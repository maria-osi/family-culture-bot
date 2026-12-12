# Family Culture Bot

Bot de Telegram para encontrar actividades culturales infantiles por zona, edad, fecha y presupuesto. En el piloto, una sola persona adulta recibe el resumen de cada viernes en su chat privado y puede preguntar en él por las actividades de una fecha y una zona. Se ejecuta con `python -m family_culture_bot`.

> **Aviso**: el bot trata datos personales de una familia (zona de residencia y franja de edad). Con Groq activado, las preguntas del chat que el intérprete local no resuelve salen a ese servicio externo. Antes de usarlo con datos reales, completa las comprobaciones de la [DPIA](docs/dpia.md#piloto-personal). Los datos de las agendas son de terceros: consulta [NOTICE](NOTICE).

## Requisitos

- Python 3.12 o posterior.
- Un bot de Telegram creado con [@BotFather](https://t.me/BotFather) y el identificador del chat privado autorizado. Sin ellos, el bot arranca en local sin conexiones de red.
- Para el servicio permanente en macOS, `launchd`: consulta la [guía de operación](docs/operations.md).

## Arranque

### 1. Entorno de desarrollo

Desde la raíz de una copia limpia:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[dev]'
```

### 2. Variables de entorno

```sh
cp .env.example .env
```

| Variable | Para qué |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token del bot. Obligatoria para el envío semanal y las preguntas del chat. |
| `TELEGRAM_CHAT_ID` | Chat privado autorizado, el único que recibe el resumen y cuyas preguntas se responden. Obligatoria. |
| `WEEKLY_SEND_TIME` | Hora del envío del viernes (`Europe/Madrid`). Por defecto `09:00`. |
| `DELIVERY_LOG_PATH` | Registro local de envíos. Por defecto `data/delivery_log.db`. |
| `GROQ_ENABLED` | Opcional. `true` activa Groq para interpretar las preguntas del chat que el intérprete local no resuelve; cualquier otro valor lo deja apagado. En el piloto está encendido con datos reales desde el 2026-12-11 por decisión de la titular, con comprobaciones abiertas; la [DPIA](docs/dpia.md#groq-en-las-preguntas-del-chat) recoge qué sale a Groq y qué sigue abierto, y la [guía de operación](docs/operations.md#apagar-groq), cómo apagarlo. |
| `GROQ_API_KEY` | Opcional. Clave de la API de Groq. Sin ella, Groq queda apagado aunque `GROQ_ENABLED` valga `true`. |
| `GROQ_MODEL` | Opcional. Modelo de Groq. Por defecto `openai/gpt-oss-20b`. |

`.env` no va a Git y el programa no lo carga por sí mismo: exporta sus variables en la shell antes de arrancar. Detalle en [docs/CONFIGURATION.md](docs/CONFIGURATION.md#variables-de-entorno).

### 3. Perfil

```sh
cp config/profiles.example.yml config/profiles.yml
```

`config/profiles.yml` es privado y Git lo ignora. Solo `display_name` es obligatorio y no debe llevar apellidos, nombres de menores ni fechas de nacimiento. Los campos y su efecto están en [docs/CONFIGURATION.md](docs/CONFIGURATION.md#perfil).

### 4. Arranque

```sh
python -m family_culture_bot
```

Sin `TELEGRAM_BOT_TOKEN` ni `TELEGRAM_CHAT_ID`, el comando confirma que la base está disponible y termina con código 0. Con ambas, valida el perfil y el mapa de zonas, envía el resumen cada viernes y responde a la vez las preguntas del chat autorizado. El uso diario, el formato del resumen, las preguntas admitidas y los reintentos están en [docs/USAGE.md](docs/USAGE.md).

### Comprobaciones

Con el entorno virtual activo:

```sh
python -m pytest
ruff check .
ruff format --check .
lint-imports
```

Import Linter analiza la copia importable del paquete. Reinstala el paquete después de editar las fuentes o usa `python -m pip install -e '.[dev]'` para desarrollar con una instalación editable.

La evaluación del intérprete de Groq va aparte y no forma parte de `python -m pytest`:

```sh
python scripts/evaluate_groq_interpreter.py
```

Pasa por el intérprete de Groq real las preguntas sintéticas de `tests/data/groq_interpreter_questions.yml`, con el mapa de `config/areas.yml`, y escribe por número de caso si acertó, falló o hubo un fallo de Groq, y el total de aciertos. Cada fallo de Groq sale con su categoría: cuota agotada, clave rechazada, tiempo de espera, red, estado HTTP con su código, forma inválida o pregunta demasiado larga. Espera 5 s entre dos peticiones y, ante una cuota agotada, espera lo que indica la cabecera `retry-after` de Groq, con un tope de 60 s (5 s sin la cabecera), y repite el caso hasta 3 intentos. La salida no lleva la clave, el texto de las preguntas, los campos de Groq ni el cuerpo de sus respuestas. Lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno y no necesita `GROQ_ENABLED`. Llama a Groq en cada caso y gasta cuota de la cuenta. Sin clave, sale con código 2 y nombra la variable.

## Cuando algo falla

| Código | Qué hacer |
| --- | --- |
| `2` | Configuración incompleta o inválida, o token rechazado por Telegram. El mensaje nombra la variable o el error del perfil o del mapa de zonas, sin mostrar valores. |
| `1` | Fallo del registro de envíos o fallo inesperado. Revisa la ruta de `DELIVERY_LOG_PATH` y sus permisos; un fallo inesperado deja un mensaje fijo sin la causa. |
| `78` | Solo en el servicio `launchd`: falta el fichero de entorno, no tiene modo `600` o no existe el intérprete. |

La lista completa está en [docs/USAGE.md](docs/USAGE.md#códigos-de-salida) y los incidentes del servicio, en [docs/operations.md](docs/operations.md).

## Documentación

- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): perfil privado, mapa de zonas, variables de entorno y registro de envíos.
- [`docs/USAGE.md`](docs/USAGE.md): funcionamiento, envío semanal, preguntas en el chat, reintentos y consulta de actividades.
- [`docs/operations.md`](docs/operations.md): instalación y operación del servicio local de `launchd`.
- [`docs/ROADMAP.md`](docs/ROADMAP.md): orden de entrega e integración con Groq.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas, dependencias y fronteras.
- [`docs/dpia.md`](docs/dpia.md), [`docs/ai-act.md`](docs/ai-act.md), [`docs/security.md`](docs/security.md), [`docs/system-card.md`](docs/system-card.md): protección de datos, AI Act, amenazas y sistema.
- [`config/search_policy.yml`](config/search_policy.yml): fuentes, campos requeridos y orden de los criterios.
- [`config/areas.yml`](config/areas.yml): distritos y barrios que el bot reconoce en una pregunta del chat.
- [`CONTRIBUTING.md`](CONTRIBUTING.md): cómo proponer cambios.
- [`AGENTS.md`](AGENTS.md): reglas para agentes de IA.

## Desarrollo con agentes

El trabajo sigue el flujo de [`AGENTS.md`](AGENTS.md): el paquete `venturars/delivery-workflow` se declara en `apm.yml`, se instala con `apm install` y se lanza con `/delivery-workflow`. Se trabaja en `staging`, la rama base, y se integra en `main` mediante pull request. Los comandos de calidad están en [Comprobaciones](#comprobaciones).

## Licencia

Todos los derechos reservados ([LICENSE](LICENSE)). Los datos de terceros y sus licencias constan en [NOTICE](NOTICE).
