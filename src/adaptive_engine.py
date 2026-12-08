"""Motor de Ajuste Dinámico de Dificultad (DDA) para AstroMath Invaders.

Calcula y acota ``difficulty_mod`` en ``[0.8, 1.3]`` a partir del desempeño
matemático y arcade del jugador, y traduce ese factor en parámetros de oleada.
"""

from __future__ import annotations

from typing import Final, Optional, TypedDict

import numpy as np
import pandas as pd

MIN_DIFFICULTY_MOD: Final[float] = 0.8
MAX_DIFFICULTY_MOD: Final[float] = 1.3
DEFAULT_DIFFICULTY_MOD: Final[float] = 1.0

MODE_INTENSITY_FACTOR: Final[dict[str, float]] = {
    "basico": 1.00,
    "intermedio": 1.12,
    "avanzado": 1.24,
}


class DDAAdjustment(TypedDict):
    """Resultado de actualizar el modificador de dificultad tras un reto."""

    previous_mod: float
    new_mod: float
    delta: float
    dda_status: str
    feedback: str


class WaveConfig(TypedDict):
    """Configuración jugable de una oleada arcade Space Invaders + Galaga."""

    modo: str
    nivel: int
    difficulty_mod: float
    enemy_rows: int
    enemy_cols: int
    total_enemies: int
    enemy_speed_px: float
    enemy_drop_px: int
    enemy_fire_interval_ms: int
    enemy_bullet_speed_px: float
    galaga_dive_enabled: bool
    galaga_dive_interval_ms: int
    max_concurrent_divers: int
    dive_speed_px: float
    ufo_spawn_interval_ms: int
    ufo_bonus_points: int
    points_per_enemy: int
    wave_clear_bonus: int
    math_bonus_points: int
    dda_status: str
    dda_feedback: str


def clamp_difficulty(value: float) -> float:
    """Acota cualquier valor numérico al rango permitido [0.8, 1.3]."""
    try:
        numeric = float(value)
        if not np.isfinite(numeric):
            return DEFAULT_DIFFICULTY_MOD
    except (TypeError, ValueError):
        return DEFAULT_DIFFICULTY_MOD
    return round(float(np.clip(numeric, MIN_DIFFICULTY_MOD, MAX_DIFFICULTY_MOD)), 2)


def classify_dda_status(difficulty_mod: float) -> tuple[str, str]:
    """Clasifica el nivel de ajuste DDA en una etiqueta legible y feedback."""
    mod = clamp_difficulty(difficulty_mod)
    if mod <= 0.90:
        return (
            "refuerzo",
            "Modo Refuerzo activo: oleada más controlada para consolidar precisión matemática.",
        )
    if mod >= 1.12:
        return (
            "desafio",
            "Modo Desafío activo: ¡alto dominio! Enemigos más rápidos y mayores recompensas.",
        )
    return (
        "equilibrado",
        "Ritmo Equilibrado: dificultad sincronizada con tu desempeño actual.",
    )


def update_difficulty_mod(
    current_mod: float,
    *,
    math_correct: bool,
    math_time_sec: float,
    math_attempts: int = 1,
    used_hint: bool = False,
    arcade_shot_accuracy: float = 0.5,
    streak_correct: int = 0,
    streak_wrong: int = 0,
) -> DDAAdjustment:
    """Calcula el nuevo ``difficulty_mod`` en ``[0.8, 1.3]`` tras completar un reto."""
    prev = clamp_difficulty(current_mod)
    delta = 0.0

    safe_time = max(0.0, float(math_time_sec))
    safe_attempts = max(1, int(math_attempts))
    safe_acc = float(np.clip(arcade_shot_accuracy, 0.0, 1.0))

    if math_correct:
        # Incremento base por respuesta correcta
        delta += 0.04
        # Bonificación por dominio rápido sin pistas al primer intento
        if safe_attempts == 1 and not used_hint and safe_time <= 12.0:
            delta += 0.04
        elif safe_attempts == 1 and not used_hint:
            delta += 0.02
        elif used_hint:
            delta -= 0.02

        # Racha sostenida de aciertos
        if streak_correct >= 3:
            delta += 0.03

        # Ajuste ligero por precisión arcade destacada
        if safe_acc >= 0.70:
            delta += 0.02
    else:
        # Reducción para evitar frustración
        delta -= 0.07
        if used_hint:
            delta -= 0.02
        if safe_attempts >= 3 or streak_wrong >= 2:
            delta -= 0.04

    new_mod = clamp_difficulty(prev + delta)
    status, feedback = classify_dda_status(new_mod)
    return {
        "previous_mod": prev,
        "new_mod": new_mod,
        "delta": round(new_mod - prev, 2),
        "dda_status": status,
        "feedback": feedback,
    }


