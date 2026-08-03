# HarnessExample — Pipeline de ETL com Arquitetura de Agentes

Aplicação Python **sem interface** (CLI/batch) que extrai, transforma e armazena **5.000 registros de usuários** da API pública [Random User](https://randomuser.me/).

É um projeto de demonstração: o objetivo real não é o ETL em si, mas mostrar como o **Harness orquestra a rotina** através de agentes especializados, skills reutilizáveis, regras de arquitetura e hooks de validação.

> **Status:** este README descreve a aplicação-alvo. As diretrizes de construção do Harness (agentes, skills, rules e hooks) estão em [START_HARNESS.md](START_HARNESS.md).

---

## Objetivo

| Requisito | Definição |
|---|---|
| Volume | 5.000 registros de usuários |
| Fonte | `GET https://randomuser.me/api/` |
| Saída bruta | `data/raw/raw_data.xlsx` — payload original, sem transformação |
| Saída final | `data/processed/processed_data.xlsx` — dados achatados, normalizados e ofuscados |
| Interface | Nenhuma — execução por CLI, idempotente e reproduzível |

---

## Como funciona

A rotina roda em quatro etapas sequenciais, cada uma sob responsabilidade de um agente:

```mermaid
flowchart LR
    A["1. Extração<br/>API REST Agent"] -->|"list[UserRaw]"| B["2. Armazenamento bruto<br/>IO Data Agent — Fase 1"]
    B -->|"raw_data.xlsx"| C["3. Transformação<br/>Datamine Agent"]
    C -->|"list[UserProcessed]"| D["4. Armazenamento final<br/>IO Data Agent — Fase 2"]
    D --> E(["processed_data.xlsx"])
```

**1. Extração** — consome a API Random User em lotes paginados, com retry e backoff, e valida cada registro contra um modelo Pydantic. A entidade segue MVC em `entities/user/`.

**2. Armazenamento bruto** — persiste o payload original em Excel antes de qualquer tratamento, permitindo auditoria e reprocessamento sem nova chamada à API.

**3. Transformação** — achata os JSONs aninhados, concatena os nomes (`title + first + last`), padroniza os e-mails (minúsculas, sem espaços, validados) e ofusca dados sensíveis: senhas nunca saem em claro e telefones preservam apenas os 4 dígitos finais.

**4. Armazenamento final** — exporta o dataset limpo em Excel, com colunas ordenadas e tipadas.

Ao final, o volume é auditado: processados + descartados fecham com o total extraído. Registros inválidos são isolados e reportados, nunca corrigidos por adivinhação.

---

## Estrutura

```
HarnessExample/
├── src/
│   ├── entities/user/       # MVC da entidade User (model / view / controller)
│   ├── agents/              # API REST, IO Data, Datamine
│   ├── core/                # config, logging, exceptions, transforms
│   └── pipeline.py          # orquestrador da rotina
├── data/
│   ├── raw/raw_data.xlsx
│   └── processed/processed_data.xlsx
├── tests/
├── .claude/                 # agents, skills, rules e hooks do Harness
├── run_etl.py               # entrypoint de linha de comando
├── pyproject.toml           # dependências, ruff e pytest
├── CLAUDE.md                # quadro de regras
├── START_HARNESS.md         # diretrizes do Harness
└── README.md
```

---

## Como rodar

```bash
# 1. Ambiente
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 2. Rotina completa de ETL
python run_etl.py --records 5000
```

As três formas abaixo são equivalentes — todas caem no mesmo `main()` de `src/pipeline.py`:

```bash
python run_etl.py --records 5000        # script comum, da raiz do projeto
python -m src.pipeline --records 5000   # módulo, da raiz do projeto
harness-etl --records 5000              # console script (exige pip install -e .)
```

> `python src/pipeline.py` **não** funciona: rodar o arquivo direto coloca `src/` no `sys.path` em vez da raiz, e os imports absolutos (`src.agents`, `src.core`) não resolvem.

### Parâmetros

| Flag | Padrão | Descrição |
|---|---|---|
| `--records` | `5000` | Total de registros a extrair |
| `--batch-size` | `500` | Tamanho do lote por requisição |
| `--seed` | `harness-etl` | Seed da API, para reprodutibilidade |
| `--output-dir` | `data/` | Destino dos artefatos Excel |

### Artefatos gerados

```
data/raw/raw_data.xlsx              # payload original
data/processed/processed_data.xlsx  # dataset limpo e ofuscado
```

---

## Qualidade

```bash
ruff check . && ruff format --check .   # análise estática e padronização
pytest -q                               # suíte de testes
```

A suíte é offline: o payload da API vem de `tests/fixtures/sample_api.json`, o que a mantém rápida e determinística. No Harness, esses dois comandos rodam automaticamente como hooks ao final de cada execução — detalhes em [START_HARNESS.md](START_HARNESS.md).

---

## Stack de desenvolvimento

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
