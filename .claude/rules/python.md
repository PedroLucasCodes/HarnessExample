---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "pyproject.toml"
---

# Python Rules

Base de código do projeto — regras **C** do [CLAUDE.md](../../CLAUDE.md). Valem para todo `.py`, sem exceção.

## Obrigatório

| Regra | O que fazer |
|---|---|
| **C1** | Python 3.11+. Type hint em toda função pública — parâmetros **e** retorno. Sintaxe moderna: `list[X]`, `dict[str, X]`, `X \| None`. Nunca `List`, `Dict`, `Optional` do `typing`. |
| **C2** | `ruff check --fix .` e `ruff format .` limpos antes de encerrar. Configuração vive no `pyproject.toml` — nada de flag inline nem `# noqa` sem justificativa na mesma linha. |
| **C4** | Erro é exceção de domínio de `core/exceptions.py`, levantada com contexto. |
| **C5** | Log estruturado pelo logger de `core/logging.py`, com etapa, volume e duração. |
| **C6** | Comentário existe para justificar decisão não óbvia — política de retry, ordem de colunas, workaround de API. |

## Proibido

| Padrão | Por quê |
|---|---|
| `except:` nu ou `except Exception: pass` | Engole falha — viola **C4** |
| `return None` no lugar de levantar exceção | Falha silenciosa que só aparece três camadas acima |
| `print(...)` | Saída não estruturada — viola **C5** |
| Constante mágica no meio do código (URL, 5000, 500, `"harness-etl"`, path) | Viola **A6** — o valor vem de `core/config.py` |
| Comentário que narra o óbvio (`# incrementa o contador`) | Viola **C6** |
| Estado global mutável entre funções | Quebra a pureza exigida em **C3** e a reprodutibilidade |

## Assinatura de função — modelo

```python
def extract_users(params: ExtractionParams) -> tuple[list[UserRaw], list[DiscardedRecord]]:
    """Extrai e valida registros da API. Descartes voltam contabilizados (D4)."""
```

Tuplas de retorno com mais de dois elementos viram modelo Pydantic (**A3**) — não devolva `dict` solto entre camadas.
