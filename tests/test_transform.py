"""As 6 regras de transformação, uma a uma (T1), mais os casos de borda (T3).

As funções da skill ``datamine`` são puras: testam direto, sem mock (C3).
"""

import pytest

from src.agents.datamine import transform_users
from src.core.exceptions import AuditError, TransformationError
from src.core.transforms import (
    concat_name,
    concat_street,
    flatten,
    hash_secret,
    mask_phone,
    normalize_email,
    normalize_text,
    to_iso_date,
)
from src.entities.user.model import UserRaw
from src.pipeline import audit_volume

KEEP_DIGITS = 4


def _digits(value: str) -> str:
    return "".join(char for char in value if char.isdigit())


def _digitos_que_sobrevivem(original: str | None) -> str:
    """Só sobram dígitos quando o número tem mais que ``KEEP_DIGITS``; curto demais some inteiro."""
    digitos = _digits(original or "")
    return digitos[-KEEP_DIGITS:] if len(digitos) > KEEP_DIGITS else ""


# --------------------------------------------------------------------------------------
# Regra 1 — Flatten
# --------------------------------------------------------------------------------------


def test_flatten_nao_deixa_nenhum_valor_do_tipo_dict() -> None:
    nested = {"location": {"street": {"number": 42, "name": "Rue des Lilas"}, "city": "Lyon"}}

    flat = flatten(nested)

    assert not any(isinstance(value, dict) for value in flat.values())


def test_flatten_usa_notacao_ponto_para_chave_aninhada() -> None:
    flat = flatten({"location": {"street": {"name": "Rue des Lilas"}}})

    assert flat == {"location.street.name": "Rue des Lilas"}


def test_flatten_preserva_valor_nulo_e_lista_sem_aninhar() -> None:
    flat = flatten({"state": None, "tags": ["a", "b"], "dob": {"age": 34}})

    assert flat == {"state": None, "tags": ["a", "b"], "dob.age": 34}


def test_transform_nao_produz_campo_do_tipo_dict(raw_users: list[UserRaw]) -> None:
    processed, _ = transform_users(raw_users, keep_digits=KEEP_DIGITS)

    for user in processed:
        assert not any(isinstance(value, dict) for value in user.model_dump().values())


# --------------------------------------------------------------------------------------
# Regra 2 — Concatenação de nomes
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "first", "last", "esperado"),
    [
        ("Ms", "Alice", "Moreau", "Ms Alice Moreau"),
        ("Mr", "  José  ", "da  Silva ", "Mr José da Silva"),
        ("", "Jürgen", "Müller", "Jürgen Müller"),
        (None, "Emily", "Nguyen", "Emily Nguyen"),
        ("   ", "Lucía", "Fernández", "Lucía Fernández"),
    ],
)
def test_concat_name_colapsa_espacos(
    title: str | None, first: str, last: str, esperado: str
) -> None:
    assert concat_name(title, first, last) == esperado


def test_concat_name_sem_title_nao_deixa_espaco_a_esquerda() -> None:
    resultado = concat_name("", "Jürgen", "Müller")

    assert resultado == resultado.strip()
    assert "  " not in resultado


def test_normalize_text_preserva_acentuacao() -> None:
    assert normalize_text("  José   da  Silva ") == "José da Silva"
    assert normalize_text("Müller") == "Müller"


def test_concat_street_junta_numero_e_logradouro() -> None:
    assert concat_street(42, "Rue des Lilas") == "42 Rue des Lilas"
    assert concat_street(None, "Rue des Lilas") == "Rue des Lilas"
    assert concat_street(42, None) == "42"


# --------------------------------------------------------------------------------------
# Regra 3 — Padronização de e-mails
# --------------------------------------------------------------------------------------


def test_normalize_email_aplica_strip_e_lower() -> None:
    assert normalize_email("  Alice.Moreau@Example.COM ") == "alice.moreau@example.com"


@pytest.mark.parametrize(
    "invalido",
    ["not-an-email", "lucia.fernandez@example", "sem@arroba@dois.com", "a b@example.com", "", None],
)
def test_normalize_email_invalido_levanta_excecao_de_dominio(invalido: str | None) -> None:
    with pytest.raises(TransformationError):
        normalize_email(invalido)


