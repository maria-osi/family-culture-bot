from enum import Enum, StrEnum


class ErrorKind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"


class ErrorLabel(Enum):
    PROFILE = "profile"
    PROFILE_DISPLAY_NAME = "profile.display_name"
    FILTERS_DATES = "filters.dates"
    FILTERS_AGE = "filters.age"
    FILTERS_DISTANCE = "filters.distance"
    FILTERS_BUDGET = "filters.budget"
    FILTERS_PREFER_FREE = "filters.prefer_free"
    FILTERS_AREAS = "filters.areas"
    FILTERS_INTERESTS = "filters.interests"
    FILTERS_PROXIMITY = "filters.proximity"
    ACTIVITY_TEXT = "activity.text"
    ACTIVITY_DATES = "activity.dates"
    ACTIVITY_START_TIME = "activity.start_time"
    ACTIVITY_AGE = "activity.age"
    ACTIVITY_PRICE = "activity.price"
    ACTIVITY_SOURCE_URL = "activity.source_url"
    DELIVERY_DATE = "delivery.date"
    AREA_MAP = "area_map"


class ErrorReason(Enum):
    MISSING = "missing"
    UNREADABLE = "unreadable"
    INVALID_YAML = "invalid_yaml"
    INVALID_SHAPE = "invalid_shape"
    INVALID = "invalid"


class DomainError(ValueError):
    def __init__(
        self,
        kind: ErrorKind,
        code: str,
        message: str,
        *,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.cause = cause


_ERRORS = {
    (ErrorLabel.PROFILE, ErrorReason.MISSING): (
        ErrorKind.NOT_FOUND,
        "No se encontró el archivo del perfil.",
    ),
    (ErrorLabel.PROFILE, ErrorReason.UNREADABLE): (
        ErrorKind.VALIDATION,
        "No se pudo leer el archivo del perfil.",
    ),
    (ErrorLabel.PROFILE, ErrorReason.INVALID_YAML): (
        ErrorKind.VALIDATION,
        "El YAML del perfil no es válido.",
    ),
    (ErrorLabel.PROFILE, ErrorReason.INVALID_SHAPE): (
        ErrorKind.VALIDATION,
        "La estructura del perfil no es válida.",
    ),
    (ErrorLabel.PROFILE_DISPLAY_NAME, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "El nombre del perfil debe contener texto.",
    ),
    (ErrorLabel.FILTERS_DATES, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "El intervalo de búsqueda no es válido.",
    ),
    (ErrorLabel.FILTERS_AGE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "La edad debe ser un entero no negativo.",
    ),
    (ErrorLabel.FILTERS_DISTANCE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "La distancia debe ser finita y positiva.",
    ),
    (ErrorLabel.FILTERS_BUDGET, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "El presupuesto no es válido.",
    ),
    (ErrorLabel.FILTERS_PREFER_FREE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "La preferencia debe ser booleana.",
    ),
    (ErrorLabel.FILTERS_AREAS, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Las zonas deben contener texto.",
    ),
    (ErrorLabel.FILTERS_INTERESTS, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Los intereses deben contener texto.",
    ),
    (ErrorLabel.FILTERS_PROXIMITY, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Las zonas de cercanía deben contener texto.",
    ),
    (ErrorLabel.ACTIVITY_TEXT, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Los campos de texto no son válidos.",
    ),
    (ErrorLabel.ACTIVITY_DATES, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Las fechas de la actividad no son válidas.",
    ),
    (ErrorLabel.ACTIVITY_START_TIME, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "La hora de inicio no es válida.",
    ),
    (ErrorLabel.ACTIVITY_AGE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "Las cotas de edad no son válidas.",
    ),
    (ErrorLabel.ACTIVITY_PRICE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "El precio o la gratuidad no es válido.",
    ),
    (ErrorLabel.ACTIVITY_SOURCE_URL, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "El enlace de la fuente no es válido.",
    ),
    (ErrorLabel.DELIVERY_DATE, ErrorReason.INVALID): (
        ErrorKind.VALIDATION,
        "La fecha de envío debe ser un viernes.",
    ),
    (ErrorLabel.AREA_MAP, ErrorReason.MISSING): (
        ErrorKind.NOT_FOUND,
        "No se encontró el archivo del mapa de zonas.",
    ),
    (ErrorLabel.AREA_MAP, ErrorReason.UNREADABLE): (
        ErrorKind.VALIDATION,
        "No se pudo leer el archivo del mapa de zonas.",
    ),
    (ErrorLabel.AREA_MAP, ErrorReason.INVALID_YAML): (
        ErrorKind.VALIDATION,
        "El YAML del mapa de zonas no es válido.",
    ),
    (ErrorLabel.AREA_MAP, ErrorReason.INVALID_SHAPE): (
        ErrorKind.VALIDATION,
        "La estructura del mapa de zonas no es válida.",
    ),
}


def domain_error(
    label: ErrorLabel,
    reason: ErrorReason,
    *,
    cause: BaseException | None = None,
) -> DomainError:
    kind, message = _ERRORS[label, reason]
    return DomainError(kind, f"{label.value}.{reason.value}", message, cause=cause)
