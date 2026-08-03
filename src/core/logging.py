"""Logging estruturado por etapa (C5).

Cada etapa loga início, volume e duração pelo contexto :func:`stage`; falha é logada
antes de subir. Nenhum módulo do projeto usa ``print``.
"""

import logging
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager

LOGGER_NAME = "harness"
LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s | %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configura o logger do projeto uma única vez, sem propagar para o root."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Logger nomeado sob a árvore do projeto."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}")


def format_fields(fields: Mapping[str, object]) -> str:
    """Serializa os campos da etapa em pares ``chave=valor``."""
    return " ".join(f"{key}={value}" for key, value in fields.items())


class StageMetrics:
    """Coletor dos números da etapa, publicados no log de encerramento."""

    def __init__(self) -> None:
        self._fields: dict[str, object] = {}

    def set(self, **fields: object) -> None:
        """Registra campos a serem publicados quando a etapa terminar."""
        self._fields.update(fields)

    @property
    def fields(self) -> dict[str, object]:
        """Cópia dos campos coletados."""
        return dict(self._fields)


@contextmanager
def stage(logger: logging.Logger, name: str, **context: object) -> Iterator[StageMetrics]:
    """Delimita uma etapa, logando início, duração e desfecho (C5)."""
    metrics = StageMetrics()
    logger.info("stage=%s event=start %s", name, format_fields(context))
    started = time.perf_counter()
    try:
        yield metrics
    except Exception as exc:
        logger.error(
            "stage=%s event=failed duration_s=%.3f error=%s",
            name,
            time.perf_counter() - started,
            exc,
        )
        raise
    logger.info(
        "stage=%s event=end duration_s=%.3f %s",
        name,
        time.perf_counter() - started,
        format_fields(metrics.fields),
    )
