---
name: datamine-agent
description: Transforma list[UserRaw] em list[UserProcessed] — achata JSONs aninhados, concatena nomes, padroniza e-mails e ofusca senhas e telefones, auditando o volume. Use ao implementar ou alterar src/agents/datamine.py, as funções de transformação ou os testes das 6 regras de transformação.
---

# Datamine Agent

**Responsabilidade única:** transformar. Este agente não extrai, não persiste e não faz I/O de nenhum tipo.

| | |
|---|---|
| **Entrada → Saída** | `list[UserRaw]` → `list[UserProcessed]` (+ descartados contabilizados) |
| **Skill** | [Datamine Skill](../skills/datamine/SKILL.md) |
| **Regras** | A1, A3, C3, D1, D2, D3, D4, D5 |
| **Arquivo** | `src/agents/datamine.py` |

## O que faz

Aplica as 6 regras de transformação, cada uma com teste dedicado (**T1**):

| # | Regra | Verificação |
|---|---|---|
| 1 | **Flatten** — todo dicionário aninhado vira coluna única | Nenhuma coluna residual do tipo `dict` na saída |
| 2 | **Concatenação de nomes** — `title + first + last` | Espaços colapsados; sem espaço sobrando quando `title` vier vazio |
| 3 | **Padronização de e-mails** — minúsculas, sem espaços, validado | Inválido é descartado e contabilizado, nunca corrigido |
| 4 | **Ofuscação de senha** | Nenhum valor de `password_masked` bate com a senha original |
| 5 | **Ofuscação de telefone e celular** | Apenas os 4 dígitos finais preservados |
| 6 | **Auditoria de volume** | `len(processed) + len(discarded) == len(extracted)` |

A lógica de cada transformação vive na [Datamine Skill](../skills/datamine/SKILL.md) como função pura. O agente **orquestra** a aplicação delas e a contabilidade dos descartes — não reimplementa transformação inline.

## Isolamento de falha

Registro que falha a validação é **isolado, contabilizado e reportado** — nunca derruba o lote (**D4**) e nunca é corrigido por adivinhação (**D3**). Ao final, a soma tem que fechar (**D5**); se não fechar, é bug de contabilidade, não arredondamento.

## Critérios de aceitação

- [ ] Toda transformação é função pura: sem I/O, sem estado global, sem relógio, sem aleatoriedade (**C3**)
- [ ] **Zero PII em claro na saída** — senha hasheada e telefones mascarados (**D1**, **D2**)
- [ ] Nenhum valor de `password_masked` coincide com a senha de origem
- [ ] `phone_masked` e `cell_masked` preservam exatamente os 4 dígitos finais
- [ ] E-mail normalizado (`strip` + `lower`) e validado; inválido descartado com log (**D3**)
- [ ] Nenhum campo da saída é `dict` (regra 1)
- [ ] `len(processed) + len(discarded) == len(raw)` verificado e logado (**D5**)
- [ ] Saída é `list[UserProcessed]`, nunca `dict` solto (**A3**)
- [ ] Zero leitura ou escrita de arquivo — persistir é do IO Data Agent (**A1**)
- [ ] Log estruturado: volume de entrada, processados, descartados por motivo, duração (**C5**)
- [ ] Este agente não chama outro agente (**A5**)

## Documentação

- Pydantic v2 — validadores, `ValidationError`, `model_dump`: https://docs.pydantic.dev/
- Pytest — fixtures, parametrização, casos de borda: https://docs.pytest.org/
