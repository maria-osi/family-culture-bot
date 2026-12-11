# Arquitectura de Family Culture Bot

El bot es un solo proceso Python para un dominio de descubrimiento de actividades culturales. Con Telegram configurado, el proceso ejecuta dos hilos: el del resumen semanal y el de la recepción de preguntas del chat. Telegram y el programador comparten los casos de uso de búsqueda. La base Python ya contiene los paquetes del mapa, el punto de entrada local y las pruebas de arranque y fronteras. El [roadmap](ROADMAP.md) describe la entrega y los flujos previstos.

## Mapa de capas

| Rol | Ruta | Responsabilidad |
| --- | --- | --- |
| Presentación | `src/family_culture_bot/presentation/` | Recibir actualizaciones de Telegram y disparos programados, validar entradas, mapearlas a solicitudes de aplicación y traducir sus resultados a mensajes. |
| Aplicación | `src/family_culture_bot/application/` | Autorizar el acceso al perfil, coordinar cada caso de uso y definir los puertos para agendas, interpretación, redacción y entrega, y combinar varias agendas en una sola (`CombinedActivitySource`). Controlar las transacciones de sus operaciones. |
| Dominio | `src/family_culture_bot/domain/` | Representar perfiles, criterios y actividades. Contener las reglas de selección, ordenación y deduplicación, con la hora recibida como dato. |
| Infraestructura | `src/family_culture_bot/infrastructure/` | Implementar los puertos con Groq (`groq/`), el registro local de envíos en SQLite (`sqlite/`), agendas (`sources/`), configuración YAML del perfil y del mapa de zonas (`profiles/`), el intérprete local de preguntas (`interpreter/`) y entrega saliente de Telegram (`telegram/`). |
| Shared | `src/family_culture_bot/shared/` | Alojar código genérico y puro cuando lo compartan varias capas. |
| Platform | `src/family_culture_bot/platform/` | Alojar integraciones transversales de ejecución cuando hagan falta. |
| Raíz de composición | `src/family_culture_bot/__main__.py` | Cargar configuración, conectar adaptadores concretos con los puertos y arrancar la aplicación. |
| Pruebas | `tests/` | Reflejar las capas y añadir pruebas de los flujos completos. |

La presentación usa los contratos públicos de aplicación. La aplicación accede a reglas del dominio y a adaptadores a través de puertos inyectados. Infraestructura implementa esos puertos y traduce los datos externos. El dominio es puro y solo puede importar código compartido. El código compartido es independiente de las demás capas. Los módulos de `platform/` usan, cuando corresponda, puertos de aplicación. La raíz de composición conecta las implementaciones concretas.

Los datos que cruzan fronteras se transforman en contratos explícitos. Las entidades de dominio y las filas de SQLite permanecen en sus respectivas capas. Fechas, precios, edades y enlaces de la respuesta salen de la información validada por el backend. El contrato de Groq recibe únicamente los campos autorizados para cada operación.

## Framework

| Ruta | Rol | Decisión |
| --- | --- | --- |
| `presentation/telegram/` | Entrada de Telegram | Long polling de `getUpdates`, con mensajes y `callback_query` (que confirma con `answerCallbackQuery`), con `http.client` de la biblioteca estándar. Sin biblioteca de Telegram. |
| `presentation/schedule/` | Entrada del programador | Bucle propio con reloj y espera inyectados, sin dependencias nuevas. Dispara el envío los viernes a la hora configurada en `Europe/Madrid`. |
| `infrastructure/telegram/` | Salida de Telegram | `http.client` de la biblioteca estándar y solo `sendMessage`. Sin biblioteca de Telegram. Traduce el mensaje neutro `RichMessage` de `application/` a HTML de Telegram. |

## Intensidad y organización

- Intensidad completa para las reglas de elegibilidad, prioridad y repetición previstas en el dominio.
- Organización por capa para un solo dominio.
- Nombres de archivo en inglés y `snake_case`. Cada caso de uso tendrá su propia unidad.

## Estilo de los casos de uso

Los casos de uso serán funciones con dependencias explícitas recibidas mediante puertos.

## Vocabulario de operaciones

Cada operación usa un verbo y un objeto del dominio. El verbo de lectura es `find`.

## Errores de dominio

El catálogo de `domain/` define excepciones tipadas de Python con categorías y códigos estables. Una única fábrica resuelve las combinaciones de etiqueta y razón del catálogo. Las categorías previstas son `VALIDATION`, `NOT_FOUND` y `CONFLICT`, según el fallo.

La infraestructura traduce los fallos previstos a los errores de dominio del catálogo. El lector de perfiles clasifica la ausencia del archivo como `NOT_FOUND` y la configuración inválida como `VALIDATION`. Los demás `OSError` de lectura se propagan con su tipo técnico original. El catálogo incluye la etiqueta de fecha de envío (`delivery.date`) para rechazar una fecha que no sea viernes. El registro SQLite tiene su propio error, `DeliveryLogError`, que no es un error de dominio: se lanza desde `infrastructure/sqlite/`, tiene un mensaje fijo sin causa ni rutas y la raíz de composición lo traduce a la salida con código 1. Una búsqueda sin coincidencias es un resultado válido. Un fallo de fuente es un error técnico que se traduce a un mensaje de servicio degradado cuando fallan todas las agendas. Si falla solo una, el resumen sale con las demás y un aviso.

Al traducir una excepción, se conserva su causa original en memoria para el diagnóstico interno. La representación del error traducido y su traceback normal muestran el mensaje del catálogo y omiten la causa. Las salidas al usuario y los registros técnicos excluyen las causas originales, los secretos y los datos de las familias.

## Verificación de fronteras

- Herramienta `import-linter`, declarada en el extra `dev` de `pyproject.toml`.
- Comando `lint-imports`, desde la raíz con el paquete instalado. El [README](../README.md#comprobaciones) indica cómo analizar las fuentes durante el desarrollo.
- Los contratos de `pyproject.toml` comprueban las dependencias directas prohibidas entre capas y hacia la raíz de composición, los ciclos entre módulos hermanos y los imports de módulos con prefijo privado desde fuera de su paquete padre. [Configuración de Import Linter](https://import-linter.readthedocs.io/en/stable/get_started/configure/).

## Excepciones y decisiones

El diseño inicial sigue los límites del mapa de capas. La aplicación define los puertos `MessageSender` y `DeliveryLog` para el envío semanal, y la elegibilidad usa la fecha de envío del catálogo como dato recibido. El registro de envíos es una excepción acotada al estado local del piloto: guarda solo fechas de viernes y huellas de fichas, durante 56 días. No guarda el chat en el registro; el identificador sigue en el adaptador y en el entorno mientras el proceso vive. Las decisiones operativas del piloto constan en el [roadmap](ROADMAP.md).
