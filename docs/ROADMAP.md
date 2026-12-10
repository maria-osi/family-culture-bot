# Hoja de ruta de Family Culture Bot

El primer despliegue entregará recomendaciones de actividades infantiles cada viernes por Telegram, en español, a una sola persona adulta en su chat privado en Madrid. El último hito añadirá preguntas en lenguaje natural desde el mismo chat. La tarea programada de Codex que ya hace la búsqueda semanal servirá de referencia para validar el envío de Telegram.

El alcance cubre el descubrimiento y la recomendación de actividades respaldadas por fuentes verificables. Quedan fuera el alta automática de otras familias, la compra de entradas, las reservas y las garantías de disponibilidad o idoneidad. Si la fuente omite un detalle opcional, el bot lo indica: «sin confirmar» para el precio y «sin detectar» para la edad.

## Orden de entrega

La aplicación arranca en local, carga el perfil piloto y selecciona actividades de la agenda municipal. El paso 7, el resumen semanal en Telegram, está entregado. La siguiente entrega es el paso 8. Las dependencias se refieren a los pasos de esta tabla.

| Paso | Tipo y título propuesto | Objetivo | Depende de | Criterio de aceptación |
| --- | --- | --- | --- | --- |
| 1 | `knowledge` · Capture the working weekly search behavior | Extraer de la tarea de Codex sus fuentes, filtros y formato. | — | Guardar ejemplos sintéticos y una lista de criterios para comparar ambos envíos. |
| 2 | `knowledge` · Define private pilot data handling | Concretar acceso, campos necesarios, conservación y condiciones de terceros. | 1 | Documentar las decisiones de tratamiento antes de desplegar con datos reales y definir cuándo puede activarse Groq. |
| 3 | `chore` · Bootstrap the Python application | Preparar el paquete, el punto de entrada y las comprobaciones. | — | Una copia limpia instala y arranca la aplicación. Pasan `pytest`, Ruff y `lint-imports`. |
| 4 | `feat` · Model family profiles and cultural activities | Definir el perfil, los filtros y la actividad normalizada. | 2, 3 | Cargar un perfil privado válido, rechazar configuraciones incoherentes y comprobar que el archivo real queda ignorado por Git. |
| 5 | `feat` · Search trusted Madrid activity sources | Integrar primero una agenda oficial y ampliar la cobertura según lo observado en la tarea de Codex. | 1, 4 | Cada actividad conserva su enlace y procedencia. Una agenda vacía y un fallo de consulta generan resultados distintos. |
| 6 | `feat` · Filter rank and deduplicate activities | Filtrar por fecha, zona, edad y presupuesto, deduplicar y ordenar las fichas de la agenda municipal. | 4, 5 | Las pruebas comprueban la elegibilidad con datos normalizados, la deduplicación de sesiones equivalentes y el orden estable. |
| 7 | `feat` · Send weekly recommendations in Telegram | Entregar el resumen del viernes al chat autorizado. | 2, 6 | El envío usa `Europe/Madrid`, cubre del viernes de envío al domingo siguiente (3 días inclusivos) con la fecha de celebración como criterio de elegibilidad, incluye fecha, lugar, precio y un enlace como la palabra «Más información» con hipervínculo, con la edad detectada del título y la descripción de la ficha (o «sin detectar»; ver #26), y los reintentos evitan repetir envíos confirmados. Los plazos de reintento constan en el [guía de uso](USAGE.md#reintentos-y-fallos-de-la-fuente). |
| 8 | `chore` · Deploy and validate the private bot | Operar el bot y comparar su resumen con el de Codex. | 7 | Completar dos viernes en paralelo y revisar cobertura, adecuación, enlaces y entrega. Si la comparación es satisfactoria, se podrá retirar la tarea de Codex. Estado: el servicio local y su [guía de operación](operations.md) están entregados; quedan pendientes la validación manual con envío real y los dos viernes en paralelo. |
| 9 | `feat` · Answer on-demand activity questions in Telegram | Añadir consultas en español con el mismo perfil y buscador. | 2, 8 | Una consulta de zona y fecha devuelve actividades verificables, solicita aclaración cuando hay ambigüedad y distingue entre una búsqueda sin coincidencias y un fallo de las fuentes. El flujo tiene una alternativa cuando Groq no está disponible. |

## Cómo funcionará el bot

**Telegram Bot API.** El bot será una aplicación Python en ejecución. Para el piloto usará `getUpdates` con long polling para recibir mensajes y `sendMessage` para responder o enviar el resumen al chat privado autorizado. Solo requiere conexiones salientes. El programador activa el envío de los viernes a la hora configurable de Madrid con `WEEKLY_SEND_TIME` (por defecto 09:00). Si el bot arranca un viernes después de esa hora sin envío confirmado, envía en el arranque. [Referencia de Telegram Bot API](https://core.telegram.org/bots/api).

**Fuentes de actividades.** El adaptador municipal consulta la agenda bajo demanda y devuelve fichas normalizadas con procedencia y enlace. Si la agenda está vacía, devuelve cero fichas y cero descartes. Si solo algunas entradas son inválidas, devuelve las fichas válidas y el número de descartes. Un fallo de acceso, una respuesta inválida o el descarte de todas las entradas generan un error técnico. La aplicación conserva el contador de descartes del adaptador y aplica los criterios disponibles de la [política de búsqueda](../config/search_policy.yml). Desde la ampliación de cobertura, la aplicación combina la agenda cultural y la de las bibliotecas municipales: si una fuente falla y otra responde, devuelve las fichas disponibles y cuenta las caídas para que el resumen avise; si fallan todas, es un fallo de fuente. Las fichas repetidas entre fuentes se deduplican por sesión (título, lugar, zona, fecha y hora).

**Estado local.** En el piloto, `config/profiles.yml` puede contener zona de residencia, franja de edad y preferencias, pero el bot conserva el nombre de su titular y, solo en memoria, la zona de residencia y las cercanas para ordenar el resumen y la franja de edad para filtrarlo. Los filtros de consulta se usan durante la sesión. La deduplicación del catálogo se basa en los datos públicos de las actividades. Como excepción acotada, el bot conserva un registro local de envíos confirmados con la fecha del viernes y una huella por ficha, durante 56 días, para no repetir envíos ni fichas. No guarda el nombre, el chat ni el texto: el bot no guarda el chat en el registro, aunque el identificador sigue en el adaptador y en el entorno mientras el proceso vive. Se suprime borrando el fichero, cuya ruta fija `DELIVERY_LOG_PATH`.

### Una pregunta en el chat

1. La persona escribe «¿Hay algo en Valdebebas este jueves?». Telegram entrega el mensaje al bot. El bot comprueba el tipo de chat, su autorización y el formato de la entrada.
2. El intérprete extrae la zona `Valdebebas` y la expresión temporal `este jueves`. Python las valida, resuelve el día en `Europe/Madrid` y pide una fecha concreta si la expresión es ambigua. Los filtros aportados en la consulta valen para esa búsqueda.
3. El buscador consulta las agendas configuradas y normaliza los resultados. El dominio descarta actividades no elegibles, elimina duplicados y ordena las coincidencias.
4. El bot prepara una respuesta en español con los datos verificados de cada actividad, incluida la fecha concreta y el enlace. Si hace una segunda llamada a Groq, la usa para redactar una introducción breve a partir de hechos autorizados. Python inserta las fichas y los enlaces. Telegram entrega el mensaje en el mismo chat.

### Dónde interviene Groq

Groq es el servicio que ejecuta el modelo de texto. La aplicación Python lo llamará por HTTPS desde un adaptador en la [capa de infraestructura](ARCHITECTURE.md). Usará Chat Completions, compatible con la API de OpenAI, mediante `POST https://api.groq.com/openai/v1/chat/completions`. La aplicación manejará la lógica de conversación y la búsqueda, y el modelo tendrá un contrato limitado a interpretar la consulta y, opcionalmente, redactar una introducción. [Compatibilidad de la API de Groq](https://console.groq.com/docs/openai).

La primera opción será `openai/gpt-oss-20b`, configurable mediante `GROQ_MODEL`. Se evaluará con preguntas ficticias en español. Está disponible en Groq y admite Structured Outputs en modo estricto. Para extraer filtros se le pedirá JSON con un esquema cerrado para campos como `area` y `date_phrase`. La aplicación también validará su significado contra las zonas y fechas admitidas. [Ficha del modelo](https://console.groq.com/docs/model/openai/gpt-oss-20b) y [salidas estructuradas](https://console.groq.com/docs/structured-outputs).

El resumen semanal funcionará con plantillas desde su primera versión. Si Groq no puede interpretar una pregunta, el bot aplicará reglas locales a expresiones sencillas o pedirá zona y fecha explícitas. Si falla la redacción opcional, enviará el texto de plantilla con las fichas verificadas.

## Configuración privada y terceros

- `config/profiles.yml` está excluido de Git. La clave del perfil es libre (`pilot` es solo un ejemplo) y `display_name` es el único campo obligatorio; el nombre es el único dato que el bot conserva y los demás campos se validan y se descartan. La autorización del chat se gestiona fuera del perfil y de Git.
- `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `WEEKLY_SEND_TIME` y `DELIVERY_LOG_PATH` se cargan desde el entorno. En desarrollo pueden configurarse en `.env`, que está excluido de Git. El despliegue local con `launchd` carga esas variables desde un fichero de entorno con modo `600` fuera del repositorio, sin copiarlas al plist ni a los argumentos del proceso ([guía de operación](operations.md)).
- Para interpretar una consulta con Groq, Python reconstruirá la frase con la zona pública y fecha admitidas. Si no puede hacerlo, pedirá una reformulación o usará el intérprete local. Para redactar, enviará solo hechos autorizados de actividades públicas. La selección y verificación de fuentes se hacen en Python.
- La prueba inicial de Groq usa ejemplos sintéticos. Antes del uso real se comprobarán las condiciones de Telegram, Groq y el alojamiento según la [política del piloto](dpia.md#piloto-personal) y el [modelo de riesgos](security.md). [Controles de datos de Groq](https://console.groq.com/docs/your-data).
