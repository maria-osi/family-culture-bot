# Configuración

Perfil privado, mapa de zonas, variables de entorno y registro local de envíos. El arranque está en el [README](../README.md#arranque) y la operación del servicio, en la [guía de operación](operations.md).

## Perfil

`config/profiles.yml` es un fichero privado que Git ignora. Admite exactamente un perfil bajo `profiles`, con cualquier nombre de clave que sea un texto con contenido, y la estructura de [`config/profiles.example.yml`](../config/profiles.example.yml). Solo `display_name` es obligatorio: debe ser un texto con contenido y la carga recorta los espacios exteriores. El perfil no lleva apellidos ni identificadores directos; como mucho, un nombre de pila que la persona titular decide incluir. El formato mínimo con solo `display_name` sigue siendo válido.

El resto de campos son opcionales y se validan solo en forma y tipo. Una clave desconocida o un tipo inválido se rechazan con salida 2 y un mensaje fijo sin valores del perfil. La finalidad prevista de cada campo es la siguiente:

- `home_area` y `nearby_areas` (zona de residencia y zonas cercanas): ordenar por cercanía el resumen y las respuestas del chat. Deben ser distritos, porque la agenda municipal solo entrega el distrito de cada ficha y la comparación es por nombre (sin distinguir mayúsculas ni espacios sobrantes), como en el perfil de ejemplo (`Centro`, `Retiro`, `Arganzuela`). Una zona que no sea un distrito no coincide con ninguna ficha. Además, `home_area` acota la búsqueda de una pregunta del chat que dice «mi zona» o «mi barrio» (ver [Preguntas en el chat](USAGE.md#preguntas-en-el-chat)); sin `home_area`, el bot pide nombrar un distrito o barrio.
- `city` y `search_radius_km`: filtrar actividades por zona. Hoy no tienen efecto.
- `child_ages` (franja de edad): filtrar por edad el resumen semanal y las respuestas del chat. Escribe una franja como `3-5` (o un entero) y no incluyas el nombre del menor ni su fecha de nacimiento. Una ficha entra si su edad detectada se solapa con alguna franja (por ejemplo, «a partir de 3 años», «de 2 a 6 años» o «4 años» entran con `3-5`; «de 6 a 12 años», «a partir de 14 años» y «sin detectar» no). Sin `child_ages` o con una lista vacía, el resumen no filtra por edad.
- `locale`, `lookahead_days`, `budget`, `interests`, `delivery` y `filters`: preferencias de selección y entrega.

Hoy el bot usa `display_name`, `home_area`, `nearby_areas` y `child_ages`; valida y descarta el resto. El resumen ordena las fichas por fecha de celebración y, dentro de cada fecha, en tres niveles: primero las del distrito de residencia («En tu zona»), después las de los distritos cercanos («Zonas cercanas») y al final el resto («Más lejos»), que conserva el orden de relevancia previo. El mensaje separa cada fecha y nivel con ese título genérico; un perfil sin zonas no lleva títulos. Si una zona figura en ambas listas, cuenta como residencia. Una ficha sin distrito reconocible va al último nivel; un perfil sin zonas ordena solo por fecha. La ordenación no excluye fichas: si el límite de 4096 caracteres obliga a cortar, queda fuera lo del final del orden, es decir, lo más tardío y, dentro de su fecha, lo más lejano. El filtro de edad descarta las fichas fuera de la franja y las que no tienen edad detectada; si ninguna cumple el criterio, el resumen usa el mensaje de «sin coincidencias» y no el de agenda vacía. La zona y la franja de edad se usan solo en local y en memoria: no se escriben en registros, errores ni ficheros y no se envían a Telegram, a Groq ni a las agendas. Lo único que puede salir a Groq es el texto de una pregunta del chat, en los casos que describe [Preguntas en el chat](USAGE.md#preguntas-en-el-chat). Al resumen solo llegan los títulos genéricos de nivel, nunca el nombre de un distrito ni la franja de edad. Las respuestas a las preguntas del chat aplican `child_ages`, `home_area` y `nearby_areas` igual que el resumen, y `home_area` como zona de búsqueda cuando la pregunta dice «mi zona» o «mi barrio», siempre en memoria y sin guardarlos. Los campos descartados no cambian la búsqueda ni el envío, que sigue fijado a los viernes. Los filtros de consulta se mantienen en memoria y el catálogo de actividades se gestiona por separado.

El perfil de ejemplo usa datos ficticios. Consulta la [política del piloto](dpia.md#piloto-personal) para gestionar el acceso, corregir o retirar el contenido del perfil, ver las condiciones para activar Groq y completar las comprobaciones previas al uso real. La [política de búsqueda](../config/search_policy.yml) recoge las fuentes iniciales, los campos requeridos y el orden de los criterios.

## Mapa de zonas

[`config/areas.yml`](../config/areas.yml) es el único origen de las zonas que el bot reconoce en una pregunta del chat. Está versionado y no contiene datos del perfil. Tiene una sola clave, `districts`: cada distrito es una clave y su valor es la lista de sus barrios, vacía si no tiene ninguno. El mapa versionado es parcial: solo trae los distritos comprobados, no todos los de Madrid. Una pregunta que nombra otro distrito tras «en», «cerca de», «alrededor de», «zona de», «barrio de» o «distrito de» recibe la petición de aclarar la zona; también tras «por la zona de», que lleva «zona de». Si ese distrito va en otra posición o tras «por» solo («por Chamartín»), el bot no lo detecta y busca en todas las zonas ([Zonas](USAGE.md#preguntas-en-el-chat)).

```yaml
districts:
  Hortaleza:
    - Valdebebas
  Centro: []
```

Escribe cada distrito como lo publica la agenda municipal en el distrito de cada ficha, porque la búsqueda compara con ese nombre. Cada distrito se reconoce por su nombre y por el de sus barrios, sin distinguir mayúsculas ni tildes. Para añadir un barrio, escríbelo en la lista de su distrito; para añadir un distrito, crea su clave. Un nombre que aparece en varios distritos hace que el bot pida aclarar la zona. Un fichero que falta, no se puede leer o no tiene esta estructura detiene el arranque con salida 2 y un mensaje fijo sin ruta ni valores.

## Variables de entorno

Los secretos del bot se leen de variables de entorno. Para desarrollo local, el archivo `.env` está excluido de Git. El programa no lo carga por sí mismo: exporta sus variables en la shell antes de arrancar. El servicio local de `launchd` las carga desde un fichero fuera del repositorio con modo `600`; consulta la [guía de operación](operations.md).

| Variable | Uso |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token del bot. Obligatoria para el envío semanal y las preguntas del chat. |
| `TELEGRAM_CHAT_ID` | Entero positivo con el único chat privado autorizado. Recibe el envío semanal y es el único chat cuyas preguntas responde el bot. Obligatoria. |
| `WEEKLY_SEND_TIME` | Hora del envío del viernes en `Europe/Madrid`, con formato `HH:MM`. Por defecto `09:00`. |
| `DELIVERY_LOG_PATH` | Ruta del registro local de envíos. Por defecto `data/delivery_log.db`. |
| `GROQ_ENABLED` | Opcional. Activa Groq como segundo intérprete de las preguntas del chat solo si vale `true`, sin distinguir mayúsculas ni espacios exteriores. Ausente o con otro valor (`1`, `yes`), Groq queda apagado. |
| `GROQ_API_KEY` | Opcional. Clave de la API de Groq. Vacía o ausente, Groq queda apagado aunque `GROQ_ENABLED` valga `true`. |
| `GROQ_MODEL` | Opcional. Modelo de Groq. Vacío o ausente, usa `openai/gpt-oss-20b`. |

Las variables de Groq solo se leen con Telegram configurado, en este orden: primero `GROQ_ENABLED`; si no vale `true`, el bot no lee las otras dos. Después `GROQ_API_KEY`; si está vacía, no lee `GROQ_MODEL`. En los dos casos el bot arranca con el intérprete local y ninguno detiene el arranque.

Con datos reales, `GROQ_ENABLED` solo vale `true` mientras se cumpla la premisa doméstica del piloto. La titular lo encendió el 2026-12-11 por decisión propia, con comprobaciones de Groq abiertas en la [DPIA](dpia.md#groq-en-las-preguntas-del-chat); otra familia u otro uso exigen elegir antes una base del RGPD art. 6.1. Para apagarlo, sigue la [guía de operación](operations.md#apagar-groq).

**Registro de envíos.** Tras cada envío que Telegram confirma, el bot guarda en un fichero SQLite la fecha del viernes y una huella por ficha enviada. Así no repite un envío ni fichas ya enviadas. No guarda el nombre, el chat, el texto ni el token. Conserva los datos 56 días, el tiempo que cubre el horizonte de la agenda municipal, y en cada ejecución borra físicamente los caducados. El fichero tiene permisos solo para su propietario y Git ignora la ruta por defecto, `data/`. Para suprimirlo, bórralo: el bot lo recrea vacío.
