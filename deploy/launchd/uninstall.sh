#!/bin/bash
# Descarga el LaunchAgent y borra el plist generado. Conserva el fichero de
# entorno, el registro de envíos y los registros del servicio.
# Puntos de sustitución: FCB_LAUNCHCTL, FCB_AGENTS_DIR.
set -eu
umask 077

label="local.family-culture-bot"
launchctl_bin="${FCB_LAUNCHCTL:-launchctl}"
agents_dir="${FCB_AGENTS_DIR:-$HOME/Library/LaunchAgents}"
plist="$agents_dir/$label.plist"
domain="gui/$(id -u)"

# Solo se tolera "servicio no cargado" (código 113 o 3, o los mensajes
# "Could not find service" y "No such process").
# Cualquier otro fallo de bootout sale con error y conserva el plist.
if bootout_out="$("$launchctl_bin" bootout "$domain/$label" 2>&1)"; then
    :
else
    bootout_rc=$?
    case "$bootout_rc:$bootout_out" in
        113:* | 3:* | *"Could not find service"* | *"No such process"*) ;;
        *)
            echo "uninstall: falló launchctl bootout para $domain/$label (código $bootout_rc); no se borra el plist" >&2
            exit 1
            ;;
    esac
fi

rm -f "$plist" || {
    echo "uninstall: no se pudo borrar el plist: $plist" >&2
    exit 1
}

echo "uninstall: servicio $label retirado; el fichero de entorno, el registro de envíos y los registros se conservan"
