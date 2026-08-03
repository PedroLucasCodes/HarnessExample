"""Orquestrador da rotina de ETL (A5).

A sequência ``extrair → gravar bruto → transformar → gravar limpo → auditar`` existe
apenas aqui: nenhum agente chama outro agente.
"""

import argparse
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from src.agents import api_rest, datamine, io_data
from src.core.config import Settings, get_settings
from src.core.exceptions import AuditError, PipelineError
from src.core.logging import configure_logging, format_fields, get_logger, stage
from src.entities.user.model import ExtractionParams

logger = get_logger("pipeline")

STAGE = "pipeline"


class PipelineReport(BaseModel):
    """Resumo auditável da execução (A3, D5)."""

    model_config = ConfigDict(frozen=True)

    extracted: int
    extraction_discarded: int
    processed: int
    transform_discarded: int
    raw_path: Path
    processed_path: Path


def run_pipeline(settings: Settings) -> PipelineReport:
    """Executa a rotina completa e devolve o relatório de volume."""
    params = ExtractionParams(
        base_url=settings.api_base_url,
        records=settings.records,
        batch_size=settings.batch_size,
        seed=settings.seed,
        timeout=settings.request_timeout,
        max_attempts=settings.max_attempts,
        backoff_factor=settings.backoff_factor,
    )
    with stage(
        logger, STAGE, records=settings.records, output_dir=str(settings.output_dir)
    ) as metrics:
        raw_users, extraction_discarded = api_rest.extract_users(params)
        io_data.save_raw(raw_users, settings.raw_path)
        processed, transform_discarded = datamine.transform_users(
            raw_users, keep_digits=settings.phone_keep_digits
        )
        io_data.save_processed(processed, settings.processed_path)
        audit_volume(
            extracted=len(raw_users),
            processed=len(processed),
            discarded=len(transform_discarded),
        )
        metrics.set(
            extracted=len(raw_users),
            extraction_discarded=len(extraction_discarded),
            processed=len(processed),
            transform_discarded=len(transform_discarded),
        )
    return PipelineReport(
        extracted=len(raw_users),
        extraction_discarded=len(extraction_discarded),
        processed=len(processed),
        transform_discarded=len(transform_discarded),
        raw_path=settings.raw_path,
        processed_path=settings.processed_path,
    )


def audit_volume(extracted: int, processed: int, discarded: int) -> None:
    """D5 — divergência de contagem falha alto, nunca vira warning."""
    if processed + discarded != extracted:
        raise AuditError(
            "auditoria de volume falhou: "
            f"processados={processed} + descartados={discarded} != extraídos={extracted}"
        )


def build_parser() -> argparse.ArgumentParser:
    """CLI da rotina. Flag ausente cai no default de ``core/config.py`` (A6)."""
    parser = argparse.ArgumentParser(
        prog="python -m src.pipeline",
        description="Extrai, transforma e armazena registros da API Random User.",
    )
    parser.add_argument("--records", type=int, help="Total de registros a extrair")
    parser.add_argument("--batch-size", type=int, help="Tamanho do lote por requisição")
    parser.add_argument("--seed", help="Seed da API, para reprodutibilidade")
    parser.add_argument("--output-dir", type=Path, help="Destino dos artefatos Excel")
    return parser


def settings_from_args(args: argparse.Namespace, base: Settings | None = None) -> Settings:
    """Sobrepõe a configuração com as flags informadas — sem duplicar valor literal."""
    settings = base if base is not None else get_settings()
    provided = {
        "records": args.records,
        "batch_size": args.batch_size,
        "seed": args.seed,
        "output_dir": args.output_dir,
    }
    overrides = {key: value for key, value in provided.items() if value is not None}
    if not overrides:
        return settings
    return Settings.model_validate({**settings.model_dump(), **overrides})


def main(argv: list[str] | None = None) -> int:
    """Entrypoint da CLI. Devolve 0 em sucesso e 1 em falha de domínio."""
    args = build_parser().parse_args(argv)
    settings = settings_from_args(args)
    configure_logging(settings.log_level)
    try:
        report = run_pipeline(settings)
    except PipelineError as exc:
        logger.error("stage=%s event=failed error=%s", STAGE, exc)
        return 1
    logger.info(
        "stage=%s event=report %s",
        STAGE,
        format_fields(report.model_dump(mode="json")),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
