<!-- setup-compliance sha256=904b9d7c6c61114f9098eb2aa4b3d5d643e85e851e631d18897ce113a03f7f63 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

La aplicación Python consulta bajo demanda la agenda cultural del Ayuntamiento de Madrid y normaliza sus fichas. El bot de Telegram previsto filtrará las actividades caducadas, duplicadas o incompatibles, ordenará los resultados y entregará recomendaciones. En el piloto personal, el archivo YAML privado conserva solo el nombre de la persona adulta y queda fuera de Git. Los filtros se usarán durante la consulta y el bot descartará los mensajes y datos de entrega al terminar la operación. El resumen de los viernes usará plantillas. La integración de Groq para consultas y redacción opcional corresponde a la fase de chatbot.

El alojamiento del piloto se define por sus requisitos de acceso, región, conservación y eliminación. La [DPIA](dpia.md#piloto-personal) recoge la comprobación previa al uso real.

Fuente: README.md; docs/ROADMAP.md; docs/ARCHITECTURE.md; config/search_policy.yml; entrevista (2026-12-04)

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a familias a descubrir actividades culturales infantiles compatibles con ubicación, edad, fecha y presupuesto.
- **Usuarios:** una única persona adulta en el piloto, en su chat privado. El alcance general contempla a personas adultas que buscan actividades para sus familias.
- **Fuera de uso:** comprar entradas, realizar reservas, garantizar disponibilidad o idoneidad, evaluar familias, tomar decisiones con efectos jurídicos o inventar datos no confirmados.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo», «Alcance» y «Datos personales»; entrevista (2026-12-04)

## Modelos y datos

La aplicación obtiene las actividades de la agenda pública municipal sin enviar datos del perfil. Normaliza los campos de las fichas y conserva la procedencia y los enlaces del dominio municipal.

El candidato inicial es `openai/gpt-oss-20b`, alojado en Groq y configurable mediante `GROQ_MODEL`. La primera prueba de Groq usará ejemplos sintéticos en español. Tras verificar las condiciones de uso real, el modelo interpretará frases reconstruidas localmente con zona pública y fecha admitidas. La redacción opcional recibirá solo hechos públicos de actividades normalizadas. El nombre permanece en el perfil local. La aplicación validará los filtros y preparará las fichas y los enlaces.

> **Hueco:** confirmar el candidato con una evaluación en español y comprobar condiciones, contenido, metadatos, región, acceso, retención y eliminación en Groq antes del uso real. El procedimiento figura en la [DPIA](dpia.md#comprobaciones-antes-de-usar-datos-reales).

Fuente: README.md; docs/ROADMAP.md; config/search_policy.yml; config/profiles.example.yml; entrevista (2026-12-04)

## Evaluación

El proyecto ejecuta las pruebas automatizadas con `python -m pytest` y comprueba la calidad del código con `ruff check .` y `ruff format --check .`.

La evaluación del recomendador comprobará fechas futuras, compatibilidad de edad, localización, precio, enlaces verificables, deduplicación y ausencia de afirmaciones inventadas. La familia conserva la decisión final sobre cada actividad.

> **Hueco:** definir un conjunto de casos de evaluación, umbrales de aceptación y métricas antes del primer despliegue.

> **Hueco:** no hay monitoreo local de trazas; definir contenido, acceso y retención antes de activarlo.

Fuente: config/search_policy.yml; AGENTS.md, sección «Comandos»; entrevista (2026-12-04)

## Limitaciones y riesgos

Las fuentes pueden estar incompletas, desactualizadas o cambiar después de la consulta. La estimación de edad, distancia y precio depende de datos externos. El modelo puede interpretar mal un filtro o redactar afirmaciones incorrectas. La aplicación validará el significado de los filtros y publicará las fichas de actividades con sus datos normalizados y enlaces verificables. La disponibilidad final y la participación las decide la familia.

La clasificación orientativa del AI Act está en `docs/ai-act.md`, la evaluación de impacto en `docs/dpia.md` y las amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; docs/ROADMAP.md; config/search_policy.yml; entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
