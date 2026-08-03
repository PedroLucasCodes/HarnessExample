---
name: io-data-agent
description: Persiste artefatos Excel nas duas fases do pipeline — Fase 1 grava o payload bruto fiel em data/raw/raw_data.xlsx, Fase 2 exporta o dataset limpo em data/processed/processed_data.xlsx com colunas ordenadas e tipadas. Use ao implementar ou alterar src/agents/io_data.py, a serialização em view.py ou qualquer escrita de arquivo do pipeline.
---

# IO Data Agent

**Responsabilidade única:** persistir. Este agente não extrai, não transforma e não valida regra de negócio.

Opera em duas fases distintas, com contratos diferentes. Não misture as duas num mesmo caminho de código.

| | |
|---|---|
| **Arquivos** | `src/agents/io_data.py`, `src/entities/user/view.py` |
| **Skill de apoio** | [MVC Skill](../skills/mvc/SKILL.md) — camada View |

---

## Fase 1 — armazenamento bruto

| | |
|---|---|
| **Entrada → Saída** | `list[UserRaw]` → `data/raw/raw_data.xlsx` |
| **Regras** | A1, A4, C5 |

Persiste o payload **original**, sem qualquer transformação, para permitir auditoria e reprocessamento sem nova chamada à API.

O achatamento aqui é **apenas estrutural** — o mínimo para caber numa planilha. Normalizar, concatenar, mascarar ou hashear nesta fase viola **A4** e invalida a auditoria.

- [ ] O arquivo é fiel ao payload: mesmos valores, apenas desaninhados
- [ ] Zero normalização, zero concatenação, zero ofuscação
- [ ] Diretório de destino criado se não existir

---

## Fase 2 — armazenamento final

| | |
|---|---|
| **Entrada → Saída** | `list[UserProcessed]` → `data/processed/processed_data.xlsx` |
| **Regras** | A1, A3, C5 |

Exporta o dataset já limpo, com as 16 colunas na ordem exata do contrato em [CLAUDE.md](../../CLAUDE.md).

- [ ] Ordem das colunas idêntica ao contrato — `uuid` primeiro, `nationality` último
- [ ] Tipagem correta: `age` inteiro, `birth_date` como `YYYY-MM-DD`
- [ ] `postcode` preservado como **texto** — conversão numérica destrói zero à esquerda
- [ ] Nenhuma coluna residual do tipo `dict` (regra de transformação 1)
- [ ] Nenhum dado sensível em claro — se chegou em claro aqui, o defeito é do Datamine Agent (**D1**, **D2**)

---

## Critérios comuns

- [ ] Entrada é sempre `list[...]` de modelo Pydantic, nunca `dict` solto (**A3**)
- [ ] Zero regra de negócio: se precisou transformar um valor para gravar, está no agente errado (**A1**)
- [ ] Caminhos de saída vêm de `core/config.py` (**A6**)
- [ ] Escrita idempotente — reexecutar sobrescreve, não duplica
- [ ] Log estruturado: fase, destino, linhas gravadas, duração (**C5**); nada de `print`
- [ ] Falha de escrita levanta exceção de domínio (**C4**)
- [ ] Este agente não chama outro agente (**A5**)

## Documentação

- Pandas — `DataFrame` a partir de lista de dicionários, ordenação e tipagem de colunas, `to_excel` com engine `openpyxl`, preservação de campo numérico como texto: https://pandas.pydata.org/docs/
