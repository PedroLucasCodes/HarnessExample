"""Hierarquia de exceções de domínio do pipeline (C4).

Toda falha do projeto sobe como uma destas exceções, com contexto na mensagem:
qual etapa, qual registro, qual campo.
"""


class PipelineError(Exception):
    """Raiz da hierarquia — todo erro de domínio do pipeline herda daqui."""


class ExtractionError(PipelineError):
    """Falha de extração: retry esgotado, payload ilegível ou 4xx de requisição malformada."""


class RecordValidationError(PipelineError):
    """Registro fora do schema. É capturada e contabilizada, nunca derruba o lote (D4)."""


class TransformationError(PipelineError):
    """Valor impossível de transformar segundo as regras — e-mail inválido, data fora do padrão."""


class StorageError(PipelineError):
    """Falha ao gravar um artefato em disco."""


class AuditError(PipelineError):
    """A contagem final não fecha: processados + descartados != extraídos (D5)."""
