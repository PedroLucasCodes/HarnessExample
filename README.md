# HarnessExample — Pipeline de ETL com Arquitetura de Agentes

Aplicação Python **sem interface** (CLI/batch) que extrai, transforma e armazena **5.000 registros de usuários** da API pública [Random User](https://randomuser.me/), servindo de caso de demonstração para **orquestração e automação de rotinas no Harness**.

O foco do case não é o ETL em si — é como o Harness coordena **agentes especializados**, **skills reutilizáveis**, **rules de arquitetura** e **hooks de validação** para executar a rotina de ponta a ponta com qualidade verificável.

> **Status:** este README define a arquitetura-alvo, o contrato de dados e o quadro de regras do projeto. A implementação segue estritamente o que está descrito aqui.

---

## Sumário

- [Objetivo](#objetivo)
- [Arquitetura de agentes](#arquitetura-de-agentes)
- [Fluxo do pipeline](#fluxo-do-pipeline)
- [Estrutura de diretórios](#estrutura-de-diretórios)
- [Quadro de Regras Básicas (Rules)](#quadro-de-regras-básicas-rules)
- [Hooks de validação](#hooks-de-validação)
- [Contrato de dados](#contrato-de-dados)
- [Regras de transformação](#regras-de-transformação)
- [Como executar](#como-executar)
- [Testes](#testes)
- [Stack](#stack)

---

## Objetivo

| Requisito | Definição |
|---|---|
| Volume | 5.000 registros de usuários |
| Fonte | `GET https://randomuser.me/api/` |
| Saída bruta | `data/raw/raw_data.xlsx` (payload original, sem transformação) |
| Saída final | `data/processed/processed_data.xlsx` (dados achatados, normalizados e ofuscados) |
| Interface | Nenhuma — execução por CLI, idempotente e reproduzível |
| Garantia | Nenhum artefato é gerado sem passar por linter e testes |

---

## Arquitetura de agentes

Cada agente tem **uma responsabilidade e um contrato de saída**. Nenhum agente lê a saída "crua" de outro: a comunicação acontece por **modelos Pydantic** e por **artefatos em disco**.

| Agente | Responsabilidade | Entrada → Saída |
|---|---|---|
| **API REST Agent** | Consome a API Random User em lotes paginados, com retry e backoff. Valida cada payload contra o modelo Pydantic. Usa a **MVC Skill**. | `params` → `list[UserRaw]` |
| **IO Data Agent — Fase 1** | Persiste o payload original, sem qualquer transformação, para auditoria e reprocessamento. | `list[UserRaw]` → `raw_data.xlsx` |
| **Datamine Agent** | Achata os JSONs aninhados, concatena nomes, padroniza e-mails e ofusca dados sensíveis. Usa a **Datamine Skill**. | `list[UserRaw]` → `list[UserProcessed]` |
| **IO Data Agent — Fase 2** | Exporta o dataset limpo, com colunas ordenadas e tipadas. | `list[UserProcessed]` → `processed_data.xlsx` |
| **Review Agent** | Revisa integridade do código e da transformação: cobertura das regras, ausência de PII em claro, contagem e schema dos artefatos. | artefatos + diff → relatório de conformidade |

### Skills

- **MVC Skill** — padrão de implementação da camada de entidade (`entidades/user/`): separação estrita entre `model` (schema/validação), `view` (serialização e apresentação tabular) e `controller` (orquestração do consumo HTTP).
- **Datamine Skill** — catálogo de transformações reutilizáveis: flatten de dicionários aninhados, normalização de strings, mascaramento de PII, concatenação de campos compostos.

---

## Fluxo do pipeline

```mermaid
flowchart TD
    H1["🔎 Linter Hook<br/>ruff check + format"] --> H2["🧪 Test Hook<br/>pytest"]
    H2 --> A["API REST Agent<br/>(MVC Skill)"]
    A -->|list[UserRaw]| B["IO Data Agent — Fase 1"]
    B -->|raw_data.xlsx| C["Datamine Agent<br/>(Datamine Skill)"]
    C -->|list[UserProcessed]| D["IO Data Agent — Fase 2"]
    D -->|processed_data.xlsx| E["Review Agent"]
    E -->|relatório de conformidade| F(["✅ Rotina concluída"])

    H1 -. falha .-> X(["❌ Pipeline abortado"])
    H2 -. falha .-> X
    E  -. reprovado .-> X
```

Os hooks são **bloqueantes e executados antes da extração**: código fora do padrão ou teste vermelho interrompe a rotina sem consumir a API nem tocar nos artefatos.

---

## Estrutura de diretórios

```
HarnessExample/
├── .claude/
│   ├── agents/                  # Definição dos agentes (API REST, IO Data, Datamine, Review)
│   │   ├── api-rest-agent.md
│   │   ├── io-data-agent.md
│   │   ├── datamine-agent.md
│   │   └── review-agent.md
│   ├── skills/
│   │   ├── mvc/SKILL.md         # Padrão MVC da camada de entidades
│   │   └── datamine/SKILL.md    # Catálogo de transformações
│   └── settings.json            # Hooks de linter e testes
├── CLAUDE.md                    # Quadro de Regras Básicas (rules)
├── src/
│   ├── entidades/
│   │   └── user/                # MVC da entidade User
│   │       ├── model.py         # UserRaw / UserProcessed (Pydantic)
│   │       ├── view.py          # Serialização → DataFrame / dict achatado
│   │       └── controller.py    # Consumo da API, paginação, retry
│   ├── agents/
│   │   ├── api_rest.py          # API REST Agent
│   │   ├── io_data.py           # IO Data Agent (fases 1 e 2)
│   │   └── datamine.py          # Datamine Agent
│   ├── core/
│   │   ├── config.py            # Settings (pydantic-settings), sem hardcode
│   │   ├── logging.py           # Log estruturado
│   │   └── exceptions.py        # Exceções de domínio
│   └── pipeline.py              # Orquestrador da rotina (entrypoint)
├── data/
│   ├── raw/raw_data.xlsx        # Artefato da Fase 1 (versionado apenas como exemplo)
│   └── processed/processed_data.xlsx
├── tests/
│   ├── test_model.py            # Validação dos schemas
│   ├── test_transform.py        # Regras de transformação (núcleo do Test Hook)
│   ├── test_io.py               # Escrita/leitura dos Excel
│   └── fixtures/sample_api.json # Payload determinístico, sem chamada de rede
├── pyproject.toml               # Dependências + configuração do ruff/pytest
└── README.md
```

---

## Quadro de Regras Básicas (Rules)

Estas são as regras que governam o projeto. Elas vivem em `CLAUDE.md` e são o critério objetivo usado pelo **Review Agent**.

### 1. Arquitetura

| # | Regra |
|---|---|
| A1 | **Uma responsabilidade por agente.** Nenhum agente extrai *e* transforma. Extração, persistência, transformação e revisão são etapas separadas. |
| A2 | **MVC obrigatório na camada de entidades.** `model` não faz I/O; `view` não faz regra de negócio; `controller` não formata saída. |
| A3 | **Contratos tipados nas fronteiras.** Todo dado que cruza a fronteira entre agentes é um modelo Pydantic — nunca `dict` solto. |
| A4 | **Fase 1 é imutável.** O `raw_data.xlsx` reflete o payload original byte a byte (achatado apenas para caber em planilha). Transformação alguma acontece antes dele. |
| A5 | **Orquestração fica no `pipeline.py`.** Agentes não chamam agentes. |
| A6 | **Configuração por ambiente.** URLs, volumes, seeds e caminhos vêm de `core/config.py` — zero valor mágico no meio do código. |

### 2. Código

| # | Regra |
|---|---|
| C1 | Python 3.11+, **type hints obrigatórios** em toda função pública. |
| C2 | `ruff check` e `ruff format` limpos — o Linter Hook é bloqueante. |
| C3 | Funções de transformação são **puras**: mesma entrada → mesma saída, sem I/O e sem estado global. |
| C4 | Exceções de domínio explícitas (`core/exceptions.py`). Proibido `except:` nu ou engolir erro em silêncio. |
| C5 | Log estruturado por etapa (início, volume processado, duração, falhas). Nada de `print`. |
| C6 | Sem comentário que descreva o óbvio; comentário existe para justificar decisão não óbvia. |

### 3. Dados e segurança

| # | Regra |
|---|---|
| D1 | **Nenhuma senha em claro** sai da Fase 2 — hash irreversível ou máscara total. |
| D2 | **Telefones ofuscados** preservando apenas os 4 últimos dígitos. |
| D3 | E-mails normalizados (`strip` + `lower`) e validados; registro inválido é descartado com log, nunca corrigido por adivinhação. |
| D4 | Falha de validação **não derruba o lote**: o registro é isolado, contabilizado e reportado. |
| D5 | Contagem final auditada: `len(processed) + len(descartados) == len(raw)`. |
| D6 | Chamadas à API usam `seed` fixa para tornar a execução reproduzível em teste. |

### 4. Testes

| # | Regra |
|---|---|
| T1 | Toda regra de transformação tem teste dedicado — a seção [Regras de transformação](#regras-de-transformação) é o checklist. |
| T2 | Testes **não fazem chamada de rede**: a API é mockada com `tests/fixtures/sample_api.json`. |
| T3 | Casos de borda cobertos: campo ausente, nulo, acentuação, e-mail malformado, telefone curto demais para mascarar. |
| T4 | O Test Hook é bloqueante — teste vermelho aborta a rotina antes da extração. |

---

## Hooks de validação

Configurados em `.claude/settings.json` e executados pelo Harness como **portões de qualidade**.

### Linter Hook

Análise estática e padronização automática a cada escrita de arquivo Python.

```bash
ruff check --fix .
ruff format .
```

### Test Hook

Execução da suíte antes de liberar a rotina e ao final de cada ciclo de edição.

```bash
pytest -q
```

### Configuração

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          { "type": "command", "command": "ruff check --fix . && ruff format ." }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "pytest -q" }
        ]
      }
    ]
  }
}
```

Exit code diferente de zero em qualquer hook **interrompe o pipeline** — nenhum Excel é gerado a partir de código não validado.

---

## Contrato de dados

### Entrada — `UserRaw` (payload da Random User)

Estrutura aninhada retornada pela API:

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

### Saída — `UserProcessed` (colunas de `processed_data.xlsx`)

| Coluna | Origem | Tratamento |
|---|---|---|
| `uuid` | `login.uuid` | chave primária |
| `full_name` | `name.title` + `name.first` + `name.last` | concatenação normalizada |
| `gender` | `gender` | — |
| `email` | `email` | `strip` + `lower` + validação |
| `username` | `login.username` | — |
| `password_masked` | `login.password` | hash/máscara irreversível |
| `phone_masked` | `phone` | `****-**-77-91` |
| `cell_masked` | `cell` | `****-**-56-78` |
| `age` | `dob.age` | inteiro |
| `birth_date` | `dob.date` | `YYYY-MM-DD` |
| `street` | `location.street.number` + `.name` | achatado e concatenado |
| `city` / `state` / `country` / `postcode` | `location.*` | achatado |
| `nationality` | `nat` | — |

---

## Regras de transformação

Cada item abaixo corresponde a um teste em `tests/test_transform.py`.

1. **Flatten** — todo dicionário aninhado vira coluna única em notação ponto (`location.street.name` → `street`); nenhuma coluna residual do tipo `dict`.
2. **Concatenação de nomes** — `title + first + last`, espaços colapsados, sem espaço à esquerda/direita quando `title` vier vazio.
3. **Padronização de e-mails** — minúsculas, sem espaços, validado; inválido é descartado e contabilizado.
4. **Ofuscação de senha** — nunca persistida em claro (regra D1).
5. **Ofuscação de telefone e celular** — apenas os 4 dígitos finais preservados (regra D2).
6. **Auditoria de volume** — a soma de processados e descartados fecha com o total extraído (regra D5).

---

## Como executar

```bash
# 1. Ambiente
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 2. Portões de qualidade (o Harness roda isso automaticamente via hooks)
ruff check . && ruff format --check .
pytest -q

# 3. Rotina completa de ETL
python -m src.pipeline --records 5000
```

### Parâmetros

| Flag | Padrão | Descrição |
|---|---|---|
| `--records` | `5000` | Total de registros a extrair |
| `--batch-size` | `500` | Tamanho do lote por requisição |
| `--seed` | `harness-etl` | Seed da API, para reprodutibilidade |
| `--output-dir` | `data/` | Destino dos artefatos Excel |

### Artefatos gerados

```
data/raw/raw_data.xlsx              # Fase 1 — payload original
data/processed/processed_data.xlsx  # Fase 2 — dataset limpo e ofuscado
```

---

## Testes

```bash
pytest -q                    # suíte completa
pytest tests/test_transform.py -v   # apenas as regras de transformação
pytest --cov=src             # cobertura
```

A suíte é offline por definição (regra T2): o payload da API vem de `tests/fixtures/sample_api.json`, o que mantém o Test Hook rápido e determinístico.

---

## Stack

| Camada | Ferramenta |
|---|---|
| Runtime | Python 3.11+ |
| HTTP | `requests` (com retry/backoff) |
| Validação | `pydantic` v2 |
| Configuração | `pydantic-settings` |
| Excel | `pandas` + `openpyxl` |
| Lint/format | `ruff` |
| Testes | `pytest`, `pytest-cov`, `responses` |
| Orquestração | Harness (agents, skills, rules e hooks) |
