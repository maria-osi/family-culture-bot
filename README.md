# Family Culture Bot

Bot de Telegram para encontrar actividades culturales infantiles por zona, edad, fecha y presupuesto. En el piloto, una sola persona adulta recibirá el resumen de cada viernes en su chat privado. El último hito añadirá preguntas en español en ese mismo chat.

## Funcionamiento previsto

1. El primer adaptador consulta la agenda cultural del Ayuntamiento de Madrid. La cobertura podrá ampliarse con fuentes verificables de bibliotecas, centros culturales y museos.
2. Python filtra, deduplica y ordena las fichas municipales según los criterios disponibles. El resumen mostrará fecha, lugar, edad, precio, enlace a la fuente y detalles de inscripción cuando consten.
3. Telegram entregará el resumen semanal mediante plantillas. El piloto descarta los datos de entrega tras cada operación.
4. La prueba inicial de Groq usará ejemplos sintéticos. El chatbot usará Groq para interpretar preguntas en lenguaje natural una vez verificado el flujo real. La aplicación aplicará los filtros y preparará la respuesta a partir de las actividades obtenidas.

## Configuración

El piloto guarda solo el nombre de la persona titular en `config/profiles.yml`, que Git ignora. La estructura YAML admite únicamente `profiles.pilot.display_name`. El nombre debe ser un texto con contenido y la carga recorta los espacios exteriores. Los filtros de consulta se mantienen en memoria y el catálogo de actividades se gestiona por separado.

El [perfil de ejemplo](config/profiles.example.yml) ilustra el alcance general con datos ficticios. Consulta la [política del piloto](docs/dpia.md#piloto-personal) para gestionar el acceso, corregir o retirar el nombre y completar las comprobaciones previas al uso real. La [política de búsqueda](config/search_policy.yml) recoge las fuentes iniciales, los campos requeridos y el orden de los criterios.

Los secretos del bot se configurarán mediante variables de entorno. Para desarrollo local, el archivo `.env` está excluido de Git.

## Estado

La aplicación arranca en local sin conexiones de red y carga el perfil piloto bajo demanda. La siguiente entrega incorporará el resumen semanal en Telegram. Consulta la [hoja de ruta](docs/ROADMAP.md).

La aplicación consulta la agenda municipal bajo demanda mediante el caso de uso `find_cultural_activities(MadridActivitySource())`. Cada ficha normalizada conserva la procedencia y el enlace municipal. Los datos proceden del [recurso JSON del Ayuntamiento de Madrid](https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100/resource/206974-0-agenda-eventos-culturales-100-json), publicado bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La llamada admite filtros opcionales, por ejemplo `find_cultural_activities(MadridActivitySource(), ActivitySearchFilters(areas=("Hortaleza",), prefer_free=True))`. Por defecto, la selección usa la fecha local de Madrid para excluir actividades caducadas. `reference_date` permite fijar esa fecha en las pruebas.

El resultado indica con `agenda_was_empty` si la agenda estaba vacía. El valor es `True` cuando la fuente devuelve cero fichas y cero descartes de normalización. Si la agenda contiene fichas válidas pero ninguna coincide con la búsqueda, el valor es `False` aunque el contador de descartes sea cero.

La agenda confirma el distrito, la fecha, la hora cuando consta y la gratuidad. El filtro de edad exige al menos un límite de edad compatible. El filtro de presupuesto exige un precio verificable o gratuidad confirmada. La agenda municipal actual deja sin confirmar la edad recomendada y el importe de las actividades de pago.

## Instalación y arranque local

Usa Python 3.12 o posterior. Desde la raíz de una copia limpia, crea un entorno virtual e instala el paquete con las herramientas de desarrollo.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[dev]'
python -m family_culture_bot
```

El comando confirma que la base está disponible y termina con código 0. Funciona desde cualquier directorio con el entorno activo, sin archivo `.env`, credenciales ni conexiones de red.

### Prueba de carga del perfil

Con el entorno virtual activo, ejecuta este ejemplo con un nombre ficticio en un archivo temporal.

```sh
python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory

from family_culture_bot.application.find_family_profile import find_family_profile
from family_culture_bot.infrastructure.profiles.yaml_profile_reader import YamlProfileReader

with TemporaryDirectory() as directory:
    path = Path(directory) / "profiles.yml"
    path.write_text("profiles:\n  pilot:\n    display_name: Persona de ejemplo\n", encoding="utf-8")
    profile = find_family_profile(YamlProfileReader(path))
    assert profile.display_name == "Persona de ejemplo"
PY
```

## Comprobaciones

Ejecuta estos comandos desde la raíz con el entorno virtual activo.

```sh
python -m pytest
ruff check .
ruff format --check .
lint-imports
```

Import Linter analiza la copia importable del paquete. Reinstala el paquete después de editar las fuentes o usa `python -m pip install -e '.[dev]'` para desarrollar con una instalación editable.
