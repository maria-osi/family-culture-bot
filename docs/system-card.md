<!-- setup-compliance sha256=904b9d7c6c61114f9098eb2aa4b3d5d643e85e851e631d18897ce113a03f7f63 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

La aplicación Python consulta bajo demanda la agenda cultural del Ayuntamiento de Madrid, normaliza sus fichas (junto con las de la agenda de las bibliotecas municipales), descarta actividades caducadas (con ventana de fechas, las que no se celebran en ella) o incompatibles con los filtros y ordena las coincidencias tras deduplicarlas. El bot envía por Telegram el resumen de los viernes, del viernes de envío al domingo siguiente (3 días inclusivos), compuesto con plantillas, sin modelo de lenguaje. También recibe las preguntas del chat autorizado y las responde: un intérprete local por reglas fijas, sin modelo, saca de cada pregunta la fecha y la zona según el mapa de zonas versionado, y la respuesta se compone con plantillas. Admite periodos de una semana («esta semana» y «la semana que viene») y «mi zona» o «mi barrio», que buscan en la zona de residencia del perfil. La ayuda lleva botones con preguntas de ejemplo de un catálogo fijo, y pulsar uno equivale a escribir su pregunta. Ignora los mensajes y las pulsaciones de cualquier otro chat. Distingue fichas encontradas, agenda vacía, búsqueda sin coincidencias, sin novedades y fallo de la fuente, y en este último caso lo comunica sin inventar fichas. En el piloto personal, el archivo YAML privado queda fuera de Git y puede contener, además del nombre para mostrar, zona de residencia, franja de edad de un menor y preferencias de selección y entrega. El bot usa el nombre y, en local y en memoria, la zona de residencia y las zonas cercanas (distritos) para ordenar y la franja de edad para filtrar el resumen y las respuestas del chat, además de la zona de residencia para acotar las preguntas con «mi zona» o «mi barrio»; valida la forma del resto y lo descarta. Los filtros se usan durante la consulta y la pregunta se descarta al responder. El bot no guarda el chat en el registro y conserva solo un registro local de envíos confirmados (fecha del viernes y una huella por ficha) durante 56 días para no repetir fichas; la [DPIA](dpia.md#registro-local-de-envíos) lo detalla. Con Groq activado, cuando el intérprete local pide aclarar la zona o la fecha, un modelo alojado en Groq interpreta la pregunta, Python valida sus campos y la respuesta termina con una línea fija de aviso de IA. La redacción opcional con Groq queda para otra entrega.

El piloto se aloja en el Mac de la persona titular como servicio local de `launchd` ([guía de operación](operations.md)). Su alojamiento se define por sus requisitos de acceso, región, conservación y eliminación. La [DPIA](dpia.md#piloto-personal) recoge la comprobación previa al uso real.

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; docs/ARCHITECTURE.md; config/search_policy.yml; entrevista

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a familias a descubrir actividades culturales infantiles compatibles con ubicación, edad, fecha y presupuesto.
- **Usuarios:** una única persona adulta en el piloto, en su chat privado. El alcance general contempla a personas adultas que buscan actividades para sus familias.
- **Fuera de uso:** comprar entradas, realizar reservas, garantizar disponibilidad o idoneidad, evaluar familias, tomar decisiones con efectos jurídicos o inventar datos no confirmados.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo», «Alcance» y «Datos personales»; entrevista

## Modelos y datos

La aplicación obtiene las actividades de la agenda pública municipal sin enviar datos del perfil. El resumen semanal y las respuestas del chat se filtran por la franja de edad del perfil (descartan las fichas fuera de ella y las de edad «sin detectar»). Zona de residencia y franja de edad no salen hacia Telegram, Groq ni las agendas en esta versión, y el mensaje solo separa las fichas por fecha y con tres títulos genéricos de cercanía («En tu zona», «Zonas cercanas», «Más lejos»), sin nombres de distrito. Telegram recibe el resumen en HTML con negrita y un enlace (como la palabra «Más información» con la URL municipal como destino) y el chat de destino, sin el nombre ni el perfil. La edad se detecta con reglas fijas (sin modelo de lenguaje) leyendo solo el título y la descripción de la ficha, nunca la URL, y se muestra como «a partir de N años», «de N a M años», «hasta N años» o «N años». Si el texto no la dice, es ambigua («3 años de historia») o se contradice, sale «sin detectar». El texto de la descripción no se guarda ni se envía: solo se conserva la edad detectada. Normaliza los campos de las fichas y conserva la procedencia y los enlaces del dominio municipal.

El modelo por defecto es `openai/gpt-oss-20b`, alojado en Groq y configurable mediante `GROQ_MODEL`. Solo interviene con `GROQ_ENABLED=true` y cuando el intérprete local pide aclarar la zona o la fecha. Recibe unas instrucciones fijas y la pregunta original, de hasta 300 caracteres, y devuelve en un esquema JSON cerrado una zona y una expresión de fecha. Python valida los dos campos con las reglas locales y calcula el distrito y las fechas; el modelo no los fija. Zona de residencia, zonas cercanas, franja de edad y nombre no salen a Groq: la zona de residencia se resuelve en local cuando el modelo devuelve «mi zona». La redacción opcional, en otra entrega, recibirá solo hechos públicos de actividades normalizadas. El uso real exige la premisa doméstica del piloto y las comprobaciones de Groq de la [DPIA](dpia.md#groq-en-las-preguntas-del-chat); hasta entonces, `GROQ_ENABLED` queda apagado con datos reales y el modelo se prueba con preguntas sintéticas.

> **Hueco:** confirmar el candidato con una evaluación en español y comprobar condiciones, contenido, metadatos, región, acceso, retención y eliminación en Groq antes del uso real. El procedimiento figura en la [DPIA](dpia.md#comprobaciones-antes-de-usar-datos-reales).

Fuente: docs/USAGE.md; docs/CONFIGURATION.md; docs/ROADMAP.md; config/search_policy.yml; config/profiles.example.yml; entrevista; decisiones de la persona titular sobre el perfil (2026-12-10)

## Evaluación

El proyecto ejecuta las pruebas automatizadas con `python -m pytest` y comprueba la calidad del código con `ruff check .` y `ruff format --check .`.

Las pruebas de selección cubren fechas, compatibilidad de edad, distrito, presupuesto, orden y deduplicación con fichas normalizadas. La evaluación del bot desplegado comprobará también los enlaces y la fidelidad de las recomendaciones a las fuentes. La familia conserva la decisión final sobre cada actividad. La validación con envío real incluye la lista de comprobación de la [guía de operación](operations.md#lista-de-comprobación-del-primer-resumen-frente-a-codex), que compara el primer resumen con el de la tarea de Codex.

El intérprete de Groq tiene un conjunto sintético de preguntas ficticias en español en `tests/data/groq_interpreter_questions.yml`, todas de las que el intérprete local no resuelve, con el resultado esperado de cada una (distrito y fechas, o tema de aclaración). `scripts/evaluate_groq_interpreter.py` las pasa por el modelo real y cuenta aciertos, fallos y fallos de Groq; necesita clave, gasta cuota y no forma parte de `python -m pytest` (ver el [README](../README.md#comprobaciones)). Las pruebas automatizadas sustituyen Groq por conexiones falsas, sin red ni clave.

> **Hueco:** definir un conjunto de casos de evaluación, umbrales de aceptación y métricas antes del primer despliegue.

El único monitoreo son los registros locales del servicio `launchd`: el bot no tiene logging propio: solo escribe en stderr, con mensajes fijos, los fallos de arranque, de configuración y del proceso, más los avisos de `run-bot.sh`, sin datos personales, con acceso de la persona titular y conservación propuesta de 56 días con purga manual. No hay alertas automáticas. El fichero de entorno con el token y el chat se guarda con modo 600 fuera del repositorio; el riesgo residual de que una copia de seguridad lo incluya se describe en [seguridad](security.md).

Fuente: config/search_policy.yml; AGENTS.md, sección «Comandos»; entrevista

## Limitaciones y riesgos

Las fuentes pueden estar incompletas, desactualizadas o cambiar después de la consulta. La agenda municipal confirma distrito, fecha, hora cuando consta y gratuidad. El filtro de edad y el límite de presupuesto requieren datos compatibles confirmados. Si una agenda no responde, el resumen sale con las demás y avisa de que puede faltar alguna actividad. La agenda actual deja sin confirmar la edad y el importe de pago. En el resumen, la edad es una inferencia por texto: puede fallar o faltar, y entonces sale «sin detectar»; no sustituye la comprobación de la familia. La selección municipal usa el distrito para filtrar y ordena con los criterios que puede comparar: primero la cercanía por distrito (residencia, cercanas y resto, según el perfil) y, dentro de cada nivel, la relevancia de siempre. La comparación es por nombre contra el distrito de la ficha, y una ficha sin distrito reconocible va al final. Si el resumen supera los 4096 caracteres, lo que queda fuera es lo más lejano. El intérprete local del chat solo entiende las formas de fecha que lista la ayuda, las zonas del mapa y «mi zona» o «mi barrio». Ante otra expresión de fecha pide una fecha concreta, sin consultar la agenda. El mapa de zonas es parcial: solo trae los distritos comprobados, y otro distrito de Madrid cuenta como zona que falta. Una zona que falta en el mapa provoca una petición de aclaración si va tras «en»; en otra posición pasa desapercibida y la búsqueda cubre todas las zonas. Con Groq activado, el modelo puede interpretar mal una zona o una fecha. Python solo acepta una zona que aparece en la pregunta y está en el mapa, y una fecha con las formas admitidas, pero puede aceptar una interpretación válida que no sea la que la persona quería; por eso la respuesta lleva la línea de aviso de IA. Si Groq falla, el bot envía la aclaración local. La redacción, en otra entrega, podrá contener afirmaciones incorrectas; la aplicación publica las fichas de actividades con sus datos normalizados y enlaces verificables. La disponibilidad final y la participación las decide la familia.

**Mejora futura (sin tarea asignada).** La fuente municipal no trae la edad como dato (se detecta del texto). Con la ventana de tres días pueden entrar muchas fichas, y el límite de 4096 caracteres de Telegram solo deja pasar las primeras que caben, sin priorizar por interés. Las fichas ya se ordenan por fecha y cercanía; el recorte deja fuera las más tardías, y ordenar por interés queda para después.

La clasificación orientativa del AI Act está en `docs/ai-act.md`, la evaluación de impacto en `docs/dpia.md` y las amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; docs/ROADMAP.md; config/search_policy.yml; entrevista

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
