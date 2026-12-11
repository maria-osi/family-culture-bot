#!/bin/bash
# Busca el token, el identificador de chat y la clave de Groq del fichero de entorno en el
# repositorio y en los registros del servicio. Solo imprime rutas de ficheros,
# nunca valores. Sale con 1 si hay coincidencias.
# Puntos de sustitución: FCB_REPO_DIR, FCB_LOG_DIR, FCB_ENV_FILE.
set -eu
set +x
umask 077

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="${FCB_REPO_DIR:-$(cd "$script_dir/../.." && pwd)}"
log_dir="${FCB_LOG_DIR:-$HOME/Library/Logs/family-culture-bot}"
env_file="${FCB_ENV_FILE:-$HOME/Library/Application Support/family-culture-bot/bot.env}"

if [ ! -f "$env_file" ]; then
    echo "check-secrets: no existe el fichero de entorno: $env_file" >&2
    exit 78
fi

mode="$(stat -f '%Lp' "$env_file" 2>/dev/null || stat -c '%a' "$env_file")"
if [ "$mode" != "600" ]; then
    echo "check-secrets: el fichero de entorno debe tener modo 600: $env_file" >&2
    exit 78
fi

work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT

# Los valores van a ficheros de patrones (modo 600) y nunca por argv.
# printf es una orden interna: no crea un proceso con el valor en sus argumentos.
set -a
# shellcheck disable=SC1090
. "$env_file"
set +a
token_file="$work_dir/token"
chat_file="$work_dir/chat"
groq_file="$work_dir/groq"
: >"$token_file"
: >"$chat_file"
: >"$groq_file"
[ -z "${TELEGRAM_BOT_TOKEN:-}" ] || printf '%s\n' "$TELEGRAM_BOT_TOKEN" >"$token_file"
[ -z "${TELEGRAM_CHAT_ID:-}" ] || printf '%s\n' "$TELEGRAM_CHAT_ID" >"$chat_file"
[ -z "${GROQ_API_KEY:-}" ] || printf '%s\n' "$GROQ_API_KEY" >"$groq_file"
unset TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID GROQ_API_KEY

dirs=()
[ ! -d "$repo_dir" ] || dirs+=("$repo_dir")
[ ! -d "$log_dir" ] || dirs+=("$log_dir")

found=0
# scan NOMBRE FICHERO_PATRONES OPCIONES_GREP
scan() {
    local name="$1" patterns="$2" opts="$3" status=0 hits="$work_dir/hits"
    if [ ! -s "$patterns" ]; then
        echo "check-secrets: aviso: $name vacío o ausente en el fichero de entorno; no se comprueba" >&2
        return 0
    fi
    [ "${#dirs[@]}" -gt 0 ] || return 0
    grep -rI"$opts" -f "$patterns" \
        --exclude-dir=.git --exclude-dir=.venv --exclude-dir=.pytest_cache \
        --exclude-dir=.ruff_cache --exclude-dir=__pycache__ --exclude-dir=.mypy_cache \
        --exclude-dir=node_modules \
        -- "${dirs[@]}" >"$hits" 2>/dev/null || status=$?
    if [ "$status" -gt 1 ]; then
        echo "check-secrets: error al buscar $name" >&2
        exit 2
    fi
    if [ -s "$hits" ]; then
        found=1
        while IFS= read -r path; do
            echo "coincidencia ($name): $path"
        done <"$hits"
    fi
}

scan TELEGRAM_BOT_TOKEN "$token_file" lF
scan TELEGRAM_CHAT_ID "$chat_file" lwF
scan GROQ_API_KEY "$groq_file" lF

if [ "$found" -ne 0 ]; then
    echo "check-secrets: se encontraron coincidencias; revisa y limpia los ficheros indicados" >&2
    exit 1
fi
echo "check-secrets: sin coincidencias"
