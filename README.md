# Family Culture Bot

Bot de Telegram para encontrar actividades culturales infantiles por zona, edad, fecha y presupuesto. En el piloto, una sola persona adulta recibirá el resumen de cada viernes en su chat privado. El último hito añadirá preguntas en español en ese mismo chat.

## Funcionamiento previsto

1. El bot consulta dos agendas oficiales del portal de datos abiertos del Ayuntamiento de Madrid: la agenda cultural y la de actividades de las bibliotecas municipales. Los museos y centros culturales municipales ya aparecen en la primera. Cada fuente nueva debe ser oficial, estable y de formato estructurado.
2. Python filtra, deduplica y ordena las fichas municipales según los criterios disponibles. El resumen muestra fecha, lugar, precio, edad y un enlace a la fuente como la palabra «Más información» con hipervínculo, y detalles de inscripción cuando consten. La edad se detecta leyendo solo el título y la descripción de la ficha (nunca la URL) y se muestra como «a partir de N años», «de N a M años», «hasta N años» o «N años»; si el texto no la dice, es ambigua («3 años de historia») o se contradice, sale «sin detectar». Telegram recibe el mensaje con formato HTML (negrita y enlace) que genera el adaptador de salida.
3. Telegram entrega el resumen semanal compuesto con plantillas. El bot no guarda el chat en el registro y conserva solo el registro local de envíos descrito en la configuración.
4. La prueba inicial de Groq usará ejemplos sintéticos. La persona titular acepta que zona de residencia y franja de edad puedan salir a Groq como parámetros de búsqueda, pero ese envío no existe todavía y, antes de activarlo, hay que completar las comprobaciones de la [DPIA](docs/dpia.md) sobre ese proveedor, que sigue pendiente. El chatbot usará Groq para interpretar preguntas en lenguaje natural una vez verificado el flujo real. La aplicación aplicará los filtros y preparará la respuesta a partir de las actividades obtenidas.

## Configuración

`config/profiles.yml` es un fichero privado que Git ignora. Admite exactamente un perfil bajo `profiles`, con cualquier nombre de clave que sea un texto con contenido, y la estructura de [`config/profiles.example.yml`](config/profiles.example.yml). Solo `display_name` es obligatorio: debe ser un texto con contenido y la carga recorta los espacios exteriores. El perfil no lleva apellidos ni identificadores directos; como mucho, un nombre de pila que la persona titular decide incluir. El formato mínimo con solo `display_name` sigue siendo válido.

El resto de campos son opcionales y se validan solo en forma y tipo. Una clave desconocida o un tipo inválido se rechazan con salida 2 y un mensaje fijo sin valores del perfil. La finalidad prevista de cada campo es la siguiente:

- `home_area` y `nearby_areas` (zona de residencia y zonas cercanas): ordenar el resumen por cercanía. Deben ser distritos, porque la agenda municipal solo entrega el distrito de cada ficha y la comparación es por nombre (sin distinguir mayúsculas ni espacios sobrantes), como en el perfil de ejemplo (`Centro`, `Retiro`, `Arganzuela`). Una zona que no sea un distrito no coincide con ninguna ficha.
- `city` y `search_radius_km`: filtrar actividades por zona. Hoy no tienen efecto.
- `child_ages` (franja de edad): filtrar actividades por edad. Escribe una franja como `3-5` (o un entero) y no incluyas el nombre del menor ni su fecha de nacimiento.
- `locale`, `lookahead_days`, `budget`, `interests`, `delivery` y `filters`: preferencias de selección y entrega.

Hoy el bot usa `display_name`, `home_area` y `nearby_areas`; valida y descarta el resto. El resumen ordena las fichas en tres niveles: primero las del distrito de residencia, después las de los distritos cercanos y al final el resto, que conserva el orden de relevancia previo. Si una zona figura en ambas listas, cuenta como residencia. Una ficha sin distrito reconocible va al último nivel; un perfil sin zonas deja el orden como estaba. La ordenación no excluye fichas: si el límite de 4096 caracteres obliga a cortar, queda fuera lo del final del orden, es decir, lo más lejano. La zona se usa solo en local y en memoria: no se escribe en registros, errores, mensajes ni ficheros y no se envía a Telegram, a Groq ni a las agendas. Los campos descartados no cambian la búsqueda ni el envío, que sigue fijado a los viernes. Los filtros de consulta se mantienen en memoria y el catálogo de actividades se gestiona por separado.

