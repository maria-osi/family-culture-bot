# Family Culture Bot

Bot de Telegram configurable para encontrar actividades culturales infantiles a partir de las preferencias de cada familia.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): requisitos, arranque, comprobaciones y mapa de la documentación.
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): perfil privado, mapa de zonas, variables de entorno y registro de envíos.
- [docs/USAGE.md](docs/USAGE.md): funcionamiento, envío semanal, preguntas en el chat, reintentos y consulta de actividades.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y tratamiento de datos personales.
- [docs/operations.md](docs/operations.md): instalación y operación del servicio local de `launchd` y lista de comprobación frente a Codex.
- [docs/ROADMAP.md](docs/ROADMAP.md): orden de entrega, funcionamiento del bot e integración con Groq.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): mapa de capas, dependencias y fronteras.
- [docs/ai-act.md](docs/ai-act.md): clasificación propuesta según el AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en la protección de datos.
- [docs/security.md](docs/security.md): amenazas y mitigaciones previstas.
- [docs/system-card.md](docs/system-card.md): uso previsto, modelos y evaluación del sistema.

## Comandos

Instala el paquete y el extra `dev` en un entorno virtual con Python 3.12 o posterior. Sigue las instrucciones del [README](README.md#arranque). Ejecuta las comprobaciones desde la raíz del repositorio con el entorno activo.

- Arranque local: `python -m family_culture_bot`.
- Pruebas: `python -m pytest`.
- Lint: `ruff check .`.
- Formato: `ruff format --check .`.
- Fronteras de importación: `lint-imports`.

## Cómo se trabaja

El proyecto usa el modo simple. Se trabaja directamente en `staging`, que es la rama base, y se integra en `main` mediante pull request.

## Idioma

La documentación, los commits y las respuestas se escriben en español. Los identificadores del código y las claves de configuración se escriben en inglés.
