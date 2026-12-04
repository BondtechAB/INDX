#!/usr/bin/env bash
# Prime bucket extension (an example extension): link its cfg next to INDX.
#   ~/INDX-Suite/extensions/prime_bucket/install.sh          install (link)
#   ~/INDX-Suite/extensions/prime_bucket/install.sh remove   uninstall (unlink)
# INDX's indx_includes.cfg includes indx/ext/*.cfg, so nothing else in printer.cfg changes.
# Needs INDX with the extension API (klipper_extras/indx_extension.py and indx_station.py,
# macros/indx_ext.cfg): run INDX's install.sh first after the update that brings them.
# Then restart Klipper.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
DST="$CONFIG_DIR/indx/ext/prime_bucket.cfg"
if [ "${1:-}" = "remove" ]; then
  if [ -L "$DST" ]; then rm "$DST"; echo "removed $DST: restart Klipper"; else echo "not installed"; fi
  exit 0
fi
MOD_DIR="$KLIPPER_DIR/klippy/extras"
[ -d "$KLIPPER_DIR/klippy/plugins" ] && MOD_DIR="$KLIPPER_DIR/klippy/plugins"
for m in indx_extension.py indx_station.py; do
  [ -e "$MOD_DIR/$m" ] || { echo "INDX's $m is not in $MOD_DIR: run INDX's install.sh first"; exit 1; }
done
[ -e "$CONFIG_DIR/indx/indx_ext.cfg" ] || { echo "INDX's indx_ext.cfg is not in $CONFIG_DIR/indx: run INDX's install.sh first"; exit 1; }
grep -qs '^\[include ext/\*\.cfg\]' "$CONFIG_DIR/indx/indx_includes.cfg" || { echo "indx_includes.cfg does not include ext/*.cfg: update INDX first"; exit 1; }
mkdir -p "$CONFIG_DIR/indx/ext"
ln -sfn "$HERE/prime_bucket.cfg" "$DST"
echo "linked $DST -> $HERE/prime_bucket.cfg: restart Klipper"
