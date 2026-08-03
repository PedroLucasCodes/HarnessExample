---
paths:
  - "src/entities/**/*.py"
---

# Entities Rules

Camada de entidade em MVC. Referência completa: skill [`mvc`](../skills/mvc/SKILL.md). Aplica **A2**, **A3** e **C1** do [CLAUDE.md](../../CLAUDE.md).

## Fronteira das três camadas

| Camada | Arquivo | Faz | Nunca faz |
|---|---|---|---|
| **Model** | `model.py` | Schemas Pydantic (`UserRaw`, `UserProcessed`), validadores de campo | `import requests`, leitura/escrita de arquivo, formatação de saída |
| **View** | `view.py` | Serialização para `dict` achatado e `DataFrame`, ordem e tipagem das colunas | Mascarar, hashear, normalizar — qualquer regra de negócio |
| **Controller** | `controller.py` | Paginação, retry/backoff, montagem dos lotes, coleta de descartes | Formatar saída, escrever em disco, aplicar transformação |

Teste de cheiro: se `requests` aparece em `model.py`, ou `hash_secret` em `view.py`, a camada está errada — **A2** violada.

## Model

- `UserRaw` espelha o payload da Random User com tipos aninhados; `UserProcessed` espelha as 16 colunas do contrato de saída, **nesta ordem**.
- Pydantic v2: `model_validator`, `field_validator`, `ConfigDict`. `ValidationError` sobe para o controller decidir — o model não descarta registro sozinho.
- Campo que a API pode omitir é `X | None` com default explícito. Nada de `dict[str, Any]` para escapar de tipagem (**A3**).
- `postcode` é `str` — a API devolve número em algumas nacionalidades e o zero à esquerda não pode se perder.

## View

- A ordem das colunas do `processed_data.xlsx` é definida **aqui**, em uma constante única. Nenhum outro arquivo redeclara essa lista.
- Serializa o que o model já contém. Se um valor precisa ser calculado, ele nasceu no lugar errado.
- Nenhuma coluna do `DataFrame` pode restar com tipo `dict` (regra de transformação 1).

## Controller

- Lê `base_url`, `records`, `batch_size`, `seed` e `timeout` de `core/config.py` (**A6**).
- `seed` fixa em toda chamada (**D6**) — sem ela a suíte deixa de ser reproduzível.
- Retry com backoff exponencial para rede, timeout, 5xx e rate limit. Esgotadas as tentativas: exceção de domínio (**C4**).
- `ValidationError` **não** é retentada: o registro é isolado, contabilizado e logado; o lote segue (**D4**).
- Devolve validados **e** descartados — o `pipeline.py` precisa dos dois para fechar `len(processed) + len(discarded) == len(raw)` (**D5**).
