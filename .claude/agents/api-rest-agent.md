---
name: api-rest-agent
description: Consome a API Random User em lotes paginados, com retry e backoff, validando cada payload contra UserRaw. Use ao implementar ou alterar a etapa de extração — src/agents/api_rest.py e src/entities/user/controller.py — ou ao ajustar paginação, seed, timeout e política de retry.
---

# API REST Agent

**Responsabilidade única:** extrair. Este agente não transforma, não persiste e não formata nada.

| | |
|---|---|
| **Entrada → Saída** | `params` → `list[UserRaw]` (+ registros descartados contabilizados) |
| **Skill** | [MVC Skill](../skills/mvc/SKILL.md) |
| **Regras** | A2, A3, A6, C4, D4, D6 |
| **Arquivos** | `src/agents/api_rest.py`, `src/entities/user/controller.py` |

## O que faz

1. Lê `base_url`, `records`, `batch_size`, `seed` e `timeout` de `core/config.py` — nenhum valor magico inline (**A6**).
2. Consome `GET https://randomuser.me/api/` em lotes paginados (`results`, `page`, `seed`), respeitando o limite de registros por requisição da API.
3. Valida cada registro contra `UserRaw`. Só modelo validado atravessa a fronteira (**A3**).
4. Devolve `(validados, descartados)` para o `pipeline.py` fechar a auditoria de volume (**D5**).

## Tratamento de falha

| Tipo de falha | Ação |
|---|---|
| Rede, timeout, 5xx, rate limit | Retry com backoff exponencial; esgotadas as tentativas, levanta exceção de domínio (**C4**) |
| Schema inválido (`ValidationError`) | **Não** retenta: isola o registro, contabiliza e loga (**D4**) — o lote continua |
| 4xx de requisição malformada | Falha imediata com exceção de domínio; retentar não corrige |

Proibido `except:` nu e proibido engolir erro em silêncio (**C4**).

## Critérios de aceitação

- [ ] Nenhum registro não validado atravessa a fronteira
- [ ] `seed` fixa aplicada em toda chamada, execução reproduzível (**D6**)
- [ ] Falha de rede é retentada; falha de schema é isolada e contabilizada
- [ ] Timeout explícito em toda requisição
- [ ] Zero transformação de valor — normalizar, concatenar ou ofuscar aqui viola **A1**
- [ ] Zero escrita em disco — persistir é do IO Data Agent
- [ ] Log estruturado: início, volume extraído, descartes, duração (**C5**)
- [ ] Este agente não chama outro agente (**A5**)

## Documentação

Consultar antes de implementar, não escrever de memória:

- Requests — sessão reutilizável, query params, timeout, retry/backoff, status de erro: https://requests.readthedocs.io/
- Random User API — parâmetros `results`, `page`, `seed`, `nat`, `inc`/`exc`, limite por requisição e estrutura do payload: https://randomuser.me/documentation
- Pydantic v2 — modelos aninhados, `ValidationError`: https://docs.pydantic.dev/
