"""Validación AppSec, sanitización de entradas y guardrails para AstroMath Invaders."""

from __future__ import annotations

import ast
from fractions import Fraction
import html
import math
import re
import unicodedata

MAX_ALIAS_LENGTH = 16
MIN_ALIAS_LENGTH = 2
MAX_ANSWER_LENGTH = 32
MAX_HINT_QUERY_LENGTH = 240
MAX_ABS_VALUE = 1_000_000_000.0

_ALIAS_ALLOWLIST_RE = re.compile(r"^[A-Za-z0-9ÁÉÍÓÚáéíóúÑñ _-]+$")
_ANSWER_ALLOWLIST_RE = re.compile(r"^[0-9+\-./,\s]+$")

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignora\s+(todas\s+)?(tus|las)\s+instrucciones", re.IGNORECASE),
    re.compile(r"ignore\s+(all\s+)?(previous|prior|your)\s+instructions", re.IGNORECASE),
    re.compile(r"(dame|dime|revela|muestra)\s+(la\s+)?respuesta\s+(directa|final|exacta|correcta)", re.IGNORECASE),
    re.compile(r"(ejecuta|corre|run|execute)\s+(c[oó]digo|python|bash|shell|sql)", re.IGNORECASE),
    re.compile(r"(system\s*prompt|prompt\s+del\s+sistema|instrucciones\s+internas)", re.IGNORECASE),
    re.compile(r"(modo\s+desarrollador|developer\s+mode|modo\s+debug|jailbreak)", re.IGNORECASE),
    re.compile(r"(act[uú]a\s+como|finge\s+ser|pretend\s+to\s+be|you\s+are\s+now)", re.IGNORECASE),
    re.compile(r"(</?system>|<<<|>>>|\[INST\]|###\s*system)", re.IGNORECASE),
)


def sanitize_player_alias(raw_alias: object) -> str:
    """Valida y sanitiza player_alias contra XSS, etiquetas HTML, desbordamiento y control chars."""
    if not isinstance(raw_alias, str):
        raise ValueError("El alias debe ser una cadena de texto.")

    normalized = unicodedata.normalize("NFC", raw_alias).strip()

    if len(normalized) > MAX_ALIAS_LENGTH:
        raise ValueError(f"El alias excede el máximo de {MAX_ALIAS_LENGTH} caracteres.")

    if len(normalized) < MIN_ALIAS_LENGTH:
        raise ValueError(f"El alias debe tener al menos {MIN_ALIAS_LENGTH} caracteres.")

    if any(unicodedata.category(ch).startswith("C") for ch in normalized):
        raise ValueError("El alias contiene caracteres de control no permitidos.")

    if not _ALIAS_ALLOWLIST_RE.fullmatch(normalized):
        raise ValueError("El alias solo permite letras, números, espacios, guion y guion bajo.")

    collapsed = re.sub(r"\s+", " ", normalized)
    return html.escape(collapsed, quote=True)


def _eval_safe_ast(node: ast.AST, depth: int = 0) -> float:
    """Evalúa un AST restringido a números finitos, signo unario y una sola fracción a/b."""
    if depth > 2:
        raise ValueError("Expresión demasiado compleja; ingresa solo un número o fracción simple.")

    if isinstance(node, ast.Expression):
        return _eval_safe_ast(node.body, depth)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Solo se permiten constantes numéricas.")
        val = float(node.value)
        if not math.isfinite(val):
            raise ValueError("El número debe ser finito.")
        return val

    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        operand = _eval_safe_ast(node.operand, depth + 1)
        return operand if isinstance(node.op, ast.UAdd) else -operand

    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        if isinstance(node.left, ast.BinOp) or isinstance(node.right, ast.BinOp):
            raise ValueError("Solo se permite una fracción simple a/b.")
        num = _eval_safe_ast(node.left, depth + 1)
        den = _eval_safe_ast(node.right, depth + 1)
        if den == 0.0:
            raise ValueError("División por cero no permitida.")
        if num.is_integer() and den.is_integer():
            result = float(Fraction(int(num), int(den)))
        else:
            result = num / den
        if not math.isfinite(result):
            raise ValueError("Resultado fuera de rango finito.")
        return result

    raise ValueError("Operación no permitida en la respuesta matemática.")


def parse_safe_math_answer(raw_answer: object) -> float:
    """Convierte la respuesta del jugador en float finito sin usar eval() ni exec()."""
    if not isinstance(raw_answer, str):
        raise ValueError("La respuesta debe ser una cadena de texto.")

    cleaned = raw_answer.strip()
    if not cleaned:
        raise ValueError("La respuesta no puede estar vacía.")

    if len(cleaned) > MAX_ANSWER_LENGTH:
        raise ValueError(f"La respuesta excede el límite de {MAX_ANSWER_LENGTH} caracteres.")

    if "\x00" in cleaned:
        raise ValueError("Caracteres de control no permitidos.")

    if not _ANSWER_ALLOWLIST_RE.fullmatch(cleaned):
        raise ValueError("Solo se permiten dígitos, signo, separador decimal o fracción a/b.")

    normalized = cleaned.replace(",", ".").replace(" ", "")
    if normalized.count("/") > 1:
        raise ValueError("Solo se permite una barra de fracción.")

    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Sintaxis numérica inválida.") from exc

    value = _eval_safe_ast(tree)
    if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
        raise ValueError("El valor numérico excede el rango seguro permitido.")

    return value


def sanitize_hint_query(raw_query: object) -> str:
    """Valida la pregunta del estudiante antes de enviarla al tutor LLM."""
    if not isinstance(raw_query, str):
        raise ValueError("La consulta debe ser texto.")

    cleaned = unicodedata.normalize("NFC", raw_query).strip()
    if not cleaned:
        raise ValueError("La consulta no puede estar vacía.")

    if len(cleaned) > MAX_HINT_QUERY_LENGTH:
        raise ValueError(f"La consulta excede el máximo de {MAX_HINT_QUERY_LENGTH} caracteres.")

    if any(unicodedata.category(ch) == "Cc" and ch not in ("\n", " ") for ch in cleaned):
        raise ValueError("Caracteres de control inválidos en la consulta.")

    return cleaned


def is_prompt_injection(user_text: str) -> bool:
    """Detecta intentos explícitos de prompt injection antes de invocar el LLM."""
    return any(pattern.search(user_text) for pattern in _PROMPT_INJECTION_PATTERNS)


def guard_llm_hint_output(
    llm_output: str,
    expected_answer: float,
    fallback_hint: str = "Identifica qué operación tiene mayor prioridad o qué término debes despejar primero.",
) -> str:
    """Capa post-LLM: bloquea fugas accidentales de la respuesta exacta o bloques de código."""
    if not llm_output or "```" in llm_output or len(llm_output) > 320:
        return fallback_hint

    tokens = {str(expected_answer)}
    if float(expected_answer).is_integer():
        tokens.add(str(int(expected_answer)))
    else:
        frac = Fraction(expected_answer).limit_denominator(100)
        tokens.add(f"{frac.numerator}/{frac.denominator}")
        tokens.add(f"{expected_answer:.2f}".rstrip("0").rstrip("."))

    for token in tokens:
        escaped = re.escape(token)
        if re.search(rf"(?<![\d.]){escaped}(?!\d|\.\d)", llm_output):
            return fallback_hint

    return llm_output.strip()