def test_email_invalido_e_descartado_e_contabilizado(raw_users: list[UserRaw]) -> None:
    processed, discarded = transform_users(raw_users, keep_digits=KEEP_DIGITS)

    assert [record.identifier for record in discarded] == ["0a9f7c1e-0005-4d3b-9a11-2f5c8b7e1005"]
    assert "e-mail inválido" in discarded[0].reason
    assert all("@" in user.email and user.email == user.email.strip().lower() for user in processed)


# --------------------------------------------------------------------------------------
# Regra 4 — Ofuscação de senha
# --------------------------------------------------------------------------------------


def test_hash_secret_e_irreversivel_e_deterministico() -> None:
    digest = hash_secret("hunter2")

    assert digest == hash_secret("hunter2")
    assert digest != "hunter2"
    assert len(digest) == 64
    assert hash_secret("hunter3") != digest


def test_password_masked_nunca_bate_com_a_senha_original(raw_users: list[UserRaw]) -> None:
    senhas = {user.login.password for user in raw_users}
    processed, _ = transform_users(raw_users, keep_digits=KEEP_DIGITS)

    for user in processed:
        assert user.password_masked not in senhas


# --------------------------------------------------------------------------------------
# Regra 5 — Ofuscação de telefone e celular
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("original", "esperado"),
    [
        ("02-46-05-77-91", "**-**-**-77-91"),
        ("06-12-34-56-78", "**-**-**-56-78"),
        ("(617) 555-0198", "(***) ***-0198"),
        ("0221-7654321", "****-***4321"),
    ],
)
def test_mask_phone_preserva_apenas_os_quatro_digitos_finais(original: str, esperado: str) -> None:
    mascarado = mask_phone(original, keep=KEEP_DIGITS)

    assert mascarado == esperado
    assert _digits(mascarado) == _digits(original)[-KEEP_DIGITS:]


def test_mask_phone_curto_demais_mascara_tudo() -> None:
    assert mask_phone("12", keep=KEEP_DIGITS) == "**"
    assert _digits(mask_phone("123", keep=KEEP_DIGITS)) == ""


def test_mask_phone_sem_valor_devolve_vazio() -> None:
    assert mask_phone(None, keep=KEEP_DIGITS) == ""
    assert mask_phone("   ", keep=KEEP_DIGITS) == ""


def test_telefone_e_celular_processados_preservam_so_o_final(raw_users: list[UserRaw]) -> None:
    processed, _ = transform_users(raw_users, keep_digits=KEEP_DIGITS)
    originais = {user.login.uuid: user for user in raw_users}

    for user in processed:
        origem = originais[user.uuid]
        assert _digits(user.phone_masked) == _digitos_que_sobrevivem(origem.phone)
        assert _digits(user.cell_masked) == _digitos_que_sobrevivem(origem.cell)
        assert user.phone_masked != origem.phone
        assert user.cell_masked != origem.cell


# --------------------------------------------------------------------------------------
# Regra 6 — Auditoria de volume
# --------------------------------------------------------------------------------------


def test_soma_de_processados_e_descartados_fecha_com_o_extraido(raw_users: list[UserRaw]) -> None:
    processed, discarded = transform_users(raw_users, keep_digits=KEEP_DIGITS)

    assert len(processed) + len(discarded) == len(raw_users)


def test_audit_volume_falha_alto_quando_a_contagem_nao_fecha() -> None:
    with pytest.raises(AuditError):
        audit_volume(extracted=5, processed=3, discarded=1)


def test_audit_volume_aceita_contagem_fechada() -> None:
    audit_volume(extracted=5, processed=4, discarded=1)


# --------------------------------------------------------------------------------------
# Casos de borda de data (T3)
# --------------------------------------------------------------------------------------


def test_to_iso_date_reduz_timestamp_para_yyyy_mm_dd() -> None:
    assert to_iso_date("1991-04-12T09:12:33.123Z") == "1991-04-12"


@pytest.mark.parametrize("invalido", ["12/04/1991", "1991-13-45T00:00:00Z", "", None])
def test_to_iso_date_invalido_levanta_excecao_de_dominio(invalido: str | None) -> None:
    with pytest.raises(TransformationError):
        to_iso_date(invalido)