El perfil de ejemplo usa datos ficticios. Consulta la [política del piloto](docs/dpia.md#piloto-personal) para gestionar el acceso, corregir o retirar el contenido del perfil, ver la decisión sobre Groq y completar las comprobaciones previas al uso real. La [política de búsqueda](config/search_policy.yml) recoge las fuentes iniciales, los campos requeridos y el orden de los criterios.

Los secretos del bot se leen de variables de entorno. Para desarrollo local, el archivo `.env` está excluido de Git. El programa no lo carga por sí mismo: exporta sus variables en la shell antes de arrancar. El servicio local de `launchd` las carga desde un fichero fuera del repositorio con modo `600`; consulta la [guía de operación](docs/operations.md).

| Variable | Uso |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token del bot. Obligatoria para el envío semanal. |
| `TELEGRAM_CHAT_ID` | Entero positivo con el único chat privado autorizado. Obligatoria para el envío semanal. |
| `WEEKLY_SEND_TIME` | Hora del envío del viernes en `Europe/Madrid`, con formato `HH:MM`. Por defecto `09:00`. |
| `DELIVERY_LOG_PATH` | Ruta del registro local de envíos. Por defecto `data/delivery_log.db`. |

**Registro de envíos.** Tras cada envío que Telegram confirma, el bot guarda en un fichero SQLite la fecha del viernes y una huella por ficha enviada. Así no repite un envío ni fichas ya enviadas. No guarda el nombre, el chat, el texto ni el token. Conserva los datos 56 días, el tiempo que cubre el horizonte de la agenda municipal, y en cada ejecución borra físicamente los caducados. El fichero tiene permisos solo para su propietario y Git ignora la ruta por defecto, `data/`. Para suprimirlo, bórralo: el bot lo recrea vacío.

**Reintentos.** Telegram: hasta 3 intentos por envío ante un error transitorio (red, 429 o 5xx), con esperas de 1 s y 2 s, o la indicada en `retry_after` con un tope de 60 s. Un error permanente no se reintenta. Si el envío queda no confirmado, el programador lo vuelve a intentar cada 30 minutos el mismo viernes, hasta el final del día, y no lo prolonga a otro día.

**Fallo de la fuente.** Si una agenda falla pero otra responde, el resumen sale con las fichas disponibles y un aviso final de que puede faltar alguna actividad. Si todas fallan, el bot envía un aviso de servicio degradado. Ese viernes queda como confirmado, sin huellas de fichas, y no se reintenta ese día.

**Códigos de salida.** `0` es una salida normal, incluido el arranque local sin Telegram. `1` indica un fallo del registro de envíos. `2` indica una configuración incompleta o inválida. Si falla una variable de entorno, el mensaje nombra la variable y no muestra su valor. Si el perfil privado es inválido, también sale con `2` y muestra el mensaje fijo del error de dominio.

## Estado

Sin configuración de Telegram, la aplicación arranca en local sin conexiones de red. Con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, valida el perfil y ejecuta el programador, que envía el resumen cada viernes y, si arranca un viernes después de la hora sin envío confirmado, envía en el arranque. El resumen cubre desde ese viernes hasta el domingo siguiente, ambos inclusive (3 días), y una actividad entra si la fecha de su celebración cae en esa ventana: una serie que empezó antes no entra aunque siga abierta. Sin ventana de fechas, sigue contando el rango abierto de la actividad. Consulta la [hoja de ruta](docs/ROADMAP.md).

El repositorio incluye un despliegue local como LaunchAgent de `launchd` en `deploy/launchd/`: arranca el bot al iniciar sesión y lo reinicia tras un fallo. Las variables de arriba no cambian y los códigos de salida del bot tampoco; `run-bot.sh` añade el `78` cuando falta el fichero de entorno, no tiene modo `600` o no existe el intérprete. La [guía de operación](docs/operations.md) explica la instalación, los registros, el caso del Mac suspendido y la lista de comprobación frente a Codex. La validación con envío real y la comparación de dos viernes siguen pendientes.

La aplicación consulta la agenda municipal bajo demanda mediante el caso de uso `find_cultural_activities(MadridActivitySource())`. Cada ficha normalizada conserva la procedencia y el enlace municipal. Las fuentes se combinan con `CombinedActivitySource`, que tolera que alguna falle y cuenta las caídas en `failed_source_count`. Los datos proceden del [recurso JSON de la agenda cultural](https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100/resource/206974-0-agenda-eventos-culturales-100-json) y del [de las bibliotecas municipales](https://datos.madrid.es/dataset/206717-0-agenda-eventos-bibliotecas), ambos publicados bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La llamada admite filtros opcionales, por ejemplo `find_cultural_activities(MadridActivitySource(), ActivitySearchFilters(areas=("Hortaleza",), prefer_free=True))`. Por defecto, la selección usa la fecha local de Madrid para excluir actividades caducadas. `reference_date` permite fijar esa fecha en las pruebas.

El resultado indica con `agenda_was_empty` si la agenda estaba vacía. El valor es `True` cuando la fuente devuelve cero fichas y cero descartes de normalización. Si la agenda contiene fichas válidas pero ninguna coincide con la búsqueda, el valor es `False` aunque el contador de descartes sea cero.

La agenda confirma el distrito, la fecha, la hora cuando consta y la gratuidad. El filtro de edad exige al menos un límite de edad compatible. El filtro de presupuesto exige un precio verificable o gratuidad confirmada. La agenda municipal actual deja sin confirmar la edad recomendada y el importe de las actividades de pago. En el resumen, la edad se detecta del texto de la ficha cuando lo dice y, si no, sale «sin detectar».

## Instalación y arranque local

Usa Python 3.12 o posterior. Desde la raíz de una copia limpia, crea un entorno virtual e instala el paquete con las herramientas de desarrollo.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[dev]'
python -m family_culture_bot
```

Sin `TELEGRAM_BOT_TOKEN` ni `TELEGRAM_CHAT_ID`, el comando confirma que la base está disponible y termina con código 0. Funciona desde cualquier directorio con el entorno activo, sin archivo `.env`, credenciales ni conexiones de red.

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

## Licencia y contribuciones

Todos los derechos reservados ([LICENSE](LICENSE)). Los datos de terceros y sus licencias constan en [NOTICE](NOTICE). Para colaborar, consulta [CONTRIBUTING.md](CONTRIBUTING.md).
