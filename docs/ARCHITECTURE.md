# Arquitectura de Family Culture Bot

El bot será un solo proceso Python para un dominio de descubrimiento de actividades culturales. Telegram y el programador compartirán los casos de uso de búsqueda. El [roadmap](ROADMAP.md) describe la entrega y los flujos previstos. Las rutas de código y pruebas de este mapa se crearán conforme avance la implementación.

## Mapa de capas

| Rol | Ruta | Responsabilidad |
| --- | --- | --- |
| Presentación | `src/family_culture_bot/presentation/` | Recibir actualizaciones de Telegram y disparos programados, validar entradas, mapearlas a solicitudes de aplicación y traducir sus resultados a mensajes. |
| Aplicación | `src/family_culture_bot/application/` | Autorizar el acceso al perfil, coordinar cada caso de uso y definir los puertos para agendas, interpretación, redacción y entrega. Controlar las transacciones de sus operaciones. |
| Dominio | `src/family_culture_bot/domain/` | Representar perfiles, criterios y actividades. Contener las reglas de selección, ordenación y deduplicación, con la hora recibida como dato. |
| Infraestructura | `src/family_culture_bot/infrastructure/` | Implementar los puertos con Groq (`groq/`), SQLite (`sqlite/`), agendas (`sources/`), configuración YAML (`profiles/`) y entrega saliente de Telegram (`telegram/`). |
| Shared | `src/family_culture_bot/shared/` | Alojar código genérico y puro cuando lo compartan varias capas. |
| Platform | `src/family_culture_bot/platform/` | Alojar integraciones transversales de ejecución cuando hagan falta. |
| Raíz de composición | `src/family_culture_bot/__main__.py` | Cargar configuración, conectar adaptadores concretos con los puertos y arrancar la aplicación. |
| Pruebas | `tests/` | Reflejar las capas y añadir pruebas de los flujos completos. |

La presentación usa los contratos públicos de aplicación. La aplicación accede a reglas del dominio y a adaptadores a través de puertos inyectados. Infraestructura implementa esos puertos y traduce los datos externos. El dominio es puro y solo puede importar código compartido. El código compartido es independiente de las demás capas. Los módulos de `platform/` usan, cuando corresponda, puertos de aplicación. La raíz de composición conecta las implementaciones concretas.

Los datos que cruzan fronteras se transforman en contratos explícitos. Las entidades de dominio y las filas de SQLite permanecen en sus respectivas capas. Fechas, precios, edades y enlaces de la respuesta salen de la información validada por el backend. El contrato de Groq recibe únicamente los campos autorizados para cada operación.

## Framework

| Ruta | Rol | Decisión |
| --- | --- | --- |
| `presentation/telegram/` | Entrada de Telegram | La biblioteca de Telegram queda por decidir durante el arranque del proyecto. Se propone un cliente con long polling para el piloto. |
| `presentation/schedule/` | Entrada del programador | El mecanismo de programación queda por decidir. Se propone configurarlo con zona `Europe/Madrid` y persistir el estado de cada envío. |

## Intensidad y organización

- Intensidad completa porque el dominio contiene reglas de elegibilidad, prioridad y repetición.
- Organización por capa para un solo dominio.
- Nombres de archivo en inglés y `snake_case`. Cada caso de uso tendrá su propia unidad.

## Estilo de los casos de uso

Por decidir durante el arranque del paquete. Se proponen funciones con dependencias explícitas recibidas mediante puertos.

## Vocabulario de operaciones

Cada operación usa un verbo y un objeto del dominio. El verbo de lectura es `find`.

## Errores de dominio

El catálogo vivirá en `domain/` y usará códigos estables. El arranque del paquete fijará una única representación de errores. Se proponen excepciones tipadas de Python y las categorías iniciales `VALIDATION`, `NOT_FOUND` y `CONFLICT` cuando correspondan. Una búsqueda sin coincidencias es un resultado válido. Un fallo de fuente es un error técnico que se traduce a un mensaje de servicio degradado. Los registros técnicos excluyen secretos y datos de las familias.

## Verificación de fronteras

- Herramienta prevista `import-linter`, declarada como dependencia de desarrollo del paquete Python.
- Comando previsto `lint-imports`, desde la raíz con el paquete instalado.
- La configuración y los contratos de importación se incorporarán al preparar el paquete. Comprobarán ciclos, dependencias hacia capas externas y acceso a módulos internos. [Documentación de Import Linter](https://import-linter.readthedocs.io/en/stable/usage.html).

## Excepciones y decisiones

El diseño inicial sigue los límites del mapa de capas. Las decisiones operativas del piloto constan en el [roadmap](ROADMAP.md).
