"""Backend FastAPI + Uvicorn para AstroMath Invaders.

Sirve el frontend arcade, gestiona retos matemáticos por sesión, ajusta la
dificultad dinámica (DDA) y persiste telemetría (CSV) y récords (JSON).
"""

from __future__ import annotations

from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
import threading
from typing import Any, Final, Literal, Optional
import uuid

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
from pydantic import BaseModel, Field

# Asegurar resolución de importaciones tanto ejecutando `python src/app.py`
# como `uvicorn src.app:app --reload` desde la raíz del repositorio.
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.adaptive_engine import (
    DEFAULT_DIFFICULTY_MOD,
    build_wave_config,
    clamp_difficulty,
    estimate_initial_difficulty_from_history,
    update_difficulty_mod,
)
from src.data_pipeline import (
    TELEMETRY_COLUMNS,
    clean_and_validate_telemetry,
    compute_analytics_summary,
    load_telemetry,
)
from src.math_generator import (
    MathChallenge,
    evaluate_answer,
    generate_challenge,
    list_curriculum_catalog,
)

logger = logging.getLogger("astromath.app")
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")

DATA_DIR: Final[Path] = PROJECT_ROOT / "data"
TEMPLATES_DIR: Final[Path] = PROJECT_ROOT / "templates"
STATIC_DIR: Final[Path] = PROJECT_ROOT / "static"
TELEMETRY_PATH: Final[Path] = DATA_DIR / "telemetry.csv"
HIGHSCORES_PATH: Final[Path] = DATA_DIR / "highscores.json"

MAX_ACTIVE_CHALLENGES: Final[int] = 1000
MAX_HIGHSCORES: Final[int] = 50
MAX_MATH_ATTEMPTS: Final[int] = 3

ModeLiteral = Literal["basico", "intermedio", "avanzado"]

_file_lock = threading.Lock()
_challenges_lock = threading.Lock()
_active_challenges: OrderedDict[str, dict[str, Any]] = OrderedDict()

@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_storage_initialized()
    yield
