#!/bin/bash
# Arranca el bot cargando el entorno desde un fichero fuera del repositorio.
# Nunca imprime valores del fichero de entorno ni activa trazas.
set -eu
umask 077

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(cd "$script_dir/../.." && pwd)"

env_file="${FCB_ENV_FILE:-$HOME/Library/Application Support/family-culture-bot/bot.env}"
python_bin="${FCB_PYTHON:-$repo_dir/.venv/bin/python}"

if [ ! -f "$env_file" ]; then
    echo "run-bot: no existe el fichero de entorno: $env_file" >&2
    exit 78
fi

# Modo octal del fichero (macOS: stat -f, GNU: stat -c).
mode="$(stat -f '%Lp' "$env_file" 2>/dev/null || stat -c '%a' "$env_file")"
if [ "$mode" != "600" ]; then
    echo "run-bot: el fichero de entorno debe tener modo 600: $env_file" >&2
    exit 78
fi

if [ ! -x "$python_bin" ]; then
    echo "run-bot: no existe el intérprete de Python: $python_bin" >&2
    exit 78
fi

set -a
# shellcheck disable=SC1090
. "$env_file"
set +a

cd "$repo_dir"
exec "$python_bin" -m family_culture_bot
