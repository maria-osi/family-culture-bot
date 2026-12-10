#!/bin/bash
# Instala el LaunchAgent del bot: genera el plist con rutas absolutas (nunca
# secretos), lo deja en el directorio de LaunchAgents y lo carga en launchd.
# Puntos de sustitución: FCB_LAUNCHCTL, FCB_AGENTS_DIR, FCB_LOG_DIR,
# FCB_ENV_FILE, FCB_PYTHON.
set -eu
umask 077

label="local.family-culture-bot"
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(cd "$script_dir/../.." && pwd)"

launchctl_bin="${FCB_LAUNCHCTL:-launchctl}"
agents_dir="${FCB_AGENTS_DIR:-$HOME/Library/LaunchAgents}"
log_dir="${FCB_LOG_DIR:-$HOME/Library/Logs/family-culture-bot}"
env_file="${FCB_ENV_FILE:-$HOME/Library/Application Support/family-culture-bot/bot.env}"
python_bin="${FCB_PYTHON:-$repo_dir/.venv/bin/python}"
template="$script_dir/$label.plist.template"
plist="$agents_dir/$label.plist"

fail() {
    echo "install: $1" >&2
    exit 1
}

# Rutas que no se pueden representar sin ambigüedad en el plist o en sed.
check_path() {
    case "$2" in
        *[\<\>\&\"\'\\\|]* | *$'\n'* | *$'\r'* | *$'\t'*)
            fail "la ruta de $1 contiene caracteres no admitidos (< > & \" ' \\ | o control): $2"
            ;;
    esac
}

check_path "el repositorio" "$repo_dir"
check_path "los registros" "$log_dir"

[ -f "$template" ] || fail "falta la plantilla: $template"
[ -x "$script_dir/run-bot.sh" ] || fail "run-bot.sh no es ejecutable: $script_dir/run-bot.sh"
[ -x "$python_bin" ] || fail "no existe el intérprete de Python: $python_bin"

if [ ! -f "$env_file" ]; then
    echo "install: aviso: no existe el fichero de entorno: $env_file" >&2
    echo "install: créalo con modo 600 (NOMBRE=valor, como .env.example); hasta entonces el servicio saldrá con error." >&2
fi

mkdir -p "$log_dir" || fail "no se pudo crear el directorio de registros: $log_dir"
chmod 700 "$log_dir" || fail "no se pudo ajustar el modo del directorio de registros: $log_dir"
mkdir -p "$agents_dir" || fail "no se pudo crear el directorio de LaunchAgents: $agents_dir"

# Se genera en un temporal del mismo directorio y se mueve al validarlo,
# para no dejar nunca un plist a medias.
tmp_plist="$(mktemp "$agents_dir/.$label.XXXXXX")" || fail "no se pudo crear el plist temporal en: $agents_dir"
trap 'rm -f "$tmp_plist"' EXIT

sed -e "s|__REPO_DIR__|$repo_dir|g" -e "s|__LOG_DIR__|$log_dir|g" "$template" >"$tmp_plist" \
    || fail "no se pudo generar el plist"
if grep -q '__[A-Z_]*__' "$tmp_plist"; then
    fail "el plist generado conserva marcadores sin sustituir"
fi
if command -v plutil >/dev/null 2>&1; then
    plutil -lint "$tmp_plist" >/dev/null || fail "el plist generado no es válido"
fi
chmod 600 "$tmp_plist"
mv -f "$tmp_plist" "$plist" || fail "no se pudo escribir el plist: $plist"

domain="gui/$(id -u)"

# Descarga el servicio anterior. Solo se tolera "servicio no cargado" (código
# 113 o 3, o los mensajes "Could not find service" y "No such process"); cualquier otro fallo de bootout aborta.
if bootout_out="$("$launchctl_bin" bootout "$domain/$label" 2>&1)"; then
    :
else
    bootout_rc=$?
    case "$bootout_rc:$bootout_out" in
        113:* | 3:* | *"Could not find service"* | *"No such process"*) ;;
        *) fail "falló launchctl bootout para $domain/$label (código $bootout_rc)" ;;
    esac
fi

if ! "$launchctl_bin" bootstrap "$domain" "$plist"; then
    fail "falló launchctl bootstrap para $plist"
fi

echo "install: servicio $label instalado en $plist"
echo "install: registros en $log_dir"
