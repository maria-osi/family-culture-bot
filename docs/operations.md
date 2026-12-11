# Instalación y operación del servicio local

El bot corre como un LaunchAgent de `launchd` en el Mac de la persona titular. Arranca al iniciar sesión, se reinicia si termina con fallo o muere por una señal y no se reinicia tras una salida con código 0. No hay servidor, contenedor ni proveedor nuevo: el bot lee las preguntas del chat por long polling, con conexiones salientes, y Telegram sigue siendo el único tercero que recibe datos. Los ficheros están en `deploy/launchd/`.

## Requisitos

- macOS con sesión de usuario iniciada y una copia local del repositorio fuera de las carpetas protegidas de macOS (`~/Documents`, `~/Desktop`, `~/Downloads`). Los procesos de `launchd` no pueden leerlas: `run-bot.sh` falla con «Operation not permitted» y el servicio sale con 126 y reintenta cada 60 s. Usa por ejemplo `~/Developer/family-culture-bot`.

- Entorno virtual en `.venv` con el paquete instalado (véase el [README](../README.md#arranque)). El servicio usa siempre `.venv/bin/python` del repositorio.
- Token del bot e identificador del chat autorizado.

## Fichero de entorno

El token, el identificador del chat y, si la usas, la clave de Groq viven solo en un fichero fuera del repositorio, en `~/Library/Application Support/family-culture-bot/bot.env`. El servicio lee siempre esa ruta.

1. Crea el directorio y el fichero con acceso solo para tu usuario (`umask 077`, modo `600`).
2. Escribe una variable por línea con la sintaxis `NOMBRE=valor` de `.env.example`: `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` con valor (obligatorias), y si quieres `WEEKLY_SEND_TIME`, `DELIVERY_LOG_PATH` y las variables de Groq (`GROQ_ENABLED`, `GROQ_API_KEY` y `GROQ_MODEL`). En el piloto, la titular encendió Groq con datos reales el 2026-12-11 por decisión propia, con comprobaciones abiertas en la [DPIA](dpia.md#groq-en-las-preguntas-del-chat).
3. Comprueba el modo con `stat -f '%Lp' <ruta>`: debe mostrar `600`.

### Apagar Groq

Quita la línea `GROQ_ENABLED=true` de `bot.env` y reinicia el servicio con `launchctl kickstart -k gui/$(id -u)/local.family-culture-bot` ([Comprobar, parar y reiniciar](#comprobar-parar-y-reiniciar)). Sin esa línea, las preguntas que el intérprete local no resuelve reciben su aclaración y no salen a Groq.

Si el fichero no define ninguna de las dos variables obligatorias, o las deja vacías, el bot arranca en modo local, imprime que la base está disponible y termina con código 0. `launchd` no reinicia tras un 0 y el servicio queda parado sin avisar: comprueba el estado con `launchctl print` tras instalar. Si falta solo una, sale con 2 y entra en el bucle descrito más abajo.

Nunca guardes este fichero dentro del repositorio ni lo pegues en un chat, una issue o un registro. Si una copia de seguridad del Mac lo incluye, protege esa copia o exclúyelo (véase [seguridad](security.md)).

## Puntos de sustitución

Los scripts leen estas variables de entorno. Valen solo al ejecutar los scripts a mano o en las pruebas. El plist no lleva `EnvironmentVariables`, así que el servicio instalado usa siempre el intérprete y el fichero de entorno por defecto: con un intérprete o un fichero de entorno personalizados, `run-bot.sh` sale con 78 en bucle. `install.sh` solo usa `FCB_PYTHON` y `FCB_ENV_FILE` para comprobar que existen. `FCB_LOG_DIR` y `FCB_AGENTS_DIR` sí se aplican en `install.sh`; con un `FCB_LOG_DIR` personalizado, `check-secrets.sh` necesita la misma variable.

| Variable | Uso | Scripts |
| --- | --- | --- |
| `FCB_ENV_FILE` | Fichero de entorno con el token y el chat. | `run-bot.sh`, `install.sh`, `check-secrets.sh` |
| `FCB_PYTHON` | Intérprete de Python. Por defecto `.venv/bin/python` del repositorio. | `run-bot.sh`, `install.sh` |
| `FCB_AGENTS_DIR` | Directorio de LaunchAgents. Por defecto `~/Library/LaunchAgents`. | `install.sh`, `uninstall.sh` |
| `FCB_LOG_DIR` | Directorio de registros. Por defecto `~/Library/Logs/family-culture-bot`. | `install.sh`, `check-secrets.sh` |
| `FCB_LAUNCHCTL` | Sustituye a `launchctl` (dobles de prueba). | `install.sh`, `uninstall.sh` |
| `FCB_REPO_DIR` | Raíz del repositorio que se examina. | `check-secrets.sh` |

## Instalación

Desde la raíz del repositorio:

```bash
deploy/launchd/install.sh
```

El script genera el plist con las rutas absolutas de esta copia (sin secretos ni variables de entorno), lo deja en `~/Library/LaunchAgents/` con modo `600`, crea el directorio de registros con modo `700` y carga el servicio en el dominio `gui/<uid>`. Funciona con rutas que contienen espacios.

- Reinstalar sustituye el servicio anterior sin dejar dos copias. El `bootout` previo solo tolera «servicio no cargado» (código 113 o 3, o los mensajes «Could not find service» y «No such process»; macOS devuelve 3 y «No such process» cuando el servicio no está cargado). Cualquier otro fallo de `launchctl`, también el de `bootstrap`, termina con código distinto de 0 e indica el paso. Si `bootout` falla de verdad, el plist nuevo ya está escrito pero el servicio no se carga: corrige la causa y vuelve a instalar.
- Si el fichero de entorno no existe, el script lo avisa e instala igualmente; el servicio saldrá con error hasta que lo crees.

## Comprobar, parar y reiniciar

```bash
launchctl print gui/$(id -u)/local.family-culture-bot       # estado
launchctl kickstart -k gui/$(id -u)/local.family-culture-bot # reinicio
launchctl bootout gui/$(id -u)/local.family-culture-bot      # parada
```

Tras una parada con `bootout` el servicio no vuelve hasta que lo cargues de nuevo con `install.sh` o inicies sesión.

## Registros y conservación

- **Ubicación:** `~/Library/Logs/family-culture-bot/`, con la salida estándar y la de error del bot.
- **Contenido:** el bot no tiene logging propio: escribe en la salida de error solo los fallos de arranque y de configuración, que nombran la variable o la ruta; los mensajes fijos del mapa de zonas inválido, del token que Telegram rechaza (nombra `TELEGRAM_BOT_TOKEN`) y de un fallo inesperado del proceso, y los avisos de `run-bot.sh`. No incluyen nombre, chat, pregunta, texto del resumen, token ni clave de Groq; un fallo de Groq no escribe nada. Compruébalo con `check-secrets.sh`.
- **Conservación propuesta:** 56 días, el mismo plazo que el registro de envíos. No hay rotación automática: la purga es manual. Hazla al menos una vez al mes, con el servicio parado (`bootout`): purgar con el servicio en marcha puede desvincular un registro abierto. Vuelve a cargarlo con `install.sh`.

```bash
find ~/Library/Logs/family-culture-bot -type f -mtime +56 -delete
```

Para vaciar el registro del todo, para el servicio y borra los ficheros del directorio.

## Revisar incidentes

Lee los registros tras cada viernes y tras cualquier reinicio inesperado. Si ves un traceback, un token, una clave o un chat en un registro, o un envío a un chat que no es el tuyo, trátalo como incidente: para el servicio, ejecuta `check-secrets.sh`, rota el token con BotFather (y la clave de Groq en su consola, si aparece) y evalúalo según [docs/security.md](security.md) y la [DPIA](dpia.md).

Códigos de salida del bot: `0` normal, `1` fallo del registro de envíos o fallo inesperado del proceso, `2` configuración incompleta o inválida, incluido el mapa de zonas, o token rechazado por Telegram (véase el [uso](USAGE.md#códigos-de-salida)). `run-bot.sh` añade el `78` si falta el fichero de entorno, no tiene modo `600` o no existe el intérprete. Con el fichero de entorno sin las dos variables obligatorias, el bot sale con `0` y el servicio no se reinicia (véase «Fichero de entorno»).

### Bucle por configuración incompleta

Como `launchd` reinicia tras cualquier salida distinta de 0, una configuración incompleta (salida 2) o un fallo de arranque (salida 78) provoca un reintento cada 60 s (`ThrottleInterval`). Se reconoce en el registro de error por el mismo mensaje repetido cada minuto, que nombra la variable o la ruta que falta (nunca su valor). Un mapa de zonas inválido o un token que Telegram rechaza también salen con 2 y repiten su mensaje fijo cada minuto; en ese caso corrige `config/areas.yml` o el token. En los demás, corrige el fichero de entorno. Después reinicia con `kickstart -k`; el bucle cesa solo cuando el arranque tiene éxito. Para cortarlo antes, para el servicio con `bootout`.

## Registro de envíos

Para suprimirlo (ruta por defecto `data/delivery_log.db`, o la de `DELIVERY_LOG_PATH`): para el servicio con `bootout`, borra el fichero y arranca de nuevo con `install.sh`. Borrarlo con el servicio en marcha puede dejar al bot con un estado inconsistente. Sin registro, el bot puede repetir el envío del viernes.

## Actualización

```bash
git pull
.venv/bin/python -m pip install -e .
launchctl kickstart -k gui/$(id -u)/local.family-culture-bot
```

Si cambian los scripts o la plantilla, vuelve a ejecutar `install.sh`.

## Desinstalación

```bash
deploy/launchd/uninstall.sh
```

Descarga el servicio y borra el plist generado. Conserva el fichero de entorno, el registro de envíos y los registros. El `bootout` solo tolera «servicio no cargado»; con otro fallo, el script sale con código distinto de 0 y conserva el plist. Para borrar también los datos, elimina esos ficheros a mano.

## Mac suspendido o apagado

Con el Mac suspendido a la hora del envío no corre ningún proceso. Al reanudarse el mismo viernes, el programador envía en el arranque o en su siguiente vuelta del bucle de espera, que es de hasta 1 hora. El reintento de 30 minutos se aplica solo tras un fallo de entrega y solo si cae el mismo día. Si el Mac no está activo en todo el viernes, ese envío se pierde: el bot no lo prolonga a otro día. Para evitarlo, mantén el Mac despierto y con sesión iniciada ese día (por ejemplo, con la programación de encendido de Ajustes del Sistema > Batería o `pmset repeat wakeorpoweron`) y fija `WEEKLY_SEND_TIME` en una hora en que esté activo.

## Validación manual con envío real

La hace la persona titular, no ningún agente, con el token y el chat reales.

1. Completa antes las comprobaciones previas al uso real de la [DPIA](dpia.md#piloto-personal).
2. Crea el fichero de entorno (modo `600`) e instala con `install.sh`.
3. Comprueba con `launchctl print` que el servicio está cargado. Cierra sesión e inicia otra vez: el bot arranca solo.
4. Termina el proceso a la fuerza con `kill -9 <pid>` (el pid sale de `launchctl print`). `launchd` lo reinicia en menos de un minuto. Comprueba el reinicio con `launchctl print` (nuevo pid) y el registro.
5. Fuerza el envío: un viernes después de `WEEKLY_SEND_TIME` sin envío confirmado y con el registro de envíos vacío, o fija `WEEKLY_SEND_TIME` en una hora ya pasada ese viernes. Debe llegar al chat autorizado un resumen con fecha, lugar, precio, la edad (detectada del texto de la ficha o «sin detectar») y el enlace como la palabra «Más información» con hipervínculo, sin la URL a la vista.
6. Ejecuta `deploy/launchd/check-secrets.sh`. Busca el token, el chat y `GROQ_API_KEY` del fichero de entorno en el repositorio y en los registros, imprime solo rutas y resume; si una de esas variables falta o está vacía, avisa de que no la comprueba y sigue con las demás; sale con 1 si hay coincidencias, con 2 si falla la búsqueda y con 78 si el fichero de entorno falta o no tiene modo `600`. Una coincidencia por un chat numérico corto puede ser un falso positivo: revisa los ficheros que nombra.

## Lista de comprobación del primer resumen frente a Codex

Compara el primer resumen real con el de la tarea de Codex del mismo periodo, según la [línea base](weekly-search-baseline.md#lista-de-comparación-del-piloto). Anota en cada punto qué muestra Codex, qué muestra Telegram y la diferencia, sin copiar datos del perfil ni identificadores.

- [ ] **Misma ventana y mismos filtros:** fechas de inicio y fin, zonas, edad, tipos de actividad y presupuesto. La ventana del bot es del viernes al domingo siguiente (3 días inclusivos, por fecha de celebración); la de la tarea de Codex puede diferir.
- [ ] **Cobertura:** zonas y fuentes comprobadas, pendientes o incompletas, y actividades presentes en ambos o solo en uno.
- [ ] **Adecuación:** precio compatible con el perfil (la edad del bot sale solo si el título o la descripción la dicen, y si no «sin detectar»; la de Codex puede aparecer), fecha, hora y lugar correctos, sin actividades caducadas.
- [ ] **Enlaces:** el enlace es la palabra «Más información» con hipervínculo, no la URL, y cada uno abre la ficha municipal o la agenda que respalda la actividad.
- [ ] **Campos «sin confirmar»:** los datos que la fuente no verifica aparecen marcados y no inventados.
- [ ] **Duplicados:** sin fichas repetidas ni ya enviadas antes.
- [ ] **Puntualidad:** el resumen llegó el viernes a la hora prevista, o en el arranque tras una suspensión.

La comparación de dos viernes en paralelo y la retirada de la tarea de Codex quedan como cierre manual del paso 8 de la [hoja de ruta](ROADMAP.md), fuera de esta guía.
