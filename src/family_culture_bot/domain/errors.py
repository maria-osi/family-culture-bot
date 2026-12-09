from enum import StrEnum


class ErrorKind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"


class DomainError(ValueError):
    def __init__(self, kind: ErrorKind, code: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code


_ERRORS = {
    "profile.missing": (ErrorKind.NOT_FOUND, "No se encontró el archivo del perfil."),
    "profile.unreadable": (
        ErrorKind.VALIDATION,
        "No se pudo leer el archivo del perfil.",
    ),
    "profile.invalid_yaml": (ErrorKind.VALIDATION, "El YAML del perfil no es válido."),
    "profile.invalid_shape": (
        ErrorKind.VALIDATION,
        "La estructura del perfil no es válida.",
    ),
    "profile.display_name.invalid": (
        ErrorKind.VALIDATION,
        "El nombre del perfil debe contener texto.",
    ),
    "filters.dates.invalid": (
        ErrorKind.VALIDATION,
        "El intervalo de búsqueda no es válido.",
    ),
    "filters.age.invalid": (
        ErrorKind.VALIDATION,
        "La edad debe ser un entero no negativo.",
    ),
    "filters.distance.invalid": (
        ErrorKind.VALIDATION,
        "La distancia debe ser finita y positiva.",
    ),
    "filters.budget.invalid": (ErrorKind.VALIDATION, "El presupuesto no es válido."),
    "filters.prefer_free.invalid": (
        ErrorKind.VALIDATION,
        "La preferencia debe ser booleana.",
    ),
    "filters.areas.invalid": (ErrorKind.VALIDATION, "Las zonas deben contener texto."),
    "filters.interests.invalid": (
        ErrorKind.VALIDATION,
        "Los intereses deben contener texto.",
    ),
    "activity.text.invalid": (
        ErrorKind.VALIDATION,
        "Los campos de texto no son válidos.",
    ),
    "activity.dates.invalid": (
        ErrorKind.VALIDATION,
        "Las fechas de la actividad no son válidas.",
    ),
    "activity.start_time.invalid": (
        ErrorKind.VALIDATION,
        "La hora de inicio no es válida.",
    ),
    "activity.age.invalid": (ErrorKind.VALIDATION, "Las cotas de edad no son válidas."),
    "activity.price.invalid": (
        ErrorKind.VALIDATION,
        "El precio o la gratuidad no es válido.",
    ),
    "activity.source_url.invalid": (
        ErrorKind.VALIDATION,
        "El enlace de la fuente no es válido.",
    ),
}


def domain_error(code: str) -> DomainError:
    kind, message = _ERRORS[code]
    return DomainError(kind, code, message)
