"""Pipeline de ingesta, validación, limpieza y analítica para AstroMath Invaders.

Gestiona el archivo ``data/telemetry.csv`` usando exclusivamente la biblioteca
estándar de Python, Pandas y NumPy.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path
from typing import Any, Final, Optional, TypedDict
import uuid

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Esquema oficial definido en la Etapa 1 (15 columnas obligatorias)
TELEMETRY_COLUMNS: Final[tuple[str, ...]] = (
    "session_id",
    "player_alias",
    "timestamp",
    "modo",
    "nivel",
    "tema",
    "arcade_score",
    "shots_fired",
    "shots_hit",
    "wave_time_sec",
    "math_time_sec",
    "math_attempts",
    "used_hint",
    "math_correct",
    "difficulty_mod",
)

COLUMN_DTYPES: Final[dict[str, str]] = {
    "session_id": "string",
    "player_alias": "string",
    "timestamp": "string",
    "modo": "string",
    "nivel": "int64",
    "tema": "string",
    "arcade_score": "int64",
    "shots_fired": "int64",
    "shots_hit": "int64",
    "wave_time_sec": "float64",
    "math_time_sec": "float64",
    "math_attempts": "int64",
    "used_hint": "bool",
    "math_correct": "bool",
    "difficulty_mod": "float64",
}

VALID_MODES: Final[frozenset[str]] = frozenset({"basico", "intermedio", "avanzado"})
MIN_LEVEL: Final[int] = 1
MAX_LEVEL: Final[int] = 10
MIN_DIFFICULTY_MOD: Final[float] = 0.8
MAX_DIFFICULTY_MOD: Final[float] = 1.3
DEFAULT_DIFFICULTY_MOD: Final[float] = 1.0

# Parámetros de ponderación para el Índice de Dominio (mastery_index: 0 a 100)
MASTERY_WEIGHT_ACCURACY: Final[float] = 0.60
MASTERY_WEIGHT_SPEED: Final[float] = 0.25
MASTERY_WEIGHT_NO_HINT: Final[float] = 0.15
FAST_MATH_TIME_SEC: Final[float] = 3.0
SLOW_MATH_TIME_SEC: Final[float] = 30.0

# En nivel de módulo de src/data_pipeline.py:
TOPICS_BY_MODE: Final[dict[str, tuple[str, ...]]] = {
    "basico": (
        "suma_resta_positivos",
        "multiplicacion_1_2_digitos",
        "division_exacta",
        "ley_de_signos",
        "pemdas_sin_parentesis",
        "pemdas_con_parentesis",
        "potencias_raices_exactas",
        "fracciones_igual_denominador",
        "fracciones_distinto_denominador",
        "porcentajes_regla_de_tres",
    ),
    "intermedio": (
        "evaluacion_expresiones",
        "reduccion_terminos_semejantes",
        "leyes_exponentes_evaluadas",
        "propiedad_distributiva_evaluada",
        "ecuacion_lineal_1_paso",
        "ecuacion_lineal_2_pasos",
        "ecuacion_x_ambos_lados",
        "ecuacion_parentesis_signos_negativos",
        "evaluacion_productos_notables",
        "sistema_2x2_valor_x",
    ),
    "avanzado": (
        "media_aritmetica",
        "mediana_moda",
        "rango_desviacion_media",
        "probabilidad_clasica_laplace",
        "regla_del_complemento",
        "eventos_mutuamente_excluyentes",
        "eventos_independientes",
        "varianza_desviacion_estandar",
        "permutaciones_combinaciones",
        "probabilidad_condicional_simple",
    ),
}

_TRUE_TOKENS: Final[frozenset[str]] = frozenset({"true", "1", "1.0", "yes", "si", "sí", "t"})
_FALSE_TOKENS: Final[frozenset[str]] = frozenset({"false", "0", "0.0", "no", "f"})


class MathTimeStats(TypedDict):
    """Estadísticos descriptivos de tiempo de resolución matemática."""

    mean: float
    median: float
    p90: float


class AnalyticsSummary(TypedDict):
    """Estructura tipada del resumen analítico de telemetría."""

    total_records: int
    global_math_accuracy: float
    topic_mastery_map: dict[str, float]
    math_time_sec_stats: MathTimeStats
    arcade_shot_accuracy: float
    overall_shot_accuracy: float
    hint_usage_rate: float
    mastery_index: float
    weakest_topic: Optional[str]
    strongest_topic: Optional[str]


def create_empty_telemetry_df() -> pd.DataFrame:
    """Inicializa un DataFrame vacío con las 15 columnas exactas y tipos consistentes."""
    return pd.DataFrame(
        {col: pd.Series(dtype=COLUMN_DTYPES[col]) for col in TELEMETRY_COLUMNS},
        columns=list(TELEMETRY_COLUMNS),
    )


def _safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Realiza una división flotante segura capturando explícitamente ZeroDivisionError."""
    try:
        if np.isnan(numerator) or np.isnan(denominator):
            return default
        result = float(numerator) / float(denominator)
        return result if np.isfinite(result) else default
    except ZeroDivisionError:
        logger.debug("División por cero detectada (numerador=%s). Retornando %s.", numerator, default)
        return default


