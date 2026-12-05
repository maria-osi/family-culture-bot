# Hoja de ruta de Family Culture Bot

El primer despliegue entregará recomendaciones de actividades infantiles cada viernes por Telegram, en español, a una familia con perfil privado en Madrid. El último hito añadirá preguntas en lenguaje natural desde el mismo chat. La aplicación está por construir. La tarea programada de Codex que ya hace la búsqueda semanal servirá de referencia para validar el envío de Telegram.

El alcance cubre el descubrimiento y la recomendación de actividades respaldadas por fuentes verificables. Quedan fuera el alta automática de otras familias, la compra de entradas, las reservas y las garantías de disponibilidad o idoneidad. Si la fuente omite un detalle opcional, el bot indica que está sin confirmar.

## Orden de entrega

El trabajo activo prepara la configuración de agentes y la documentación de gobernanza. Después, se ejecutan las siguientes tareas. Las dependencias se refieren a los pasos de esta tabla.

| Paso | Tipo y título propuesto | Objetivo | Depende de | Criterio de aceptación |
| --- | --- | --- | --- | --- |
| 1 | `knowledge` · Capture the working weekly search behavior | Extraer de la tarea de Codex sus fuentes, filtros y formato. | — | Guardar ejemplos sintéticos y una lista de criterios para comparar ambos envíos. |
| 2 | `knowledge` · Define private pilot data handling | Concretar acceso, campos necesarios, conservación y condiciones de terceros. | 1 | Documentar las decisiones de tratamiento antes de desplegar con datos reales y definir cuándo puede activarse Groq. |
| 3 | `chore` · Bootstrap the Python application | Preparar el paquete, el punto de entrada y las comprobaciones. | — | Una copia limpia instala y arranca la aplicación. Pasan `pytest`, Ruff y `lint-imports`. |
| 4 | `feat` · Model family profiles and cultural activities | Definir el perfil, los filtros y la actividad normalizada. | 2, 3 | Cargar un perfil privado válido, rechazar configuraciones incoherentes y comprobar que el archivo real queda ignorado por Git. |
| 5 | `feat` · Search trusted Madrid activity sources | Integrar primero una agenda oficial y ampliar la cobertura según lo observado en la tarea de Codex. | 1, 4 | Cada actividad conserva su enlace y procedencia. Una agenda vacía y un fallo de consulta generan resultados distintos. |
| 6 | `feat` · Filter rank and deduplicate activities | Aplicar la política de edad, fecha, zona, presupuesto y repetición. | 4, 5 | Las pruebas comprueban casos elegibles e incompatibles, duplicados entre fuentes y actividades reenviables por cambios relevantes. |
| 7 | `feat` · Send weekly recommendations in Telegram | Entregar el resumen del viernes al chat autorizado. | 2, 6 | El envío usa `Europe/Madrid`, incluye fecha, lugar, precio, edad y enlace cuando corresponde, y los reintentos evitan repetir envíos confirmados. |
| 8 | `chore` · Deploy and validate the private bot | Operar el bot y comparar su resumen con el de Codex. | 7 | Completar dos viernes en paralelo y revisar cobertura, adecuación, enlaces y entrega. Si la comparación es satisfactoria, se podrá retirar la tarea de Codex. |
| 9 | `feat` · Answer on-demand activity questions in Telegram | Añadir consultas en español con el mismo perfil y buscador. | 2, 8 | Una consulta de zona y fecha devuelve actividades verificables, solicita aclaración cuando hay ambigüedad y distingue entre una búsqueda sin coincidencias y un fallo de las fuentes. El flujo tiene una alternativa cuando Groq no está disponible. |

## Cómo funcionará el bot

