---
name: mvc
description: Padrão MVC da camada de entidade em src/entities/user/ — separa model (schemas Pydantic), view (serialização e DataFrame) e controller (paginação, retry, coleta de descartes). Use ao criar ou alterar qualquer arquivo em src/entities/, ao definir UserRaw/UserProcessed, ao montar a serialização para Excel ou ao implementar a consulta paginada à API Random User.
---

# MVC Skill

Padrão de implementação da camada de entidade em `src/entities/user/`. Aplica as regras **A2**, **A3** e **C1** do [CLAUDE.md](../../../CLAUDE.md).

## Divisão de responsabilidades

| Camada | Arquivo | Faz | Não faz |
|---|---|---|---|
| **Model** | `model.py` | Schemas Pydantic (`UserRaw`, `UserProcessed`), validadores de campo | I/O, requisição HTTP, formatação |
| **View** | `view.py` | Serialização para `dict` achatado e `DataFrame`, ordenação de colunas | Regra de negócio, transformação de valor |
| **Controller** | `controller.py` | Paginação, retry/backoff, montagem dos lotes, coleta de descartes | Formatação de saída, escrita em disco |

A fronteira é rígida: se um `import` de `requests` aparecer em `model.py`, ou uma regra de mascaramento aparecer em `view.py`, a camada está errada — viola **A2**.

## Model — `model.py`

- `UserRaw` espelha o payload da Random User com tipos aninhados (`Name`, `Location`, `Login`, `Dob`, `Street`). Nada de `dict[str, Any]` no lugar de submodelo — viola **A3**.
- `UserProcessed` declara exatamente as 16 colunas do contrato de saída, na ordem definida no [CLAUDE.md](../../../CLAUDE.md).
- Validadores de campo (`field_validator`) cuidam de formato; validadores de modelo (`model_validator`) cuidam de coerência entre campos.
- Um payload inválido levanta `ValidationError` — quem captura e contabiliza é o controller (**D4**), nunca o model.
- Consultar: definição de modelos, tipos aninhados, `field_validator`, `model_validator`, `ValidationError`, `model_dump` — https://docs.pydantic.dev/

## View — `view.py`

- Converte `list[UserRaw]` ou `list[UserProcessed]` em `DataFrame` com colunas **ordenadas e tipadas** conforme o contrato.
- Achatamento aqui é **estrutural**, não semântico: transformar `location.city` em coluna `city` é view; normalizar ou ofuscar o valor é Datamine Skill.
- `postcode` é preservado como texto — a Random User devolve tanto inteiro quanto string, e a conversão automática do pandas destruiria códigos com zero à esquerda.
- A exportação para Excel usa engine `openpyxl`.
- Consultar: `DataFrame` a partir de lista de dicionários, ordenação e tipagem de colunas, `to_excel` — https://pandas.pydata.org/docs/

## Controller — `controller.py`

- Sessão `requests` reutilizável, com `timeout` explícito em toda chamada.
- Paginação por lotes (`results`, `page`) e `seed` fixa vinda de `core/config.py` (**A6**, **D6**).
- Retry com backoff para falha de rede/5xx. Falha de **schema** não é retentada: o registro é isolado e contabilizado (**D4**).
- Devolve o par `(validados, descartados)` para o `pipeline.py` fechar a auditoria de volume (**D5**).
- Nenhuma escrita em disco e nenhuma formatação de saída acontecem aqui.
- Consultar: sessão reutilizável, parâmetros de query, timeout, retry/backoff, tratamento de status de erro — https://requests.readthedocs.io/

## Checklist

- [ ] `model.py` sem `import requests`, `import pandas` e sem acesso a arquivo
- [ ] `view.py` sem regra de negócio — só serialização e ordem de colunas
- [ ] `controller.py` sem `to_excel`, sem `open()`, sem montar string de saída
- [ ] Type hints em toda função pública (**C1**)
- [ ] Fronteiras trafegam modelos Pydantic, nunca `dict` solto (**A3**)
