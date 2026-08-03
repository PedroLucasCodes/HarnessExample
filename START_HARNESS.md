# START HARNESS — Diretrizes de Construção

Documento-âncora do Harness deste projeto. Define **os agentes**, **as skills**, **o quadro de regras** e **os hooks de validação** que orquestram o pipeline de ETL descrito no [README.md](README.md).

Ordem de leitura para quem for implementar: regras → agentes → skills → hooks → contrato de dados.

---

## Sumário

- [Documentação de referência](#documentação-de-referência)
- [Princípio de orquestração](#princípio-de-orquestração)
- [Quadro de Regras Básicas (Rules)](#quadro-de-regras-básicas-rules)
- [Agentes](#agentes)
- [Skills](#skills)
- [Hooks de validação](#hooks-de-validação)
- [Contrato de dados](#contrato-de-dados)
- [Regras de transformação](#regras-de-transformação)
- [Layout do Harness](#layout-do-harness)
- [Checklist de implementação](#checklist-de-implementação)

---

## Documentação de referência

Fontes oficiais a consultar durante a geração do Harness. Na dúvida sobre uma API, **consulte a documentação antes de implementar** — não escreva de memória.

| Biblioteca | Papel no projeto | Documentação |
|---|---|---|
| **Pydantic** v2 | Modelos e validação (`UserRaw`, `UserProcessed`) | https://docs.pydantic.dev/ |
| **Requests** | Extração da API Random User | https://requests.readthedocs.io/ |
| **Pandas** | Tratamento e exportação para Excel | https://pandas.pydata.org/docs/ |
| **Ruff** | Linter e formatador — usado no Linter Hook | https://docs.astral.sh/ruff/ |
| **Pytest** | Testes automatizados — usados no Test Hook | https://docs.pytest.org/ |
| **Random User API** | Fonte dos dados | https://randomuser.me/ |

### O que consultar em cada uma

| Onde é usada | Tópicos a verificar na documentação |
|---|---|
| `entities/user/model.py` — **Pydantic** | Definição de modelos, tipos aninhados, validadores de campo, `model_validator`, tratamento de erro de validação (`ValidationError`), serialização (`model_dump`) |
| `entities/user/controller.py` — **Requests** | Sessão reutilizável, parâmetros de query, timeout, políticas de retry/backoff, tratamento de status de erro |
| `agents/io_data.py` — **Pandas** | Construção de `DataFrame` a partir de lista de dicionários, ordenação e tipagem de colunas, exportação para Excel (engine `openpyxl`), preservação de campos numéricos que devem ficar como texto (ex.: `postcode`) |
| `.claude/settings.json` + `pyproject.toml` — **Ruff** | Configuração no `pyproject.toml`, seleção de regras, modo `--fix`, comando de formatação, códigos de saída |
| `tests/` — **Pytest** | Fixtures, parametrização de casos, asserções, execução silenciosa (`-q`), códigos de saída, mock de HTTP sem chamada de rede |
| Extração — **Random User API** | Parâmetros `results`, `page`, `seed`, `nat`, `inc`/`exc`; limite de registros por requisição; estrutura exata do payload de resposta |

> **Random User API:** a página de documentação com todos os parâmetros e o formato de resposta fica em https://randomuser.me/documentation — é a referência para o [contrato de dados](#contrato-de-dados) e para o fixture `tests/fixtures/sample_api.json`.

---

## Princípio de orquestração

O Harness coordena **agentes de responsabilidade única** que se comunicam por **contratos tipados** (modelos Pydantic) e **artefatos em disco**. Nenhum agente chama outro: a sequência vive no orquestrador (`src/pipeline.py`).

A validação é **posterior e bloqueante**: os hooks de linter e testes rodam **uma única vez, ao final de todo o processo do prompt** — não a cada arquivo escrito. Isso evita ruído durante a construção e concentra o portão de qualidade num único ponto, com o trabalho já completo.

```mermaid
flowchart TD
    subgraph EXEC["Execução do prompt"]
        A["API REST Agent<br/>(MVC Skill)"] -->|"list[UserRaw]"| B["IO Data Agent — Fase 1"]
        B -->|"raw_data.xlsx"| C["Datamine Agent<br/>(Datamine Skill)"]
        C -->|"list[UserProcessed]"| D["IO Data Agent — Fase 2"]
        D --> E(["processed_data.xlsx"])
    end

    EXEC ==> H1["🔎 Linter Hook<br/>ruff check + format"]
    H1 --> H2["🧪 Test Hook<br/>pytest"]
    H2 --> R["Review Agent<br/>integridade de código e transformação"]
    R -->|"aprovado"| OK(["✅ Rotina concluída"])

    H1 -. falha .-> X(["❌ Reprovado — corrigir e reexecutar"])
    H2 -. falha .-> X
    R  -. reprovado .-> X
```

---

## Quadro de Regras Básicas (Rules)

Regras numeradas para serem **citáveis**: o Review Agent reprova apontando o identificador (ex.: "viola D1").

O quadro completo vive no `CLAUDE.md` e vale para o projeto inteiro. Além dele, `.claude/rules/` traz **rules por caminho** — arquivos com `paths:` no frontmatter, carregados apenas quando um arquivo correspondente entra em contexto:

| Arquivo | Escopo | Rules que detalha |
|---|---|---|
| `python.md` | todo `.py` + `pyproject.toml` | C1, C2, C4, C5, C6 |
| `entities.md` | `src/entities/**` | A2, A3, C1, D6 |
| `agents.md` | `src/agents/**` | A1, A4, A5, C3, C5, D1–D5 |
| `orchestration.md` | `src/pipeline.py`, `src/core/**` | A5, A6, C4, C5, D5, D6 |
| `tests.md` | `tests/**` | T1, T2, T3, T4 |

A divisão de trabalho: o `CLAUDE.md` diz **qual é a regra**; a rule de caminho diz **como ela se aplica naquele arquivo**.

### A — Arquitetura

| # | Regra |
|---|---|
| A1 | **Uma responsabilidade por agente.** Nenhum agente extrai *e* transforma. Extração, persistência, transformação e revisão são etapas separadas. |
| A2 | **MVC obrigatório na camada de entidades.** `model` não faz I/O; `view` não faz regra de negócio; `controller` não formata saída. |
| A3 | **Contratos tipados nas fronteiras.** Todo dado que cruza a fronteira entre agentes é um modelo Pydantic — nunca `dict` solto. |
| A4 | **Fase 1 é imutável.** O `raw_data.xlsx` reflete o payload original (achatado apenas para caber em planilha). Nenhuma transformação acontece antes dele. |
| A5 | **Orquestração fica no `pipeline.py`.** Agentes não chamam agentes. |
| A6 | **Configuração por ambiente.** URLs, volumes, seeds e caminhos vêm de `core/config.py` — zero valor mágico no meio do código. |

### C — Código

| # | Regra |
|---|---|
| C1 | Python 3.11+, **type hints obrigatórios** em toda função pública. |
| C2 | `ruff check` e `ruff format` limpos — o Linter Hook é bloqueante. |
| C3 | Funções de transformação são **puras**: mesma entrada → mesma saída, sem I/O e sem estado global. |
| C4 | Exceções de domínio explícitas (`core/exceptions.py`). Proibido `except:` nu ou engolir erro em silêncio. |
| C5 | Log estruturado por etapa (início, volume processado, duração, falhas). Nada de `print`. |
| C6 | Sem comentário que descreva o óbvio; comentário existe para justificar decisão não óbvia. |

### D — Dados e segurança

| # | Regra |
|---|---|
| D1 | **Nenhuma senha em claro** sai da Fase 2 — hash irreversível ou máscara total. |
| D2 | **Telefones ofuscados** preservando apenas os 4 últimos dígitos. |
| D3 | E-mails normalizados (`strip` + `lower`) e validados; registro inválido é descartado com log, nunca corrigido por adivinhação. |
| D4 | Falha de validação **não derruba o lote**: o registro é isolado, contabilizado e reportado. |
| D5 | Contagem final auditada: `len(processed) + len(discarded) == len(raw)`. |
| D6 | Chamadas à API usam `seed` fixa para tornar a execução reproduzível em teste. |

### T — Testes

| # | Regra |
|---|---|
| T1 | Toda regra de transformação tem teste dedicado — a seção [Regras de transformação](#regras-de-transformação) é o checklist. |
| T2 | Testes **não fazem chamada de rede**: a API é mockada com `tests/fixtures/sample_api.json`. |
| T3 | Casos de borda cobertos: campo ausente, nulo, acentuação, e-mail malformado, telefone curto demais para mascarar. |
| T4 | O Test Hook é bloqueante — teste vermelho reprova a entrega. |

---

## Agentes

Cada agente vive em `.claude/agents/<nome>.md` com responsabilidade, contrato e regras que deve honrar.

### API REST Agent

| | |
|---|---|
| **Responsabilidade** | Consumir a API Random User em lotes paginados, com retry e backoff, validando cada payload. |
| **Entrada → Saída** | `params` → `list[UserRaw]` |
| **Skill** | MVC Skill |
| **Regras** | A2, A3, A6, C4, D4, D6 |
| **Critérios** | Nenhum registro não validado atravessa a fronteira. Falha de rede é retentada; falha de schema é isolada e contabilizada. |

### IO Data Agent — Fase 1

| | |
|---|---|
| **Responsabilidade** | Persistir o payload original, sem qualquer transformação, para auditoria e reprocessamento. |
| **Entrada → Saída** | `list[UserRaw]` → `data/raw/raw_data.xlsx` |
| **Regras** | A1, A4, C5 |
| **Critérios** | O arquivo é fiel ao payload; achatamento apenas estrutural, sem normalizar, concatenar ou ofuscar nada. |

### Datamine Agent

| | |
|---|---|
| **Responsabilidade** | Achatar JSONs aninhados, concatenar nomes, padronizar e-mails e ofuscar senhas e telefones. |
| **Entrada → Saída** | `list[UserRaw]` → `list[UserProcessed]` |
| **Skill** | Datamine Skill |
| **Regras** | A1, A3, C3, D1, D2, D3, D4, D5 |
| **Critérios** | Transformações puras e testáveis. Zero PII em claro na saída. Volume auditado. |

### IO Data Agent — Fase 2

| | |
|---|---|
| **Responsabilidade** | Exportar o dataset limpo, com colunas ordenadas e tipadas. |
| **Entrada → Saída** | `list[UserProcessed]` → `data/processed/processed_data.xlsx` |
| **Regras** | A1, A3, C5 |
| **Critérios** | Ordem e tipagem das colunas conforme o [contrato de dados](#contrato-de-dados). |

### Review Agent

| | |
|---|---|
| **Responsabilidade** | Revisar integridade do código e da transformação **após** os hooks passarem. |
| **Entrada → Saída** | artefatos + diff → relatório de conformidade |
| **Regras** | todas — é o auditor do quadro |
| **Critérios** | Verifica: cobertura das 6 regras de transformação, ausência de PII em claro no `processed_data.xlsx`, contagem e schema dos artefatos, aderência às rules A/C/D/T. Reprova citando o identificador da regra violada. |

---

## Skills

### MVC Skill

Padrão de implementação da camada de entidade em `src/entities/user/`:

| Camada | Arquivo | Faz | Não faz |
|---|---|---|---|
| **Model** | `model.py` | Schemas Pydantic (`UserRaw`, `UserProcessed`), validadores de campo | I/O, requisição HTTP, formatação |
| **View** | `view.py` | Serialização para `dict` achatado e `DataFrame`, ordenação de colunas | Regra de negócio, transformação de valor |
| **Controller** | `controller.py` | Paginação, retry/backoff, montagem dos lotes, coleta de descartes | Formatação de saída, escrita em disco |

Aplica as regras A2, A3 e C1.

### Datamine Skill

Catálogo de transformações puras e reutilizáveis, consumido pelo Datamine Agent:

| Função | Contrato |
|---|---|
| `flatten(d: dict) -> dict` | Achata dicionários aninhados em notação ponto; sem coluna residual do tipo `dict` |
| `normalize_text(s: str) -> str` | `strip`, colapso de espaços múltiplos, preservação de acentuação |
| `concat_name(title, first, last) -> str` | Concatena sem espaço sobrando quando algum campo vier vazio |
| `normalize_email(s: str) -> str` | `strip` + `lower` + validação; levanta exceção de domínio se inválido |
| `mask_phone(s: str, keep: int = 4) -> str` | Preserva os `keep` dígitos finais, mascara o restante |
| `hash_secret(s: str) -> str` | Hash irreversível — nunca reversível, nunca em claro |

Aplica as regras C3, D1, D2 e D3.

---

## Hooks de validação

> **Momento de execução:** os dois hooks rodam **apenas ao final de todo o processo do prompt**, no evento `Stop` — nunca a cada arquivo escrito. O trabalho é validado inteiro, de uma vez.

### Linter Hook

Análise estática e padronização do código.

```bash
ruff check --fix . && ruff format .
```

### Test Hook

Execução da suíte automatizada, validando a integridade das transformações.

```bash
pytest -q
```

### Configuração — `.claude/settings.json`

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "ruff check --fix . && ruff format ." },
          { "type": "command", "command": "pytest -q" }
        ]
      }
    ]
  }
}
```

Os dois comandos ficam no mesmo bloco `Stop` e executam em ordem: linter primeiro, testes depois. Exit code diferente de zero **reprova a entrega** — a correção é feita e o ciclo reexecutado antes de considerar a rotina concluída.

> No arquivo real, cada comando é prefixado por `cd "$CLAUDE_PROJECT_DIR" && export PATH="$CLAUDE_PROJECT_DIR/.venv/bin:$PATH"`, para que `ruff` e `pytest` resolvam no ambiente do projeto mesmo quando o `.venv` não estiver ativado na sessão. Os comandos em si são exatamente os acima.

---

## Contrato de dados

### Entrada — `UserRaw` (payload da Random User)

```json
{
  "gender": "female",
  "name":     { "title": "Ms", "first": "Alice", "last": "Moreau" },
  "location": { "street": { "number": 42, "name": "Rue des Lilas" }, "city": "Lyon", "country": "France" },
  "email":    "Alice.Moreau@Example.COM",
  "login":    { "uuid": "…", "username": "bluefrog123", "password": "hunter2" },
  "dob":      { "date": "1991-04-12T…", "age": 34 },
  "phone":    "02-46-05-77-91",
  "cell":     "06-12-34-56-78",
  "nat":      "FR"
}
```

### Saída — `UserProcessed` (colunas de `processed_data.xlsx`, nesta ordem)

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

## Regras de transformação

Cada item corresponde a um teste dedicado em `tests/test_transform.py` (regra T1) e é verificado pelo Review Agent.

| # | Regra | Verificação |
|---|---|---|
| 1 | **Flatten** — todo dicionário aninhado vira coluna única | Nenhuma coluna residual do tipo `dict` no `processed_data.xlsx` |
| 2 | **Concatenação de nomes** — `title + first + last` | Espaços colapsados; sem espaço sobrando quando `title` vier vazio |
| 3 | **Padronização de e-mails** — minúsculas, sem espaços, validado | Inválido é descartado e contabilizado, nunca corrigido |
| 4 | **Ofuscação de senha** | Nenhum valor da coluna `password_masked` bate com a senha original |
| 5 | **Ofuscação de telefone e celular** | Apenas os 4 dígitos finais preservados |
| 6 | **Auditoria de volume** | `len(processed) + len(discarded) == len(extracted)` |

---

## Layout do Harness

```
.claude/
├── agents/
│   ├── api-rest-agent.md
│   ├── io-data-agent.md
│   ├── datamine-agent.md
│   └── review-agent.md
├── skills/
│   ├── mvc/SKILL.md
│   └── datamine/SKILL.md
├── rules/                 # rules por caminho (frontmatter `paths:`)
│   ├── python.md
│   ├── entities.md
│   ├── agents.md
│   ├── orchestration.md
│   └── tests.md
└── settings.json          # hooks no evento Stop
CLAUDE.md                  # quadro de regras (espelha a seção Rules deste documento)
```

---

## Checklist de implementação

- [ ] `CLAUDE.md` com o quadro de regras A/C/D/T
- [ ] `.claude/settings.json` com Linter Hook e Test Hook no evento `Stop`
- [ ] `.claude/skills/mvc/SKILL.md` e `.claude/skills/datamine/SKILL.md`
- [ ] `.claude/rules/` — as 5 rules por caminho (`python`, `entities`, `agents`, `orchestration`, `tests`)
- [ ] Os 4 agentes em `.claude/agents/`
- [ ] `src/entities/user/` — `model.py`, `view.py`, `controller.py`
- [ ] `src/core/` — `config.py`, `logging.py`, `exceptions.py`
- [ ] `src/agents/` — `api_rest.py`, `io_data.py`, `datamine.py`
- [ ] `src/pipeline.py` — orquestrador com as flags do README
- [ ] `tests/fixtures/sample_api.json` — payload determinístico
- [ ] `tests/` — schemas, transformações (6 regras), I/O e casos de borda
- [ ] `pyproject.toml` — dependências + configuração do `ruff` e do `pytest`
- [ ] Execução completa gerando `raw_data.xlsx` e `processed_data.xlsx` com 5.000 registros
- [ ] Review Agent aprovando sem violação de regra
