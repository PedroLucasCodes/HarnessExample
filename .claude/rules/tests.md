---
paths:
  - "tests/**/*.py"
  - "tests/fixtures/*.json"
  - "**/conftest.py"
---

# Tests Rules

Regras **T** do [CLAUDE.md](../../CLAUDE.md). O Test Hook é bloqueante (**T4**): teste vermelho reprova a entrega.

## Suíte offline (**T2**)

Nenhum teste faz chamada de rede. A API é mockada com `responses` sobre o payload determinístico de `tests/fixtures/sample_api.json`.

Um teste que precisa de internet para passar está errado — reescreva o mock, não afrouxe o teste.

## Checklist de cobertura (**T1**)

Cada regra de transformação tem teste dedicado em `tests/test_transform.py`:

| # | Regra | O que o teste prova |
|---|---|---|
| 1 | Flatten | Nenhuma coluna resultante tem tipo `dict` |
| 2 | Concatenação de nomes | Espaços colapsados; sem espaço à esquerda quando `title` vem vazio |
| 3 | Padronização de e-mails | Minúsculo, sem espaço, validado; inválido descartado e contabilizado |
| 4 | Ofuscação de senha | Nenhum valor de `password_masked` bate com a senha original |
| 5 | Ofuscação de telefone e celular | Apenas os 4 dígitos finais sobrevivem |
| 6 | Auditoria de volume | `len(processed) + len(discarded) == len(extracted)` |

Regra de transformação nova entra com teste no mesmo commit.

## Casos de borda obrigatórios (**T3**)

| Caso | Comportamento esperado |
|---|---|
| Campo ausente no payload | Registro descartado e contabilizado, ou default explícito — nunca `KeyError` |
| Campo nulo | Tratado sem quebrar o lote (**D4**) |
| Acentuação (`José`, `Müller`) | Preservada por `normalize_text` |
| E-mail malformado | Descartado com log, nunca corrigido por adivinhação (**D3**) |
| Telefone curto demais para mascarar | Mascara o que der; não levanta exceção fatal |
| `postcode` numérico com zero à esquerda | Sobrevive como texto |

## Como escrever

- Funções puras (skill [`datamine`](../skills/datamine/SKILL.md)) testam direto, sem mock — se precisou de mock, a função não é pura (**C3**).
- `pytest.mark.parametrize` para variações do mesmo comportamento; um teste por regra, não um teste que valida seis coisas.
- Nome do teste descreve o comportamento: `test_concat_name_sem_title_nao_deixa_espaco_a_esquerda`.
- Asserção sobre o valor exato esperado. `assert result` não prova nada.
- Testes de I/O escrevem em `tmp_path`, nunca em `data/`.
