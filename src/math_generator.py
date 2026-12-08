"""Generador procedural de retos matemáticos (30 niveles) para AstroMath Invaders.

Implementa generación inversa para evitar decimales periódicos indeseados y
divisiones entre cero. Prohibido el uso de ``eval()`` para validar respuestas.
"""

from __future__ import annotations

from fractions import Fraction
import math
import random
from typing import Callable, Final, Optional, TypedDict


class MathChallenge(TypedDict):
    """Estructura completa de un reto matemático generado."""

    modo: str
    nivel: int
    tema: str
    micro_leccion: str
    enunciado: str
    respuesta_correcta: float
    tolerancia_decimal: float
    pista: str
    explicacion_paso_a_paso: str


VALID_MODES: Final[frozenset[str]] = frozenset({"basico", "intermedio", "avanzado"})
FLOAT_EPSILON: Final[float] = 1e-9


def _fmt_signed(val: int) -> str:
    """Formatea un entero como '+ k' o '- k' para expresiones algebraicas limpias."""
    return f"+ {val}" if val >= 0 else f"- {abs(val)}"


def _fmt_term(coeff: int, var: str = "x", leading: bool = False) -> str:
    """Formatea un término algebraico (ej. 1x -> x, -1x -> -x)."""
    if leading:
        if coeff == 1:
            return var
        if coeff == -1:
            return f"-{var}"
        return f"{coeff}{var}"
    sign = "+" if coeff >= 0 else "-"
    abs_c = abs(coeff)
    coeff_str = "" if abs_c == 1 else str(abs_c)
    return f"{sign} {coeff_str}{var}"


def _fmt_num(val: float) -> str:
    """Formatea un número eliminando '.0' innecesarios."""
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.4f}".rstrip("0").rstrip(".")


def parse_user_numeric_answer(raw_answer: str | int | float) -> float:
    """Convierte de forma segura la respuesta del usuario a float sin usar eval().

    Acepta enteros, decimales con punto o coma y fracciones simples 'a/b'.
    Lanza ValueError si el formato es inválido o el denominador es cero.
    """
    if isinstance(raw_answer, bool):
        raise ValueError("La respuesta debe ser numérica, no booleana.")
    if isinstance(raw_answer, (int, float)):
        val = float(raw_answer)
        if not math.isfinite(val):
            raise ValueError("La respuesta numérica debe ser finita.")
        return val

    text = str(raw_answer).strip().replace(" ", "").replace(",", ".")
    if not text:
        raise ValueError("La respuesta está vacía.")

    if "/" in text:
        parts = text.split("/")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError("Formato de fracción inválido. Usa 'numerador/denominador'.")
        numerator = float(parts[0])
        denominator = float(parts[1])
        if denominator == 0.0:
            raise ValueError("El denominador no puede ser cero.")
        val = numerator / denominator
    else:
        val = float(text)

    if not math.isfinite(val):
        raise ValueError("La respuesta numérica debe ser finita.")
    return val


def evaluate_answer(
    user_raw_answer: str | int | float,
    expected_answer: float,
    tolerance: float,
) -> tuple[bool, Optional[float], Optional[str]]:
    """Evalúa de forma segura la respuesta del jugador contra la esperada.

    Retorna ``(es_correcta, valor_parseado, mensaje_error)``.
    """
    try:
        parsed = parse_user_numeric_answer(user_raw_answer)
    except ValueError as exc:
        return False, None, str(exc)

    tol = max(0.0, float(tolerance))
    is_correct = abs(parsed - float(expected_answer)) <= (tol + FLOAT_EPSILON)
    return is_correct, parsed, None


# =============================================================================
# MODO BÁSICO: ARITMÉTICA (NIVELES 1 A 10)
# =============================================================================


def _basico_n1(rng: random.Random) -> MathChallenge:
    a = rng.randint(18, 85)
    b = rng.randint(12, 60)
    c = rng.randint(5, a + b - 5)
    ans = a + b - c
    return {
        "modo": "basico",
        "nivel": 1,
        "tema": "suma_resta_positivos",
        "micro_leccion": "Suma y resta de números positivos se resuelven de izquierda a derecha agrupando unidades y decenas.",
        "enunciado": f"Calcula el resultado de: {a} + {b} - {c}",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Primero suma {a} + {b} = {a + b}, y luego resta {c}.",
        "explicacion_paso_a_paso": f"1) {a} + {b} = {a + b}\n2) {a + b} - {c} = {ans}",
    }


