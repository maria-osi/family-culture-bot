<!-- setup-compliance sha256=904b9d7c6c61114f9098eb2aa4b3d5d643e85e851e631d18897ce113a03f7f63 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

Family Culture Bot se diseñará como bot de Telegram en Python. Recogerá preferencias familiares, consultará agendas culturales verificables, normalizará las actividades y descartará las caducadas, duplicadas o incompatibles. Después ordenará los resultados y entregará recomendaciones. El perfil privado del piloto se leerá de un archivo YAML excluido de Git. SQLite almacenará el historial de recomendaciones. El resumen de los viernes usará plantillas. En la fase de chatbot, la API de Groq interpretará consultas y podrá ayudar a redactar explicaciones.

El despliegue previsto es una instancia gestionada por el proyecto en una región de la UE o del EEE.

> **Hueco:** elegir y documentar el proveedor, la región exacta, la arquitectura del despliegue y las copias de seguridad.

Fuente: README.md; docs/ROADMAP.md; docs/ARCHITECTURE.md; config/search_policy.yml; entrevista (2026-12-04)

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a familias a descubrir actividades culturales infantiles compatibles con ubicación, edad, fecha y presupuesto.
- **Usuarios:** personas adultas que buscan actividades para sus familias, incluidos hogares con menores de 14 años.
- **Fuera de uso:** comprar entradas, realizar reservas, garantizar disponibilidad o idoneidad, evaluar familias, tomar decisiones con efectos jurídicos o inventar datos no confirmados.

Fuente: docs/CONSTITUTION.md, secciones «Objetivo», «Alcance» y «Datos personales»; entrevista (2026-12-04)

## Modelos y datos

El candidato inicial es `openai/gpt-oss-20b`, alojado en Groq y configurable mediante `GROQ_MODEL`. El modelo interpretará frases de búsqueda minimizadas y, cuando se use para redactar, recibirá hechos de actividades normalizadas. La aplicación validará los filtros y preparará las fichas y los enlaces. Los datos de actividades procederán de fuentes oficiales, municipales, culturales y comunitarias verificables. La persona usuaria aportará los datos familiares necesarios para buscar y filtrar. No hay modelo propio ni conjunto de entrenamiento propio.

> **Hueco:** confirmar el candidato con una evaluación en español, fijar el modelo efectivo y documentar condiciones, región de tratamiento y controles de retención de Groq antes de activarlo.

Fuente: README.md; docs/ROADMAP.md; config/search_policy.yml; config/profiles.example.yml; entrevista (2026-12-04)

## Evaluación

La evaluación prevista comprobará fechas futuras, compatibilidad de edad, localización, precio, enlace verificable, deduplicación y ausencia de afirmaciones inventadas. Las pruebas automatizadas previstas son `python -m pytest`, con `ruff check .` y `ruff format --check .` como comprobaciones de calidad. La familia conserva la decisión final sobre cada actividad.

> **Hueco:** definir un conjunto de casos de evaluación, umbrales de aceptación y métricas antes del primer despliegue.

> **Hueco:** no hay monitoreo local de trazas; definir contenido, acceso y retención antes de activarlo.

Fuente: config/search_policy.yml; AGENTS.md, sección «Comandos»; entrevista (2026-12-04)

## Limitaciones y riesgos

Las fuentes pueden estar incompletas, desactualizadas o cambiar después de la consulta. La estimación de edad, distancia y precio depende de datos externos. El modelo puede interpretar mal un filtro o redactar afirmaciones incorrectas. La aplicación validará el significado de los filtros y publicará las fichas de actividades con sus datos normalizados y enlaces verificables. La disponibilidad final y la participación las decide la familia.

La clasificación orientativa del AI Act está en `docs/ai-act.md`, la evaluación de impacto en `docs/dpia.md` y las amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; docs/ROADMAP.md; config/search_policy.yml; entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
