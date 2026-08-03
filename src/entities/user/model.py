"""Camada Model do MVC (A2, A3, C1).

Schemas Pydantic da entidade User. Sem I/O, sem HTTP, sem formatação de saída:
``ValidationError`` sobe para o controller decidir o que fazer com o registro (D4).
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.config import API_MAX_RESULTS_PER_REQUEST

BIRTH_DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"


class Name(BaseModel):
    """``name`` do payload."""

    title: str | None = None
    first: str
    last: str


class Street(BaseModel):
    """``location.street`` do payload."""

    number: int | None = None
    name: str | None = None


class Coordinates(BaseModel):
    """``location.coordinates`` do payload."""

    latitude: str | None = None
    longitude: str | None = None


class Timezone(BaseModel):
    """``location.timezone`` do payload."""

    offset: str | None = None
    description: str | None = None


class Location(BaseModel):
    """``location`` do payload."""

    street: Street = Field(default_factory=Street)
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postcode: str | None = None
    coordinates: Coordinates | None = None
    timezone: Timezone | None = None

    @field_validator("postcode", mode="before")
    @classmethod
    def _postcode_as_text(cls, value: object) -> str | None:
        """Postcode vem numérico em algumas nacionalidades e o zero à esquerda se perderia."""
        if value is None:
            return None
        return str(value)


class Login(BaseModel):
    """``login`` do payload."""

    uuid: str
    username: str
    password: str
    salt: str | None = None
    md5: str | None = None
    sha1: str | None = None
    sha256: str | None = None


class Dob(BaseModel):
    """``dob`` do payload."""

    date: str
    age: int


class Registered(BaseModel):
    """``registered`` do payload."""

    date: str | None = None
    age: int | None = None


class IdDocument(BaseModel):
    """``id`` do payload."""

    name: str | None = None
    value: str | None = None


class Picture(BaseModel):
    """``picture`` do payload."""

    large: str | None = None
    medium: str | None = None
    thumbnail: str | None = None


class UserRaw(BaseModel):
    """Espelho tipado do payload da Random User — nenhum valor é tratado aqui (A4)."""

    model_config = ConfigDict(frozen=True)

    gender: str | None = None
    name: Name
    location: Location = Field(default_factory=Location)
    email: str
    login: Login
    dob: Dob
    registered: Registered | None = None
    phone: str | None = None
    cell: str | None = None
    id: IdDocument | None = None
    picture: Picture | None = None
    nat: str | None = None


class UserProcessed(BaseModel):
    """As 16 colunas do contrato de saída, nesta ordem."""

    model_config = ConfigDict(frozen=True)

    uuid: str
    full_name: str
    gender: str | None = None
    email: str
    username: str
    password_masked: str
    phone_masked: str
    cell_masked: str
    age: int
    birth_date: str = Field(pattern=BIRTH_DATE_PATTERN)
    street: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postcode: str | None = None
    nationality: str | None = None


class DiscardedRecord(BaseModel):
    """Registro isolado do lote, contabilizado para a auditoria de volume (D4, D5)."""

    model_config = ConfigDict(frozen=True)

    stage: str
    identifier: str | None = None
    reason: str


class ExtractionParams(BaseModel):
    """Contrato de entrada da extração — os valores vêm de ``core/config.py`` (A6)."""

    model_config = ConfigDict(frozen=True)

    base_url: str
    records: int = Field(ge=1)
    batch_size: int = Field(ge=1, le=API_MAX_RESULTS_PER_REQUEST)
    seed: str
    timeout: float = Field(gt=0)
    max_attempts: int = Field(ge=1)
    backoff_factor: float = Field(ge=0)
