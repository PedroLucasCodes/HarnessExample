"""Schemas da entidade User: coerções, campos ausentes e nulos (A3, T3)."""

from typing import Any

import pytest
from pydantic import ValidationError

from src.entities.user.model import UserProcessed, UserRaw


def test_postcode_numerico_vira_texto(raw_records: list[dict[str, Any]]) -> None:
    alemao = UserRaw.model_validate(raw_records[1])

    assert alemao.location.postcode == "63104"


def test_postcode_com_zero_a_esquerda_sobrevive(raw_records: list[dict[str, Any]]) -> None:
    americano = UserRaw.model_validate(raw_records[3])

    assert americano.location.postcode == "01234"


def test_campo_nulo_no_payload_nao_quebra_a_validacao(raw_records: list[dict[str, Any]]) -> None:
    brasileiro = UserRaw.model_validate(raw_records[2])

    assert brasileiro.location.state is None


def test_campo_opcional_ausente_assume_default(raw_records: list[dict[str, Any]]) -> None:
    record = raw_records[0]
    del record["picture"]
    del record["registered"]

    user = UserRaw.model_validate(record)

    assert user.picture is None
    assert user.registered is None


@pytest.mark.parametrize("campo", ["login", "name", "email", "dob"])
def test_campo_obrigatorio_ausente_levanta_validation_error(
    raw_records: list[dict[str, Any]], campo: str
) -> None:
    record = raw_records[0]
    del record[campo]

    with pytest.raises(ValidationError):
        UserRaw.model_validate(record)


def test_user_raw_nao_altera_o_payload_original(raw_records: list[dict[str, Any]]) -> None:
    user = UserRaw.model_validate(raw_records[0])

    assert user.email == "  Alice.Moreau@Example.COM "
    assert user.login.password == "hunter2"
    assert user.phone == "02-46-05-77-91"


def test_user_processed_recusa_birth_date_fora_do_formato() -> None:
    with pytest.raises(ValidationError):
        UserProcessed(
            uuid="u",
            full_name="Alice Moreau",
            email="alice@example.com",
            username="bluefrog123",
            password_masked="x" * 64,
            phone_masked="**-**-**-77-91",
            cell_masked="**-**-**-56-78",
            age=34,
            birth_date="12/04/1991",
            street="42 Rue des Lilas",
        )
