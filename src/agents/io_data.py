"""IO Data Agent — persistir (A1).

Duas fases, dois contratos, dois caminhos de código separados. Este módulo cuida de
caminho, diretório e engine; schema e ordem de colunas vêm de ``entities/user/view.py``.
"""

from pathlib import Path

import pandas as pd

from src.core.exceptions import StorageError
from src.core.logging import get_logger, stage
from src.entities.user import view
from src.entities.user.model import UserProcessed, UserRaw

logger = get_logger("agents.io_data")

EXCEL_ENGINE = "openpyxl"


def save_raw(users: list[UserRaw], destination: Path) -> Path:
    """Fase 1 — grava o payload apenas desaninhado, sem transformar valor algum (A4)."""
    with stage(logger, "store_raw", destination=str(destination), received=len(users)) as metrics:
        frame = view.raw_to_dataframe(users)
        _write_excel(frame, destination)
        metrics.set(rows=len(frame), columns=len(frame.columns))
    return destination


def save_processed(users: list[UserProcessed], destination: Path) -> Path:
    """Fase 2 — exporta as 16 colunas na ordem e na tipagem do contrato."""
    with stage(
        logger, "store_processed", destination=str(destination), received=len(users)
    ) as metrics:
        frame = view.processed_to_dataframe(users)
        _write_excel(frame, destination)
        metrics.set(rows=len(frame), columns=len(frame.columns))
    return destination


def _write_excel(frame: pd.DataFrame, destination: Path) -> None:
    """Escrita idempotente: reexecutar sobrescreve o artefato, nunca duplica."""
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        frame.to_excel(destination, index=False, engine=EXCEL_ENGINE)
    except (OSError, ValueError) as exc:
        raise StorageError(f"falha ao gravar {destination}: {exc}") from exc
