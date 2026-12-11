<!-- setup-compliance sha256=dbbbeff912d18435f6fb8148dab0c14802ff58c15c963d60502866b1875eabad -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-04.

## Datos del proyecto

Estos datos describen el alcance general. El apartado siguiente define el piloto personal.

- **Rol en el tratamiento:** responsable.
- **Interesados:** personas adultas usuarias y sus hijos, incluidos menores de 14 años.
- **Categorías especiales:** no se solicitan ni almacenan categorías especiales del artículo 9 del RGPD.
- **Estado de la DPIA:** pendiente.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## Piloto personal

Una sola persona adulta operará el bot para sí misma en su chat privado de Telegram. El perfil privado puede contener, además del nombre para mostrar, la zona de residencia y zonas cercanas, la franja de edad de un menor y preferencias de selección y entrega. No lleva apellidos ni identificadores directos; como mucho, un nombre de pila que la persona titular decide incluir. La edad se escribe como franja, sin nombre del menor ni fecha de nacimiento. El piloto excluye el alta de otras familias y el historial de consultas. Hoy el bot usa el nombre y, en memoria durante la ejecución, la zona de residencia y las zonas cercanas para ordenar el resumen y las respuestas del chat, la zona de residencia para acotar la búsqueda de una pregunta con «mi zona» o «mi barrio», y la franja de edad para filtrarlos; valida el resto de campos y lo descarta. Como excepción acotada, conserva un registro local mínimo de los envíos confirmados para no repetir fichas.

