"""Orquestração ponta a ponta, com a API mockada (T2) e artefatos em ``tmp_path``."""

from pathlib import Path
from typing import Any

import openpyxl
import pytest
import responses

from src.core.config import Settings
from src.core.exceptions import AuditError, ExtractionError
from src.entities.user.model import DiscardedRecord, UserProcessed, UserRaw
from src.pipeline import build_parser, main, run_pipeline, settings_from_args

API_URL = "https://randomuser.me/api/"


@responses.activate
def test_rotina_completa_gera_os_dois_artefatos(
    settings: Settings, api_payload: dict[str, Any]
) -> None:
    responses.get(API_URL, json=api_payload)

    report = run_pipeline(settings)

    assert report.extracted == 5
    assert report.extraction_discarded == 0
    assert report.processed == 4
    assert report.transform_discarded == 1
    assert settings.raw_path.exists()
    assert settings.processed_path.exists()


@responses.activate
def test_artefatos_fecham_a_auditoria_de_volume(
    settings: Settings, api_payload: dict[str, Any]
) -> None:
    responses.get(API_URL, json=api_payload)

    report = run_pipeline(settings)

    linhas_raw = len(list(openpyxl.load_workbook(settings.raw_path).active.values)) - 1
    linhas_processadas = (
        len(list(openpyxl.load_workbook(settings.processed_path).active.values)) - 1
    )

    assert linhas_raw == report.extracted
    assert linhas_processadas == report.processed
    assert report.processed + report.transform_discarded == report.extracted


@responses.activate
def test_contagem_divergente_levanta_erro_de_auditoria(
    settings: Settings, api_payload: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    responses.get(API_URL, json=api_payload)

    def _perde_registro(
        users: list[UserRaw], keep_digits: int
    ) -> tuple[list[UserProcessed], list[DiscardedRecord]]:
        return [], []

    monkeypatch.setattr("src.pipeline.datamine.transform_users", _perde_registro)

    with pytest.raises(AuditError, match="auditoria de volume falhou"):
        run_pipeline(settings)


def test_flag_ausente_cai_no_default_da_configuracao(settings: Settings) -> None:
    args = build_parser().parse_args([])

    resultado = settings_from_args(args, base=settings)

    assert resultado == settings


def test_flags_da_cli_sobrescrevem_a_configuracao(settings: Settings, tmp_path: Path) -> None:
    destino = tmp_path / "outra"
    args = build_parser().parse_args(
        [
            "--records",
            "10",
            "--batch-size",
            "5",
            "--seed",
            "outra-seed",
            "--output-dir",
            str(destino),
        ]
    )

    resultado = settings_from_args(args, base=settings)

    assert resultado.records == 10
    assert resultado.batch_size == 5
    assert resultado.seed == "outra-seed"
    assert resultado.raw_path == destino / "raw" / "raw_data.xlsx"
    assert resultado.processed_path == destino / "processed" / "processed_data.xlsx"


def test_main_devolve_codigo_de_erro_em_falha_de_dominio(monkeypatch: pytest.MonkeyPatch) -> None:
    def _falha(settings: Settings) -> None:
        raise ExtractionError("rede indisponível")

    monkeypatch.setattr("src.pipeline.run_pipeline", _falha)

    assert main([]) == 1