app = FastAPI(
    title="AstroMath Invaders API",
    description="Arcade Space Invaders + Galaga con currículo matemático progresivo de 30 niveles y motor DDA.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# =============================================================================
# MODELOS DE ENTRADA / SALIDA (PYDANTIC)
# =============================================================================


class StartLevelRequest(BaseModel):
    player_alias: str = Field(default="Piloto", min_length=1, max_length=24)
    modo: ModeLiteral = "basico"
    nivel: int = Field(default=1, ge=1, le=10)
    session_id: Optional[str] = Field(default=None, max_length=64)
    difficulty_mod: Optional[float] = Field(default=None, ge=0.8, le=1.3)


class SubmitAnswerRequest(BaseModel):
    challenge_id: str = Field(..., min_length=1, max_length=64)
    session_id: str = Field(..., min_length=1, max_length=64)
    player_alias: str = Field(default="Piloto", min_length=1, max_length=24)
    user_answer: str = Field(..., max_length=64)
    arcade_score: int = Field(default=0, ge=0)
    shots_fired: int = Field(default=0, ge=0)
    shots_hit: int = Field(default=0, ge=0)
    wave_time_sec: float = Field(default=0.0, ge=0.0)
    math_time_sec: float = Field(default=0.0, ge=0.0)
    math_attempts: int = Field(default=1, ge=1, le=20)
    used_hint: bool = False
    difficulty_mod: float = Field(default=DEFAULT_DIFFICULTY_MOD, ge=0.8, le=1.3)
    streak_correct: int = Field(default=0, ge=0)
    streak_wrong: int = Field(default=0, ge=0)
    finalize: bool = False


class HighscoreCreateRequest(BaseModel):
    player_alias: str = Field(..., min_length=1, max_length=24)
    modo: ModeLiteral = "basico"
    nivel_alcanzado: int = Field(default=1, ge=1, le=10)
    score: int = Field(..., ge=0)
    mastery_index: float = Field(default=0.0, ge=0.0, le=100.0)


# =============================================================================
# UTILIDADES DE PERSISTENCIA SEGURA
# =============================================================================


def _ensure_storage_initialized() -> None:
    """Garantiza que existan data/, data/telemetry.csv y data/highscores.json."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not TELEMETRY_PATH.exists():
        empty_df = pd.DataFrame(columns=list(TELEMETRY_COLUMNS))
        empty_df.to_csv(TELEMETRY_PATH, index=False, encoding="utf-8")
    if not HIGHSCORES_PATH.exists():
        HIGHSCORES_PATH.write_text("[]", encoding="utf-8")


def _append_telemetry_row(row: dict[str, Any]) -> None:
    """Agrega de forma atómica y validada una fila de telemetría a data/telemetry.csv."""
    with _file_lock:
        _ensure_storage_initialized()
        row_df = pd.DataFrame([row], columns=list(TELEMETRY_COLUMNS))
        validated_df = clean_and_validate_telemetry(row_df)
        if validated_df.empty:
            logger.warning("Fila de telemetría descartada por validación: %s", row)
            return

        write_header = not TELEMETRY_PATH.exists() or TELEMETRY_PATH.stat().st_size == 0
        validated_df.to_csv(
            TELEMETRY_PATH,
            mode="a",
            header=write_header,
            index=False,
            encoding="utf-8",
        )


def _load_highscores_unlocked() -> list[dict[str, Any]]:
    _ensure_storage_initialized()
    try:
        raw = json.loads(HIGHSCORES_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [entry for entry in raw if isinstance(entry, dict)]
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Error leyendo highscores.json (%s). Reiniciando lista.", exc)
    return []


def _save_highscore_entry(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Inserta un récord en data/highscores.json ordenado por score descendente."""
    with _file_lock:
        scores = _load_highscores_unlocked()
        scores.append(entry)
        scores.sort(key=lambda item: (int(item.get("score", 0)), int(item.get("nivel_alcanzado", 1))), reverse=True)
        trimmed = scores[:MAX_HIGHSCORES]
        HIGHSCORES_PATH.write_text(
            json.dumps(trimmed, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return trimmed


def _store_active_challenge(challenge_id: str, payload: dict[str, Any]) -> None:
    with _challenges_lock:
        _active_challenges[challenge_id] = payload
        _active_challenges.move_to_end(challenge_id)
        while len(_active_challenges) > MAX_ACTIVE_CHALLENGES:
            _active_challenges.popitem(last=False)


def _get_active_challenge(challenge_id: str) -> Optional[dict[str, Any]]:
    with _challenges_lock:
        return _active_challenges.get(challenge_id)


def _pop_active_challenge(challenge_id: str) -> None:
    with _challenges_lock:
        _active_challenges.pop(challenge_id, None)


# =============================================================================
# ENDPOINTS HTTP
# =============================================================================





@app.get("/", response_class=FileResponse)
def serve_index() -> FileResponse:
    """Sirve la pantalla principal del juego arcade."""
    index_path = TEMPLATES_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No se encontró templates/index.html. Verifica la estructura del proyecto.",
        )
    return FileResponse(index_path, media_type="text/html")


@app.get("/api/curriculum")
def get_curriculum() -> dict[str, Any]:
    """Expone el catálogo oficial de los 30 niveles (3 modos × 10 niveles)."""
    return {"levels": list_curriculum_catalog()}


@app.post("/api/start-level")
def start_level(payload: StartLevelRequest) -> dict[str, Any]:
    """Inicia una oleada + estación matemática para el modo y nivel indicados."""
    alias = payload.player_alias.strip() or "Piloto"
    session_id = (payload.session_id or f"sess-{uuid.uuid4().hex[:10]}").strip()

    if payload.difficulty_mod is not None:
        current_mod = clamp_difficulty(payload.difficulty_mod)
    else:
        with _file_lock:
            hist_df = clean_and_validate_telemetry(load_telemetry(TELEMETRY_PATH))
        current_mod = estimate_initial_difficulty_from_history(
            hist_df,
            player_alias=alias,
            modo=payload.modo,
        )

    try:
        challenge: MathChallenge = generate_challenge(payload.modo, payload.nivel)
        wave_config = build_wave_config(payload.modo, payload.nivel, current_mod)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    challenge_id = f"ch-{uuid.uuid4().hex[:12]}"
    _store_active_challenge(
        challenge_id,
        {
            "challenge": challenge,
            "session_id": session_id,
            "player_alias": alias,
            "difficulty_mod": current_mod,
            "math_bonus_points": wave_config["math_bonus_points"],
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )

    return {
        "session_id": session_id,
        "challenge_id": challenge_id,
        "player_alias": alias,
        "modo": challenge["modo"],
        "nivel": challenge["nivel"],
        "tema": challenge["tema"],
        "difficulty_mod": current_mod,
        "wave_config": wave_config,
        "math_station": {
            "micro_leccion": challenge["micro_leccion"],
            "enunciado": challenge["enunciado"],
            "pista": challenge["pista"],
            "tolerancia_decimal": challenge["tolerancia_decimal"],
            "max_attempts": MAX_MATH_ATTEMPTS,
        },
    }


@app.post("/api/submit-answer")
def submit_answer(payload: SubmitAnswerRequest) -> dict[str, Any]:
    """Evalúa la respuesta matemática, aplica DDA y persiste telemetría al cerrar el reto."""
    stored = _get_active_challenge(payload.challenge_id)
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail="Reto no encontrado o ya finalizado. Solicita un nuevo nivel en /api/start-level.",
        )

    challenge: MathChallenge = stored["challenge"]
    is_correct, parsed_value, parse_error = evaluate_answer(
        user_raw_answer=payload.user_answer,
        expected_answer=challenge["respuesta_correcta"],
        tolerance=challenge["tolerancia_decimal"],
    )

    if parse_error is not None and not payload.finalize:
        return {
            "correct": False,
            "resolved": False,
            "parse_error": parse_error,
            "attempts_used": payload.math_attempts,
            "attempts_remaining": max(0, MAX_MATH_ATTEMPTS - payload.math_attempts),
            "pista": challenge["pista"],
            "respuesta_correcta": None,
            "explicacion_paso_a_paso": None,
            "math_bonus_awarded": 0,
            "dda": None,
            "next_level": None,
        }

    resolved = is_correct or payload.finalize or (payload.math_attempts >= MAX_MATH_ATTEMPTS)
    if not resolved:
        return {
            "correct": False,
            "resolved": False,
            "parse_error": None,
            "parsed_value": parsed_value,
            "attempts_used": payload.math_attempts,
            "attempts_remaining": max(0, MAX_MATH_ATTEMPTS - payload.math_attempts),
            "pista": challenge["pista"],
            "respuesta_correcta": None,
            "explicacion_paso_a_paso": None,
            "math_bonus_awarded": 0,
            "dda": None,
            "next_level": None,
        }

    # Calcular precisión arcade segura (evitando shots_hit > shots_fired y división por cero)
    safe_shots_fired = max(0, int(payload.shots_fired))
    safe_shots_hit = min(safe_shots_fired, max(0, int(payload.shots_hit)))
    shot_accuracy = (safe_shots_hit / safe_shots_fired) if safe_shots_fired > 0 else 0.0

    # Bonificación de puntos matemáticos (reducida si usó pista o múltiples intentos)
    base_math_bonus = int(stored.get("math_bonus_points", 200))
    if is_correct:
        hint_factor = 0.75 if payload.used_hint else 1.0
        attempt_factor = max(0.5, 1.0 - 0.15 * (payload.math_attempts - 1))
        math_bonus_awarded = int(round(base_math_bonus * hint_factor * attempt_factor))
    else:
        math_bonus_awarded = 0

    total_arcade_score = int(payload.arcade_score) + math_bonus_awarded

    dda_result = update_difficulty_mod(
        current_mod=payload.difficulty_mod,
        math_correct=is_correct,
        math_time_sec=payload.math_time_sec,
        math_attempts=payload.math_attempts,
        used_hint=payload.used_hint,
        arcade_shot_accuracy=shot_accuracy,
        streak_correct=payload.streak_correct + (1 if is_correct else 0),
        streak_wrong=0 if is_correct else (payload.streak_wrong + 1),
    )

    # Persistir fila en data/telemetry.csv cumpliendo las 15 columnas exactas
    telemetry_row: dict[str, Any] = {
        "session_id": payload.session_id.strip(),
        "player_alias": payload.player_alias.strip() or "Piloto",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "modo": challenge["modo"],
        "nivel": challenge["nivel"],
        "tema": challenge["tema"],
        "arcade_score": total_arcade_score,
        "shots_fired": safe_shots_fired,
        "shots_hit": safe_shots_hit,
        "wave_time_sec": round(float(payload.wave_time_sec), 2),
        "math_time_sec": round(float(payload.math_time_sec), 2),
        "math_attempts": int(payload.math_attempts),
        "used_hint": bool(payload.used_hint),
        "math_correct": bool(is_correct),
        "difficulty_mod": dda_result["new_mod"],
    }
    _append_telemetry_row(telemetry_row)
    _pop_active_challenge(payload.challenge_id)

    next_level = challenge["nivel"] + 1 if (is_correct and challenge["nivel"] < 10) else challenge["nivel"]
    mode_completed = bool(is_correct and challenge["nivel"] == 10)

    return {
        "correct": is_correct,
        "resolved": True,
        "parse_error": parse_error,
        "parsed_value": parsed_value,
        "attempts_used": payload.math_attempts,
        "attempts_remaining": 0,
        "pista": challenge["pista"],
        "respuesta_correcta": challenge["respuesta_correcta"],
        "explicacion_paso_a_paso": challenge["explicacion_paso_a_paso"],
        "math_bonus_awarded": math_bonus_awarded,
        "total_arcade_score": total_arcade_score,
        "dda": dda_result,
        "next_level": next_level,
        "mode_completed": mode_completed,
    }


@app.get("/api/highscores")
def get_highscores(
    modo: Optional[ModeLiteral] = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
) -> dict[str, Any]:
    """Devuelve el tablero de récords guardado en data/highscores.json."""
    with _file_lock:
        scores = _load_highscores_unlocked()

    if modo is not None:
        scores = [s for s in scores if s.get("modo") == modo]

    return {"highscores": scores[:limit], "total": len(scores)}


@app.post("/api/highscores")
def post_highscore(payload: HighscoreCreateRequest) -> dict[str, Any]:
    """Registra una puntuación final de partida en data/highscores.json."""
    entry = {
        "id": uuid.uuid4().hex[:8],
        "player_alias": payload.player_alias.strip() or "Piloto",
        "modo": payload.modo,
        "nivel_alcanzado": payload.nivel_alcanzado,
        "score": payload.score,
        "mastery_index": round(float(payload.mastery_index), 2),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    updated = _save_highscore_entry(entry)
    rank = next((idx + 1 for idx, item in enumerate(updated) if item.get("id") == entry["id"]), None)
    return {"saved": entry, "rank": rank, "highscores": updated[:15]}


@app.get("/api/analytics")
def get_analytics(
    player_alias: Optional[str] = Query(default=None),
    modo: Optional[ModeLiteral] = Query(default=None),
) -> dict[str, Any]:
    """Calcula y expone métricas analíticas desde data/telemetry.csv vía data_pipeline."""
    with _file_lock:
        raw_df = load_telemetry(TELEMETRY_PATH)

    clean_df = clean_and_validate_telemetry(raw_df)

    if player_alias:
        alias_norm = player_alias.strip().lower()
        clean_df = clean_df.loc[
            clean_df["player_alias"].astype(str).str.strip().str.lower() == alias_norm
        ].copy()

    if modo:
        clean_df = clean_df.loc[clean_df["modo"] == modo].copy()

    summary = compute_analytics_summary(clean_df)

    # Desglose rápido por modo y últimos 12 eventos para la vista de analítica
    mode_breakdown: dict[str, dict[str, Any]] = {}
    for mode_key in ("basico", "intermedio", "avanzado"):
        sub_df = clean_df.loc[clean_df["modo"] == mode_key]
        if not sub_df.empty:
            sub_summary = compute_analytics_summary(sub_df)
            mode_breakdown[mode_key] = {
                "records": sub_summary["total_records"],
                "math_accuracy": sub_summary["global_math_accuracy"],
                "mastery_index": sub_summary["mastery_index"],
                "arcade_shot_accuracy": sub_summary["arcade_shot_accuracy"],
            }
        else:
            mode_breakdown[mode_key] = {
                "records": 0,
                "math_accuracy": 0.0,
                "mastery_index": 0.0,
                "arcade_shot_accuracy": 0.0,
            }

    recent_records: list[dict[str, Any]] = []
    if not clean_df.empty:
        tail_df = clean_df.tail(12).iloc[::-1]
        recent_records = tail_df.to_dict(orient="records")

    return {
        "summary": summary,
        "mode_breakdown": mode_breakdown,
        "recent_records": recent_records,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.app:app", host="127.0.0.1", port=8000, reload=True)