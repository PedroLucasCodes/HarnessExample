---
paths:
  - "src/agents/**/*.py"
---

# Agents Rules

Cada módulo aqui tem **uma** responsabilidade (**A1**) e não conhece os outros (**A5**). Quem encadeia é o `src/pipeline.py`.

| Arquivo | Responsabilidade | Entrada → Saída | Nunca faz |
|---|---|---|---|
| `api_rest.py` | extrair | `params` → `list[UserRaw]` + descartes | transformar, persistir, formatar |
| `io_data.py` | persistir | modelos → `.xlsx` | transformar, validar regra de negócio |
| `datamine.py` | transformar | `list[UserRaw]` → `list[UserProcessed]` + descartes | extrair, ler ou escrever arquivo |

Nenhum módulo importa outro módulo de `src/agents/`. Se precisou, a etapa está no lugar errado.

## `api_rest.py`

Fachada fina sobre `entities/user/controller.py` — a mecânica de paginação e retry mora no controller (**A2**), não aqui. Só modelo validado atravessa a fronteira (**A3**).

## `io_data.py` — duas fases, dois contratos

Não misture as duas num mesmo caminho de código.

| | Fase 1 | Fase 2 |
|---|---|---|
| Entrada | `list[UserRaw]` | `list[UserProcessed]` |
| Saída | `data/raw/raw_data.xlsx` | `data/processed/processed_data.xlsx` |
| Tratamento | achatamento **estrutural** apenas | colunas ordenadas e tipadas conforme o contrato |

**A4** — a Fase 1 é imutável: normalizar, concatenar, mascarar ou hashear antes do `raw_data.xlsx` invalida a auditoria. O arquivo bruto tem os mesmos valores do payload, apenas desaninhados.

Serialização e ordem de colunas vêm de `entities/user/view.py`. Este módulo cuida de caminho, diretório e engine (`openpyxl`) — não redeclara schema.

## `datamine.py`

Orquestra as funções puras da skill [`datamine`](../skills/datamine/SKILL.md); **não reimplementa transformação inline**.

| Regra | Exigência |
|---|---|
| **C3** | Transformação é pura: mesma entrada → mesma saída, sem I/O, sem estado global, sem relógio, sem aleatoriedade |
| **D1** | `password_masked` é hash irreversível ou máscara total — nenhum valor bate com a senha original |
| **D2** | `phone_masked` e `cell_masked` preservam **exatamente** os 4 dígitos finais |
| **D3** | E-mail é `strip` + `lower` + validado; inválido é descartado com log, nunca corrigido por adivinhação |
| **D4** | Registro que falha validação é isolado e contabilizado — o lote não cai |
| **D5** | Devolve processados **e** descartados para o `pipeline.py` fechar a contagem |

Telefone curto demais para mascarar não é exceção fatal: mascara o que der e segue — o caso tem teste dedicado (**T3**).

## Logging (**C5**)

Toda etapa loga início, volume processado, duração e falhas pelo logger de `core/logging.py`. Nada de `print`, nada de etapa silenciosa.