**Telegram Bot API.** El bot será una aplicación Python en ejecución. Para el piloto usará `getUpdates` con long polling para recibir mensajes y `sendMessage` para responder o enviar el resumen al chat privado autorizado. Solo requiere conexiones salientes. El programador activará el envío de los viernes en una hora configurable de Madrid. [Referencia de Telegram Bot API](https://core.telegram.org/bots/api).

**Fuentes de actividades.** Cada adaptador lee una agenda cultural de la lista permitida mediante su API, sus datos publicados o su página, según lo que ofrezca. Los adaptadores devuelven un formato común con procedencia y enlace. Python aplica las reglas de búsqueda y ordena las coincidencias con la [política del proyecto](../config/search_policy.yml).

**Estado local.** Para el piloto, el archivo privado `config/profiles.yml` aportará las preferencias. SQLite conservará el historial de actividades y envíos por chat para decidir qué recomendaciones ya se entregaron y detectar duplicados. Queda por decidir si una pregunta explícita podrá recuperar una actividad ya enviada.

### Una pregunta en el chat

1. La persona escribe «¿Hay algo en Valdebebas este jueves?». Telegram entrega el mensaje al bot. El bot comprueba el tipo de chat, su autorización y el formato de la entrada.
2. El intérprete extrae la zona `Valdebebas` y la expresión temporal `este jueves`. Python las valida, resuelve el día en `Europe/Madrid` y pide una fecha concreta si la expresión es ambigua. La zona y la fecha de la pregunta valen para esa búsqueda. Los demás filtros, como edad y presupuesto, vienen del perfil privado.
3. El buscador consulta las agendas configuradas y normaliza los resultados. El dominio descarta actividades no elegibles, elimina duplicados y ordena las coincidencias.
4. El bot prepara una respuesta en español con los datos verificados de cada actividad, incluida la fecha concreta y el enlace. Si hace una segunda llamada a Groq, la usa para redactar una introducción breve a partir de hechos autorizados. Python inserta las fichas y los enlaces. Telegram entrega el mensaje en el mismo chat.

### Dónde interviene Groq

Groq es el servicio que ejecuta el modelo de texto. La aplicación Python lo llamará por HTTPS desde un adaptador en la [capa de infraestructura](ARCHITECTURE.md). Usará Chat Completions, compatible con la API de OpenAI, mediante `POST https://api.groq.com/openai/v1/chat/completions`. La aplicación manejará la lógica de conversación y la búsqueda, y el modelo tendrá un contrato limitado a interpretar la consulta y, opcionalmente, redactar una introducción. [Compatibilidad de la API de Groq](https://console.groq.com/docs/openai).

La primera opción será `openai/gpt-oss-20b`, configurable mediante `GROQ_MODEL`. Es una elección inicial para probar con preguntas reales redactadas como ejemplos sintéticos en español. Está disponible en Groq y admite Structured Outputs en modo estricto. Para extraer filtros se le pedirá JSON con un esquema cerrado para campos como `area` y `date_phrase`. La aplicación también validará su significado contra las zonas y fechas admitidas. [Ficha del modelo](https://console.groq.com/docs/model/openai/gpt-oss-20b) y [salidas estructuradas](https://console.groq.com/docs/structured-outputs).

El resumen semanal funcionará con plantillas desde su primera versión. Si Groq no puede interpretar una pregunta, el bot aplicará reglas locales a expresiones sencillas o pedirá zona y fecha explícitas. Si falla la redacción opcional, enviará el texto de plantilla con las fichas verificadas.

## Configuración privada y terceros

- `config/profiles.yml` está excluido de Git. Para el piloto bastan las preferencias necesarias para filtrar. El chat se autoriza con una lista explícita de identificadores gestionada fuera de Git.
- `GROQ_API_KEY` y `TELEGRAM_BOT_TOKEN` se cargarán desde el entorno. En desarrollo pueden configurarse en `.env`, que está excluido de Git. El despliegue usará el mecanismo de secretos del alojamiento.
- Antes de enviar texto a Groq, la aplicación seleccionará localmente la frase de búsqueda necesaria y excluirá nombres, identificadores, direcciones privadas, historial y el perfil familiar. Si no puede separar la consulta de datos privados, pedirá una reformulación o usará el intérprete local. Para redactar, enviará solo hechos autorizados de actividades públicas. La selección y verificación de fuentes se hacen en Python.
- Antes de activar la integración con Groq, se revisarán las condiciones del proveedor y su región de tratamiento, y se evaluará la activación del control de retención cero. El piloto requiere resolver también las decisiones pendientes sobre Telegram y el alojamiento descritas en la [evaluación de impacto](dpia.md) y el [modelo de riesgos](security.md). [Controles de datos de Groq](https://console.groq.com/docs/your-data).
