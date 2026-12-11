<!-- setup-compliance sha256=eb3b4516dd90d5f5a59d8e25840baed979a22213f2edcfd5041deb8d19812c27 -->
# Threat model

Fecha: 2026-12-04.

El modelo de amenazas describe los componentes y las mitigaciones previstos para el bot.

## Activos

| Activo | Ubicación actual o prevista | Por qué importa |
| --- | --- | --- |
| Perfil de la única persona adulta del piloto: nombre para mostrar y, de forma opcional, zona de residencia, franja de edad de un menor y preferencias | Archivo privado `config/profiles.yml`, excluido de Git. El bot conserva el nombre y, solo en memoria, la zona de residencia y las cercanas para ordenar el resumen y las respuestas del chat, la zona de residencia para acotar la búsqueda cuando la pregunta dice «mi zona» o «mi barrio», y la franja de edad para filtrarlos; descarta el resto tras validarlo | Distingue el perfil local. Zona y franja de edad son datos de un menor y de su domicilio aproximado: no se escriben en registros, errores ni mensajes ni salen a terceros. |
| Datos técnicos de Telegram, preguntas del chat y pulsaciones de botones | En tránsito y en memoria durante la operación del bot; cada pregunta o pulsación se descarta al responder. Con Groq activado, una pregunta que el intérprete local no resuelve viaja también a Groq por HTTPS | Permiten verificar el chat privado, interpretar la pregunta y entregar la respuesta. |
| Token de Telegram y clave de Groq | Variables de entorno fuera de Git, cargadas desde el fichero de entorno del servicio. El token viaja en la ruta de la petición a Telegram; la clave de Groq, solo en la cabecera `Authorization` de la petición HTTPS a `api.groq.com`. | Permiten operar servicios externos y consumir sus cuotas. |
| Registro local de envíos | Fichero SQLite con permisos de propietario, ubicado por `DELIVERY_LOG_PATH` y fuera de Git | Evita repetir envíos. Su pérdida o manipulación provoca duplicados u omisiones. Contiene fechas de viernes y huellas de fichas. |
| Catálogo normalizado de actividades | Memoria, almacenamiento y cachés del bot | Alimenta filtros, ranking y respuestas. |
| Reglas de búsqueda y ranking | `config/search_policy.yml` | Evitan recomendaciones caducadas, duplicadas o no verificables. |
| Fichero de entorno del servicio | Fuera del repositorio, con modo `600` (por defecto en `~/Library/Application Support/family-culture-bot/`) | Contiene el token, el chat y, si se usa, la clave de Groq. Solo lo leen `run-bot.sh`, que lo carga en el entorno del proceso, y `check-secrets.sh`, que busca sus valores en el repositorio y los registros sin imprimirlos. |
| Registros del servicio | `~/Library/Logs/family-culture-bot/`, directorio con modo `700`, conservación propuesta de 56 días y purga manual | Solo los fallos de arranque, de configuración y del proceso que el bot escribe con mensajes fijos en la salida de error (no tiene logging propio) y los avisos de `run-bot.sh`. Sirven para detectar incidentes y no deben contener datos personales. |
| Código, dependencias y despliegue | Repositorio y servicio `launchd` en el Mac de la persona titular | Controlan el tratamiento y la disponibilidad del sistema. |

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; docs/CONSTITUTION.md, sección «Principios»; config/search_policy.yml

## Actores

