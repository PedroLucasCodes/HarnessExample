"""Extração: paginação, seed, retry e isolamento de registro fora do schema.

Toda resposta HTTP é mockada com ``responses`` — a suíte não faz chamada de rede (T2).
"""

from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
import responses
from responses import matchers

from src.agents.api_rest import extract_users
from src.core.exceptions import ExtractionError
from src.entities.user.model import ExtractionParams

API_URL = "https://randomuser.me/api/"


def _query_of(call_index: int) -> dict[str, list[str]]:
    return parse_qs(urlparse(responses.calls[call_index].request.url).query)


@responses.activate
def test_extrai_e_valida_todos_os_registros(
    params: ExtractionParams, api_payload: dict[str, Any]
) -> None:
    responses.get(API_URL, json=api_payload)

    users, discarded = extract_users(params)

    assert len(users) == 5
    assert discarded == []


@responses.activate
def test_seed_fixa_vai_em_toda_requisicao(
    params: ExtractionParams, api_payload: dict[str, Any]
) -> None:
    responses.get(API_URL, json=api_payload)

    extract_users(params)

    assert _query_of(0)["seed"] == ["harness-etl"]


@responses.activate
def test_pagina_ate_completar_o_volume_pedido(api_payload: dict[str, Any]) -> None:
    params = ExtractionParams(
        base_url=API_URL,
        records=10,
        batch_size=5,
        seed="harness-etl",
        timeout=5.0,
        max_attempts=2,
        backoff_factor=0.0,
    )
    for page in (1, 2):
        responses.get(
            API_URL,
            json=api_payload,
            match=[
                matchers.query_param_matcher(
                    {"results": "5", "page": str(page), "seed": "harness-etl"}
                )
            ],
        )

    users, _ = extract_users(params)

    assert len(users) == 10
    assert len(responses.calls) == 2
    assert _query_of(1)["page"] == ["2"]


@responses.activate
def test_ultimo_lote_pede_apenas_o_que_falta(api_payload: dict[str, Any]) -> None:
    params = ExtractionParams(
        base_url=API_URL,
        records=8,
        batch_size=5,
        seed="harness-etl",
        timeout=5.0,
        max_attempts=2,
        backoff_factor=0.0,
    )
    responses.get(API_URL, json=api_payload)
    responses.get(API_URL, json={"results": api_payload["results"][:3], "info": {}})

    users, _ = extract_users(params)

    assert len(users) == 8
    assert _query_of(1)["results"] == ["3"]


@responses.activate
def test_falha_de_rede_e_retentada_e_a_extracao_segue(
    params: ExtractionParams, api_payload: dict[str, Any]
) -> None:
    responses.get(API_URL, status=503)
    responses.get(API_URL, json=api_payload)

    users, _ = extract_users(params)

    assert len(users) == 5
    assert len(responses.calls) == 2


@responses.activate
def test_tentativas_esgotadas_levantam_excecao_de_dominio(params: ExtractionParams) -> None:
    for _ in range(params.max_attempts):
        responses.get(API_URL, status=500)

    with pytest.raises(ExtractionError, match="tentativas esgotadas"):
        extract_users(params)

    assert len(responses.calls) == params.max_attempts


@responses.activate
def test_erro_4xx_nao_e_retentado(params: ExtractionParams) -> None:
    responses.get(API_URL, status=400)

    with pytest.raises(ExtractionError, match="não é retentável"):
        extract_users(params)

    assert len(responses.calls) == 1


@responses.activate
def test_registro_fora_do_schema_e_isolado_e_contabilizado(
    params: ExtractionParams, api_payload: dict[str, Any]
) -> None:
    corrompido = {"results": [dict(record) for record in api_payload["results"]], "info": {}}
    del corrompido["results"][1]["login"]
    responses.get(API_URL, json=corrompido)

    users, discarded = extract_users(params)

    assert len(users) == 4
    assert len(discarded) == 1
    assert discarded[0].stage == "extraction"
    assert discarded[0].reason.startswith("login")
    assert len(users) + len(discarded) == len(api_payload["results"])


@responses.activate
def test_payload_sem_lista_results_levanta_excecao_de_dominio(params: ExtractionParams) -> None:
    responses.get(API_URL, json={"info": {"results": 0}})

    with pytest.raises(ExtractionError, match="sem a lista 'results'"):
        extract_users(params)


@responses.activate
def test_lista_de_resultados_vazia_levanta_excecao_de_dominio(params: ExtractionParams) -> None:
    responses.get(API_URL, json={"results": [], "info": {}})

    with pytest.raises(ExtractionError, match="lista vazia"):
        extract_users(params)
