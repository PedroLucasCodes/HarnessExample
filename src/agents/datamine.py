"""Datamine Agent — transformar (A1).

Orquestra as funções puras da skill ``datamine`` e a contabilidade dos descartes.
Nenhuma transformação é reimplementada aqui e nenhum arquivo é lido ou escrito.
"""

from pydantic import ValidationError

from src.core.exceptions import TransformationError
from src.core.logging import get_logger, stage
from src.core.transforms import (
    concat_name,
    concat_street,
    hash_secret,
    mask_phone,
    normalize_email,
    normalize_text,
    to_iso_date,
)
from src.entities.user.model import DiscardedRecord, UserProcessed, UserRaw

logger = get_logger("agents.datamine")

STAGE = "transform"


def transform_users(
    users: list[UserRaw], keep_digits: int
) -> tuple[list[UserProcessed], list[DiscardedRecord]]:
    """Aplica as 6 regras de transformação. Registro inválido é isolado, o lote segue (D4)."""
    processed: list[UserProcessed] = []
    discarded: list[DiscardedRecord] = []
    with stage(logger, STAGE, received=len(users)) as metrics:
        for user in users:
            try:
                processed.append(to_processed(user, keep_digits=keep_digits))
            except (TransformationError, ValidationError) as exc:
                discarded.append(
                    DiscardedRecord(stage=STAGE, identifier=user.login.uuid, reason=str(exc))
                )
                logger.warning(
                    "stage=%s event=discard identifier=%s reason=%s", STAGE, user.login.uuid, exc
                )
        metrics.set(processed=len(processed), discarded=len(discarded))
    return processed, discarded


def to_processed(user: UserRaw, keep_digits: int) -> UserProcessed:
    """Converte um ``UserRaw`` no contrato de saída, sem PII em claro (D1, D2, D3)."""
    return UserProcessed(
        uuid=user.login.uuid,
        full_name=concat_name(user.name.title, user.name.first, user.name.last),
        gender=normalize_text(user.gender) or None,
        email=normalize_email(user.email),
        username=normalize_text(user.login.username),
        password_masked=hash_secret(user.login.password),
        phone_masked=mask_phone(user.phone, keep=keep_digits),
        cell_masked=mask_phone(user.cell, keep=keep_digits),
        age=user.dob.age,
        birth_date=to_iso_date(user.dob.date),
        street=concat_street(user.location.street.number, user.location.street.name),
        city=normalize_text(user.location.city) or None,
        state=normalize_text(user.location.state) or None,
        country=normalize_text(user.location.country) or None,
        postcode=normalize_text(user.location.postcode) or None,
        nationality=normalize_text(user.nat) or None,
    )