def _coerce_boolean_series(series: pd.Series) -> pd.Series:
    """Convierte de forma segura una serie heterogénea a booleano sin lanzar excepciones."""

    def _parse_value(val: Any) -> bool:
        if pd.isna(val):
            return False
        if isinstance(val, (bool, np.bool_)):
            return bool(val)
        if isinstance(val, (int, float, np.integer, np.floating)):
            return bool(val != 0)
        token = str(val).strip().lower()
        if token in _TRUE_TOKENS:
            return True
        if token in _FALSE_TOKENS:
            return False
        return False

    return series.map(_parse_value).astype("bool")


def load_telemetry(filepath: str | Path = "data/telemetry.csv") -> pd.DataFrame:
    """Lee ``data/telemetry.csv`` de forma segura respetando el esquema de 15 columnas.

    Si el archivo no existe, está vacío o no puede parsearse, retorna un DataFrame
    vacío con las 15 columnas obligatorias sin interrumpir la ejecución.
    """
    csv_path = Path(filepath)

    try:
        raw_df = pd.read_csv(csv_path, encoding="utf-8")
    except FileNotFoundError:
        logger.warning(
            "Archivo de telemetría no encontrado en '%s'. Inicializando DataFrame vacío.",
            csv_path,
        )
        return create_empty_telemetry_df()
    except pd.errors.EmptyDataError:
        logger.warning(
            "Archivo de telemetría vacío en '%s'. Inicializando DataFrame vacío.",
            csv_path,
        )
        return create_empty_telemetry_df()
    except (pd.errors.ParserError, UnicodeDecodeError, OSError) as exc:
        logger.error("Error de lectura en '%s': %s. Inicializando DataFrame vacío.", csv_path, exc)
        return create_empty_telemetry_df()

    if raw_df.empty and len(raw_df.columns) == 0:
        return create_empty_telemetry_df()

    # Normalizar nombres de columnas (espacios accidentales en encabezados)
    raw_df.columns = [str(col).strip() for col in raw_df.columns]

    # Garantizar las 15 columnas exactas en el orden oficial
    for col in TELEMETRY_COLUMNS:
        if col not in raw_df.columns:
            logger.warning("Columna faltante '%s' en '%s'. Rellenando con NaN.", col, csv_path)
            raw_df[col] = np.nan

    aligned_df = raw_df.loc[:, list(TELEMETRY_COLUMNS)].copy()
    if aligned_df.empty:
        return create_empty_telemetry_df()

    return aligned_df


