# Uso y comportamiento

Cómo funciona el bot una vez configurado. Las variables y el perfil están en [CONFIGURATION.md](CONFIGURATION.md) y el orden de entrega, en la [hoja de ruta](ROADMAP.md).

## Funcionamiento previsto

1. El bot consulta dos agendas oficiales del portal de datos abiertos del Ayuntamiento de Madrid: la agenda cultural y la de actividades de las bibliotecas municipales. Los museos y centros culturales municipales ya aparecen en la primera. Cada fuente nueva debe ser oficial, estable y de formato estructurado.
2. Python filtra, deduplica y ordena las fichas municipales según los criterios disponibles. El resumen muestra fecha, lugar, precio, edad y un enlace a la fuente como la palabra «Más información» con hipervínculo, y detalles de inscripción cuando consten. La edad se detecta leyendo solo el título y la descripción de la ficha (nunca la URL) y se muestra como «a partir de N años», «de N a M años», «hasta N años» o «N años»; si el texto no la dice, es ambigua («3 años de historia») o se contradice, sale «sin detectar». Telegram recibe el mensaje con formato HTML (negrita y enlace) que genera el adaptador de salida.
3. Telegram entrega el resumen semanal compuesto con plantillas. El bot no guarda el chat en el registro y conserva solo el registro local de envíos descrito en la configuración.
4. La prueba inicial de Groq usará ejemplos sintéticos. La persona titular acepta que zona de residencia y franja de edad puedan salir a Groq como parámetros de búsqueda, pero ese envío no existe todavía y, antes de activarlo, hay que completar las comprobaciones de la [DPIA](dpia.md) sobre ese proveedor, que sigue pendiente. El chatbot usará Groq para interpretar preguntas en lenguaje natural una vez verificado el flujo real. La aplicación aplicará los filtros y preparará la respuesta a partir de las actividades obtenidas.

## Estado y envío semanal

Sin configuración de Telegram, la aplicación arranca en local sin conexiones de red. Con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, valida el perfil y ejecuta el programador, que envía el resumen cada viernes y, si arranca un viernes después de la hora sin envío confirmado, envía en el arranque. El resumen cubre desde ese viernes hasta el domingo siguiente, ambos inclusive (3 días), y una actividad entra si la fecha de su celebración cae en esa ventana: una serie que empezó antes no entra aunque siga abierta. Sin ventana de fechas, sigue contando el rango abierto de la actividad. Consulta la [hoja de ruta](ROADMAP.md).

El repositorio incluye un despliegue local como LaunchAgent de `launchd` en `deploy/launchd/`: arranca el bot al iniciar sesión y lo reinicia tras un fallo. Las variables de arriba no cambian y los códigos de salida del bot tampoco; `run-bot.sh` añade el `78` cuando falta el fichero de entorno, no tiene modo `600` o no existe el intérprete. La [guía de operación](operations.md) explica la instalación, los registros, el caso del Mac suspendido y la lista de comprobación frente a Codex. La validación con envío real y la comparación de dos viernes siguen pendientes.

## Reintentos y fallos de la fuente

**Reintentos.** Telegram: hasta 3 intentos por envío ante un error transitorio (red, 429 o 5xx), con esperas de 1 s y 2 s, o la indicada en `retry_after` con un tope de 60 s. Un error permanente no se reintenta. Si el envío queda no confirmado, el programador lo vuelve a intentar cada 30 minutos el mismo viernes, hasta el final del día, y no lo prolonga a otro día.

**Fallo de la fuente.** Si una agenda falla pero otra responde, el resumen sale con las fichas disponibles y un aviso final de que puede faltar alguna actividad. Si todas fallan, el bot envía un aviso de servicio degradado. Ese viernes queda como confirmado, sin huellas de fichas, y no se reintenta ese día.

## Códigos de salida

**Códigos de salida.** `0` es una salida normal, incluido el arranque local sin Telegram. `1` indica un fallo del registro de envíos. `2` indica una configuración incompleta o inválida. Si falla una variable de entorno, el mensaje nombra la variable y no muestra su valor. Si el perfil privado es inválido, también sale con `2` y muestra el mensaje fijo del error de dominio.

## Consulta de actividades

La aplicación consulta la agenda municipal bajo demanda mediante el caso de uso `find_cultural_activities(MadridActivitySource())`. Cada ficha normalizada conserva la procedencia y el enlace municipal. Las fuentes se combinan con `CombinedActivitySource`, que tolera que alguna falle y cuenta las caídas en `failed_source_count`. Los datos proceden del [recurso JSON de la agenda cultural](https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100/resource/206974-0-agenda-eventos-culturales-100-json) y del [de las bibliotecas municipales](https://datos.madrid.es/dataset/206717-0-agenda-eventos-bibliotecas), ambos publicados bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La llamada admite filtros opcionales, por ejemplo `find_cultural_activities(MadridActivitySource(), ActivitySearchFilters(areas=("Hortaleza",), prefer_free=True))`. Por defecto, la selección usa la fecha local de Madrid para excluir actividades caducadas. `reference_date` permite fijar esa fecha en las pruebas.

El resultado indica con `agenda_was_empty` si la agenda estaba vacía. El valor es `True` cuando la fuente devuelve cero fichas y cero descartes de normalización. Si la agenda contiene fichas válidas pero ninguna coincide con la búsqueda, el valor es `False` aunque el contador de descartes sea cero.

La agenda confirma el distrito, la fecha, la hora cuando consta y la gratuidad. El filtro de edad exige al menos un límite de edad compatible. En el resumen semanal, la franja `child_ages` del perfil descarta las fichas cuya edad detectada no se solapa con ella y las de edad «sin detectar»; sin `child_ages`, no se filtra por edad. El filtro de presupuesto exige un precio verificable o gratuidad confirmada. La agenda municipal actual deja sin confirmar la edad recomendada y el importe de las actividades de pago. En el resumen, la edad se detecta del texto de la ficha cuando lo dice y, si no, sale «sin detectar».

## Prueba de carga del perfil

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
