# Estilo del código

Normas de código de Family Culture Bot. Complementan el mapa de capas de [ARCHITECTURE.md](ARCHITECTURE.md) y se comprueban con los comandos del [README](../README.md#comprobaciones). Si una norma de aquí choca con la skill `layered-architecture-guideline`, manda este documento.

## Lenguaje y herramientas

- Python 3.12 o posterior, con anotaciones de tipo en las firmas públicas.
- `ruff check .` con la regla `I` (orden de imports) y `ruff format --check .`. Los imports van absolutos desde `family_culture_bot`.
- Los comentarios y la documentación se escriben en español. Los identificadores y las claves de configuración, en inglés.

## Nombres

- Ficheros y funciones en `snake_case`, en inglés. Las clases, en `PascalCase`.
- Cada caso de uso vive en su propio fichero, con el nombre de la operación (`answer_activity_question.py`, `send_weekly_recommendations.py`).
- Una operación se nombra con un verbo del negocio y su objeto. El verbo de lectura es `find` (`find_cultural_activities`, `find_next_delivery_date`). No se usan `get`, `fetch` ni `handle` para operaciones propias; solo los nombres que impone el protocolo de Telegram (`get_updates`) quedan fuera.
- Los nombres técnicos (`Sqlite`, `Http`, `Yaml`, `Telegram`) solo aparecen en `infrastructure/` y en las entradas de `presentation/` que hablan el protocolo.
- Lo privado de un módulo lleva prefijo `_`. Otro paquete no importa un módulo con ese prefijo.

## Casos de uso y puertos

- Un caso de uso es una función con sus dependencias explícitas. Recibe los puertos por parámetro y no los crea.
- Los puertos son `Protocol` definidos en `application/`. Las implementaciones concretas se crean solo en `__main__.py`.
- La presentación llama a un solo caso de uso por operación. No importa `domain/` ni `infrastructure/`. Si necesita una regla del dominio, la aplicación la expone con una función propia.

## Dominio

- Sin entrada y salida, sin red y sin leer el reloj. La fecha y la hora entran como parámetro.
- Las reglas de negocio se escriben una sola vez en `domain/`. Una constante como el día del envío semanal no se repite en otra capa.
- Los modelos y los criterios son inmutables.

## Errores

- Un fallo de negocio es un `DomainError` creado con `domain_error(etiqueta, razón)`. Etiquetas y razones son listas cerradas del catálogo de `domain/errors.py`.
- Las excepciones de infraestructura se traducen a errores del catálogo o a un error técnico propio, y conservan la causa en memoria sin mostrarla en el mensaje.
- Ningún mensaje al usuario ni registro técnico incluye secretos, rutas, causas originales o datos de las familias.
- No se silencia ninguna excepción. `__main__.py` es el único sitio que convierte un fallo en código de salida.

## Datos personales

- No se guardan nombres de menores, apellidos, fechas de nacimiento ni el identificador del chat fuera del entorno y del adaptador. El detalle está en [CONSTITUTION.md](CONSTITUTION.md) y en [dpia.md](dpia.md).
- Los perfiles privados (`config/profiles.yml`) y `.env` no se suben a Git.

## Pruebas

- Una prueba por regla, con `pytest`, en `tests/test_<unidad>.py`. El nombre de la prueba dice el comportamiento (`test_delivery_window_rejects_non_friday`).
- Reloj, espera y red se inyectan. Ninguna prueba abre una conexión real ni depende de la fecha actual.
- Los contratos de capa se verifican con `lint-imports`. `tests/test_architecture.py` comprueba que el contrato rechaza un import prohibido del dominio.
