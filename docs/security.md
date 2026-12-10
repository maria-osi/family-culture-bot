<!-- setup-compliance sha256=eb3b4516dd90d5f5a59d8e25840baed979a22213f2edcfd5041deb8d19812c27 -->
# Threat model

Fecha: 2026-12-04.

El modelo de amenazas describe los componentes y las mitigaciones previstos para el bot.

## Activos

| Activo | Ubicación actual o prevista | Por qué importa |
| --- | --- | --- |
| Nombre de la única persona adulta del piloto | Archivo privado `config/profiles.yml`, excluido de Git | Distingue el perfil local. |
| Datos técnicos de Telegram | En tránsito y en memoria durante la operación del bot | Permiten verificar el chat privado y entregar la respuesta. |
| Token de Telegram y claves de Groq | Variables de entorno fuera de Git. El token viaja en la ruta de la petición a Telegram. | Permiten operar servicios externos y consumir sus cuotas. |
| Registro local de envíos | Fichero SQLite con permisos de propietario, ubicado por `DELIVERY_LOG_PATH` y fuera de Git | Evita repetir envíos. Su pérdida o manipulación provoca duplicados u omisiones. Contiene fechas de viernes y huellas de fichas. |
| Catálogo normalizado de actividades | Memoria, almacenamiento y cachés del bot | Alimenta filtros, ranking y respuestas. |
| Reglas de búsqueda y ranking | `config/search_policy.yml` | Evitan recomendaciones caducadas, duplicadas o no verificables. |
| Código, dependencias y despliegue | Repositorio y alojamiento por elegir | Controlan el tratamiento y la disponibilidad del sistema. |

Fuente: README.md; docs/ROADMAP.md; docs/CONSTITUTION.md, sección «Principios»; config/search_policy.yml

## Actores

| Actor | Acceso previsto | Motivación |
| --- | --- | --- |
| Titular del piloto | Su chat privado y su perfil local | Recibir recomendaciones y gestionar el nombre guardado. |
| Persona responsable del proyecto | Repositorio, configuración, despliegue y base de datos | Operar y mantener el servicio. |
| Telegram, Groq y proveedor de alojamiento | Datos mínimos necesarios para prestar cada servicio | Ejecutar sus servicios contratados. |
| Atacante externo o usuario abusivo | Entradas del bot, enlaces y endpoints expuestos | Robar datos o credenciales, manipular respuestas o agotar recursos. |
| Fuente externa comprometida | Contenido que el bot recopila | Introducir datos falsos o instrucciones maliciosas. |

Fuente: README.md; docs/CONSTITUTION.md, sección «Datos personales»; entrevista (2026-12-04)

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones desde mensajes o páginas recopiladas | Prompts, reglas y respuestas | Tratar todo contenido externo como datos, separar instrucciones del sistema, usar esquemas de salida y validar cada campo antes de mostrarlo. |
| T-02 | Fuga de datos por las respuestas o solicitudes | Nombre, perfil y mensajes | Responder al único chat privado autorizado. Limitar el contenido enviado a Groq a una frase reconstruida con zona pública y fecha admitidas o a hechos públicos autorizados. Excluir el nombre, el mensaje original, los identificadores de Telegram y los secretos del contenido enviado. |
| T-03 | Envenenamiento de datos | Catálogo de actividades | Priorizar fuentes oficiales, conservar procedencia, validar fechas y enlaces, deduplicar y poner en cuarentena fuentes anómalas. |
| T-04 | Filtración de tokens o claves | Credenciales externas | Variables de entorno, exclusión de Git, rotación, permisos mínimos y escaneo de secretos. |
| T-05 | Acceso no autorizado al perfil | YAML privado y copias si existen | Autorización del único chat privado, cifrado en tránsito y en reposo, acceso operativo mínimo y pruebas de aislamiento. |
| T-06 | Registros o errores con datos personales | Registros del servicio | Redacción estructurada y pruebas para excluir nombres, mensajes, identificadores y secretos. |
| T-07 | Enlaces maliciosos o suplantación de fuentes | Personas usuarias | Lista de dominios fiables, validación de URL y etiqueta visible de la fuente antes de entregar el enlace. |
| T-08 | Abuso, denegación de servicio o gasto de cuotas | Telegram, Groq y alojamiento | Límites por chat, colas, tiempos de espera, reintentos acotados (3 intentos por envío y un reintento cada 30 minutos el mismo viernes), caché, presupuestos y degradación sin generación de IA. |
| T-09 | Dependencia comprometida o despliegue alterado | Código y servicio | Versiones fijadas, revisión de dependencias, CI, despliegues reproducibles y acceso restringido. |
| T-10 | Pérdida, corrupción o reaparición de un nombre retirado | YAML privado y copias si existen | Si se hacen copias, cifrarlas, restringir el acceso, aplicar la retirada a las copias y comprobar que la restauración no repone nombres retirados. |
| T-11 | Fuga del token por errores, registros o trazas, incluida la ruta de la petición a Telegram | Token de Telegram | El adaptador traduce los fallos a errores propios sin token, sin identificador de chat, sin texto del resumen y sin la causa original. Los mensajes de configuración nombran la variable y no su valor, y un perfil privado inválido sale con código 2 con el mensaje fijo del error de dominio. Pruebas con un token ficticio comprueban su ausencia. |
| T-12 | Manipulación, pérdida o lectura del fichero del registro | Registro local de envíos | Permisos solo para el propietario, exclusión de Git y contenido mínimo (fechas y huellas). Un fallo del registro detiene el envío con un error sin datos. El registro puede suprimirse borrando el fichero y el bot lo recrea vacío. |

Fuente: README.md; config/search_policy.yml; docs/ROADMAP.md; docs/CONSTITUTION.md; entrevista (2026-12-04)

## Riesgo residual

Persisten los riesgos de datos externos incorrectos, cambios posteriores en las actividades, respuestas inesperadas del modelo, indisponibilidad de terceros y ataques desconocidos. La persona responsable del proyecto debe revisarlos antes del despliegue y después de incidentes o cambios de arquitectura.

Queda un riesgo residual de duplicado: si Telegram acepta el mensaje y el bot no llega a registrarlo, o si se pierde el registro, el siguiente intento puede repetir un envío o fichas ya enviadas. Se acepta porque una repetición ocasional cuesta menos que una omisión.

Para el piloto, la [DPIA](dpia.md#piloto-personal) define las comprobaciones pendientes de acceso, alojamiento y condiciones de terceros antes del uso real. Groq empieza con ejemplos sintéticos. Queda por concretar el procedimiento de incidentes y los límites operativos antes del primer despliegue.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
