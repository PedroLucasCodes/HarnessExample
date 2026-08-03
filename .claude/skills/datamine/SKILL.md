---
name: datamine
description: Catálogo de transformações puras do pipeline — flatten, normalize_text, concat_name, normalize_email, mask_phone e hash_secret. Use ao implementar ou alterar qualquer transformação de dados, ao achatar JSON aninhado, ao concatenar nomes, normalizar e-mails, ofuscar senhas ou mascarar telefones, e ao escrever os testes dessas regras.
---

# Datamine Skill

Catálogo de transformações **puras e reutilizáveis**, consumido pelo Datamine Agent. Aplica as regras **C3**, **D1**, **D2** e **D3** do [CLAUDE.md](../../../CLAUDE.md).

Pureza é o contrato central (**C3**): mesma entrada → mesma saída, sem I/O, sem estado global, sem relógio, sem aleatoriedade. Toda função aqui é testável isoladamente sem mock.

## Catálogo

| Função | Contrato |
|---|---|
| `flatten(d: dict) -> dict` | Achata dicionários aninhados em notação ponto; sem coluna residual do tipo `dict` |
| `normalize_text(s: str) -> str` | `strip`, colapso de espaços múltiplos, preservação de acentuação |
| `concat_name(title, first, last) -> str` | Concatena sem espaço sobrando quando algum campo vier vazio |
| `normalize_email(s: str) -> str` | `strip` + `lower` + validação; levanta exceção de domínio se inválido |
| `mask_phone(s: str, keep: int = 4) -> str` | Preserva os `keep` dígitos finais, mascara o restante |
| `hash_secret(s: str) -> str` | Hash irreversível — nunca reversível, nunca em claro |

## Detalhamento

### `flatten`
Percorre recursivamente e produz chaves em notação ponto (`location.street.name`). Nenhum valor do resultado pode ser `dict` — se sobrar, a regra de transformação 1 falha.

### `normalize_text`
`strip` nas pontas e colapso de espaços internos. **Não** remove acento nem altera caixa: `"  José   da  Silva "` → `"José da Silva"`. Descaracterizar acentuação é bug, não normalização.

### `concat_name`
Junta apenas as partes não vazias, com um espaço entre elas. `title` ausente não pode gerar espaço à esquerda nem duplicado — é exatamente o caso de borda testado (**T3**).

### `normalize_email`
`strip` + `lower`, depois valida. Inválido levanta exceção de domínio de `core/exceptions.py` (**C4**) — quem captura e descarta o registro é o agente (**D3**, **D4**). Nunca "consertar" o e-mail por adivinhação.

### `mask_phone`
Preserva os `keep` últimos **dígitos** e mascara o restante, mantendo os separadores originais: `"02-46-05-77-91"` → `"****-**-77-91"`. Se a string tiver menos dígitos que `keep`, mascara tudo — nunca vaza o número por ser curto demais (**T3**).

### `hash_secret`
Digest criptográfico irreversível (família SHA-2), determinístico para o mesmo input. Proibido base64, ROT, truncamento ou qualquer esquema reversível — viola **D1**. O valor de saída jamais pode coincidir com a senha original.

## Checklist

- [ ] Nenhuma função abre arquivo, faz rede ou lê variável global (**C3**)
- [ ] Nenhuma função depende de hora, aleatoriedade ou ordem de chamada
- [ ] Erro de validação é exceção de domínio, nunca `except:` nu (**C4**)
- [ ] Uma transformação, uma função — sem função que normaliza *e* mascara (**A1**)
- [ ] Cada função tem teste dedicado em `tests/test_transform.py` (**T1**)
- [ ] Casos de borda cobertos: ausente, nulo, acentuado, malformado, curto demais (**T3**)
