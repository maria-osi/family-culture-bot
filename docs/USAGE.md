# Uso y comportamiento

Cómo funciona el bot una vez configurado. Las variables y el perfil están en [CONFIGURATION.md](CONFIGURATION.md) y el orden de entrega, en la [hoja de ruta](ROADMAP.md).

## Funcionamiento

1. El bot consulta dos agendas oficiales del portal de datos abiertos del Ayuntamiento de Madrid: la agenda cultural y la de actividades de las bibliotecas municipales. Los museos y centros culturales municipales ya aparecen en la primera. Cada fuente nueva debe ser oficial, estable y de formato estructurado.
2. Python filtra, deduplica y ordena las fichas municipales según los criterios disponibles. El resumen muestra fecha, lugar, precio, edad y un enlace a la fuente como la palabra «Más información» con hipervínculo, y detalles de inscripción cuando consten. La edad se detecta leyendo solo el título y la descripción de la ficha (nunca la URL) y se muestra como «a partir de N años», «de N a M años», «hasta N años» o «N años»; si el texto no la dice, es ambigua («3 años de historia») o se contradice, sale «sin detectar». Telegram recibe el mensaje con formato HTML (negrita y enlace) que genera el adaptador de salida.
3. Telegram entrega el resumen semanal y las respuestas a las preguntas del chat autorizado, compuestos con plantillas. El bot no guarda el chat en el registro y conserva solo el registro local de envíos descrito en la configuración.
4. Un intérprete local por reglas, sin modelo de IA, saca la fecha y la zona de cada pregunta del chat; la aplicación aplica los filtros y prepara la respuesta con las actividades obtenidas (ver [Preguntas en el chat](#preguntas-en-el-chat)).
5. Groq es un segundo intérprete opcional, apagado por defecto. Con `GROQ_ENABLED=true` y una clave, interpreta solo las preguntas en las que el intérprete local pide aclarar la zona o la fecha, y recibe solo el texto de la pregunta (ver [Preguntas en el chat](#preguntas-en-el-chat)). En el piloto está encendido con datos reales desde el 2026-12-11 por decisión de la titular, con comprobaciones abiertas en la [DPIA](dpia.md#groq-en-las-preguntas-del-chat); la [guía de operación](operations.md#apagar-groq) explica cómo apagarlo.

## Estado y envío semanal

Sin configuración de Telegram, la aplicación arranca en local sin conexiones de red. Con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, valida el perfil y el mapa de zonas y ejecuta a la vez la recepción de preguntas del chat y el programador, que envía el resumen cada viernes y, si arranca un viernes después de la hora sin envío confirmado, envía en el arranque. El resumen cubre desde ese viernes hasta el domingo siguiente, ambos inclusive (3 días), y una actividad entra si la fecha de su celebración cae en esa ventana: una serie que empezó antes no entra aunque siga abierta. Sin ventana de fechas, sigue contando el rango abierto de la actividad. Consulta la [hoja de ruta](ROADMAP.md).

El repositorio incluye un despliegue local como LaunchAgent de `launchd` en `deploy/launchd/`: arranca el bot al iniciar sesión y lo reinicia tras un fallo. Las variables de arriba no cambian y los códigos de salida del bot tampoco; `run-bot.sh` añade el `78` cuando falta el fichero de entorno, no tiene modo `600` o no existe el intérprete. La [guía de operación](operations.md) explica la instalación, los registros, el caso del Mac suspendido y la lista de comprobación frente a Codex. La validación con envío real y la comparación de dos viernes siguen pendientes.

## Reintentos y fallos de la fuente

**Reintentos.** Telegram: hasta 3 intentos por envío ante un error transitorio (red, 429 o 5xx), con esperas de 1 s y 2 s, o la indicada en `retry_after` con un tope de 60 s. Un error permanente no se reintenta. Si el envío queda no confirmado, el programador lo vuelve a intentar cada 30 minutos el mismo viernes, hasta el final del día, y no lo prolonga a otro día. Groq: un tiempo de espera de 10 s por intento y un solo reintento inmediato ante un error de red, un tiempo de espera agotado o una respuesta 5xx, así que una pregunta espera a Groq como mucho dos intentos. Una cuota agotada (429), una clave rechazada, otro estado HTTP o una respuesta inválida no se reintentan.

**Fallo de la fuente.** Si una agenda falla pero otra responde, el resumen sale con las fichas disponibles y un aviso final de que puede faltar alguna actividad. Si todas fallan, el bot envía un aviso de servicio degradado. Ese viernes queda como confirmado, sin huellas de fichas, y no se reintenta ese día.

## Preguntas en el chat

El bot responde las preguntas de texto y las pulsaciones de los botones de ejemplo del chat de `TELEGRAM_CHAT_ID` con las actividades de una fecha y, si la pregunta la nombra o dice «mi zona», de una zona. Lee los mensajes y las pulsaciones por long polling y no guarda nada: ni la pregunta, ni la zona, ni la fecha, ni el chat. Ignora sin responder los mensajes y las pulsaciones de cualquier otro chat.

**Fechas.** El bot calcula la fecha a partir del día en que llega la pregunta. Un número N va en cifra o en letra, de «uno» a «treinta», y «un par de» vale 2. Las formas admitidas son estas:

- **Relativas:** «hoy», «mañana» y «pasado mañana»; «en N días» o «dentro de N días» (hoy + N, con N de 1 a 60); «en una semana», «en N semanas» o «dentro de N semanas» (hoy + 7·N, con N de 1 a 8); «los próximos días» (de hoy a hoy + 6), y «los próximos N días» o «en los próximos N días» (de hoy a hoy + N − 1, con N de 1 a 60).
- **Partes del día:** «esta mañana», «esta tarde» y «esta noche» son hoy; «mañana por la mañana», «mañana por la tarde» y «mañana por la noche» son mañana. La parte del día no filtra por hora, y «por la mañana» o «de la mañana» no son fecha.
- **Días de la semana:** «sábado» o «el sábado» es su próxima aparición, hoy incluido. «próximo sábado», «el sábado próximo» y «el sábado que viene» no cuentan hoy: preguntado un sábado, son el de la semana siguiente. «este sábado» incluye hoy y, si ese día de esta semana ya pasó, es una fecha pasada.
- **Fines de semana:** «finde», «este finde», «fin de semana» y «este fin de semana», con o sin «el», son el sábado y el domingo de esta semana o, si ya es sábado o domingo, lo que queda de ese fin de semana. «el próximo finde», «el finde que viene», «el próximo fin de semana» y «el fin de semana que viene» son el de esta semana de lunes a viernes y el de la semana siguiente en sábado y domingo.
- **Semanas:** «esta semana» va de hoy al domingo. «la semana que viene», «la próxima semana» y «la semana próxima» van del lunes al domingo de la semana siguiente.
- **Fechas con mes:** «15 de diciembre», «el 15 de diciembre» o «el día 15 de diciembre», con «de AAAA» opcional, y las fechas `d/m`, `d/m/aa` o `d/m/aaaa`. Sin año, la fecha es del año en curso o, si ya ha pasado, del siguiente. «el 15», «el día 15» o «día 15» son la próxima aparición de ese día del mes, hoy incluido: si ya pasó este mes o el mes no lo tiene, el primer mes siguiente que lo tenga.
- **Rangos:** «del 20 al 22 de diciembre», «del 28 de diciembre al 3 de enero» o «del 20/12 al 22/12», con «de AAAA» opcional, incluyen las dos fechas. Sin año, el rango cae en el año en curso si su final no ha pasado y, si no, en el siguiente; un rango que cruza el año termina en el siguiente. Si el inicio ya pasó y el final no, empieza hoy.
- **Meses:** «este mes» va de hoy al último día del mes. «el mes que viene», «el próximo mes» y «el mes próximo» son el mes siguiente completo. Un nombre de mes, con o sin «en» y con «de AAAA» opcional, es ese mes en su próxima aparición; si es el mes en curso, de hoy a su último día. «setiembre» vale como «septiembre».

Una cifra solo es fecha en esas formas: «niños de 3 años» o «a las 5» no aportan fecha. «ayer», «anteayer» o «antes de ayer», un N fuera de sus límites, una pregunta sin fecha, varias fechas distintas, una fecha imposible («31 de febrero»), un rango con el final antes del inicio o una fecha pasada hacen que el bot pida una fecha concreta, sin consultar la agenda.

**Zonas.** Reconoce los distritos y barrios de [`config/areas.yml`](CONFIGURATION.md#mapa-de-zonas) como palabras completas, sin distinguir mayúsculas ni tildes, y prefiere el nombre más largo. Una zona del mapa vale en cualquier posición de la pregunta, también tras «por», «cerca de», «alrededor de», «por la zona de», «en el barrio de» o «en el distrito de». El mapa es parcial: solo trae los distritos comprobados, así que otro distrito de Madrid cuenta como una zona que el mapa no conoce. Un barrio busca en su distrito. Sin zona, busca en todas. El bot pide aclarar la zona, sin consultar la agenda, si el nombre lleva a varios distritos o si la pregunta no nombra ninguna zona del mapa y tras «en», «cerca de», «alrededor de», «zona de», «barrio de» o «distrito de», con o sin artículo, viene una palabra que el mapa no conoce. No la piden un número, el comienzo de una fecha («en dos días», «en enero») ni las palabras de lugar o de modo que el dominio declara como no zona (`_NON_AREA_WORDS` en `domain/interpret_activity_question.py`), como «en familia», «en metro», «en inglés» o «en directo». «por» solo no anuncia zona: «por la tarde», «por favor» o «por Navidad» no piden aclararla, y una zona que el mapa no conoce tras «por» solo («por Chamartín») no se detecta. Tras «por la zona de» sí se detecta, porque lleva «zona de». Un fallo de zona se avisa antes que uno de fecha.

**Mi zona.** «mi zona» y «mi barrio» buscan en la zona de residencia del perfil (`home_area`, ver [Perfil](CONFIGURATION.md#perfil)), también en «por mi zona», «cerca de mi zona» o «cerca de mi barrio». Si esa zona es un distrito o barrio del mapa, busca en su distrito; si el mapa no la conoce, busca con el nombre tal como figura en el perfil. Si el perfil no tiene zona de residencia, el bot pide nombrar un distrito o barrio. Si la zona del perfil lleva a varios distritos, o la pregunta nombra además una zona de otro distrito, el bot pide aclarar la zona. En estos casos no consulta la agenda.

**Interpretación con Groq.** Con Groq activado ([variables](CONFIGURATION.md#variables-de-entorno)), el intérprete local actúa primero y, si resuelve la pregunta, Groq no interviene. Si pide aclarar la zona o la fecha, el bot pasa la pregunta a Groq. Si pide nombrar un distrito porque el perfil no tiene zona de residencia, no la pasa: Groq no puede aportar ese dato. Groq recibe unas instrucciones fijas y el texto de la pregunta sin espacios exteriores, de hasta 300 caracteres. No recibe el perfil (zona de residencia, zonas cercanas ni franja de edad), el nombre, el chat, la fecha de hoy ni identificadores. Devuelve un JSON con un esquema cerrado de dos campos, `area` y `date_phrase`, que Python valida con las reglas de zonas y fechas de arriba:

- `area` vacío, o sin lugar (solo artículos, fórmulas de zona o palabras que no son zona, como «familia»), busca en todas las zonas, y «mi zona» o «mi barrio» usa la zona de residencia del perfil como en una pregunta escrita. Otra zona solo vale si aparece con esas mismas palabras en la pregunta y el mapa la reconoce («cerca de Sanchinarro» busca en Hortaleza). Si no aparece, el mapa no la conoce o lleva a varios distritos, el bot pide aclarar la zona.
- `date_phrase` se calcula con las mismas formas de fecha que una pregunta escrita («pasado mañana», «del 20 al 22 de diciembre»). Vacío, con una expresión no admitida, con varias fechas o con una fecha pasada, el bot pide una fecha concreta.

Groq no fija el distrito ni la fecha: los calcula Python a partir de los dos campos, y un fallo de zona se avisa antes que uno de fecha. Toda respuesta construida con los campos de Groq, también una petición de aclaración, termina con una línea fija que avisa de que la pregunta se interpretó con un modelo de IA. Si Groq falla (red, tiempo de espera, cuota agotada, clave rechazada, otra respuesta HTTP distinta de 200, respuesta con otra forma o pregunta demasiado larga, de más de 300 caracteres), el bot envía la aclaración del intérprete local, sin esa línea y sin escribir nada en la salida de error.

**Respuestas.** La respuesta lleva un título con la fecha o el intervalo y las fichas ordenadas y filtradas por edad como en el resumen semanal, hasta el límite de 4096 caracteres de Telegram. Si ninguna ficha coincide, si la agenda está vacía o si ninguna agenda responde, el bot envía un mensaje distinto para cada caso; si falla solo una agenda, añade el aviso de que puede faltar alguna actividad. Los textos fijos de las respuestas no repiten la pregunta, la zona ni la franja de edad.

**Ayuda y límites.** Un mensaje que empieza por `/` recibe la ayuda con las formas de fecha admitidas, agrupadas en relativas, días de la semana, fines de semana, semanas, fechas con mes, rangos y meses, las preguntas de ejemplo y un botón por cada una. Pulsar un botón equivale a escribir su pregunta: el bot confirma la pulsación a Telegram y responde igual que a la pregunta escrita. Solo atiende las pulsaciones del chat autorizado, cuentan en el mismo límite de ritmo que los mensajes y, si la clave del botón no está en el catálogo de ejemplos, el bot envía la ayuda. Un mensaje sin texto recibe el aviso de que solo entiende texto. Una pregunta de más de 300 caracteres, sin contar los espacios exteriores, recibe el aviso de que es demasiado larga. Se atienden como mucho 5 mensajes o pulsaciones por minuto: el primero que excede el límite recibe un aviso y los siguientes se ignoran hasta que la ventana de un minuto deja sitio.

**Arranque y fallos.** Al arrancar, el bot descarta los mensajes que llegaron mientras estaba parado y solo responde los nuevos. Si Telegram no responde, pide esperar o devuelve otro error que no sea el rechazo del token, el bot reintenta con esperas que empiezan en 1 s y se duplican hasta 60 s, o la indicada en `retry_after` con el mismo tope. Si una respuesta no se puede entregar, el bot la descarta y sigue con el mensaje siguiente.

## Códigos de salida

**Códigos de salida.** `0` es una salida normal, incluido el arranque local sin Telegram y la parada con Ctrl+C. `1` indica un fallo del registro de envíos o un fallo inesperado del proceso; en este caso el mensaje es fijo y no lleva la causa. `2` indica una configuración incompleta o inválida, o que Telegram rechaza el token al leer los mensajes. Si falla una variable de entorno, el mensaje nombra la variable y no muestra su valor; si Telegram rechaza el token, el mensaje nombra `TELEGRAM_BOT_TOKEN` sin su valor. Si el perfil privado o el mapa de zonas son inválidos, también sale con `2` y muestra el mensaje fijo del error de dominio.

## Consulta de actividades

La aplicación consulta la agenda municipal bajo demanda mediante el caso de uso `find_cultural_activities(MadridActivitySource())`. Cada ficha normalizada conserva la procedencia y el enlace municipal. Las fuentes se combinan con `CombinedActivitySource`, que tolera que alguna falle y cuenta las caídas en `failed_source_count`. Los datos proceden del [recurso JSON de la agenda cultural](https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100/resource/206974-0-agenda-eventos-culturales-100-json) y del [de las bibliotecas municipales](https://datos.madrid.es/dataset/206717-0-agenda-eventos-bibliotecas), ambos publicados bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La llamada admite filtros opcionales, por ejemplo `find_cultural_activities(MadridActivitySource(), ActivitySearchFilters(areas=("Hortaleza",), prefer_free=True))`. Por defecto, la selección usa la fecha local de Madrid para excluir actividades caducadas. `reference_date` permite fijar esa fecha en las pruebas.

El resultado indica con `agenda_was_empty` si la agenda estaba vacía. El valor es `True` cuando la fuente devuelve cero fichas y cero descartes de normalización. Si la agenda contiene fichas válidas pero ninguna coincide con la búsqueda, el valor es `False` aunque el contador de descartes sea cero.

La agenda confirma el distrito, la fecha, la hora cuando consta y la gratuidad. El filtro de edad exige al menos un límite de edad compatible. En el resumen semanal y en las respuestas del chat, la franja `child_ages` del perfil descarta las fichas cuya edad detectada no se solapa con ella y las de edad «sin detectar»; sin `child_ages`, no se filtra por edad. El filtro de presupuesto exige un precio verificable o gratuidad confirmada. La agenda municipal actual deja sin confirmar la edad recomendada y el importe de las actividades de pago. En el resumen, la edad se detecta del texto de la ficha cuando lo dice y, si no, sale «sin detectar».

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