| Actor | Acceso previsto | Motivación |
| --- | --- | --- |
| Titular del piloto | Su chat privado y su perfil local | Recibir recomendaciones y gestionar el contenido de su perfil. |
| Persona responsable del proyecto | Repositorio, configuración, despliegue y base de datos | Operar y mantener el servicio. |
| Telegram, Groq y proveedor de alojamiento | Datos mínimos necesarios para prestar cada servicio. Groq, servicio externo de IA que su acuerdo de tratamiento de datos sitúa como encargado o subencargado ([DPIA](dpia.md#condiciones-de-groq-revisadas)), recibe solo la pregunta cuando el intérprete local pide aclarar | Ejecutar sus servicios contratados. |
| Atacante externo o usuario abusivo | Entradas del bot, enlaces y endpoints expuestos | Robar datos o credenciales, manipular respuestas o agotar recursos. |
| Fuente externa comprometida | Contenido que el bot recopila | Introducir datos falsos o instrucciones maliciosas. |

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/CONSTITUTION.md, sección «Datos personales»; entrevista

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones desde mensajes o páginas recopiladas | Prompts, reglas y respuestas | Tratar todo contenido externo como datos, separar instrucciones del sistema, usar esquemas de salida y validar cada campo antes de mostrarlo. Las preguntas del chat se interpretan primero con reglas locales, sin modelo. Con Groq activado, la pregunta va como mensaje de usuario, separada de las instrucciones fijas; Groq devuelve un esquema JSON cerrado y Python valida cada campo: una zona solo vale si aparece en la pregunta y el mapa la reconoce, y la fecha se calcula con las formas admitidas. Las respuestas son textos fijos y fichas de la agenda que no repiten la pregunta. Las pulsaciones de botones también son entrada no confiable: su dato solo se busca como clave en el catálogo cerrado de preguntas de ejemplo, y una clave desconocida recibe la ayuda. |
| T-02 | Fuga de datos por las respuestas o solicitudes | Nombre, perfil y mensajes | Responder al único chat privado autorizado: los mensajes y las pulsaciones de botones de cualquier otro chat se ignoran sin respuesta. Limitar lo que sale a Groq a la pregunta original, de hasta 300 caracteres, solo cuando el intérprete local pide aclarar la zona o la fecha y Groq está activado. La petición lleva una lista blanca de claves (modelo, mensajes, formato de respuesta y temperatura) y excluye el nombre, el perfil (zona de residencia, zonas cercanas y franja de edad), la fecha de hoy, los identificadores de Telegram y los secretos. En Groq, los datos se conservan en Estados Unidos y las entradas y salidas pueden quedar registradas hasta 30 días para depurar o investigar abusos, salvo con Zero Data Retention; la [DPIA](dpia.md#condiciones-de-groq-revisadas) recoge las condiciones revisadas el 2026-12-11 y lo que queda pendiente. |
| T-03 | Envenenamiento de datos | Catálogo de actividades | Priorizar fuentes oficiales, conservar procedencia, validar fechas y enlaces, deduplicar y poner en cuarentena fuentes anómalas. |
| T-04 | Filtración de tokens o claves | Credenciales externas | Variables de entorno, exclusión de Git, rotación, permisos mínimos y escaneo de secretos. El plist no lleva variables de entorno, `run-bot.sh` se niega a usar un fichero de entorno sin modo `600` y `check-secrets.sh` busca el token, el chat y `GROQ_API_KEY` en el repositorio y en los registros sin imprimir valores. |
| T-05 | Acceso no autorizado al perfil, que puede contener zona y franja de edad de un menor | YAML privado y copias si existen | Autorización del único chat privado, cifrado en tránsito y en reposo, acceso operativo mínimo y pruebas de aislamiento. |
| T-06 | Registros o errores con datos personales | Registros del servicio | Redacción estructurada y pruebas para excluir nombres, valores del perfil (zona y franja de edad), mensajes, identificadores y secretos. El mensaje de validación del perfil es fijo y no contiene valores ni nombres de clave. Ni las preguntas ni las pulsaciones de botones se registran. La salida de error no lleva preguntas del chat: los fallos del mapa de zonas, el rechazo del token y los fallos inesperados se escriben con mensajes fijos, sin la causa. Un fallo de Groq no escribe nada en la salida de error, y el error del adaptador lleva un mensaje fijo sin la clave, la pregunta, los campos de Groq ni el cuerpo de la respuesta. Los registros del servicio están en un directorio con modo `700`, se conservan 56 días y se purgan a mano, y `check-secrets.sh` los revisa. |
| T-07 | Enlaces maliciosos o suplantación de fuentes | Personas usuarias | Lista de dominios fiables, validación de URL antes de entregar el enlace. La etiqueta visible es genérica («Más información») y oculta el destino, que es la URL municipal validada en la fuente. El adaptador solo enlaza `http` o `https` y escapa el texto variable y la URL en el HTML de Telegram. |
| T-08 | Abuso, denegación de servicio o gasto de cuotas | Telegram, Groq y alojamiento | Límites por chat, colas, tiempos de espera, reintentos acotados (3 intentos por envío y un reintento cada 30 minutos el mismo viernes), caché, presupuestos y degradación sin generación de IA. En el chat, las preguntas tienen como máximo 300 caracteres y se atienden 5 mensajes o pulsaciones de botones por minuto, con un límite común para ambos; el exceso recibe un aviso y después se ignora. La confirmación de una pulsación a Telegram se intenta una sola vez, sin reintentos. La lectura por long polling espera 30 s por petición con un tiempo de espera de red de 40 s, lee como mucho 1 MiB por respuesta y, ante un fallo, reintenta con un retroceso que empieza en 1 s y se duplica hasta 60 s, o con la espera que pida Telegram y el mismo tope. Groq: tiempo de espera de 10 s por intento, lectura de como mucho 64 KiB por respuesta y un solo reintento inmediato ante un error de red, un tiempo de espera agotado o un 5xx; una cuota agotada (429) y las demás respuestas no se reintentan, y el bot vuelve a la aclaración local. Con `launchd`, `ThrottleInterval` de 60 s limita los reinicios ante una configuración incompleta. |
| T-09 | Dependencia comprometida o despliegue alterado | Código y servicio | Versiones fijadas, revisión de dependencias, CI, despliegues reproducibles y acceso restringido. El servicio es un LaunchAgent del usuario sin privilegios añadidos y `install.sh` y `uninstall.sh` solo toleran «servicio no cargado» en `bootout`; el resto de fallos de `launchctl` detiene el script. |
| T-10 | Pérdida, corrupción o reaparición de un contenido retirado del perfil (nombre, zona o franja de edad) | YAML privado y copias si existen | Si se hacen copias, cifrarlas, restringir el acceso, aplicar la retirada a las copias y comprobar que la restauración no repone contenido retirado. |
| T-11 | Fuga del token por errores, registros o trazas, incluida la ruta de la petición a Telegram | Token de Telegram | El adaptador traduce los fallos a errores propios sin token, sin identificador de chat, sin texto del resumen y sin la causa original. La lectura de mensajes del chat también descarta la causa de sus fallos y, si Telegram rechaza el token, el mensaje nombra la variable y no su valor. Los mensajes de configuración nombran la variable y no su valor, los scripts de `deploy/launchd/` no imprimen valores ni activan trazas, y un perfil privado inválido sale con código 2 con el mensaje fijo del error de dominio. Pruebas con un token ficticio comprueban su ausencia. |
| T-12 | Manipulación, pérdida o lectura del fichero del registro | Registro local de envíos | Permisos solo para el propietario, exclusión de Git y contenido mínimo (fechas y huellas). Un fallo del registro detiene el envío con un error sin datos. El registro puede suprimirse borrando el fichero y el bot lo recrea vacío. |

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; config/search_policy.yml; docs/ROADMAP.md; docs/CONSTITUTION.md; entrevista

## Riesgo residual

Persisten los riesgos de datos externos incorrectos, cambios posteriores en las actividades, respuestas inesperadas del modelo, indisponibilidad de terceros y ataques desconocidos. La persona responsable del proyecto debe revisarlos antes del despliegue y después de incidentes o cambios de arquitectura.

Con el servicio local persisten estos riesgos: un Mac suspendido o apagado todo el viernes pierde ese envío; quien tenga acceso físico o a la sesión del Mac puede leer el fichero de entorno y los registros; y una copia de seguridad del Mac puede incluir el fichero de entorno, por lo que hay que cifrar la copia o excluir el fichero. Se mitigan con los permisos, el cifrado del disco y la [guía de operación](operations.md).

Queda un riesgo residual de duplicado: si Telegram acepta el mensaje y el bot no llega a registrarlo, o si se pierde el registro, el siguiente intento puede repetir un envío o fichas ya enviadas. Se acepta porque una repetición ocasional cuesta menos que una omisión.

Para el piloto, la [DPIA](dpia.md#piloto-personal) define las comprobaciones pendientes de acceso, alojamiento y condiciones de terceros antes del uso real. La titular encendió `GROQ_ENABLED` en el servicio real el 2026-12-11, por decisión propia y con abiertos los tres huecos de Groq (entrenamiento, metadatos y subencargados) y la decisión sobre Zero Data Retention de la [DPIA](dpia.md#condiciones-de-groq-revisadas). A Groq sale solo la pregunta original, sin perfil ni identificadores (T-02). Apagarlo es quitar `GROQ_ENABLED=true` del fichero de entorno y reiniciar el servicio ([guía de operación](operations.md#apagar-groq)). La guía de operación recoge la revisión de registros y códigos de salida; queda por concretar el procedimiento completo de incidentes y notificación antes del primer despliegue.

Fuente: entrevista

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
