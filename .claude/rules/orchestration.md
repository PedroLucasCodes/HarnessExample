---
paths:
  - "src/pipeline.py"
  - "src/core/**/*.py"
---

# Orchestration & Core Rules

O orquestrador e a infraestrutura compartilhada. Aplica **A5**, **A6**, **C4**, **C5**, **D5** e **D6** do [CLAUDE.md](../../CLAUDE.md).

## `pipeline.py` — o único lugar onde a sequência existe

```
extrair → gravar bruto (Fase 1) → transformar → gravar limpo (Fase 2) → auditar
```

- **A5** — agentes não chamam agentes. O encadeamento vive aqui e em nenhum outro arquivo.
- **D5** — ao final, `len(processed) + len(discarded) == len(raw)`. A auditoria é explícita e falha alto: divergência levanta exceção de domínio, não vira warning.
- **C5** — cada etapa loga início, volume e duração; o encerramento loga o resumo da auditoria.
- Entrypoint por CLI, com as flags do [README](../../README.md):

| Flag | Padrão |
|---|---|
| `--records` | `5000` |
| `--batch-size` | `500` |
| `--seed` | `harness-etl` |
| `--output-dir` | `data/` |

Flag ausente cai no default de `core/config.py` — o `argparse` sobrescreve configuração, nunca duplica valor literal.

## `core/config.py` (**A6**)

Fonte única de URL, volumes, seed, timeout, política de retry e caminhos. Zero valor mágico espalhado pelo código.

- `pydantic-settings` com override por variável de ambiente.
- `seed` tem default fixo (**D6**) — é o que torna extração e teste reproduzíveis.
- Caminhos derivam de `output_dir`; nenhum módulo monta path com string concatenada à mão.

## `core/exceptions.py` (**C4**)

Hierarquia de domínio explícita, com contexto na mensagem (qual etapa, qual registro, qual campo).

| Exceção | Quando |
|---|---|
| Base do projeto | raiz da hierarquia — todo erro de domínio herda dela |
| Extração | retry esgotado, 4xx de requisição malformada |
| Validação | registro fora do schema — capturada e contabilizada, não fatal (**D4**) |
| Transformação | e-mail inválido, valor impossível de mascarar segundo a regra |
| I/O | falha ao escrever artefato |
| Auditoria | contagem final não fecha (**D5**) |

Capturar exceção só para logar e seguir é falha silenciosa — ou trata, ou deixa subir.

## `core/logging.py` (**C5**)

Logger estruturado, configurado uma vez e importado pelos demais módulos. Campos por etapa: nome, volume de entrada, volume de saída, descartes, duração. Sem `print` em lugar nenhum do projeto.
