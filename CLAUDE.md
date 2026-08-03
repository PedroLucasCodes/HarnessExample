# CLAUDE.md — Quadro de Regras

Regras vinculantes deste projeto. São **citáveis por identificador**: o Review Agent reprova apontando o código da regra violada (ex.: "viola D1").

Contexto completo do Harness em [START_HARNESS.md](START_HARNESS.md); descrição da aplicação-alvo em [README.md](README.md).

Este quadro vale para o projeto inteiro. O detalhamento por camada fica em `.claude/rules/` — carregado automaticamente quando um arquivo do escopo entra em contexto: [`python`](.claude/rules/python.md) (todo `.py`), [`entities`](.claude/rules/entities.md), [`agents`](.claude/rules/agents.md), [`orchestration`](.claude/rules/orchestration.md) e [`tests`](.claude/rules/tests.md).

---

## Visão geral

Pipeline de ETL sem interface que extrai 5.000 registros da API [Random User](https://randomuser.me/), persiste o payload bruto, transforma/ofusca e exporta o dataset limpo.

Agentes de responsabilidade única se comunicam por **contratos tipados** (modelos Pydantic) e **artefatos em disco**. Nenhum agente chama outro — a sequência vive em `src/pipeline.py`.

```
API REST Agent → IO Data (Fase 1) → Datamine Agent → IO Data (Fase 2)
                  raw_data.xlsx                       processed_data.xlsx
```

---

## A — Arquitetura

| # | Regra |
|---|---|
| A1 | **Uma responsabilidade por agente.** Nenhum agente extrai *e* transforma. Extração, persistência, transformação e revisão são etapas separadas. |
| A2 | **MVC obrigatório na camada de entidades.** `model` não faz I/O; `view` não faz regra de negócio; `controller` não formata saída. |
| A3 | **Contratos tipados nas fronteiras.** Todo dado que cruza a fronteira entre agentes é um modelo Pydantic — nunca `dict` solto. |
| A4 | **Fase 1 é imutável.** O `raw_data.xlsx` reflete o payload original (achatado apenas para caber em planilha). Nenhuma transformação acontece antes dele. |
| A5 | **Orquestração fica no `pipeline.py`.** Agentes não chamam agentes. |
| A6 | **Configuração por ambiente.** URLs, volumes, seeds e caminhos vêm de `core/config.py` — zero valor mágico no meio do código. |

## C — Código

| # | Regra |
|---|---|
| C1 | Python 3.11+, **type hints obrigatórios** em toda função pública. |
| C2 | `ruff check` e `ruff format` limpos — o Linter Hook é bloqueante. |
| C3 | Funções de transformação são **puras**: mesma entrada → mesma saída, sem I/O e sem estado global. |
| C4 | Exceções de domínio explícitas (`core/exceptions.py`). Proibido `except:` nu ou engolir erro em silêncio. |
| C5 | Log estruturado por etapa (início, volume processado, duração, falhas). Nada de `print`. |
| C6 | Sem comentário que descreva o óbvio; comentário existe para justificar decisão não óbvia. |

## D — Dados e segurança

| # | Regra |
|---|---|
| D1 | **Nenhuma senha em claro** sai da Fase 2 — hash irreversível ou máscara total. |
| D2 | **Telefones ofuscados** preservando apenas os 4 últimos dígitos. |
| D3 | E-mails normalizados (`strip` + `lower`) e validados; registro inválido é descartado com log, nunca corrigido por adivinhação. |
| D4 | Falha de validação **não derruba o lote**: o registro é isolado, contabilizado e reportado. |
| D5 | Contagem final auditada: `len(processed) + len(discarded) == len(raw)`. |
| D6 | Chamadas à API usam `seed` fixa para tornar a execução reproduzível em teste. |

## T — Testes

| # | Regra |
|---|---|
| T1 | Toda regra de transformação tem teste dedicado — as [regras de transformação](#regras-de-transformação) são o checklist. |
| T2 | Testes **não fazem chamada de rede**: a API é mockada com `tests/fixtures/sample_api.json`. |
| T3 | Casos de borda cobertos: campo ausente, nulo, acentuação, e-mail malformado, telefone curto demais para mascarar. |
| T4 | O Test Hook é bloqueante — teste vermelho reprova a entrega. |

---

## Regras de transformação

Cada item corresponde a um teste dedicado em `tests/test_transform.py` (regra T1).

| # | Regra | Verificação |
|---|---|---|
| 1 | **Flatten** — todo dicionário aninhado vira coluna única | Nenhuma coluna residual do tipo `dict` no `processed_data.xlsx` |
| 2 | **Concatenação de nomes** — `title + first + last` | Espaços colapsados; sem espaço sobrando quando `title` vier vazio |
| 3 | **Padronização de e-mails** — minúsculas, sem espaços, validado | Inválido é descartado e contabilizado, nunca corrigido |
| 4 | **Ofuscação de senha** | Nenhum valor da coluna `password_masked` bate com a senha original |
| 5 | **Ofuscação de telefone e celular** | Apenas os 4 dígitos finais preservados |
| 6 | **Auditoria de volume** | `len(processed) + len(discarded) == len(extracted)` |

---

## Contrato de saída — `processed_data.xlsx`

Colunas nesta ordem:

| # | Coluna | Origem | Tratamento |
|---|---|---|---|
| 1 | `uuid` | `login.uuid` | chave primária |
| 2 | `full_name` | `name.title` + `name.first` + `name.last` | concatenação normalizada |
| 3 | `gender` | `gender` | — |
| 4 | `email` | `email` | `strip` + `lower` + validação |
| 5 | `username` | `login.username` | — |
| 6 | `password_masked` | `login.password` | hash/máscara irreversível |
| 7 | `phone_masked` | `phone` | `****-**-77-91` |
| 8 | `cell_masked` | `cell` | `****-**-56-78` |
| 9 | `age` | `dob.age` | inteiro |
| 10 | `birth_date` | `dob.date` | `YYYY-MM-DD` |
| 11 | `street` | `location.street.number` + `.name` | achatado e concatenado |
| 12 | `city` | `location.city` | achatado |
| 13 | `state` | `location.state` | achatado |
| 14 | `country` | `location.country` | achatado |
| 15 | `postcode` | `location.postcode` | achatado, mantido como texto |
| 16 | `nationality` | `nat` | — |

---

## Validação

Os hooks rodam **uma única vez, ao final de todo o processo do prompt** (evento `Stop`) — nunca a cada arquivo escrito.

```bash
ruff check --fix . && ruff format .   # Linter Hook  (C2)
pytest -q                             # Test Hook    (T4)
```

Exit code diferente de zero **reprova a entrega**: corrija e reexecute antes de considerar a rotina concluída. Configuração em [.claude/settings.json](.claude/settings.json).

---

## Documentação de referência

Na dúvida sobre uma API, **consulte a documentação antes de implementar** — não escreva de memória.

| Biblioteca | Papel | Documentação |
|---|---|---|
| Pydantic v2 | Modelos e validação | https://docs.pydantic.dev/ |
| Requests | Extração da API | https://requests.readthedocs.io/ |
| Pandas | Tratamento e exportação Excel | https://pandas.pydata.org/docs/ |
| Ruff | Linter e formatador | https://docs.astral.sh/ruff/ |
| Pytest | Testes automatizados | https://docs.pytest.org/ |
| Random User API | Fonte dos dados | https://randomuser.me/documentation |
