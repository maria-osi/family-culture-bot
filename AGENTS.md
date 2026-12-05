# Family Culture Bot

Bot de Telegram configurable para encontrar actividades culturales infantiles a partir de las preferencias de cada familia.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): funcionamiento previsto, configuración y estado del proyecto.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y tratamiento de datos personales.
- [docs/ROADMAP.md](docs/ROADMAP.md): orden de entrega, funcionamiento del bot e integración con Groq.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): mapa de capas, dependencias y fronteras.
- [docs/ai-act.md](docs/ai-act.md): clasificación propuesta según el AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en la protección de datos.
- [docs/security.md](docs/security.md): amenazas y mitigaciones previstas.
- [docs/system-card.md](docs/system-card.md): uso previsto, modelos y evaluación del sistema.

## Comandos

Los comandos de comprobación se usarán cuando el proyecto tenga instaladas sus herramientas de Python.

- Pruebas: `python -m pytest`.
- Lint: `ruff check .`.
- Formato: `ruff format --check .`.
- Instalación y arranque: por definir cuando se creen el manifiesto Python y el punto de entrada.

## Cómo se trabaja

El proyecto usa el modo simple. Se trabaja directamente en `staging`, que es la rama base, y se integra en `main` mediante pull request.

## Idioma

La documentación, los commits y las respuestas se escriben en español. Los identificadores del código y las claves de configuración se escriben en inglés.
