# Contribuir

Family Culture Bot es un proyecto privado de piloto personal con todos los derechos reservados ([LICENSE](LICENSE)). Las contribuciones se hacen solo por invitación de la persona titular.

Antes de empezar, lee el [objetivo y los principios](docs/CONSTITUTION.md) y el [mapa de capas](docs/ARCHITECTURE.md). El [README](README.md#instalación-y-arranque-local) explica la instalación.

## Flujo de trabajo

- Cada cambio parte de una issue y se trabaja en `staging`, la rama base.
- Se integra en `main` mediante pull request, que fusiona la persona titular con merge commit.
- La documentación, los commits y las respuestas se escriben en español. Los identificadores del código y las claves de configuración, en inglés.
- Los commits siguen el formato `tipo: descripción` (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`) y referencian la issue.

## Comprobaciones

Con el entorno virtual activo, estas cuatro comprobaciones deben pasar antes de abrir la pull request:

```sh
python -m pytest
ruff check .
ruff format --check .
lint-imports
```

## Datos personales y secretos

- No subas `.env`, tokens, identificadores de chat ni `config/profiles.yml`: son privados y Git los ignora.
- Los ejemplos y las pruebas usan datos ficticios. No incluyas nombres de menores, fechas de nacimiento ni direcciones.
- Si tocas el tratamiento de datos, revisa la [DPIA](docs/dpia.md) y la [política de seguridad](docs/security.md).
