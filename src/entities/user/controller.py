"""Camada Controller do MVC (A2, D4, D6).

Paginação, retry com backoff e coleta de descartes. Não formata saída e não escreve
em disco: devolve o par ``(validados, descartados)`` para o pipeline fechar a auditoria.
"""

import time
from types import TracebackType
from typing import Self

import requests
from pydantic import ValidationError

from src.core.exceptions import ExtractionError
from src.core.logging import get_logger
from src.entities.user.model import DiscardedRecord, ExtractionParams, UserRaw

logger = get_logger("entities.user.controller")

STAGE = "extraction"
RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


class UserController:
    """Consulta paginada à Random User, com validação registro a registro."""

    def __init__(self, params: ExtractionParams, session: requests.Session | None = None) -> None:
        self._params = params
        self._session = session or requests.Session()
        self._owns_session = session is None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Encerra a sessão HTTP quando ela foi criada por este controller."""
        if self._owns_session:
            self._session.close()

    def fetch_all(self) -> tuple[list[UserRaw], list[DiscardedRecord]]:
        """Percorre as páginas até completar ``records``, isolando registros fora do schema."""
        users: list[UserRaw] = []
        discarded: list[DiscardedRecord] = []
        remaining = self._params.records
        page = 1
        while remaining > 0:
            payload = self._fetch_page(page=page, size=min(self._params.batch_size, remaining))
            if not payload:
                raise ExtractionError(
                    f"página {page}: a API devolveu uma lista vazia de resultados"
                )
            validated, rejected = self._validate_batch(payload, page=page)
            users.extend(validated)
            discarded.extend(rejected)
            remaining -= len(payload)
            page += 1
        return users, discarded

    def _fetch_page(self, page: int, size: int) -> list[object]:
        """Busca uma página com retry exponencial. Esgotadas as tentativas, falha alto (C4)."""
        query = {"results": size, "page": page, "seed": self._params.seed}
        last_error: Exception | None = None
        for attempt in range(1, self._params.max_attempts + 1):
            try:
                response = self._session.get(
                    self._params.base_url, params=query, timeout=self._params.timeout
                )
            except requests.RequestException as exc:
                last_error = exc
            else:
                if response.ok:
                    return self._read_results(response, page=page)
                if response.status_code not in RETRYABLE_STATUS:
                    raise ExtractionError(
                        f"página {page}: resposta {response.status_code} não é retentável"
                    )
                last_error = ExtractionError(f"página {page}: resposta {response.status_code}")
            logger.warning(
                "stage=%s event=retry page=%s attempt=%s/%s error=%s",
                STAGE,
                page,
                attempt,
                self._params.max_attempts,
                last_error,
            )
            if attempt < self._params.max_attempts:
                time.sleep(self._params.backoff_factor * 2 ** (attempt - 1))
        raise ExtractionError(
            f"página {page}: {self._params.max_attempts} tentativas esgotadas"
        ) from last_error

    def _read_results(self, response: requests.Response, page: int) -> list[object]:
        """Extrai a lista ``results`` do corpo da resposta."""
        try:
            body = response.json()
        except ValueError as exc:
            raise ExtractionError(f"página {page}: corpo da resposta não é JSON") from exc
        results = body.get("results") if isinstance(body, dict) else None
        if not isinstance(results, list):
            raise ExtractionError(f"página {page}: payload sem a lista 'results'")
        return results

    def _validate_batch(
        self, payload: list[object], page: int
    ) -> tuple[list[UserRaw], list[DiscardedRecord]]:
        """Valida registro a registro. Falha de schema não é retentada: é isolada (D4)."""
        users: list[UserRaw] = []
        discarded: list[DiscardedRecord] = []
        for index, record in enumerate(payload):
            try:
                users.append(UserRaw.model_validate(record))
            except ValidationError as exc:
                identifier = _identifier_of(record)
                reason = _first_error(exc)
                discarded.append(DiscardedRecord(stage=STAGE, identifier=identifier, reason=reason))
                logger.warning(
                    "stage=%s event=discard page=%s index=%s identifier=%s reason=%s",
                    STAGE,
                    page,
                    index,
                    identifier,
                    reason,
                )
        return users, discarded


def _identifier_of(record: object) -> str | None:
    """Recupera ``login.uuid`` do payload cru para rastrear o descarte."""
    if not isinstance(record, dict):
        return None
    login = record.get("login")
    if not isinstance(login, dict):
        return None
    uuid = login.get("uuid")
    return str(uuid) if uuid is not None else None


def _first_error(error: ValidationError) -> str:
    """Resume o erro de validação como ``campo: mensagem``."""
    first = error.errors()[0]
    location = ".".join(str(part) for part in first["loc"])
    return f"{location}: {first['msg']}"
