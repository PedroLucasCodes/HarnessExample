"""Fixtures compartilhadas da suíte. Nenhum teste toca a rede (T2)."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from src.core.config import Settings
from src.entities.user.model import ExtractionParams, UserRaw

FIXTURES_DIR = Path(__file__).parent / "fixtures"
API_URL = "https://randomuser.me/api/"
SEED = "harness-etl"


@pytest.fixture(scope="session")
def api_payload() -> dict[str, Any]:
    """Payload determinístico da Random User, no formato exato da API."""
    return json.loads((FIXTURES_DIR / "sample_api.json").read_text(encoding="utf-8"))


@pytest.fixture
def raw_records(api_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Cópia mutável dos registros do payload, para o teste montar seus próprios casos."""
    return copy.deepcopy(api_payload["results"])


@pytest.fixture
def raw_users(raw_records: list[dict[str, Any]]) -> list[UserRaw]:
    """Registros do fixture já validados contra o schema de entrada."""
    return [UserRaw.model_validate(record) for record in raw_records]


@pytest.fixture
def params(raw_records: list[dict[str, Any]]) -> ExtractionParams:
    """Parâmetros de extração do tamanho do fixture, sem espera entre tentativas."""
    return ExtractionParams(
        base_url=API_URL,
        records=len(raw_records),
        batch_size=len(raw_records),
        seed=SEED,
        timeout=5.0,
        max_attempts=3,
        backoff_factor=0.0,
    )


@pytest.fixture
def settings(tmp_path: Path, raw_records: list[dict[str, Any]]) -> Settings:
    """Configuração apontando os artefatos para ``tmp_path`` — nunca para ``data/``."""
    return Settings(
        api_base_url=API_URL,
        records=len(raw_records),
        batch_size=len(raw_records),
        seed=SEED,
        output_dir=tmp_path,
        backoff_factor=0.0,
        log_level="WARNING",
    )
