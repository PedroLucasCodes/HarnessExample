"""Catálogo de transformações puras da skill ``datamine`` (C3, D1, D2, D3).

Nenhuma função deste módulo faz I/O, consulta relógio, sorteia valor ou lê estado
global: mesma entrada, mesma saída. Cada uma tem teste dedicado em
``tests/test_transform.py`` (T1).
"""

import hashlib
import re
from collections.abc import Iterable, Mapping
from datetime import datetime

from src.core.exceptions import TransformationError

MASK_CHAR = "*"
DEFAULT_KEEP_DIGITS = 4
ISO_DATE_FORMAT = "%Y-%m-%d"

_WHITESPACE = re.compile(r"\s+")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$")


def flatten(
    data: Mapping[str, object], separator: str = ".", prefix: str = ""
) -> dict[str, object]:
    """Achata dicionários aninhados em notação ponto (regra 1).

    Nenhum valor do retorno é ``dict`` — ``location.street.name`` vira uma coluna só.
    """
    flat: dict[str, object] = {}
    for key, value in data.items():
        composite = f"{prefix}{separator}{key}" if prefix else str(key)
        if isinstance(value, Mapping):
            flat.update(flatten(value, separator=separator, prefix=composite))
        else:
            flat[composite] = value
    return flat


def normalize_text(value: str | None) -> str:
    """`strip` nas pontas e colapso de espaços internos, preservando acentuação."""
    if value is None:
        return ""
    return _WHITESPACE.sub(" ", str(value)).strip()


def join_parts(parts: Iterable[str | None], separator: str = " ") -> str:
    """Junta apenas as partes não vazias — parte ausente não deixa separador sobrando."""
    normalized = (normalize_text(part) for part in parts)
    return separator.join(part for part in normalized if part)


def concat_name(title: str | None, first: str | None, last: str | None) -> str:
    """Concatena ``title + first + last`` sem espaço sobrando quando um campo vier vazio.

    Regra de transformação 2.
    """
    return join_parts((title, first, last))


def concat_street(number: int | str | None, name: str | None) -> str:
    """Concatena o número e o logradouro achatados de ``location.street``."""
    return join_parts((None if number is None else str(number), name))


def normalize_email(value: str | None) -> str:
    """`strip` + `lower` + validação (regra 3, D3).

    Inválido levanta exceção de domínio para o agente descartar o registro (D4) — o
    e-mail nunca é "consertado" por adivinhação, nem mesmo removendo espaços internos.
    """
    candidate = (value or "").strip().lower()
    if not _EMAIL.match(candidate):
        raise TransformationError(f"e-mail inválido: {value!r}")
    return candidate


def mask_phone(value: str | None, keep: int = DEFAULT_KEEP_DIGITS) -> str:
    """Preserva os ``keep`` dígitos finais e mascara os demais (regra 5, D2).

    Os separadores originais são mantidos. Com menos dígitos que ``keep``, mascara tudo:
    número curto demais não pode vazar por ser curto (T3).
    """
    text = normalize_text(value)
    if not text:
        return ""
    digit_count = sum(1 for char in text if char.isdigit())
    to_mask = digit_count - keep if digit_count > keep else digit_count
    masked_so_far = 0
    output: list[str] = []
    for char in text:
        if char.isdigit() and masked_so_far < to_mask:
            output.append(MASK_CHAR)
            masked_so_far += 1
        else:
            output.append(char)
    return "".join(output)


def hash_secret(value: str | None) -> str:
    """Digest SHA-256 irreversível e determinístico (regra 4, D1)."""
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def to_iso_date(value: str | None) -> str:
    """Reduz o timestamp ISO-8601 da API à data ``YYYY-MM-DD`` do contrato de saída."""
    text = normalize_text(value)
    try:
        parsed = datetime.strptime(text[:10], ISO_DATE_FORMAT)
    except ValueError as exc:
        raise TransformationError(f"data fora do formato ISO-8601: {value!r}") from exc
    return parsed.strftime(ISO_DATE_FORMAT)
