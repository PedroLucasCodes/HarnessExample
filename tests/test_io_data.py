"""Persistência das duas fases: fidelidade do bruto e contrato do processado.

Todo artefato de teste é escrito em ``tmp_path``, nunca em ``data/``.
"""

from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from src.agents.datamine import transform_users
from src.agents.io_data import save_processed, save_raw
from src.core.exceptions import StorageError
from src.entities.user.model import UserRaw
from src.entities.user.view import PROCESSED_COLUMNS

KEEP_DIGITS = 4


def _sheet_values(path: Path) -> list[tuple[object, ...]]:
    workbook = openpyxl.load_workbook(path)
    return list(workbook.active.values)


def _processed_file(raw_users: list[UserRaw], tmp_path: Path) -> Path:
    processed, _ = transform_users(raw_users, keep_digits=KEEP_DIGITS)
    return save_processed(processed, tmp_path / "processed" / "processed_data.xlsx")


def test_fase_1_grava_o_payload_sem_transformar(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = save_raw(raw_users, tmp_path / "raw" / "raw_data.xlsx")

    frame = pd.read_excel(destino, dtype=object)

    assert frame.loc[0, "email"] == "  Alice.Moreau@Example.COM "
    assert frame.loc[0, "login.password"] == "hunter2"
    assert frame.loc[0, "phone"] == "02-46-05-77-91"
    assert frame.loc[0, "name.first"] == "Alice"


def test_fase_1_cria_o_diretorio_de_destino(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = save_raw(raw_users, tmp_path / "novo" / "nivel" / "raw_data.xlsx")

    assert destino.exists()


def test_fase_1_nao_deixa_coluna_aninhada(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = save_raw(raw_users, tmp_path / "raw" / "raw_data.xlsx")

    frame = pd.read_excel(destino, dtype=object)

    assert "location.street.name" in frame.columns
    assert not frame.map(lambda value: isinstance(value, dict)).any().any()


def test_fase_2_grava_as_16_colunas_na_ordem_do_contrato(
    raw_users: list[UserRaw], tmp_path: Path
) -> None:
    destino = _processed_file(raw_users, tmp_path)

    cabecalho = _sheet_values(destino)[0]

    assert cabecalho == PROCESSED_COLUMNS
    assert cabecalho[0] == "uuid"
    assert cabecalho[-1] == "nationality"


def test_fase_2_preserva_postcode_como_texto(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = _processed_file(raw_users, tmp_path)

    linhas = _sheet_values(destino)
    coluna = linhas[0].index("postcode")
    postcodes = [linha[coluna] for linha in linhas[1:]]

    assert all(isinstance(valor, str) for valor in postcodes)
    assert "01234" in postcodes


def test_fase_2_grava_age_como_inteiro_e_birth_date_normalizada(
    raw_users: list[UserRaw], tmp_path: Path
) -> None:
    destino = _processed_file(raw_users, tmp_path)

    frame = pd.read_excel(destino, dtype={"postcode": str})

    assert frame["age"].dtype.kind == "i"
    assert frame.loc[0, "birth_date"] == "1991-04-12"


def test_fase_2_nao_grava_pii_em_claro(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = _processed_file(raw_users, tmp_path)

    linhas = _sheet_values(destino)
    celulas = {str(valor) for linha in linhas for valor in linha if valor is not None}
    conteudo = "\n".join(sorted(celulas))

    for user in raw_users:
        assert user.login.password not in conteudo
        assert user.phone not in celulas
        assert user.cell not in celulas


def test_fase_2_mascara_toda_coluna_de_telefone(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = _processed_file(raw_users, tmp_path)

    linhas = _sheet_values(destino)
    colunas = [linhas[0].index("phone_masked"), linhas[0].index("cell_masked")]
    mascarados = [linha[coluna] for linha in linhas[1:] for coluna in colunas]

    assert mascarados
    assert all("*" in str(valor) for valor in mascarados)


def test_escrita_e_idempotente(raw_users: list[UserRaw], tmp_path: Path) -> None:
    destino = tmp_path / "raw" / "raw_data.xlsx"
    save_raw(raw_users, destino)
    save_raw(raw_users, destino)

    assert len(_sheet_values(destino)) == len(raw_users) + 1


def test_falha_de_escrita_levanta_excecao_de_dominio(
    raw_users: list[UserRaw], tmp_path: Path
) -> None:
    bloqueio = tmp_path / "arquivo.txt"
    bloqueio.write_text("nao sou diretorio", encoding="utf-8")

    with pytest.raises(StorageError):
        save_raw(raw_users, bloqueio / "raw_data.xlsx")