| Dato y origen | Finalidad y destino | Acceso, conservación y eliminación |
| --- | --- | --- |
| Nombre para mostrar introducido por su titular | Distinguir su perfil en `config/profiles.yml`, excluido de Git. Es el único campo del perfil que el bot conserva y usa. | Su titular lo consulta y corrige. Se conserva mientras use el piloto y se retira al terminar la prueba, dejar de usarlo o decidir borrarlo. |
| Zona de residencia y zonas cercanas (`city`, `home_area`, `nearby_areas`, `search_radius_km`) | Finalidad: ordenar el resumen semanal y las respuestas a las preguntas del chat por fecha y, dentro de cada una, por cercanía (`home_area` y `nearby_areas`, que deben ser distritos), y acotar a la zona de residencia la búsqueda de una pregunta del chat que dice «mi zona» o «mi barrio» (`home_area`), solo en local y en memoria durante la ejecución. Fuera de esas preguntas no filtra ni excluye fichas. No se escribe en registros, errores ni ficheros. No sale a Groq ni a las agendas; a Telegram solo llegan tres títulos genéricos de nivel («En tu zona», «Zonas cercanas», «Más lejos»), sin nombres de distrito. `city` y `search_radius_km` se validan y se descartan. | Existe solo mientras exista el fichero privado, porque el bot no lo conserva. Su titular lo consulta, corrige o borra editando el fichero. |
| Franja de edad de un menor (`child_ages`) | Finalidad: filtrar por edad el resumen semanal y las respuestas a las preguntas del chat, solo en local y en memoria durante la ejecución. Descarta las fichas fuera de la franja y las de edad sin detectar. No se escribe en registros, errores, mensajes ni ficheros y no sale del proceso. Sin nombre del menor ni fecha de nacimiento. | Igual que la zona: solo mientras exista el fichero privado. |
| Preferencias de selección y entrega (`locale`, `lookahead_days`, `budget`, `interests`, `delivery`, `filters`) | Preferencias para la selección y la entrega futuras. Hoy se validan y se descartan, y no cambian la búsqueda ni el envío. | Igual que la zona: solo mientras exista el fichero privado. |
| Actividades, lugares y fechas de agendas públicas | Buscar y presentar fichas verificables. El bot maneja el catálogo y Telegram recibe las fichas para entregarlas. La redacción con Groq, prevista para otra entrega, recibiría hechos públicos seleccionados. | El bot puede conservar el catálogo separado del perfil y de los envíos por chat. Actualiza o descarta los datos al caducar. |
| Mensaje, identificador del chat y filtros de la consulta | Telegram entrega el mensaje. El bot comprueba que viene del chat autorizado, ignora los de cualquier otro chat y responde solo a ese chat. Saca la zona y la fecha de la pregunta con reglas locales y las aplica solo en esa consulta. Si las reglas locales piden aclarar la zona o la fecha y Groq está activado, la pregunta sale a Groq (última fila de esta tabla). Las agendas se descargan completas, sin parámetros de la pregunta: la zona y la fecha se aplican en local. | El bot guarda la pregunta, su zona y su fecha solo en memoria y las descarta al responder; no lleva historial de consultas ni las escribe en registros, errores o ficheros. Al reiniciar descarta sin procesarlos los mensajes que llegaron con el bot parado. El resumen semanal solo lleva el chat de destino, configurado fuera de Git y del perfil, y el texto del resumen. La conservación en Telegram depende de las condiciones del servicio que se verifiquen. |
| Fecha del viernes de cada envío confirmado y una huella por cada ficha enviada | Registro local en SQLite para no repetir envíos ni fichas. Sin ninguna otra finalidad. | Solo su titular tiene acceso: el fichero se crea con permisos de propietario y Git lo ignora. Se conserva 56 días. Cada ejecución purga lo caducado con borrado físico y el bot no hace copia de respaldo. Su titular lo suprime borrando el fichero y el bot lo recrea vacío. |
| Pregunta original del chat, sin espacios exteriores y de hasta 300 caracteres, solo cuando el intérprete local pide aclarar la zona o la fecha y Groq está activado | Groq la recibe con unas instrucciones fijas para extraer una zona y una expresión de fecha, que Python valida con las reglas locales. Es la única finalidad del envío. No recibe el nombre, la zona de residencia, las zonas cercanas, la franja de edad, la fecha de hoy, los identificadores de Telegram ni los secretos. Una aclaración por falta de zona de residencia no sale a Groq. | El bot no guarda la pregunta, la respuesta de Groq ni sus campos: viven en memoria durante la respuesta. El envío va cifrado por HTTPS, y ni la pregunta ni la clave aparecen en registros ni en mensajes de error. El acceso, la región, la retención y la eliminación en Groq, también para los metadatos de la cuenta y la solicitud, están en [Condiciones de Groq revisadas](#condiciones-de-groq-revisadas), con lo que sigue abierto. |

El alojamiento del piloto es el Mac de la persona titular, con el bot como servicio local de `launchd` y el token y el chat en un fichero de entorno fuera del repositorio con modo `600` ([guía de operación](operations.md)); no añade proveedores. En general, el alojamiento, local o externo, se evaluará según los archivos y datos en tránsito a los que pueda acceder, quién puede verlos y las condiciones de conservación y eliminación. La persona titular consultará esta política antes de usar datos reales. Si se aplica el RGPD, la persona responsable justificará la base por finalidad y completará la información exigible, incluidos los derechos y un contacto cuando corresponda.

Premisa de piloto doméstico: una sola persona adulta, en su chat privado, sin publicar nada y sin vínculo profesional o comercial (RGPD, art. 2.2.c). Es una premisa de la persona titular, no una certificación, y se mantiene aunque el perfil lleve zona y franja de edad de un menor. En el piloto no se exige el consentimiento de quien ejerce la patria potestad (RGPD art. 8, LOPDGDD art. 7), porque el menor no usa el bot. Si cambia la premisa (otras familias, publicación o uso profesional), se reevalúan ese consentimiento, la base jurídica (RGPD art. 6) y esta evaluación (RGPD art. 35).

Groq en el piloto: solo se activa mientras se cumpla esa premisa doméstica. Con ella, el envío de la pregunta por la persona titular no necesita una base del RGPD art. 6. La exención cubre a la titular, no a Groq, que responde de su propio tratamiento (RGPD art. 2.2.c y considerando 18). Si la premisa cambia, hay que elegir una base del RGPD art. 6.1 para cada interesado antes de activar Groq, también para los hijos que nombre la pregunta. La zona de residencia y la franja de edad no salen a Groq: la decisión de la persona titular que aceptaba enviarlas como parámetros de búsqueda no se aplica en el código. El envío puede implicar una transferencia internacional (RGPD, arts. 44 y siguientes). Esta evaluación sigue pendiente y no afirma que el envío cumpla.

Para corregir o retirar el contenido del perfil (nombre, zona y franja de edad), la persona titular editará o eliminará el archivo privado y retirará la versión anterior de cualquier ubicación bajo su control. Si existen copias, serán cifradas y de acceso restringido. Se eliminará la versión anterior cuando sea posible o se mantendrá fuera del uso activo hasta que caduque la copia, con el plazo documentado. Antes de reactivar una restauración se aplicará la corrección o retirada pendiente. Si procede aplicar derechos o bloqueo, se documentarán el alcance sobre destinatarios, la atención y el plazo aplicable.

### Registro local de envíos

- **Contenido:** la fecha del viernes de cada envío confirmado y una huella por ficha enviada, calculada a partir del enlace de la fuente y la fecha de inicio. No incluye el nombre, el identificador de chat, el texto del mensaje ni el token. Un envío solo se registra cuando Telegram confirma su aceptación.
- **Fallo de la fuente:** si fallan todas las agendas se envía un aviso de servicio degradado (si falla solo una, el resumen sale con las demás y un aviso de que puede faltar alguna actividad), ese viernes queda confirmado sin huellas de fichas y no se reintenta ese día.
- **Finalidad única:** no repetir un envío del mismo viernes ni fichas ya enviadas. Un cambio de información de una ficha ya enviada no provoca su reenvío.
- **Conservación:** 56 días, definidos en un solo lugar del código. Cubren el horizonte de la agenda municipal, de modo que una ficha ya enviada no reaparece mientras sigue publicada. Una caducidad menor repetiría fichas. La purga corre en cada ejecución del envío, es un borrado físico y el bot no mantiene copia de respaldo del registro.
- **Calificación:** es un dato personal de su titular. La huella no anonimiza, porque cualquiera puede recalcularla contra la agenda pública. Se trata bajo la exención doméstica: una sola persona adulta, para sí misma, en su chat privado, sin publicar datos personales y sin vínculo profesional o comercial.
- **Condición de salida:** la exención se pierde si el bot sirve a más de una persona, se ofrece como servicio a otras familias o se publican datos personales. Cualquiera de esos cambios obliga a reevaluar el registro, el bloqueo previo a la supresión y el papel de Telegram.
- **Supresión:** su titular borra el fichero. Con el fichero ausente, el bot lo recrea vacío y sigue funcionando.
- **Bloqueo:** mientras dure la exención no se implementa el bloqueo previo a la supresión. Se reevalúa al salir de ella.

> **Pendiente de la persona titular:** definir cómo bloquear el registro local antes de destruirlo si el piloto sale de la exención doméstica. El art. 32 de la LOPDGDD no fija el método.

> **Pendiente de la persona titular:** confirmar la exención doméstica y la justificación de los 56 días en la revisión.

### Telegram en el envío semanal y en las preguntas del chat

- **Papel:** responsable del tratamiento independiente, con sus propios fines y medios, tanto en los mensajes que el bot envía como en los que recibe. No actúa como encargado del bot.
- **Datos que recibe:** el chat de destino, el texto del resumen y de las respuestas y los metadatos técnicos de la comunicación. El resumen y las respuestas contienen solo datos públicos de las fichas y textos fijos, y excluyen el nombre y el perfil. Telegram también trata las preguntas que la persona titular escribe en el chat y se las entrega al bot. La ayuda lleva botones con las preguntas de ejemplo: Telegram recibe sus textos y sus claves, que son fijos e iguales para cualquier perfil, y entrega al bot cada pulsación del chat con la clave del botón; el bot la confirma a Telegram con el identificador de la pulsación. Ni los botones ni la confirmación llevan datos del perfil.
- **Contrato de encargo:** no existe ni se prevé, porque Telegram no es encargado.
- **Retención:** los chats de bot no tienen cifrado de extremo a extremo y Telegram conserva los mensajes según sus condiciones.

> **Hueco:** verificar antes del uso real con datos reales la retención en Telegram y las transferencias internacionales, con su mecanismo de transferencia.

### Groq en las preguntas del chat

- **Papel:** servicio externo de IA que, según su acuerdo de tratamiento de datos, actúa como encargado o subencargado. Si usara la pregunta para entrenar o la conservara con su criterio, sería responsable de esos fines propios; las condiciones revisadas no lo resuelven (RGPD arts. 4.7, 4.8 y 28.1).
- **Datos que recibe:** la pregunta original descrita en la tabla del piloto, con unas instrucciones fijas, y los metadatos técnicos de la cuenta y de la solicitud.
- **Activación:** `GROQ_ENABLED` está apagado por defecto. La titular lo encendió en el servicio real del piloto el 2026-12-11, con la premisa doméstica vigente y sin esperar a cerrar las comprobaciones pendientes de la tabla siguiente (entrenamiento con datos de clientes, metadatos y subencargados) ni a decidir sobre Zero Data Retention. Es una decisión suya como titular, no el resultado de una comprobación cumplida. A Groq sale solo la pregunta original, sin el perfil, la zona de residencia, la franja de edad ni los identificadores de Telegram. Para apagarlo, se quita `GROQ_ENABLED=true` del fichero de entorno del servicio y se reinicia ([guía de operación](operations.md#apagar-groq)). Ampliar el alcance a otra familia u otro uso exige elegir antes una base del RGPD art. 6.1 ([Piloto personal](#piloto-personal)). Si Groq falla o está apagado, el bot envía la aclaración del intérprete local. El resumen semanal usa plantillas.

#### Condiciones de Groq revisadas

La revisión del 2026-12-11 usa dos fuentes oficiales, consultadas ese día: el [Customer Data Processing Addendum de GroqCloud](https://console.groq.com/docs/legal/customer-data-processing-addendum) (en adelante, DPA), vigente desde el 2025-10-15, y la página [Your Data](https://console.groq.com/docs/your-data). No se han leído el Services Agreement, el Trust Center ni la lista de subencargados. Cada comprobación queda cubierta por el texto, cubierta con una acción de la persona titular o pendiente. La revisión no afirma que el envío cumpla.

| Comprobación | Estado | Evidencia |
| --- | --- | --- |
| Papel de Groq | Cubierta | El DPA §2.1 sitúa a Groq como encargado o subencargado. Según el §2.3, trata los datos solo para prestar el servicio y siguiendo instrucciones documentadas, y no los vende ni los comparte. El Anexo I.B fija como finalidad prestar los Cloud Services (RGPD arts. 4.8 y 28.1). |
| Contrato de encargo | Cubierta con acción de la titular | El DPA forma parte del Services Agreement y se acepta por vía electrónica (Anexo I.A). Recoge el aviso de brecha sin demora y en 72 horas (§6), los subencargados con autorización general y aviso de cambios con 15 días si hay suscripción (§7), la auditoría mediante informes SOC 2 (§9) y el borrado a petición al terminar, en un plazo de hasta 180 días (§10). Acción: registrar que la titular ha aceptado el contrato con su cuenta; no hay evidencia registrada (RGPD art. 28.3). |
| Región | Cubierta: tratamiento fuera del EEE | Your Data, apartado «Data Location»: los datos de clientes se conservan en buckets de Google Cloud Platform situados en Estados Unidos. El DPA §8.1 menciona Estados Unidos y los demás países donde Groq o sus subencargados traten datos, sin opción de elegir región. |
| Mecanismo de transferencia | Cubierta con acción de la titular | El DPA §8.2 incorpora las cláusulas tipo de la Decisión de Ejecución (UE) 2021/914, módulos 2 (de responsable a encargado) y 3 (de encargado a subencargado), que se consideran firmadas al aceptar el contrato. Las cláusulas 17 y 18 remiten a la ley y los tribunales de Irlanda, y la autoridad de control es la Data Protection Commission de Irlanda cuando sea posible. El DPA no menciona el Marco de Privacidad de Datos UE-EE. UU. ni incluye una evaluación de impacto de la transferencia. Acción: valorar esa evaluación, según la sentencia del Tribunal de Justicia de la UE en el asunto C-311/18 (RGPD arts. 44 y 46.2.c; LOPDGDD art. 28.2). |
| Retención de la pregunta y la respuesta | Cubierta con acción de la titular | Your Data: por defecto, Groq no retiene los datos de las peticiones de inferencia. Puede registrar entradas y salidas durante un tiempo, solo para depurar errores de fiabilidad o investigar abusos, hasta 30 días salvo obligación legal; su tabla incluye `/openai/v1/chat/completions`, la ruta que usa el bot. Zero Data Retention se activa en Data Controls, para la organización o por funcionalidad, y desactiva las funciones que dependen de la retención. Acción: decidir si se activa Zero Data Retention; solo la titular puede hacerlo en su consola. |
| Entrenamiento con datos de clientes | Pendiente | Ninguna de las dos páginas dice si Groq entrena con datos de clientes. El DPA §2.3 y el Anexo II limitan el uso a los términos del contrato, que están en el Services Agreement, sin leer. |
| Metadatos | Pendiente | Your Data indica «Usage Metadata (always retained)», sin entradas ni salidas. No detalla si incluye la IP, la cuenta o la hora, ni cuánto tiempo se conservan. |
| Subencargados | Pendiente | La lista está en el Trust Center de Groq, sin revisar. |

> **Pendiente de la persona titular:** con Groq ya encendido, registrar la aceptación del DPA con su cuenta, decidir sobre Zero Data Retention y valorar la evaluación de impacto de la transferencia. Siguen abiertas la lectura del Services Agreement (entrenamiento con datos de clientes), los metadatos que conserva Groq y la lista de subencargados del Trust Center.

### Comprobaciones antes de usar datos reales

| Comprobación | Responsable | Evidencia esperada | Si queda pendiente |
| --- | --- | --- | --- |
| Uso exclusivamente personal, una persona adulta, acceso privado y ausencia de publicación de datos personales. El piloto encaja en principio en la exención doméstica (RGPD, art. 2.2.c y considerando 18). | Titular del piloto | Alcance confirmado y revisión antes de cambiar finalidad, ampliar acceso o publicar datos personales. | Mantener la prueba sintética y reevaluar el alcance. |
| Minimización del contenido del perfil (nombre, zona y franja de edad), información y retirada, incluidas las copias si existen. | Titular del piloto | Inspección con valores ficticios, política disponible y recorrido de corrección, retirada y restauración. | Mantener el perfil con datos sintéticos. |
| Seguridad del chat, los archivos, las comunicaciones, los registros y los errores. | Titular del piloto | Comprobación del chat autorizado, acceso mínimo, protección en tránsito y del almacenamiento, y ausencia de datos personales o secretos en registros y errores. | Mantener pendiente el flujo real afectado. |
| Condiciones de Telegram, Groq y el alojamiento elegido, por cuenta y operación. | Titular del piloto | Registro de finalidad, destinatario, datos de negocio y técnicos, quién determina fines y medios, región y países de tratamiento y acceso, acceso efectivo, retención y eliminación. Cuando proceda, incluir avisos, función de cada proveedor, contrato de encargo y evidencia del mecanismo de transferencia. | Mantener pendiente la integración real afectada y usar la alternativa local si está prevista. |
| Groq con datos reales: premisa doméstica vigente y comprobaciones de [Condiciones de Groq revisadas](#condiciones-de-groq-revisadas). A 2026-12-11, papel y región cubiertos; contrato, transferencia y retención cubiertos con acción de la titular; entrenamiento, metadatos y subencargados pendientes. | Titular del piloto | Premisa confirmada, acciones de la titular registradas (aceptación del DPA, decisión sobre Zero Data Retention y valoración de la evaluación de impacto de la transferencia) y comprobaciones pendientes cerradas con su fuente y fecha. | La titular encendió Groq el 2026-12-11 con estos puntos abiertos. Para volver a las reglas locales, quitar `GROQ_ENABLED=true` del fichero de entorno y reiniciar el servicio. |
| Contenido y metadatos de Groq. A 2026-12-11, pendiente: Groq conserva siempre los metadatos de uso y no detalla sus campos ni su plazo. | Titular del piloto | Inspección con entrada sintética del contenido efectivo y revisión de posibles vínculos con una persona por cuenta, IP, hora o registros. Registrar la configuración de retención y la decisión sobre Zero Data Retention. | Groq sigue encendido por decisión de la titular del 2026-12-11. Para volver a las reglas locales, quitar `GROQ_ENABLED=true` del fichero de entorno y reiniciar el servicio. |

Las comprobaciones de esta lista están previstas. Los recorridos documentales usan ejemplos sintéticos sin invocar servicios ni aportar credenciales. Los proveedores conservan las obligaciones que les correspondan según sus funciones y los datos que reciban, incluidos los metadatos vinculables.

## 1. Descripción del tratamiento y sus fines en el alcance general

El bot tratará el identificador necesario para mantener la conversación de Telegram, ciudad, zonas de búsqueda, edades infantiles, fechas, presupuesto, intereses e historial de actividades ya enviadas. Los datos se usarán para buscar, filtrar, ordenar y entregar recomendaciones culturales, evitar repeticiones y enviar avisos solicitados. En el alcance general, los perfiles y el historial se conservarán mientras estén activos y se eliminarán tras una solicitud válida o doce meses de inactividad. El piloto personal no aplica ese plazo: su registro de envíos caduca a los 56 días y los campos del perfil existen solo mientras exista el fichero privado, según el apartado anterior.

Las fuentes de actividades son agendas públicas y verificables. Para interpretar consultas, Groq recibe solo la pregunta original cuando el intérprete local pide aclarar la zona o la fecha, sin datos del perfil. Para redactar explicaciones, recibirá únicamente hechos autorizados de actividades públicas. El nombre, los identificadores de Telegram, las direcciones privadas, el perfil completo y el historial se mantienen fuera de ambas solicitudes.

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; config/profiles.example.yml; config/search_policy.yml; entrevista

## 2. Necesidad y proporcionalidad en el alcance general

La finalidad exige conocer un área aproximada, la edad o franja de edad, las fechas, el presupuesto y los intereses. No necesita el nombre real del menor, su dirección exacta ni categorías especiales. Para el bot futuro, el plazo propuesto es la vida activa del perfil, con eliminación automática tras doce meses de inactividad. El piloto conserva el registro de envíos durante 56 días, y el bot no conserva los campos del perfil salvo el nombre.

> **Hueco:** determinar y documentar la base jurídica de cada tratamiento antes de recoger datos; si se elige el consentimiento, definir su prueba, retirada y, cuando corresponda, la intervención de quien ejerza la patria potestad o tutela. Ampliar el alcance fuera del piloto exige elegirla antes, también para el envío de preguntas a Groq (RGPD art. 6.1 y considerando 47).

Fuente: docs/CONSTITUTION.md, secciones «Principios» y «Datos personales»; entrevista

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger datos familiares que no sean necesarios o conservarlos más tiempo del previsto. | Media | Media | DP-01; RGPD 5 |
| Tratar datos de menores sin una base o intervención adulta adecuadas. | Media | Alta | DP-04; RGPD 8, LOPDGDD 7 y 92 |
| No explicar con claridad el tratamiento al iniciar el bot. | Media | Media | DP-06; RGPD 12-14, LOPDGDD 11 |
| No poder atender acceso, rectificación, supresión, limitación, portabilidad u oposición. | Media | Media | DP-07; RGPD 15-21 |
| Enviar a Telegram, Groq o al alojamiento más datos de los necesarios. | Media | Alta | DP-10; RGPD 28, LOPDGDD 28 |
| Exponer perfiles, identificadores, tokens o preferencias en registros, errores o accesos no autorizados. | Media | Alta | DP-11; RGPD 32, LOPDGDD 5 |
| No detectar, evaluar o documentar una brecha con tiempo suficiente. | Media | Alta | DP-12; RGPD 33-34 |
| Suprimir o rectificar datos sin aplicar el bloqueo exigible. | Baja | Media | DP-13; LOPDGDD 32 |
| Ampliar el sistema a tratamiento a gran escala de datos de menores sin revisar la DPIA. | Baja | Alta | DP-14; RGPD 35 |

Fuente: docs/CONSTITUTION.md; docs/USAGE.md; docs/CONFIGURATION.md; data-protection-guideline, checklist v0.1.0; entrevista

## 4. Medidas previstas para el alcance general

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Recogida o conservación excesivas | Limitar el perfil a los campos necesarios, justificar cada campo y borrar tras doce meses de inactividad en el bot futuro. El piloto purga su registro de envíos a los 56 días. | Pendiente de implementación |
| Tratamiento de datos de menores | Dirigir el alta a una persona adulta y definir el flujo aplicable si la base jurídica es el consentimiento. En el piloto doméstico no se exige ese consentimiento y se reevalúa si cambia la premisa. | Pendiente de decidir la base jurídica |
| Falta de información | Mostrar información básica de privacidad durante el alta y enlazar la información completa. | Pendiente de implementación |
| Ejercicio de derechos | Crear una vía para exportar, rectificar, borrar, limitar y oponerse al tratamiento. | Pendiente de implementación |
| Terceros con datos excesivos | Documentar Telegram, Groq y el alojamiento. Revisar las condiciones aplicables y limitar los campos por integración. | Parcial: Groq recibe solo la pregunta cuando el intérprete local pide aclarar. Pendiente de revisar las condiciones de los proveedores |
| Exposición o acceso no autorizado | TLS, secretos fuera de Git, acceso mínimo, cifrado del almacenamiento y registros sin datos personales. | Parcial: secretos fuera de Git y servicio local con fichero de entorno `600` y registros en directorio `700`, documentados. Pendiente la validación con envío real |
| Brechas | Registrar accesos e incidentes sin copiar datos personales y definir evaluación y notificación. | Pendiente de implementación |
| Supresión y rectificación | Diseñar bloqueo con plazo y destrucción posterior cuando sea jurídicamente exigible. | Pendiente de análisis |
| Cambio de escala o finalidad | Revisar la DPIA antes de ampliar usuarios, datos, fuentes personales o decisiones sobre personas. | Pendiente |

Fuente: docs/CONSTITUTION.md, sección «Principios»; docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; data-protection-guideline, checklist v0.1.0; entrevista

> **Hueco:** completar la revisión de Groq antes de activar la interpretación externa con datos reales. La lista del piloto recoge las comprobaciones.

## Registro local de trazas

- **Monitoreo local de trazas:** los registros de salida y error del servicio `launchd`, sin herramienta de monitoreo adicional.
- **Dónde se guardan:** `~/Library/Logs/family-culture-bot/`, directorio con modo `700` en el Mac de la persona titular.
- **Contenido:** el bot no tiene logging propio; solo escribe en la salida de error fallos de arranque, de configuración y del proceso, con mensajes fijos sin nombre, chat, pregunta, texto del resumen, token ni clave de Groq. `check-secrets.sh` lo comprueba.
- **Retención documentada:** 56 días propuestos, con purga manual descrita en la [guía de operación](operations.md#registros-y-conservación).
- **Ámbito y acceso:** solo la persona titular, con la sesión del Mac.

Fuente: entrevista

> **Pendiente:** la primera ejecución real exige haber completado antes las comprobaciones previas de esta DPIA y ejecutar `check-secrets.sh` después para confirmar que los registros no contienen datos personales.

## Revisión

La persona responsable del proyecto revisará esta evaluación antes del primer despliegue con familias y cuando cambien la finalidad, las categorías de datos, los destinatarios, el proveedor de IA, la escala o las decisiones automatizadas.

Fuente: entrevista

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