def _basico_n2(rng: random.Random) -> MathChallenge:
    a = rng.randint(12, 48)
    b = rng.randint(3, 14)
    ans = a * b
    tens = (a // 10) * 10
    units = a % 10
    return {
        "modo": "basico",
        "nivel": 2,
        "tema": "multiplicacion_1_2_digitos",
        "micro_leccion": "Para multiplicar rápido números de 1 y 2 dígitos, descompón el mayor en decenas y unidades y suma los productos parciales.",
        "enunciado": f"Calcula el producto: {a} × {b}",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Descompón {a} en {tens} + {units} y multiplica cada parte por {b}.",
        "explicacion_paso_a_paso": (
            f"1) {tens} × {b} = {tens * b}\n"
            f"2) {units} × {b} = {units * b}\n"
            f"3) {tens * b} + {units * b} = {ans}"
        ),
    }


def _basico_n3(rng: random.Random) -> MathChallenge:
    divisor = rng.randint(3, 14)
    quotient = rng.randint(4, 19)
    dividend = divisor * quotient
    return {
        "modo": "basico",
        "nivel": 3,
        "tema": "division_exacta",
        "micro_leccion": "La división exacta es la operación inversa de la multiplicación: busca qué número multiplicado por el divisor da el dividendo.",
        "enunciado": f"Resuelve la división exacta: {dividend} ÷ {divisor}",
        "respuesta_correcta": float(quotient),
        "tolerancia_decimal": 0.0,
        "pista": f"Piensa qué número multiplicado por {divisor} da exactamente {dividend}.",
        "explicacion_paso_a_paso": (
            f"1) Buscamos q tal que {divisor} × q = {dividend}\n"
            f"2) Como {divisor} × {quotient} = {dividend}, el resultado es {quotient}."
        ),
    }


def _basico_n4(rng: random.Random) -> MathChallenge:
    variant = rng.choice(("mul_neg_neg", "mul_neg_pos", "sub_neg"))
    a = rng.randint(3, 12)
    b = rng.randint(3, 12)
    if variant == "mul_neg_neg":
        ans = a * b
        enunciado = f"Aplica la ley de signos y calcula: (-{a}) × (-{b})"
        pista = "Negativo por negativo siempre da resultado positivo."
        explicacion = f"1) (-) × (-) = (+)\n2) {a} × {b} = {ans}\n3) Resultado: {ans}"
    elif variant == "mul_neg_pos":
        ans = -a * b
        enunciado = f"Aplica la ley de signos y calcula: (-{a}) × ({b})"
        pista = "Signos distintos en una multiplicación producen resultado negativo."
        explicacion = f"1) (-) × (+) = (-)\n2) {a} × {b} = {a * b}\n3) Resultado: {ans}"
    else:
        ans = -a + b
        enunciado = f"Aplica la ley de signos y calcula: (-{a}) - (-{b})"
        pista = "Restar un número negativo equivale a sumar su opuesto positivo: -(-b) = +b."
        explicacion = f"1) (-{a}) - (-{b}) = -{a} + {b}\n2) -{a} + {b} = {ans}"

    return {
        "modo": "basico",
        "nivel": 4,
        "tema": "ley_de_signos",
        "micro_leccion": "Ley de signos: signos iguales producen positivo (+·+=+, -·-=+); signos opuestos producen negativo (+·-=-, -·+=-).",
        "enunciado": enunciado,
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": pista,
        "explicacion_paso_a_paso": explicacion,
    }


def _basico_n5(rng: random.Random) -> MathChallenge:
    a = rng.randint(4, 20)
    b = rng.randint(2, 9)
    c = rng.randint(2, 8)
    divisor = rng.randint(2, 8)
    quotient = rng.randint(2, 9)
    dividend = divisor * quotient
    ans = a + (b * c) - quotient
    return {
        "modo": "basico",
        "nivel": 5,
        "tema": "pemdas_sin_parentesis",
        "micro_leccion": "Sin paréntesis, las multiplicaciones y divisiones tienen prioridad sobre las sumas y restas (orden PEMDAS).",
        "enunciado": f"Respeta la jerarquía de operaciones: {a} + {b} × {c} - {dividend} ÷ {divisor}",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Resuelve primero {b} × {c} y {dividend} ÷ {divisor} antes de sumar o restar.",
        "explicacion_paso_a_paso": (
            f"1) Multiplicación y división primero: {b} × {c} = {b * c} y {dividend} ÷ {divisor} = {quotient}\n"
            f"2) Sustituye: {a} + {b * c} - {quotient}\n"
            f"3) De izquierda a derecha: {a + b * c} - {quotient} = {ans}"
        ),
    }


def _basico_n6(rng: random.Random) -> MathChallenge:
    a = rng.randint(3, 12)
    b = rng.randint(2, 9)
    c = rng.randint(2, 7)
    d = rng.randint(4, 15)
    e = rng.randint(1, d - 1)
    f = rng.randint(2, 5)
    ans = c * (a + b) - f * (d - e)
    return {
        "modo": "basico",
        "nivel": 6,
        "tema": "pemdas_con_parentesis",
        "micro_leccion": "En PEMDAS, siempre se resuelven primero las operaciones dentro de los paréntesis, luego multiplicaciones y al final sumas o restas.",
        "enunciado": f"Calcula respetando paréntesis: {c} × ({a} + {b}) - {f} × ({d} - {e})",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Calcula ({a} + {b}) = {a + b} y ({d} - {e}) = {d - e} primero.",
        "explicacion_paso_a_paso": (
            f"1) Paréntesis: ({a} + {b}) = {a + b} y ({d} - {e}) = {d - e}\n"
            f"2) Multiplicaciones: {c} × {a + b} = {c * (a + b)} y {f} × {d - e} = {f * (d - e)}\n"
            f"3) Resta final: {c * (a + b)} - {f * (d - e)} = {ans}"
        ),
    }


def _basico_n7(rng: random.Random) -> MathChallenge:
    base = rng.randint(2, 6)
    exp = 2 if base >= 5 else rng.choice((2, 3))
    root = rng.randint(3, 12)
    radicand = root * root
    power_val = base**exp
    ans = power_val + root
    return {
        "modo": "basico",
        "nivel": 7,
        "tema": "potencias_raices_exactas",
        "micro_leccion": "Una potencia a^n multiplica la base por sí misma n veces; la raíz cuadrada √k busca el número positivo cuyo cuadrado es k.",
        "enunciado": f"Calcula: {base}^{exp} + √{radicand}",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Evalúa {base}^{exp} y busca qué número al cuadrado da {radicand}.",
        "explicacion_paso_a_paso": (
            f"1) {base}^{exp} = {power_val}\n"
            f"2) √{radicand} = {root} (porque {root} × {root} = {radicand})\n"
            f"3) {power_val} + {root} = {ans}"
        ),
    }


def _basico_n8(rng: random.Random) -> MathChallenge:
    denom = rng.choice((4, 5, 8, 10))
    n1 = rng.randint(1, denom - 1)
    n2 = rng.randint(1, denom - 1)
    op = rng.choice(("+", "-"))
    if op == "-" and n1 < n2:
        n1, n2 = n2, n1
    num_res = n1 + n2 if op == "+" else n1 - n2
    ans = round(num_res / denom, 4)
    return {
        "modo": "basico",
        "nivel": 8,
        "tema": "fracciones_igual_denominador",
        "micro_leccion": "Al sumar o restar fracciones con el mismo denominador, se operan solo los numeradores y el denominador se mantiene igual.",
        "enunciado": f"Resuelve {n1}/{denom} {op} {n2}/{denom} (responde en decimal o fracción a/b):",
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Conserva el denominador {denom} y calcula {n1} {op} {n2} en el numerador.",
        "explicacion_paso_a_paso": (
            f"1) Numerador: {n1} {op} {n2} = {num_res}\n"
            f"2) Fracción resultante: {num_res}/{denom}\n"
            f"3) En decimal: {num_res} ÷ {denom} = {_fmt_num(ans)}"
        ),
    }


def _basico_n9(rng: random.Random) -> MathChallenge:
    d1, d2 = rng.choice(((2, 4), (2, 5), (4, 5), (2, 8), (4, 8), (5, 10), (2, 10), (4, 10)))
    n1 = rng.randint(1, d1 - 1)
    n2 = rng.randint(1, d2 - 1)
    f1 = Fraction(n1, d1)
    f2 = Fraction(n2, d2)
    op = "+" if rng.random() < 0.65 else "-"
    if op == "-" and f1 < f2:
        f1, f2 = f2, f1
        n1, d1, n2, d2 = n2, d2, n1, d1
    res = f1 + f2 if op == "+" else f1 - f2
    lcm = math.lcm(d1, d2)
    eq1 = n1 * (lcm // d1)
    eq2 = n2 * (lcm // d2)
    num_res = eq1 + eq2 if op == "+" else eq1 - eq2
    ans = round(float(res), 4)
    return {
        "modo": "basico",
        "nivel": 9,
        "tema": "fracciones_distinto_denominador",
        "micro_leccion": "Para sumar o restar fracciones con distinto denominador, conviértelas al mínimo común denominador (MCM) y luego opera los numeradores.",
        "enunciado": f"Calcula {n1}/{d1} {op} {n2}/{d2} (responde en decimal o fracción a/b):",
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"El mínimo común denominador entre {d1} y {d2} es {lcm}.",
        "explicacion_paso_a_paso": (
            f"1) MCM({d1}, {d2}) = {lcm}\n"
            f"2) Equivalentes: {n1}/{d1} = {eq1}/{lcm} y {n2}/{d2} = {eq2}/{lcm}\n"
            f"3) ({eq1} {op} {eq2})/{lcm} = {num_res}/{lcm} = {_fmt_num(ans)}"
        ),
    }


def _basico_n10(rng: random.Random) -> MathChallenge:
    if rng.random() < 0.5:
        pct = rng.choice((10, 15, 20, 25, 30, 35, 40, 60, 75))
        base = rng.choice((40, 60, 80, 120, 160, 200, 240, 300))
        ans = round(base * pct / 100.0, 2)
        return {
            "modo": "basico",
            "nivel": 10,
            "tema": "porcentajes_regla_de_tres",
            "micro_leccion": "El p% de una cantidad N equivale a multiplicar N por (p / 100).",
            "enunciado": f"¿Cuánto es el {pct}% de {base}?",
            "respuesta_correcta": ans,
            "tolerancia_decimal": 0.05,
            "pista": f"Multiplica {base} por {pct} y divide entre 100.",
            "explicacion_paso_a_paso": (
                f"1) {pct}% = {pct}/100 = {pct / 100:.2f}\n"
                f"2) {base} × {pct / 100:.2f} = {_fmt_num(ans)}"
            ),
        }

    unit_cost = rng.randint(3, 12)
    qty_a = rng.randint(2, 6)
    cost_a = qty_a * unit_cost
    qty_b = rng.randint(qty_a + 2, qty_a + 8)
    ans = float(qty_b * unit_cost)
    return {
        "modo": "basico",
        "nivel": 10,
        "tema": "porcentajes_regla_de_tres",
        "micro_leccion": "En una regla de tres directa, dos magnitudes crecen en la misma proporción: x = (b × c) ÷ a.",
        "enunciado": (
            f"Si {qty_a} escudos espaciales requieren {cost_a} celdas de energía, "
            f"¿cuántas celdas requieren {qty_b} escudos?"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.05,
        "pista": f"Primero obtén cuántas celdas usa 1 escudo ({cost_a} ÷ {qty_a}) y multiplica por {qty_b}.",
        "explicacion_paso_a_paso": (
            f"1) Celdas por escudo: {cost_a} ÷ {qty_a} = {unit_cost}\n"
            f"2) Para {qty_b} escudos: {unit_cost} × {qty_b} = {_fmt_num(ans)}"
        ),
    }


# =============================================================================
# MODO INTERMEDIO: ÁLGEBRA BÁSICA (NIVELES 1 A 10 — RESPUESTA NUMÉRICA FLOAT)
# =============================================================================


def _intermedio_n1(rng: random.Random) -> MathChallenge:
    a = rng.randint(2, 7)
    b = rng.randint(-6, 6)
    while b == 0:
        b = rng.randint(-6, 6)
    c = rng.randint(-10, 12)
    x_val = rng.randint(-4, 6)
    ans = a * (x_val**2) + b * x_val + c
    expr = f"{a}x² {_fmt_term(b)} {_fmt_signed(c)}"
    return {
        "modo": "intermedio",
        "nivel": 1,
        "tema": "evaluacion_expresiones",
        "micro_leccion": "Evaluar una expresión algebraica consiste en sustituir la variable por su valor numérico y aplicar el orden de operaciones.",
        "enunciado": f"Evalúa la expresión {expr} cuando x = {x_val}.",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Sustituye x por ({x_val}): calcula primero ({x_val})² = {x_val**2}.",
        "explicacion_paso_a_paso": (
            f"1) Sustituimos x = {x_val}: {a}({x_val})² {_fmt_signed(b)}({x_val}) {_fmt_signed(c)}\n"
            f"2) Potencia y productos: {a * (x_val**2)} {_fmt_signed(b * x_val)} {_fmt_signed(c)}\n"
            f"3) Resultado final: {ans}"
        ),
    }


def _intermedio_n2(rng: random.Random) -> MathChallenge:
    c1 = rng.randint(2, 10)
    c2 = rng.randint(-9, -2)
    c3 = rng.randint(1, 8)
    while (c1 + c2 + c3) == 0:
        c3 += 1
    k1 = rng.randint(1, 9)
    k2 = rng.randint(-8, -1)
    ans = c1 + c2 + c3
    expr = f"{_fmt_term(c1, leading=True)} {_fmt_signed(k1)} {_fmt_term(c2)} {_fmt_term(c3)} {_fmt_signed(k2)}"
    return {
        "modo": "intermedio",
        "nivel": 2,
        "tema": "reduccion_terminos_semejantes",
        "micro_leccion": "Términos semejantes tienen la misma variable con el mismo exponente. Se reducen sumando o restando únicamente sus coeficientes.",
        "enunciado": f"Reduce la expresión {expr}. ¿Cuál es el coeficiente resultante de x?",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Suma únicamente los números que multiplican a x: {c1}, {c2} y {c3}.",
        "explicacion_paso_a_paso": (
            f"1) Términos con x: {c1}x {_fmt_term(c2)} {_fmt_term(c3)}\n"
            f"2) Suma de coeficientes: {c1} + ({c2}) + {c3} = {ans}\n"
            f"3) El coeficiente resultante de x es {ans}."
        ),
    }


def _intermedio_n3(rng: random.Random) -> MathChallenge:
    base = rng.choice((2, 3, 4, 5))
    m = rng.randint(2, 5)
    n = rng.randint(2, 4)
    target_exp = rng.randint(1, 3 if base >= 4 else 4)
    k = m + n - target_exp
    if k < 1:
        m += 1 - k
        k = 1
    ans = base**target_exp
    return {
        "modo": "intermedio",
        "nivel": 3,
        "tema": "leyes_exponentes_evaluadas",
        "micro_leccion": "Con la misma base: al multiplicar se suman los exponentes (a^m · a^n = a^(m+n)) y al dividir se restan (a^p ÷ a^k = a^(p-k)).",
        "enunciado": f"Simplifica aplicando leyes de exponentes y calcula el valor numérico de: ({base}^{m} × {base}^{n}) ÷ {base}^{k}",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Combina los exponentes primero: {m} + {n} - {k} = {target_exp}.",
        "explicacion_paso_a_paso": (
            f"1) Producto en el numerador: {base}^({m}+{n}) = {base}^{m + n}\n"
            f"2) División: {base}^({m + n}-{k}) = {base}^{target_exp}\n"
            f"3) Valor numérico: {base}^{target_exp} = {ans}"
        ),
    }


def _intermedio_n4(rng: random.Random) -> MathChallenge:
    a = rng.randint(2, 6)
    b = rng.randint(1, 5)
    c = rng.randint(-6, 6)
    while c == 0:
        c = rng.randint(-6, 6)
    d = rng.randint(2, 5)
    e = rng.randint(-5, 5)
    while e == 0:
        e = rng.randint(-5, 5)
    x_val = rng.randint(-3, 5)
    ans = a * (b * x_val + c) + d * (x_val + e)
    expr = f"{a}({_fmt_term(b, leading=True)} {_fmt_signed(c)}) + {d}(x {_fmt_signed(e)})"
    coeff_x = a * b + d
    const_term = a * c + d * e
    return {
        "modo": "intermedio",
        "nivel": 4,
        "tema": "propiedad_distributiva_evaluada",
        "micro_leccion": "La propiedad distributiva indica que a(bx + c) = abx + ac. Después de expandir, reduce y evalúa en el valor de x.",
        "enunciado": f"Aplica la propiedad distributiva y evalúa {expr} para x = {x_val}.",
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"Al expandir obtienes {a * b}x {_fmt_signed(a * c)} + {d}x {_fmt_signed(d * e)}.",
        "explicacion_paso_a_paso": (
            f"1) Expandimos: {a * b}x {_fmt_signed(a * c)} + {d}x {_fmt_signed(d * e)}\n"
            f"2) Reducimos: {coeff_x}x {_fmt_signed(const_term)}\n"
            f"3) Evaluamos en x = {x_val}: {coeff_x}({x_val}) {_fmt_signed(const_term)} = {ans}"
        ),
    }


def _intermedio_n5(rng: random.Random) -> MathChallenge:
    x_sol = rng.randint(-12, 15)
    if rng.random() < 0.5:
        b = rng.randint(-15, 15)
        while b == 0:
            b = rng.randint(-15, 15)
        rhs = x_sol + b
        enunciado = f"Despeja x en la ecuación: x {_fmt_signed(b)} = {rhs}"
        inv_op = f"resta {b}" if b > 0 else f"suma {abs(b)}"
        pista = f"Para aislar x, {inv_op} en ambos lados de la igualdad."
        explicacion = f"1) x = {rhs} {_fmt_signed(-b)}\n2) x = {x_sol}"
    else:
        a = rng.randint(2, 9)
        rhs = a * x_sol
        enunciado = f"Despeja x en la ecuación: {a}x = {rhs}"
        pista = f"Divide ambos lados entre {a}."
        explicacion = f"1) x = {rhs} ÷ {a}\n2) x = {x_sol}"

    return {
        "modo": "intermedio",
        "nivel": 5,
        "tema": "ecuacion_lineal_1_paso",
        "micro_leccion": "En una ecuación de 1 paso se aplica la operación inversa en ambos lados para despejar la incógnita x.",
        "enunciado": enunciado,
        "respuesta_correcta": float(x_sol),
        "tolerancia_decimal": 0.0,
        "pista": pista,
        "explicacion_paso_a_paso": explicacion,
    }


def _intermedio_n6(rng: random.Random) -> MathChallenge:
    x_sol = rng.randint(-9, 12)
    a = rng.randint(2, 9)
    b = rng.randint(-14, 14)
    while b == 0:
        b = rng.randint(-14, 14)
    rhs = a * x_sol + b
    step1_rhs = rhs - b
    return {
        "modo": "intermedio",
        "nivel": 6,
        "tema": "ecuacion_lineal_2_pasos",
        "micro_leccion": "Para resolver ax + b = c: primero elimina el término independiente b (sumando o restando), luego divide entre el coeficiente a.",
        "enunciado": f"Resuelve para x: {a}x {_fmt_signed(b)} = {rhs}",
        "respuesta_correcta": float(x_sol),
        "tolerancia_decimal": 0.0,
        "pista": f"Paso 1: pasa {_fmt_signed(b)} al lado derecho para obtener {a}x = {step1_rhs}.",
        "explicacion_paso_a_paso": (
            f"1) {a}x = {rhs} {_fmt_signed(-b)} = {step1_rhs}\n"
            f"2) x = {step1_rhs} ÷ {a} = {x_sol}"
        ),
    }


def _intermedio_n7(rng: random.Random) -> MathChallenge:
    # Generación inversa con solución entera o mitad exacta (.5)
    x_sol = rng.choice((-6.0, -4.0, -2.5, -2.0, -1.0, 1.5, 2.0, 3.0, 3.5, 4.0, 5.0, 6.0))
    diff_ac = rng.choice((2, 4, 6))
    c = rng.randint(2, 7)
    a = c + diff_ac
    b = rng.randint(-12, 12)
    d = int(round(diff_ac * x_sol + b))
    return {
        "modo": "intermedio",
        "nivel": 7,
        "tema": "ecuacion_x_ambos_lados",
        "micro_leccion": "Cuando x aparece en ambos lados, agrupa los términos con x en un lado y las constantes en el otro.",
        "enunciado": f"Encuentra el valor de x en: {a}x {_fmt_signed(b)} = {c}x {_fmt_signed(d)}",
        "respuesta_correcta": float(x_sol),
        "tolerancia_decimal": 0.01,
        "pista": f"Resta {c}x en ambos lados para obtener {diff_ac}x {_fmt_signed(b)} = {d}.",
        "explicacion_paso_a_paso": (
            f"1) Agrupamos x: ({a} - {c})x = {d} {_fmt_signed(-b)}\n"
            f"2) {diff_ac}x = {d - b}\n"
            f"3) x = {d - b} ÷ {diff_ac} = {_fmt_num(x_sol)}"
        ),
    }


def _intermedio_n8(rng: random.Random) -> MathChallenge:
    x_sol = rng.choice((-5.0, -3.0, -2.0, -1.5, 1.0, 2.0, 2.5, 4.0, 5.0))
    a = rng.choice((-2, -4, -6))
    b = rng.randint(-5, 5)
    while b == 0:
        b = rng.randint(-5, 5)
    c = rng.randint(-10, 10)
    rhs = int(round(a * (x_sol + b) + c))
    const_left = a * b + c
    return {
        "modo": "intermedio",
        "nivel": 8,
        "tema": "ecuacion_parentesis_signos_negativos",
        "micro_leccion": "Un factor negativo frente a un paréntesis cambia el signo de todos los términos interiores al distribuir.",
        "enunciado": f"Resuelve para x: {a}(x {_fmt_signed(b)}) {_fmt_signed(c)} = {rhs}",
        "respuesta_correcta": float(x_sol),
        "tolerancia_decimal": 0.01,
        "pista": f"Distribuye {a}: obtienes {a}x {_fmt_signed(a * b)} {_fmt_signed(c)} = {rhs}.",
        "explicacion_paso_a_paso": (
            f"1) Distribuimos: {a}x {_fmt_signed(a * b)} {_fmt_signed(c)} = {rhs}\n"
            f"2) Reducimos constantes: {a}x {_fmt_signed(const_left)} = {rhs}\n"
            f"3) {a}x = {rhs - const_left} -> x = ({rhs - const_left}) ÷ ({a}) = {_fmt_num(x_sol)}"
        ),
    }


def _intermedio_n9(rng: random.Random) -> MathChallenge:
    a = rng.randint(1, 3)
    b = rng.randint(1, 6)
    x_val = rng.randint(-3, 5)
    if rng.random() < 0.5:
        ans = (a * x_val + b) ** 2
        enunciado = f"Evalúa el cuadrado de binomio ({_fmt_term(a, leading=True)} + {b})² cuando x = {x_val}."
        pista = f"Puedes sustituir directo ({a}·{x_val} + {b})² o usar (u + v)² = u² + 2uv + v²."
        explicacion = (
            f"1) Identidad: ({_fmt_term(a, leading=True)} + {b})² = {a * a}x² + {2 * a * b}x + {b * b}\n"
            f"2) Sustituyendo x = {x_val}: ({a * x_val + b})² = {ans}"
        )
    else:
        ans = (a * x_val) ** 2 - b**2
        enunciado = (
            f"Evalúa el producto conjugado ({_fmt_term(a, leading=True)} + {b})"
            f"({_fmt_term(a, leading=True)} - {b}) cuando x = {x_val}."
        )
        pista = "Recuerda la diferencia de cuadrados: (u + v)(u - v) = u² - v²."
        explicacion = (
            f"1) Diferencia de cuadrados: {a * a}x² - {b * b}\n"
            f"2) Con x = {x_val}: {a * a}({x_val})² - {b * b} = {(a * x_val) ** 2} - {b * b} = {ans}"
        )

    return {
        "modo": "intermedio",
        "nivel": 9,
        "tema": "evaluacion_productos_notables",
        "micro_leccion": "Productos notables clave: (u + v)² = u² + 2uv + v² y (u + v)(u - v) = u² - v².",
        "enunciado": enunciado,
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": pista,
        "explicacion_paso_a_paso": explicacion,
    }


def _intermedio_n10(rng: random.Random) -> MathChallenge:
    # Generación inversa de sistema 2x2 con determinante != 0 y solución exacta
    x_sol = rng.randint(-6, 7)
    y_sol = rng.randint(-6, 7)
    a1 = rng.randint(1, 5)
    b1 = rng.choice((1, 2, 3))
    a2 = rng.randint(1, 5)
    b2 = -b1  # Facilita eliminación directa o controlada
    if a1 + a2 == 0:
        a2 += 1
    c1 = a1 * x_sol + b1 * y_sol
    c2 = a2 * x_sol + b2 * y_sol
    sum_a = a1 + a2
    sum_c = c1 + c2
    return {
        "modo": "intermedio",
        "nivel": 10,
        "tema": "sistema_2x2_valor_x",
        "micro_leccion": "En un sistema 2×2 por reducción, suma o resta las ecuaciones para eliminar una incógnita y despejar directamente la otra.",
        "enunciado": (
            f"Resuelve el sistema y escribe únicamente el valor de x:\n"
            f"  Ec. 1: {_fmt_term(a1, 'x', leading=True)} {_fmt_term(b1, 'y')} = {c1}\n"
            f"  Ec. 2: {_fmt_term(a2, 'x', leading=True)} {_fmt_term(b2, 'y')} = {c2}"
        ),
        "respuesta_correcta": float(x_sol),
        "tolerancia_decimal": 0.01,
        "pista": "Observa los coeficientes de y: si sumas Ec. 1 + Ec. 2, la variable y se cancela de inmediato.",
        "explicacion_paso_a_paso": (
            f"1) Sumamos ambas ecuaciones para eliminar y: ({a1} + {a2})x = {c1} + ({c2})\n"
            f"2) {sum_a}x = {sum_c}\n"
            f"3) x = {sum_c} ÷ {sum_a} = {x_sol}"
        ),
    }


# =============================================================================
# MODO AVANZADO: PROBABILIDAD Y ESTADÍSTICA BÁSICA (NIVELES 1 A 10)
# =============================================================================


def _avanzado_n1(rng: random.Random) -> MathChallenge:
    n = 5
    mean_target = rng.randint(10, 30)
    offsets = [rng.randint(-8, 8) for _ in range(n - 1)]
    offsets.append(-sum(offsets))
    data = [mean_target + d for d in offsets]
    rng.shuffle(data)
    total = sum(data)
    ans = round(total / n, 2)
    return {
        "modo": "avanzado",
        "nivel": 1,
        "tema": "media_aritmetica",
        "micro_leccion": "La media aritmética (promedio) se obtiene sumando todos los datos y dividiendo entre la cantidad total de observaciones.",
        "enunciado": f"Calcula la media aritmética del siguiente conjunto de datos: {data}",
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.05,
        "pista": f"Suma los {n} valores (total = {total}) y divide entre {n}.",
        "explicacion_paso_a_paso": (
            f"1) Suma total: {' + '.join(map(str, data))} = {total}\n"
            f"2) Media = {total} ÷ {n} = {_fmt_num(ans)}"
        ),
    }


def _avanzado_n2(rng: random.Random) -> MathChallenge:
    if rng.random() < 0.5:
        # Mediana con 7 datos ordenables (entero exacto)
        vals = sorted(rng.sample(range(5, 40), 7))
        median_val = vals[3]
        shuffled = vals[:]
        rng.shuffle(shuffled)
        return {
            "modo": "avanzado",
            "nivel": 2,
            "tema": "mediana_moda",
            "micro_leccion": "La mediana es el valor central de un conjunto ordenado de menor a mayor; la moda es el valor que más se repite.",
            "enunciado": f"Encuentra la MEDIANA de los siguientes datos: {shuffled}",
            "respuesta_correcta": float(median_val),
            "tolerancia_decimal": 0.0,
            "pista": "Ordena primero los 7 datos de menor a mayor y toma el cuarto elemento.",
            "explicacion_paso_a_paso": (
                f"1) Datos ordenados: {vals}\n"
                f"2) El valor central (posición 4 de 7) es {median_val}."
            ),
        }

    # Moda única garantizada
    distinct = rng.sample(range(4, 25), 5)
    mode_val = distinct[0]
    dataset = [mode_val, mode_val, mode_val, distinct[1], distinct[2], distinct[3], distinct[4]]
    rng.shuffle(dataset)
    return {
        "modo": "avanzado",
        "nivel": 2,
        "tema": "mediana_moda",
        "micro_leccion": "La mediana es el valor central al ordenar los datos; la moda es el dato con mayor frecuencia absoluta.",
        "enunciado": f"Encuentra la MODA del siguiente conjunto de datos: {dataset}",
        "respuesta_correcta": float(mode_val),
        "tolerancia_decimal": 0.0,
        "pista": "Cuenta cuántas veces aparece cada número; uno se repite 3 veces.",
        "explicacion_paso_a_paso": (
            f"1) Contamos frecuencias en {dataset}\n"
            f"2) El número {mode_val} aparece 3 veces y los demás 1 vez.\n"
            f"3) Moda = {mode_val}"
        ),
    }


def _avanzado_n3(rng: random.Random) -> MathChallenge:
    if rng.random() < 0.45:
        data = rng.sample(range(6, 55), 6)
        ans = float(max(data) - min(data))
        return {
            "modo": "avanzado",
            "nivel": 3,
            "tema": "rango_desviacion_media",
            "micro_leccion": "El rango mide la amplitud total (Máximo - Mínimo) y la desviación media mide el promedio de las distancias absolutas respecto a la media.",
            "enunciado": f"Calcula el RANGO del conjunto de datos: {data}",
            "respuesta_correcta": ans,
            "tolerancia_decimal": 0.05,
            "pista": f"Resta el valor mínimo ({min(data)}) al valor máximo ({max(data)}).",
            "explicacion_paso_a_paso": f"1) Máximo = {max(data)}, Mínimo = {min(data)}\n2) Rango = {max(data)} - {min(data)} = {_fmt_num(ans)}",
        }

    # Desviación media con media entera exacta (n=4 -> división entre 4 siempre exacta)
    mean_val = rng.randint(10, 25)
    d1 = rng.randint(1, 6)
    d2 = rng.randint(1, 6)
    data = [mean_val - d1, mean_val - d2, mean_val + d2, mean_val + d1]
    rng.shuffle(data)
    abs_devs = [abs(x - mean_val) for x in data]
    ans = round(sum(abs_devs) / len(data), 4)
    return {
        "modo": "avanzado",
        "nivel": 3,
        "tema": "rango_desviacion_media",
        "micro_leccion": "La desviación media (DM) es el promedio de |xᵢ - media| para todos los datos del conjunto.",
        "enunciado": f"Calcula la DESVIACIÓN MEDIA del conjunto: {data}",
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.05,
        "pista": f"La media es {mean_val}. Suma las distancias positivas |x - {mean_val}| y divide entre 4.",
        "explicacion_paso_a_paso": (
            f"1) Media = {sum(data)} ÷ 4 = {mean_val}\n"
            f"2) Desviaciones absolutas |x - {mean_val}|: {abs_devs} (suma = {sum(abs_devs)})\n"
            f"3) Desviación media = {sum(abs_devs)} ÷ 4 = {_fmt_num(ans)}"
        ),
    }


def _avanzado_n4(rng: random.Random) -> MathChallenge:
    total = rng.choice((8, 10, 16, 20, 25))
    favorable = rng.randint(2, total - 2)
    ans = round(favorable / total, 4)
    return {
        "modo": "avanzado",
        "nivel": 4,
        "tema": "probabilidad_clasica_laplace",
        "micro_leccion": "Regla de Laplace: para resultados equiprobables, P(A) = (casos favorables) ÷ (casos totales), siempre entre 0 y 1.",
        "enunciado": (
            f"Un radar detecta {total} cápsulas idénticas, de las cuales {favorable} contienen "
            f"escudos de energía. ¿Cuál es la probabilidad de elegir una con escudo al azar? (decimal o fracción)"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Divide los casos favorables ({favorable}) entre el total ({total}).",
        "explicacion_paso_a_paso": f"1) P(escudo) = {favorable} / {total}\n2) En decimal: {_fmt_num(ans)}",
    }


def _avanzado_n5(rng: random.Random) -> MathChallenge:
    p_event = rng.choice((0.15, 0.2, 0.25, 0.32, 0.35, 0.4, 0.65, 0.72, 0.85))
    ans = round(1.0 - p_event, 4)
    return {
        "modo": "avanzado",
        "nivel": 5,
        "tema": "regla_del_complemento",
        "micro_leccion": "Regla del complemento: la probabilidad de que un evento NO ocurra es P(A') = 1 - P(A).",
        "enunciado": (
            f"La probabilidad de que una nave enemiga ejecute una picada crítica es P(A) = {p_event}. "
            f"¿Cuál es la probabilidad de que NO la ejecute, P(A')?"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Resta {p_event} a 1.",
        "explicacion_paso_a_paso": f"1) P(A') = 1 - P(A)\n2) P(A') = 1 - {p_event} = {_fmt_num(ans)}",
    }


def _avanzado_n6(rng: random.Random) -> MathChallenge:
    total = rng.choice((10, 20, 25))
    red = rng.randint(2, total // 3)
    blue = rng.randint(2, total // 3)
    green = total - red - blue
    ans = round((red + blue) / total, 4)
    return {
        "modo": "avanzado",
        "nivel": 6,
        "tema": "eventos_mutuamente_excluyentes",
        "micro_leccion": "Si dos eventos A y B no pueden ocurrir al mismo tiempo (mutuamente excluyentes), entonces P(A o B) = P(A) + P(B).",
        "enunciado": (
            f"En un contenedor hay {total} núcleos: {red} rojos, {blue} azules y {green} verdes. "
            f"Al extraer uno al azar, ¿cuál es la probabilidad de que sea rojo O azul?"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Suma {red}/{total} + {blue}/{total}.",
        "explicacion_paso_a_paso": (
            f"1) P(rojo) = {red}/{total}, P(azul) = {blue}/{total}\n"
            f"2) Como son excluyentes: P(rojo o azul) = ({red} + {blue})/{total} = {red + blue}/{total} = {_fmt_num(ans)}"
        ),
    }


def _avanzado_n7(rng: random.Random) -> MathChallenge:
    p1 = rng.choice((0.2, 0.25, 0.4, 0.5, 0.6, 0.75, 0.8))
    p2 = rng.choice((0.2, 0.25, 0.4, 0.5, 0.6, 0.8))
    ans = round(p1 * p2, 4)
    return {
        "modo": "avanzado",
        "nivel": 7,
        "tema": "eventos_independientes",
        "micro_leccion": "Si A y B son eventos independientes (uno no afecta al otro), la probabilidad de que ocurran ambos es P(A y B) = P(A) × P(B).",
        "enunciado": (
            f"Dos torretas disparan de forma independiente con probabilidades de acierto "
            f"P(A) = {p1} y P(B) = {p2}. ¿Cuál es la probabilidad de que AMBAS acierten?"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Multiplica {p1} × {p2}.",
        "explicacion_paso_a_paso": f"1) P(A ∩ B) = P(A) × P(B)\n2) {p1} × {p2} = {_fmt_num(ans)}",
    }


def _avanzado_n8(rng: random.Random) -> MathChallenge:
    # Conjuntos simétricos con media entera exacta y varianza poblacional limpia
    patterns = (
        (-2, -2, 2, 2),       # var = 4.0, std = 2.0
        (-3, -1, 1, 3),       # var = 5.0, std = 2.24
        (-4, -2, 0, 2, 4),    # var = 8.0, std = 2.83
        (-3, -3, 3, 3),       # var = 9.0, std = 3.0
        (-4, 0, 0, 4),        # var = 8.0, std = 2.83
    )
    offsets = rng.choice(patterns)
    mean_val = rng.randint(8, 22)
    data = [mean_val + d for d in offsets]
    rng.shuffle(data)
    sq_diffs = [(x - mean_val) ** 2 for x in data]
    variance = round(sum(sq_diffs) / len(data), 4)
    std_dev = round(math.sqrt(variance), 4)

    ask_std = rng.random() < 0.5
    if ask_std:
        return {
            "modo": "avanzado",
            "nivel": 8,
            "tema": "varianza_desviacion_estandar",
            "micro_leccion": "La varianza poblacional σ² es el promedio de (xᵢ - μ)²; la desviación estándar poblacional es σ = √(σ²).",
            "enunciado": f"Calcula la DESVIACIÓN ESTÁNDAR POBLACIONAL (σ) de los datos: {data}",
            "respuesta_correcta": std_dev,
            "tolerancia_decimal": 0.05,
            "pista": f"La media es μ = {mean_val}. Obtén primero σ² = {variance} y luego saca su raíz cuadrada.",
            "explicacion_paso_a_paso": (
                f"1) Media μ = {mean_val}\n"
                f"2) Cuadrados (x - μ)²: {sq_diffs}, suma = {sum(sq_diffs)}\n"
                f"3) Varianza σ² = {sum(sq_diffs)} ÷ {len(data)} = {_fmt_num(variance)}\n"
                f"4) Desviación estándar σ = √{_fmt_num(variance)} ≈ {_fmt_num(std_dev)}"
            ),
        }

    return {
        "modo": "avanzado",
        "nivel": 8,
        "tema": "varianza_desviacion_estandar",
        "micro_leccion": "La varianza poblacional σ² mide la dispersión promediando los cuadrados de las diferencias respecto a la media: Σ(xᵢ - μ)² / N.",
        "enunciado": f"Calcula la VARIANZA POBLACIONAL (σ²) de los datos: {data}",
        "respuesta_correcta": variance,
        "tolerancia_decimal": 0.05,
        "pista": f"La media es μ = {mean_val}. Eleva al cuadrado cada (x - {mean_val}) y divide la suma entre {len(data)}.",
        "explicacion_paso_a_paso": (
            f"1) Media μ = {mean_val}\n"
            f"2) Cuadrados (x - μ)²: {sq_diffs}, suma = {sum(sq_diffs)}\n"
            f"3) Varianza σ² = {sum(sq_diffs)} ÷ {len(data)} = {_fmt_num(variance)}"
        ),
    }


def _avanzado_n9(rng: random.Random) -> MathChallenge:
    n = rng.randint(5, 8)
    r = rng.randint(2, 3)
    if rng.random() < 0.5:
        ans = math.perm(n, r)
        return {
            "modo": "avanzado",
            "nivel": 9,
            "tema": "permutaciones_combinaciones",
            "micro_leccion": "Permutaciones nPr = n! / (n - r)! cuentan arreglos donde el ORDEN importa; combinaciones nCr = n! / [r!(n - r)!] donde el orden NO importa.",
            "enunciado": (
                f"Hay {n} pilotos disponibles para asignar {r} puestos distintos (comandante, artillero"
                f"{', navegante' if r == 3 else ''}). ¿De cuántas formas ordenadas (nPr) se pueden elegir?"
            ),
            "respuesta_correcta": float(ans),
            "tolerancia_decimal": 0.0,
            "pista": f"El orden importa: calcula {n}P{r} = {n}! ÷ ({n - r})!.",
            "explicacion_paso_a_paso": (
                f"1) Fórmula de permutación: {n}P{r} = {n}! / ({n} - {r})!\n"
                f"2) {' × '.join(str(n - i) for i in range(r))} = {ans}"
            ),
        }

    ans = math.comb(n, r)
    return {
        "modo": "avanzado",
        "nivel": 9,
        "tema": "permutaciones_combinaciones",
        "micro_leccion": "En combinaciones nCr = n! / [r!(n - r)!] seleccionamos subconjuntos donde el orden NO importa.",
        "enunciado": (
            f"De un escuadrón de {n} naves se seleccionan {r} para formar una patrulla sin roles distintos. "
            f"¿Cuántas combinaciones (nCr) posibles existen?"
        ),
        "respuesta_correcta": float(ans),
        "tolerancia_decimal": 0.0,
        "pista": f"El orden no importa: calcula {n}C{r} = {n}! ÷ ({r}! × {n - r}!).",
        "explicacion_paso_a_paso": (
            f"1) Fórmula de combinación: {n}C{r} = {n}! / ({r}! × {n - r}!)\n"
            f"2) Numerador = {math.perm(n, r)}, denominador = {math.factorial(r)}\n"
            f"3) {math.perm(n, r)} ÷ {math.factorial(r)} = {ans}"
        ),
    }


def _avanzado_n10(rng: random.Random) -> MathChallenge:
    # Generación inversa para que P(A|B) = n_ab / n_b tenga decimal exacto
    n_b = rng.choice((8, 10, 16, 20, 25))
    n_ab = rng.randint(2, n_b - 2)
    n_not_b = rng.randint(10, 30)
    total = n_b + n_not_b
    ans = round(n_ab / n_b, 4)
    return {
        "modo": "avanzado",
        "nivel": 10,
        "tema": "probabilidad_condicional_simple",
        "micro_leccion": "Probabilidad condicional P(A | B) = P(A ∩ B) / P(B) = n(A ∩ B) / n(B): restringe el universo únicamente a los casos donde ocurre B.",
        "enunciado": (
            f"De {total} naves escaneadas, {n_b} tienen escudo activo (evento B). "
            f"Entre esas {n_b} naves con escudo, {n_ab} además tienen láser pesado (evento A ∩ B). "
            f"¿Cuál es la probabilidad condicional P(A | B) de tener láser pesado dado que tiene escudo?"
        ),
        "respuesta_correcta": ans,
        "tolerancia_decimal": 0.01,
        "pista": f"Limita el denominador a las {n_b} naves con escudo: divide {n_ab} ÷ {n_b}.",
        "explicacion_paso_a_paso": (
            f"1) P(A | B) = n(A ∩ B) ÷ n(B)\n"
            f"2) P(A | B) = {n_ab} ÷ {n_b} = {_fmt_num(ans)}"
        ),
    }


# Registro explícito de los 30 generadores (3 modos × 10 niveles)
_GENERATORS: Final[dict[tuple[str, int], Callable[[random.Random], MathChallenge]]] = {
    ("basico", 1): _basico_n1,
    ("basico", 2): _basico_n2,
    ("basico", 3): _basico_n3,
    ("basico", 4): _basico_n4,
    ("basico", 5): _basico_n5,
    ("basico", 6): _basico_n6,
    ("basico", 7): _basico_n7,
    ("basico", 8): _basico_n8,
    ("basico", 9): _basico_n9,
    ("basico", 10): _basico_n10,
    ("intermedio", 1): _intermedio_n1,
    ("intermedio", 2): _intermedio_n2,
    ("intermedio", 3): _intermedio_n3,
    ("intermedio", 4): _intermedio_n4,
    ("intermedio", 5): _intermedio_n5,
    ("intermedio", 6): _intermedio_n6,
    ("intermedio", 7): _intermedio_n7,
    ("intermedio", 8): _intermedio_n8,
    ("intermedio", 9): _intermedio_n9,
    ("intermedio", 10): _intermedio_n10,
    ("avanzado", 1): _avanzado_n1,
    ("avanzado", 2): _avanzado_n2,
    ("avanzado", 3): _avanzado_n3,
    ("avanzado", 4): _avanzado_n4,
    ("avanzado", 5): _avanzado_n5,
    ("avanzado", 6): _avanzado_n6,
    ("avanzado", 7): _avanzado_n7,
    ("avanzado", 8): _avanzado_n8,
    ("avanzado", 9): _avanzado_n9,
    ("avanzado", 10): _avanzado_n10,
}


def generate_challenge(
    modo: str,
    nivel: int,
    seed: Optional[int] = None,
) -> MathChallenge:
    """Genera un reto matemático válido para el modo y nivel solicitados."""
    normalized_mode = str(modo).strip().lower()
    if normalized_mode not in VALID_MODES:
        raise ValueError(f"Modo inválido '{modo}'. Debe ser uno de: {sorted(VALID_MODES)}")
    if not isinstance(nivel, int) or not (1 <= nivel <= 10):
        raise ValueError(f"Nivel inválido '{nivel}'. Debe ser un entero entre 1 y 10.")

    rng = random.Random(seed)
    return _GENERATORS[(normalized_mode, nivel)](rng)


def list_curriculum_catalog() -> list[dict[str, object]]:
    """Retorna el catálogo determinista de los 30 niveles con tema y tolerancia."""
    catalog: list[dict[str, object]] = []
    for mode in ("basico", "intermedio", "avanzado"):
        for level in range(1, 11):
            sample = generate_challenge(mode, level, seed=100 + level)
            catalog.append(
                {
                    "modo": mode,
                    "nivel": level,
                    "tema": sample["tema"],
                    "tolerancia_decimal": sample["tolerancia_decimal"],
                }
            )
    return catalog


if __name__ == "__main__":
    for mode_name in ("basico", "intermedio", "avanzado"):
        for lvl in range(1, 11):
            ch = generate_challenge(mode_name, lvl, seed=42)
            ok, parsed, err = evaluate_answer(ch["respuesta_correcta"], ch["respuesta_correcta"], ch["tolerancia_decimal"])
            assert ok and err is None, f"Falló autoverificación en {mode_name} N{lvl}"
    print("Verificación exitosa: los 30 niveles generan retos y validan sin eval().")