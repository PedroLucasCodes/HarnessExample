"""Camada View do MVC (A2).

Serialização e ordem das colunas. O achatamento aqui é **estrutural**: desaninhar
``location.city`` em uma coluna é view; normalizar ou ofuscar o valor é a skill datamine.
"""

import pandas as pd

from src.core.transforms import flatten
from src.entities.user.model import UserProcessed, UserRaw

PROCESSED_COLUMNS: tuple[str, ...] = (
    "uuid",
    "full_name",
    "gender",
    "email",
    "username",
    "password_masked",
    "phone_masked",
    "cell_masked",
    "age",
    "birth_date",
    "street",
    "city",
    "state",
    "country",
    "postcode",
    "nationality",
)
"""Ordem oficial do ``processed_data.xlsx`` — nenhum outro arquivo redeclara esta lista."""

RAW_TEXT_COLUMNS: tuple[str, ...] = ("location.postcode",)
PROCESSED_TEXT_COLUMNS: tuple[str, ...] = ("postcode",)


def raw_to_records(users: list[UserRaw]) -> list[dict[str, object]]:
    """Achata cada payload em notação ponto, preservando os valores originais (A4)."""
    return [flatten(user.model_dump(mode="json")) for user in users]


def raw_to_dataframe(users: list[UserRaw]) -> pd.DataFrame:
    """``DataFrame`` fiel ao payload — apenas desaninhado."""
    frame = pd.DataFrame(raw_to_records(users))
    return _as_text(frame, RAW_TEXT_COLUMNS)


def processed_to_dataframe(users: list[UserProcessed]) -> pd.DataFrame:
    """``DataFrame`` com as 16 colunas do contrato, na ordem e na tipagem esperadas."""
    records = [user.model_dump() for user in users]
    frame = pd.DataFrame(records, columns=list(PROCESSED_COLUMNS))
    if not frame.empty:
        frame["age"] = frame["age"].astype("int64")
    return _as_text(frame, PROCESSED_TEXT_COLUMNS)


def _as_text(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Fixa colunas como texto — a inferência numérica do pandas destruiria o zero à esquerda."""
    for column in columns:
        if column in frame.columns:
            frame[column] = frame[column].astype("string")
    return frame