def estimate_initial_difficulty_from_history(
    df: pd.DataFrame,
    player_alias: Optional[str] = None,
    modo: Optional[str] = None,
    window: int = 5,
) -> float:
    """Estima ``difficulty_mod`` inicial a partir de los últimos registros históricos."""
    if df is None or df.empty:
        return DEFAULT_DIFFICULTY_MOD

    filtered = df
    if player_alias:
        alias_norm = player_alias.strip().lower()
        alias_mask = filtered["player_alias"].astype(str).str.strip().str.lower() == alias_norm
        if alias_mask.any():
            filtered = filtered.loc[alias_mask]

    if modo:
        mode_norm = modo.strip().lower()
        mode_mask = filtered["modo"].astype(str).str.strip().str.lower() == mode_norm
        if mode_mask.any():
            filtered = filtered.loc[mode_mask]

    if filtered.empty:
        return DEFAULT_DIFFICULTY_MOD

    recent = filtered.tail(max(1, window))
    last_mod = clamp_difficulty(float(recent["difficulty_mod"].iloc[-1]))
    recent_acc = float(recent["math_correct"].astype("bool").mean())

    # Suavizado ligero hacia el desempeño reciente
    if recent_acc >= 0.85:
        return clamp_difficulty(last_mod + 0.03)
    if recent_acc <= 0.45:
        return clamp_difficulty(last_mod - 0.05)
    return last_mod


def build_wave_config(
    modo: str,
    nivel: int,
    difficulty_mod: float = DEFAULT_DIFFICULTY_MOD,
) -> WaveConfig:
    """Construye la configuración completa de una oleada arcade para el nivel dado."""
    mode_norm = str(modo).strip().lower()
    if mode_norm not in MODE_INTENSITY_FACTOR:
        raise ValueError(f"Modo inválido '{modo}'.")
    if not isinstance(nivel, int) or not (1 <= nivel <= 10):
        raise ValueError(f"Nivel inválido '{nivel}'. Debe estar entre 1 y 10.")

    mod = clamp_difficulty(difficulty_mod)
    mode_scale = MODE_INTENSITY_FACTOR[mode_norm]
    level_idx = nivel - 1

    # Formación estilo Space Invaders (crece progresivamente con nivel y DDA)
    enemy_rows = min(5, 3 + (nivel // 4))
    base_cols = 6 + (nivel // 3)
    col_adjust = 1 if mod >= 1.18 else (-1 if mod <= 0.86 else 0)
    enemy_cols = int(np.clip(base_cols + col_adjust, 5, 10))
    total_enemies = enemy_rows * enemy_cols

    # Velocidad lateral y descenso (en px/segundo a 60 FPS)
    enemy_speed_px = round((58.0 + level_idx * 9.5) * mode_scale * mod, 2)
    enemy_drop_px = int(14 + (nivel // 3) * 3)

    # Cadencia de disparo enemigo (menor intervalo = mayor presión)
    raw_fire_ms = (1550.0 - level_idx * 85.0) / (mode_scale * mod)
    enemy_fire_interval_ms = int(np.clip(raw_fire_ms, 480, 1900))
    enemy_bullet_speed_px = round((220.0 + level_idx * 16.0) * mod, 2)

    # Mecánica de picadas estilo Galaga (1981)
    galaga_dive_enabled = nivel >= 2 or mode_norm != "basico" or mod >= 1.05
    raw_dive_ms = (4600.0 - level_idx * 260.0) / (mode_scale * mod)
    galaga_dive_interval_ms = int(np.clip(raw_dive_ms, 1500, 5200))
    max_concurrent_divers = int(np.clip(1 + (nivel // 4) + (1 if mod >= 1.15 else 0), 1, 4))
    dive_speed_px = round((195.0 + level_idx * 15.0) * mode_scale * mod, 2)

    # OVNI bonus periódico
    ufo_spawn_interval_ms = int(np.clip(14000 - level_idx * 500, 9000, 14500))
    ufo_bonus_points = int(round((150 + nivel * 35) * mod))

    # Puntuación escalada por dificultad para recompensar el riesgo
    points_per_enemy = int(round((20 + nivel * 6) * mode_scale * mod))
    wave_clear_bonus = int(round((120 + nivel * 45) * mode_scale * mod))
    math_bonus_points = int(round((180 + nivel * 50) * mode_scale * mod))

    dda_status, dda_feedback = classify_dda_status(mod)

    return {
        "modo": mode_norm,
        "nivel": nivel,
        "difficulty_mod": mod,
        "enemy_rows": enemy_rows,
        "enemy_cols": enemy_cols,
        "total_enemies": total_enemies,
        "enemy_speed_px": enemy_speed_px,
        "enemy_drop_px": enemy_drop_px,
        "enemy_fire_interval_ms": enemy_fire_interval_ms,
        "enemy_bullet_speed_px": enemy_bullet_speed_px,
        "galaga_dive_enabled": galaga_dive_enabled,
        "galaga_dive_interval_ms": galaga_dive_interval_ms,
        "max_concurrent_divers": max_concurrent_divers,
        "dive_speed_px": dive_speed_px,
        "ufo_spawn_interval_ms": ufo_spawn_interval_ms,
        "ufo_bonus_points": ufo_bonus_points,
        "points_per_enemy": points_per_enemy,
        "wave_clear_bonus": wave_clear_bonus,
        "math_bonus_points": math_bonus_points,
        "dda_status": dda_status,
        "dda_feedback": dda_feedback,
    }