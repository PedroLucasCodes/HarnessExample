"""Fonte única de configuração do pipeline (A6).

URLs, volumes, seed, timeout, política de retry e caminhos vivem aqui — nenhum outro
módulo declara valor literal. Todo campo aceita override por variável de ambiente
com o prefixo ``HARNESS_`` (ex.: ``HARNESS_BATCH_SIZE=250``).
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_MAX_RESULTS_PER_REQUEST = 5000
"""Teto documentado da Random User para o parâmetro ``results`` de uma única requisição."""

RAW_FILENAME = "raw_data.xlsx"
PROCESSED_FILENAME = "processed_data.xlsx"


class Settings(BaseSettings):
    """Parâmetros de execução da rotina de ETL."""

    model_config = SettingsConfigDict(env_prefix="HARNESS_", env_file=".env", extra="ignore")

    api_base_url: str = "https://randomuser.me/api/"
    records: int = Field(default=5000, ge=1)
    batch_size: int = Field(default=500, ge=1, le=API_MAX_RESULTS_PER_REQUEST)
    seed: str = "harness-etl"
    request_timeout: float = Field(default=30.0, gt=0)
    max_attempts: int = Field(default=4, ge=1)
    backoff_factor: float = Field(default=0.5, ge=0)
    output_dir: Path = Path("data")
    phone_keep_digits: int = Field(default=4, ge=0)
    log_level: str = "INFO"

    @property
    def raw_path(self) -> Path:
        """Destino da Fase 1 — payload bruto."""
        return self.output_dir / "raw" / RAW_FILENAME

    @property
    def processed_path(self) -> Path:
        """Destino da Fase 2 — dataset limpo."""
        return self.output_dir / "processed" / PROCESSED_FILENAME


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Configuração do processo, carregada uma única vez."""
    return Settings()