def clean_and_validate_telemetry(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia duplicados, valida tipos numéricos y aplica reglas de dominio.

    Reglas aplicadas:
    - Descarta filas duplicadas.
    - Descarta filas sin ``modo`` válido o sin ``nivel`` entero en ``[1, 10]``.
    - Coacciona tipos numéricos con ``pd.to_numeric(..., errors="coerce")``.
    - Garantiza ``shots_hit <= shots_fired`` y contadores no negativos.
    - Acota ``difficulty_mod`` al rango cerrado ``[0.8, 1.3]``.
    """
    if df is None or df.empty:
        return create_empty_telemetry_df()

    try:
        working = df.copy()
        working.columns = [str(col).strip() for col in working.columns]

        # Verificar columnas críticas obligatorias; lanza KeyError si faltan
        _ = working["modo"]
        _ = working["nivel"]

        for col in TELEMETRY_COLUMNS:
            if col not in working.columns:
                working[col] = np.nan

        working = working.loc[:, list(TELEMETRY_COLUMNS)].copy()
    except KeyError as exc:
        logger.error(
            "Columna crítica ausente durante validación (%s). Retornando DataFrame vacío.",
            exc,
        )
        return create_empty_telemetry_df()

    # Normalizar cadenas clave antes de deduplicar para detectar duplicados con espacios
    for str_col in ("session_id", "player_alias", "timestamp", "modo", "tema"):
        working[str_col] = working[str_col].where(working[str_col].notna(), np.nan)
        non_null_mask = working[str_col].notna()
        working.loc[non_null_mask, str_col] = (
            working.loc[non_null_mask, str_col].astype(str).str.strip()
        )
        working.loc[working[str_col] == "", str_col] = np.nan

    working = working.drop_duplicates().copy()

    # Validar 'modo' y 'nivel' y descartar filas corruptas
    working["modo"] = working["modo"].str.lower()
    valid_mode_mask = working["modo"].isin(VALID_MODES)

    coerced_level = pd.to_numeric(working["nivel"], errors="coerce")
    valid_level_mask = (
        coerced_level.notna()
        & (np.floor(coerced_level) == coerced_level)
        & coerced_level.between(MIN_LEVEL, MAX_LEVEL)
    )

    working = working.loc[valid_mode_mask & valid_level_mask].copy()
    if working.empty:
        return create_empty_telemetry_df()

    try:
        working["nivel"] = (
            pd.to_numeric(working["nivel"], errors="coerce").astype("int64")
        )

        # Rellenar identificadores y metadatos faltantes en filas ya válidas
        working["session_id"] = working["session_id"].fillna("unknown_session").astype("string")
        working["player_alias"] = working["player_alias"].fillna("anon").astype("string")
        working["timestamp"] = (
            working["timestamp"]
            .fillna(datetime.now(timezone.utc).isoformat(timespec="seconds"))
            .astype("string")
        )
        working["modo"] = working["modo"].astype("string")
        working["tema"] = working["tema"].fillna("general").str.lower().astype("string")

        # Coerción numérica segura para métricas arcade
        working["arcade_score"] = (
            pd.to_numeric(working["arcade_score"], errors="coerce")
            .fillna(0)
            .clip(lower=0)
            .round()
            .astype("int64")
        )
        working["shots_fired"] = (
            pd.to_numeric(working["shots_fired"], errors="coerce")
            .fillna(0)
            .clip(lower=0)
            .round()
            .astype("int64")
        )
        working["shots_hit"] = (
            pd.to_numeric(working["shots_hit"], errors="coerce")
            .fillna(0)
            .clip(lower=0)
            .round()
            .astype("int64")
        )
        # Regla de integridad: shots_hit nunca puede superar a shots_fired
        working["shots_hit"] = np.minimum(
            working["shots_hit"].to_numpy(dtype=np.int64),
            working["shots_fired"].to_numpy(dtype=np.int64),
        ).astype("int64")

        # Coerción numérica segura para tiempos e intentos
        working["wave_time_sec"] = (
            pd.to_numeric(working["wave_time_sec"], errors="coerce")
            .fillna(0.0)
            .clip(lower=0.0)
            .astype("float64")
        )
        # Tiempos matemáticos corruptos o negativos se marcan como NaN para no sesgar p90
        math_time = pd.to_numeric(working["math_time_sec"], errors="coerce")
        working["math_time_sec"] = math_time.where(math_time >= 0.0, np.nan).astype("float64")

        working["math_attempts"] = (
            pd.to_numeric(working["math_attempts"], errors="coerce")
            .fillna(1)
            .clip(lower=1)
            .round()
            .astype("int64")
        )

        # Coerción segura de booleanos
        working["used_hint"] = _coerce_boolean_series(working["used_hint"])
        working["math_correct"] = _coerce_boolean_series(working["math_correct"])

        # Regla de integridad: difficulty_mod acotado en [0.8, 1.3]
        working["difficulty_mod"] = (
            pd.to_numeric(working["difficulty_mod"], errors="coerce")
            .fillna(DEFAULT_DIFFICULTY_MOD)
            .clip(lower=MIN_DIFFICULTY_MOD, upper=MAX_DIFFICULTY_MOD)
            .astype("float64")
        )
    except (ValueError, TypeError) as exc:
        logger.error("Error de conversión de tipos durante limpieza: %s", exc)
        return create_empty_telemetry_df()

    # Eliminar duplicados residuales tras la normalización de tipos
    working = working.drop_duplicates().reset_index(drop=True)
    return working.loc[:, list(TELEMETRY_COLUMNS)]


def compute_shot_accuracy_series(df: pd.DataFrame) -> pd.Series:
    """Calcula la precisión de disparo por fila evitando división por cero."""
    if df.empty:
        return pd.Series(dtype="float64", name="arcade_shot_accuracy")

    try:
        shots_fired = pd.to_numeric(df["shots_fired"], errors="coerce").fillna(0).to_numpy(dtype=np.float64)
        shots_hit = pd.to_numeric(df["shots_hit"], errors="coerce").fillna(0).to_numpy(dtype=np.float64)
    except KeyError as exc:
        logger.error("Columna faltante al calcular precisión de disparo: %s", exc)
        return pd.Series(0.0, index=df.index, dtype="float64", name="arcade_shot_accuracy")

    safe_hits = np.minimum(np.maximum(shots_hit, 0.0), np.maximum(shots_fired, 0.0))
    accuracy = np.where(shots_fired > 0.0, np.divide(safe_hits, np.where(shots_fired > 0.0, shots_fired, 1.0)), 0.0)
    return pd.Series(accuracy, index=df.index, dtype="float64", name="arcade_shot_accuracy")


def _compute_mastery_index(
    global_math_accuracy: float,
    mean_math_time_sec: float,
    hint_usage_rate: float,
) -> float:
    """Calcula el Índice de Dominio en escala [0, 100].

    Ponderación:
    - 60% tasa de acierto matemático.
    - 25% velocidad de resolución (1.0 si <= 3s, decaimiento lineal hasta 0.0 en >= 30s).
    - 15% autonomía sin pistas (1 - hint_usage_rate).
    """
    accuracy_component = float(np.clip(global_math_accuracy, 0.0, 1.0))

    if mean_math_time_sec <= 0.0:
        speed_component = 0.0
    else:
        time_span = SLOW_MATH_TIME_SEC - FAST_MATH_TIME_SEC
        normalized_delay = _safe_divide(mean_math_time_sec - FAST_MATH_TIME_SEC, time_span, default=1.0)
        speed_component = float(np.clip(1.0 - normalized_delay, 0.0, 1.0))

    no_hint_component = float(np.clip(1.0 - hint_usage_rate, 0.0, 1.0))

    raw_index = (
        MASTERY_WEIGHT_ACCURACY * accuracy_component
        + MASTERY_WEIGHT_SPEED * speed_component
        + MASTERY_WEIGHT_NO_HINT * no_hint_component
    ) * 100.0
    return round(float(np.clip(raw_index, 0.0, 100.0)), 2)


def compute_analytics_summary(df: pd.DataFrame) -> AnalyticsSummary:
    """Calcula el resumen analítico completo usando Pandas y NumPy."""
    empty_summary: AnalyticsSummary = {
        "total_records": 0,
        "global_math_accuracy": 0.0,
        "topic_mastery_map": {},
        "math_time_sec_stats": {"mean": 0.0, "median": 0.0, "p90": 0.0},
        "arcade_shot_accuracy": 0.0,
        "overall_shot_accuracy": 0.0,
        "hint_usage_rate": 0.0,
        "mastery_index": 0.0,
        "weakest_topic": None,
        "strongest_topic": None,
    }

    if df is None or df.empty:
        return empty_summary

    try:
        total_records = int(len(df))
        math_correct = df["math_correct"].astype("bool")
        used_hint = df["used_hint"].astype("bool")

        global_math_accuracy = round(
            _safe_divide(float(math_correct.sum()), float(total_records)),
            4,
        )
        hint_usage_rate = round(
            _safe_divide(float(used_hint.sum()), float(total_records)),
            4,
        )

        # Tasa de acierto matemático por tema
        grouped_topics = (
            df.assign(_correct_num=math_correct.astype("float64"))
            .groupby("tema", sort=True)["_correct_num"]
            .mean()
        )
        topic_mastery_map: dict[str, float] = {
            str(topic): round(float(rate), 4)
            for topic, rate in grouped_topics.items()
        }

        # Detección determinista de tema más débil y más fuerte
        if topic_mastery_map:
            sorted_topics = sorted(topic_mastery_map.keys())
            weakest_topic: Optional[str] = min(sorted_topics, key=lambda t: topic_mastery_map[t])
            strongest_topic: Optional[str] = max(sorted_topics, key=lambda t: topic_mastery_map[t])
        else:
            weakest_topic = None
            strongest_topic = None

        # Estadísticos de tiempo matemático (promedio, mediana y percentil 90)
        valid_times = df["math_time_sec"].dropna().to_numpy(dtype=np.float64)
        if valid_times.size > 0:
            mean_time = round(float(np.mean(valid_times)), 3)
            median_time = round(float(np.median(valid_times)), 3)
            p90_time = round(float(np.percentile(valid_times, 90)), 3)
        else:
            mean_time, median_time, p90_time = 0.0, 0.0, 0.0

        # Precisión de disparo arcade (promedio por registro y tasa agregada global)
        shot_acc_series = compute_shot_accuracy_series(df)
        arcade_shot_accuracy = round(float(np.mean(shot_acc_series.to_numpy(dtype=np.float64))), 4)

        total_hits = float(df["shots_hit"].sum())
        total_fired = float(df["shots_fired"].sum())
        overall_shot_accuracy = round(_safe_divide(total_hits, total_fired, default=0.0), 4)

        mastery_index = _compute_mastery_index(
            global_math_accuracy=global_math_accuracy,
            mean_math_time_sec=mean_time,
            hint_usage_rate=hint_usage_rate,
        )
    except (KeyError, ValueError) as exc:
        logger.error("Error al calcular el resumen analítico: %s", exc)
        return empty_summary

    return {
        "total_records": total_records,
        "global_math_accuracy": global_math_accuracy,
        "topic_mastery_map": topic_mastery_map,
        "math_time_sec_stats": {
            "mean": mean_time,
            "median": median_time,
            "p90": p90_time,
        },
        "arcade_shot_accuracy": arcade_shot_accuracy,
        "overall_shot_accuracy": overall_shot_accuracy,
        "hint_usage_rate": hint_usage_rate,
        "mastery_index": mastery_index,
        "weakest_topic": weakest_topic,
        "strongest_topic": strongest_topic,
    }


def generate_synthetic_telemetry(
    n_rows: int = 100,
    filepath: str | Path = "data/telemetry.csv",
    seed: Optional[int] = 42,
) -> pd.DataFrame:
    """Genera datos sintéticos realistas respetando las 15 columnas y los guarda en CSV.

    Incluye variaciones realistas de desempeño por modo/tema y algunos casos de
    ``shots_fired == 0`` para ejercitar la protección contra división por cero.
    """
    if not isinstance(n_rows, int) or n_rows < 0:
        raise ValueError(f"n_rows debe ser un entero mayor o igual a 0; recibido: {n_rows!r}")

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if n_rows == 0:
        empty_df = create_empty_telemetry_df()
        empty_df.to_csv(output_path, index=False, encoding="utf-8")
        return empty_df

    rng = np.random.default_rng(seed)
    aliases = ("NovaPilot", "VectorX", "EulerAce", "CosmoKid", "Gauss99")
    modes = ("basico", "intermedio", "avanzado")
    mode_probs = (0.40, 0.35, 0.25)

    # Habilidad base por tema para producir weakest_topic y strongest_topic diferenciados
    # Dentro de generate_synthetic_telemetry() en src/data_pipeline.py:
    topic_base_accuracy: dict[str, float] = {
        # Básico (Aritmética)
        "suma_resta_positivos": 0.94,
        "multiplicacion_1_2_digitos": 0.90,
        "division_exacta": 0.87,
        "ley_de_signos": 0.82,
        "pemdas_sin_parentesis": 0.80,
        "pemdas_con_parentesis": 0.77,
        "potencias_raices_exactas": 0.81,
        "fracciones_igual_denominador": 0.78,
        "fracciones_distinto_denominador": 0.72,
        "porcentajes_regla_de_tres": 0.75,
        # Intermedio (Álgebra Básica)
        "evaluacion_expresiones": 0.83,
        "reduccion_terminos_semejantes": 0.80,
        "leyes_exponentes_evaluadas": 0.76,
        "propiedad_distributiva_evaluada": 0.75,
        "ecuacion_lineal_1_paso": 0.82,
        "ecuacion_lineal_2_pasos": 0.77,
        "ecuacion_x_ambos_lados": 0.71,
        "ecuacion_parentesis_signos_negativos": 0.67,
        "evaluacion_productos_notables": 0.69,
        "sistema_2x2_valor_x": 0.64,
        # Avanzado (Probabilidad y Estadística Básica)
        "media_aritmetica": 0.82,
        "mediana_moda": 0.80,
        "rango_desviacion_media": 0.73,
        "probabilidad_clasica_laplace": 0.76,
        "regla_del_complemento": 0.78,
        "eventos_mutuamente_excluyentes": 0.72,
        "eventos_independientes": 0.68,
        "varianza_desviacion_estandar": 0.61,
        "permutaciones_combinaciones": 0.59,
        "probabilidad_condicional_simple": 0.56,
    }

    session_pool = [f"sess-{uuid.uuid4().hex[:8]}" for _ in range(max(1, n_rows // 10))]
    base_time = datetime.now(timezone.utc) - timedelta(hours=6)

    records: list[dict[str, Any]] = []
    for idx in range(n_rows):
        session_id = str(rng.choice(session_pool))
        player_alias = str(rng.choice(aliases))
        timestamp = (base_time + timedelta(seconds=idx * int(rng.integers(35, 95)))).isoformat(
            timespec="seconds"
        )
        modo = str(rng.choice(modes, p=mode_probs))
        nivel = int(rng.integers(MIN_LEVEL, MAX_LEVEL + 1))
        tema = str(rng.choice(TOPICS_BY_MODE[modo]))

        # Simular casos esporádicos con 0 disparos (~3%) y rangos realistas el resto del tiempo
        if rng.random() < 0.03:
            shots_fired = 0
            shots_hit = 0
        else:
            shots_fired = int(rng.integers(10, 65))
            hit_rate = float(np.clip(rng.normal(loc=0.62, scale=0.15), 0.10, 0.98))
            shots_hit = int(min(shots_fired, round(shots_fired * hit_rate)))

        wave_time_sec = round(float(np.clip(rng.normal(loc=32.0 + nivel * 2.5, scale=8.0), 8.0, 120.0)), 2)
        arcade_score = int(shots_hit * (15 + nivel * 5) + max(0, int((60.0 - wave_time_sec) * 4)))

        mode_time_offset = {"basico": 0.0, "intermedio": 4.0, "avanzado": 8.5}[modo]
        math_time_sec = round(
            float(np.clip(rng.gamma(shape=3.0, scale=2.6) + mode_time_offset + nivel * 0.4, 1.5, 45.0)),
            2,
        )

        # La probabilidad de acierto depende del tema, el nivel y el tiempo empleado
        base_prob = topic_base_accuracy[tema] - (nivel - 1) * 0.015
        prob_correct = float(np.clip(base_prob, 0.25, 0.97))
        used_hint = bool(rng.random() < (0.35 - 0.25 * prob_correct))
        effective_prob = float(np.clip(prob_correct + (0.08 if used_hint else 0.0), 0.25, 0.98))
        math_correct = bool(rng.random() < effective_prob)

        if math_correct:
            math_attempts = int(rng.choice((1, 2, 3), p=(0.75, 0.20, 0.05)))
        else:
            math_attempts = int(rng.choice((2, 3, 4), p=(0.40, 0.40, 0.20)))

        raw_diff = 1.0 + (0.12 if math_correct and not used_hint else -0.10) + rng.normal(0.0, 0.08)
        difficulty_mod = round(float(np.clip(raw_diff, MIN_DIFFICULTY_MOD, MAX_DIFFICULTY_MOD)), 2)

        records.append(
            {
                "session_id": session_id,
                "player_alias": player_alias,
                "timestamp": timestamp,
                "modo": modo,
                "nivel": nivel,
                "tema": tema,
                "arcade_score": arcade_score,
                "shots_fired": shots_fired,
                "shots_hit": shots_hit,
                "wave_time_sec": wave_time_sec,
                "math_time_sec": math_time_sec,
                "math_attempts": math_attempts,
                "used_hint": used_hint,
                "math_correct": math_correct,
                "difficulty_mod": difficulty_mod,
            }
        )

    synthetic_df = pd.DataFrame(records, columns=list(TELEMETRY_COLUMNS))
    cleaned_df = clean_and_validate_telemetry(synthetic_df)
    cleaned_df.to_csv(output_path, index=False, encoding="utf-8")
    logger.info("Telemetría sintética guardada en '%s' (%d filas).", output_path, len(cleaned_df))
    return cleaned_df


def run_pipeline(filepath: str | Path = "data/telemetry.csv") -> tuple[pd.DataFrame, AnalyticsSummary]:
    """Ejecuta el pipeline completo: carga segura -> limpieza/validación -> analítica."""
    raw_df = load_telemetry(filepath)
    clean_df = clean_and_validate_telemetry(raw_df)
    summary = compute_analytics_summary(clean_df)
    return clean_df, summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")

    telemetry_file = Path("data/telemetry.csv")
    if not telemetry_file.exists():
        generate_synthetic_telemetry(n_rows=100, filepath=telemetry_file)

    cleaned_data, analytics = run_pipeline(telemetry_file)
    print(f"Registros válidos procesados: {len(cleaned_data)}")
    print(json.dumps(analytics, indent=2, ensure_ascii=False))