"""API REST Agent — extrair (A1).

Fachada fina sobre ``entities/user/controller.py``: a mecânica de paginação e retry
mora no controller. Este módulo não transforma, não persiste e não formata nada.
"""

import requests

from src.core.logging import get_logger, stage
from src.entities.user.controller import UserController
from src.entities.user.model import DiscardedRecord, ExtractionParams, UserRaw

logger = get_logger("agents.api_rest")

STAGE = "extract"


def extract_users(
    params: ExtractionParams, session: requests.Session | None = None
) -> tuple[list[UserRaw], list[DiscardedRecord]]:
    """Extrai e valida registros da API. Descartes voltam contabilizados (D4)."""
    with (
        stage(
            logger,
            STAGE,
            records=params.records,
            batch_size=params.batch_size,
            seed=params.seed,
        ) as metrics,
        UserController(params, session=session) as controller,
    ):
        users, discarded = controller.fetch_all()
        metrics.set(extracted=len(users), discarded=len(discarded))
    return users, discarded
