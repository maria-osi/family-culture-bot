<!-- setup-compliance sha256=904b9d7c6c61114f9098eb2aa4b3d5d643e85e851e631d18897ce113a03f7f63 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

La aplicación Python consulta bajo demanda la agenda cultural del Ayuntamiento de Madrid, normaliza sus fichas, descarta actividades caducadas o incompatibles con los filtros y ordena las coincidencias tras deduplicarlas. El bot envía por Telegram, sin recibir mensajes, el resumen de los viernes compuesto con plantillas, sin modelo de lenguaje. Distingue fichas encontradas, agenda vacía, búsqueda sin coincidencias, sin novedades y fallo de la fuente, y en este último caso lo comunica sin inventar fichas. En el piloto personal, el archivo YAML privado conserva solo el nombre de la persona adulta y queda fuera de Git. Los filtros se usan durante la consulta. El bot no guarda el chat en el registro y conserva solo un registro local de envíos confirmados (fecha del viernes y una huella por ficha) durante 56 días para no repetir fichas; la [DPIA](dpia.md#registro-local-de-envíos) lo detalla. La integración de Groq para consultas y redacción opcional corresponde a la fase de chatbot.

El alojamiento del piloto se define por sus requisitos de acceso, región, conservación y eliminación. La [DPIA](dpia.md#piloto-personal) recoge la comprobación previa al uso real.

Fuente: README.md; docs/ROADMAP.md; docs/ARCHITECTURE.md; config/search_policy.yml; entrevista (2026-12-04)

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a familias a descubrir actividades culturales infantiles compatibles con ubicación, edad, fecha y presupuesto.
- **Usuarios:** una única persona adulta en el piloto, en su chat privado. El alcance general contempla a personas adultas que buscan actividades para sus familias.
- **Fuera de uso:** comprar entradas, realizar reservas, garantizar disponibilidad o idoneidad, evaluar familias, tomar decisiones con efectos jurídicos o inventar datos no confirmados.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo», «Alcance» y «Datos personales»; entrevista (2026-12-04)

## Modelos y datos

La aplicación obtiene las actividades de la agenda pública municipal sin enviar datos del perfil. Telegram recibe el texto del resumen y el chat de destino, sin el nombre ni el perfil. Normaliza los campos de las fichas y conserva la procedencia y los enlaces del dominio municipal.

El candidato inicial es `openai/gpt-oss-20b`, alojado en Groq y configurable mediante `GROQ_MODEL`. La primera prueba de Groq usará ejemplos sintéticos en español. Tras verificar las condiciones de uso real, el modelo interpretará frases reconstruidas localmente con zona pública y fecha admitidas. La redacción opcional recibirá solo hechos públicos de actividades normalizadas. El nombre permanece en el perfil local. La aplicación validará los filtros y preparará las fichas y los enlaces.

> **Hueco:** confirmar el candidato con una evaluación en español y comprobar condiciones, contenido, metadatos, región, acceso, retención y eliminación en Groq antes del uso real. El procedimiento figura en la [DPIA](dpia.md#comprobaciones-antes-de-usar-datos-reales).

Fuente: README.md; docs/ROADMAP.md; config/search_policy.yml; config/profiles.example.yml; entrevista (2026-12-04)

## Evaluación

El proyecto ejecuta las pruebas automatizadas con `python -m pytest` y comprueba la calidad del código con `ruff check .` y `ruff format --check .`.

Las pruebas de selección cubren fechas, compatibilidad de edad, distrito, presupuesto, orden y deduplicación con fichas normalizadas. La evaluación del bot desplegado comprobará también los enlaces y la fidelidad de las recomendaciones a las fuentes. La familia conserva la decisión final sobre cada actividad.

> **Hueco:** definir un conjunto de casos de evaluación, umbrales de aceptación y métricas antes del primer despliegue.

> **Hueco:** no hay monitoreo local de trazas; definir contenido, acceso y retención antes de activarlo.

Fuente: config/search_policy.yml; AGENTS.md, sección «Comandos»; entrevista (2026-12-04)

## Limitaciones y riesgos

Las fuentes pueden estar incompletas, desactualizadas o cambiar después de la consulta. La agenda municipal confirma distrito, fecha, hora cuando consta y gratuidad. El filtro de edad y el límite de presupuesto requieren datos compatibles confirmados. La agenda actual deja sin confirmar la edad y el importe de pago. La selección municipal usa el distrito para filtrar y ordena con los criterios que puede comparar. El modelo puede interpretar mal un filtro o redactar afirmaciones incorrectas. La aplicación validará el significado de los filtros y publicará las fichas de actividades con sus datos normalizados y enlaces verificables. La disponibilidad final y la participación las decide la familia.

La clasificación orientativa del AI Act está en `docs/ai-act.md`, la evaluación de impacto en `docs/dpia.md` y las amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; docs/ROADMAP.md; config/search_policy.yml; entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
