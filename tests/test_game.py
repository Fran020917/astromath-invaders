"""Suite QA determinista para AstroMath Invaders."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.adaptive_engine import (
    build_wave_config,
    clamp_difficulty,
    update_difficulty_mod,
)
from src.app import app
from src.data_pipeline import (
    clean_and_validate_telemetry,
    compute_analytics_summary,
    generate_synthetic_telemetry,
    load_telemetry,
)
from src.math_generator import evaluate_answer, generate_challenge

MODES = ("basico", "intermedio", "avanzado")
LEVELS = tuple(range(1, 11))
ITERATIONS_PER_LEVEL = 100


# 1. ESTRÉS DE GENERACIÓN MATEMÁTICA: 3,000 EJERCICIOS (30 NIVELES x 100)
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("level", LEVELS)
def test_math_generator_stress_3000_challenges(mode: str, level: int) -> None:
    base_seed = 2026 + MODES.index(mode) * 1000 + level * 100
    for idx in range(ITERATIONS_PER_LEVEL):
        ch = generate_challenge(mode, level, seed=base_seed + idx)

        assert isinstance(ch["enunciado"], str) and ch["enunciado"].strip() != ""
        assert isinstance(ch["micro_leccion"], str) and ch["micro_leccion"].strip() != ""

        ans = float(ch["respuesta_correcta"])
        tol = float(ch["tolerancia_decimal"])
        assert math.isfinite(ans), f"Valor no finito en {mode} N{level} #{idx}"

        if mode == "avanzado" and level in (4, 5, 6, 7, 10):
            assert 0.0 <= ans <= 1.0, f"Probabilidad fuera de [0,1]: {ans} en N{level}"

        ok, parsed, err = evaluate_answer(str(ans), ans, tol)
        assert ok is True and err is None and parsed is not None


def test_evaluate_answer_handles_invalid_inputs_safely() -> None:
    for bad in ("1/0", "NaN", "Infinity", "", "__import__('os').system('echo pwn')"):
        ok, parsed, err = evaluate_answer(bad, 5.0, 0.0)
        assert ok is False and parsed is None and err is not None


# 2. MOTOR ADAPTATIVO: LÍMITES [0.8, 1.3]
def test_clamp_difficulty_strict_bounds() -> None:
    assert clamp_difficulty(0.1) == pytest.approx(0.8)
    assert clamp_difficulty(0.8) == pytest.approx(0.8)
    assert clamp_difficulty(1.05) == pytest.approx(1.05)
    assert clamp_difficulty(1.3) == pytest.approx(1.3)
    assert clamp_difficulty(9.9) == pytest.approx(1.3)


def test_adaptive_engine_increases_on_streak_and_caps_at_1_3() -> None:
    mod = 0.8
    history = [mod]
    for streak in range(1, 20):
        res = update_difficulty_mod(
            mod,
            math_correct=True,
            math_time_sec=7.0,
            math_attempts=1,
            used_hint=False,
            streak_correct=streak,
        )
        mod = res["new_mod"]
        assert 0.8 <= mod <= 1.3
        history.append(mod)

    assert all(a <= b for a, b in zip(history, history[1:]))
    assert history[-1] == pytest.approx(1.3)


def test_adaptive_engine_decreases_on_failures_and_floors_at_0_8() -> None:
    mod = 1.3
    history = [mod]
    for fails in range(1, 20):
        res = update_difficulty_mod(
            mod,
            math_correct=False,
            math_time_sec=22.0,
            math_attempts=3,
            used_hint=True,
            streak_wrong=fails,
        )
        mod = res["new_mod"]
        assert 0.8 <= mod <= 1.3
        history.append(mod)

    assert all(a >= b for a, b in zip(history, history[1:]))
    assert history[-1] == pytest.approx(0.8)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("difficulty_mod", [0.8, 1.0, 1.3])
def test_build_wave_config_returns_valid_parameters(mode: str, difficulty_mod: float) -> None:
    cfg = build_wave_config(mode, 1, difficulty_mod)
    assert cfg["total_enemies"] >= 1
    assert cfg["enemy_speed_px"] > 0
    assert cfg["enemy_fire_interval_ms"] > 0


# 3. PIPELINE DE TELEMETRÍA: CSV VACÍO, CORRUPTO Y shots_fired == 0
def test_data_pipeline_missing_and_empty_csv(tmp_path: Path) -> None:
    missing_csv = tmp_path / "missing.csv"
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")

    for path in (missing_csv, empty_csv):
        df = load_telemetry(path)
        cleaned = clean_and_validate_telemetry(df)
        summary = compute_analytics_summary(cleaned)
        assert isinstance(cleaned, pd.DataFrame)
        json.dumps(summary, allow_nan=False)


def test_data_pipeline_corrupted_rows_and_zero_shots(tmp_path: Path) -> None:
    synth_path = tmp_path / "synthetic.csv"
    df_synth = generate_synthetic_telemetry(n_rows=10, filepath=synth_path, seed=7)
    assert len(df_synth.columns) == 15

    corrupt_df = df_synth.head(3).copy()
    corrupt_df.loc[:, "shots_fired"] = 0
    corrupt_df.loc[0, "shots_hit"] = 5
    corrupt_df.loc[1, "shots_hit"] = np.nan
    corrupt_df["math_time_sec"] = corrupt_df["math_time_sec"].astype(object)
    corrupt_df.loc[2, "math_time_sec"] = "corrupto"

    corrupt_csv = tmp_path / "corrupt.csv"
    corrupt_df.to_csv(corrupt_csv, index=False)

    cleaned = clean_and_validate_telemetry(load_telemetry(corrupt_csv))
    summary = compute_analytics_summary(cleaned)

    assert not cleaned.empty
    assert (cleaned["shots_hit"] <= cleaned["shots_fired"]).all()
    json.dumps(summary, allow_nan=False)


# 4. INTEGRACIÓN DE ENDPOINTS FASTAPI (src/app.py + lifespan)
@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def test_api_start_level_and_submit_answer_flow(client: TestClient) -> None:
    start_resp = client.post(
        "/api/start-level",
        json={"modo": "basico", "nivel": 1, "difficulty_mod": 1.0},
    )
    assert start_resp.status_code == 200
    payload = start_resp.json()

    submit_resp = client.post(
        "/api/submit-answer",
        json={
            "challenge_id": payload["challenge_id"],
            "session_id": payload["session_id"],
            "player_alias": "QA_Pilot",
            "user_answer": "42",
            "math_time_sec": 3.5,
            "difficulty_mod": 1.0,
        },
    )
    assert submit_resp.status_code == 200


def test_api_highscores_and_analytics_endpoints(client: TestClient) -> None:
    hs_resp = client.get("/api/highscores")
    assert hs_resp.status_code == 200

    analytics_resp = client.get("/api/analytics")
    assert analytics_resp.status_code == 200
    json.dumps(analytics_resp.json(), allow_nan=False)