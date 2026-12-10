# Contribuir

Family Culture Bot es un proyecto privado con todos los derechos reservados ([LICENSE](LICENSE)). Las contribuciones se hacen solo por invitación de la persona titular.

Antes de empezar, lee el [objetivo y los principios](docs/CONSTITUTION.md) y el [mapa de capas](docs/ARCHITECTURE.md). El [README](README.md#arranque) explica la instalación.

## Qué cambios se aceptan

- Correcciones, mejoras acotadas, documentación y pruebas, siempre con una issue abierta.
- Un cambio que amplíe el tratamiento de datos personales, añada una fuente o un proveedor, o modifique la arquitectura necesita la aprobación previa de la persona titular en la issue.

## Flujo de trabajo

- Cada cambio parte de una issue y se trabaja en `staging`, la rama base.
- El flujo de la issue sigue `delivery-workflow` (paquete APM declarado en `apm.yml`): spec, plan y tasks en la issue, rondas de código y revisión. Las reglas para agentes están en [AGENTS.md](AGENTS.md).
- Se integra en `main` mediante pull request, que fusiona la persona titular con merge commit.
- La documentación, los commits y las respuestas se escriben en español. Los identificadores del código y las claves de configuración, en inglés.

## Comprobaciones

Con el entorno virtual activo, estas cuatro comprobaciones deben pasar antes de abrir la pull request:

```sh
python -m pytest
ruff check .
ruff format --check .
lint-imports
```

Si el cambio afecta al servicio local de `launchd`, sigue también la [guía de operación](docs/operations.md).

## Datos personales y secretos

- No subas `.env`, tokens, identificadores de chat ni `config/profiles.yml`: son privados y Git los ignora.
- Los ejemplos y las pruebas usan datos ficticios. No incluyas nombres de menores, fechas de nacimiento ni direcciones.
- Si tocas el tratamiento de datos, revisa la [DPIA](docs/dpia.md) y la [política de seguridad](docs/security.md).

## Licencia

Todos los derechos reservados ([LICENSE](LICENSE)). Conserva [NOTICE](NOTICE) y la atribución de los datos de terceros.
