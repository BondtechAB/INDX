#!/usr/bin/env bash
# INDX install and update links. Run from the INDX checkout:
#   git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite && ~/INDX-Suite/install.sh
# Safe to run again (an update that brings new files needs it; the INDX Suite interface's
# Updates card does the same through Moonraker).
#
# Two install levels:
#   install.sh                the full install (recommended): everything below
#   install.sh --macros-only  INDX Macros: the INDX macros on stock Kalico, no
#                             INDX Python: no Klipper module, no Moonraker
#                             component, so no INDX Suite interface either. The full
#                             install's macro files (indx_suite*.cfg,
#                             indx_ext*.cfg, indx_heat_watch*.cfg: macros that
#                             only run with INDX's modules) are not linked, so
#                             those macros do not exist there;
#                             indx_macros_only.cfg is linked instead. An
#                             earlier full install's module, component
#                             and macro file links are removed. Run it again
#                             after an update (new macro files need a link).
#                             [EL-UI-008] [EL-UI-013]
# The two are alternatives: run one of them, not both. Over a full install,
# --macros-only stops and changes nothing; install.sh --macros-only --downgrade
# goes down to INDX Macros on purpose (the Python modules and the INDX Suite interface are
# removed). [EL-UI-039]
#
# It links, never copies, so a git pull (Moonraker's update manager) updates
# everything in place:
#   macros/*.cfg (not indx.cfg)  -> ~/printer_data/config/indx/
#   klipper_extras/indx_*.py, xy_dual_stall.py, scanner_z_seek.py, tmc_sg_log.py
#                                -> ~/klipper/klippy/plugins/ (Kalico; extras/ on Klipper)
#   moonraker_extras/*.py        -> ~/moonraker/moonraker/components/
#   klipperscreen/indx.conf      -> ~/printer_data/config/indx/KlipperScreen-indx.conf
#                                   (KlipperScreen.conf gets its [include])
# Your own indx.cfg is copied from the template only when there is none. An
# existing one is brought up to the template, keeping its values, with a
# backup first (tools/indx_migrate.py).
# moonraker.conf gets [indx] and [update_manager indx] when missing.
# install.sh --uninstall removes what the installer added (see the block after the options).
# Paths: KLIPPER_DIR, MOONRAKER_DIR, CONFIG_DIR override the defaults.
# The full install stops on a Klipper folder that is not Kalico unless
# INDX_ALLOW_MAINLINE=1 is set (or y is answered at a terminal).
set -euo pipefail
MODE=full
DOWNGRADE=0
UNINSTALL=0
DRY=0
for a in "$@"; do
  case "$a" in
    --macros-only) MODE=macros ;;
    --downgrade) DOWNGRADE=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d'; exit 0 ;;
    *) echo "Unknown option $a (install.sh for the full install, or install.sh --macros-only for INDX Macros)"; exit 1 ;;
  esac
done
if [ "$DOWNGRADE" = 1 ] && [ "$MODE" != macros ]; then
  echo "--downgrade goes with --macros-only: install.sh --macros-only --downgrade (the full install has nothing to go down from)"; exit 1
fi
if [ "$DRY" = 1 ] && [ "$UNINSTALL" != 1 ]; then
  echo "--dry-run goes with --uninstall: install.sh --uninstall --dry-run"; exit 1
fi
if [ "$UNINSTALL" = 1 ] && { [ "$MODE" != full ] || [ "$DOWNGRADE" = 1 ]; }; then
  echo "--uninstall stands alone: install.sh --uninstall (and --dry-run to only list what it would do)"; exit 1
fi
REPO="$(cd "$(dirname "$0")" && pwd)"
MOONRAKER_DIR="${MOONRAKER_DIR:-$HOME/moonraker}"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"

# install.sh --uninstall removes what this installer added and nothing else
# [EL-SET-087]: the links into this checkout (INDX config folder, Klipper
# modules, Moonraker components, the KlipperScreen file), [indx] and
# [update_manager indx] in moonraker.conf, the INDX entry in Mainsail's
# sidebar, the INDX include in KlipperScreen.conf and the INDX dashboard
# webcam. printer.cfg, indx.cfg, the saved-variables file, calibration,
# the user's own files and this checkout are never touched. It stops before
# removing anything while printer.cfg still includes indx/...: without the
# links Klipper would not start. Safe to run again.
if [ "$UNINSTALL" = 1 ]; then
  _n=0
  _stamp="$(date +%Y%m%d)"
  _did() { if [ "$DRY" = 1 ]; then echo "  would $1"; else echo "  $2"; fi; _n=$((_n + 1)); }
  # a link into this checkout, whether or not its target still exists
  _ours() { [ -L "$1" ] && case "$(readlink "$1")" in "$REPO"/*) return 0 ;; esac; return 1; }
  _mods=
  for f in "$REPO"/klipper_extras/*.py; do [ -e "$f" ] && _mods="$_mods $(basename "$f" .py)"; done
  # 1. printer.cfg first: the include lines go before the links do
  _inc=$(for f in "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR"/*.cfg; do
    [ -f "$f" ] && grep -nE '^[[:space:]]*\[include[[:space:]]+indx/' "$f" 2>/dev/null | sed "s|^|$f:|"
  done | sort -u) || true
  _stop=0
  if [ -n "$_inc" ]; then
    _stop=1
    echo "These lines in your config still include INDX:"
    echo "$_inc" | sed 's/^/  /'
    echo "Removing INDX's links now would stop Klipper from starting. Remove those lines, and everything else in your config that is INDX's, then run install.sh --uninstall again."
    echo "What else in your config is INDX's: the sections of INDX's Klipper modules (for example [indx_clog], [indx_preflight], [scanner_z_seek], [indx_tool_align], [xy_dual_stall], [indx_dock_sensor], [tmc_sg_log]), and [force_move] if you added it only for INDX on mainline Klipper."
    _sec=$(for f in "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR"/*.cfg; do
      [ -f "$f" ] || continue
      for m in $_mods; do grep -qE "^\[$m([[:space:]][^]]*)?\]" "$f" 2>/dev/null && echo "[$m] ($f)"; done
    done | sort -u) || true
    if [ -n "$_sec" ]; then echo "Found in your config now:"; echo "$_sec" | sed 's/^/  /'; fi
    if [ "$DRY" != 1 ]; then echo "Stopped. Nothing was changed."; exit 1; fi
    echo "(--dry-run: the list below is what would be removed once those lines are gone)"
  fi
  echo "INDX uninstall from $REPO$([ "$DRY" = 1 ] && echo " (dry run: nothing is changed)")"
  # 2. the links into this checkout
  for _d in "$CONFIG_DIR/indx" "$CONFIG_DIR/indx/ext"; do
    for l in "$_d"/*; do
      if _ours "$l"; then
        _did "remove the link $l" "removed the link $l"
        [ "$DRY" = 1 ] || rm "$l"
      fi
    done
  done
  for _k in "$MOONRAKER_DIR/moonraker/components"; do
    for l in "$_k"/*; do
      if _ours "$l"; then _did "remove the link $l" "removed the link $l"; [ "$DRY" = 1 ] || rm "$l"; fi
    done
  done
  _kdirs=
  if [ -n "${KLIPPER_DIR:-}" ]; then _kdirs="$KLIPPER_DIR"; else
    for _d in "$HOME/klipper" "$HOME/kalico" "$HOME"/kalico-*; do [ -d "$_d/klippy" ] && _kdirs="$_kdirs $_d"; done
  fi
  for _kd in $_kdirs; do
    for _sub in plugins extras; do
      for l in "$_kd/klippy/$_sub"/*; do
        if _ours "$l"; then _did "remove the link $l" "removed the link $l"; [ "$DRY" = 1 ] || rm "$l"; fi
      done
    done
  done
  # the INDX config folder and its ext/ folder go only when nothing of the user's is in them
  for _d in "$CONFIG_DIR/indx/ext" "$CONFIG_DIR/indx"; do
    if [ -d "$_d" ] && [ -z "$(ls -A "$_d" 2>/dev/null)" ]; then
      _did "remove the empty folder $_d" "removed the empty folder $_d"
      [ "$DRY" = 1 ] || rmdir "$_d"
    fi
  done
  # a dry run does not remove the links, so the folders only count as empty after them
  # 3. moonraker.conf: [indx], and [update_manager indx] when it is this checkout's
  MC="$CONFIG_DIR/moonraker.conf"
  if [ -f "$MC" ]; then
    _res=$(python3 - "$MC" "$REPO" "$DRY" "$_stamp" <<'PY'
import re, shutil, sys
p, repo, dry, stamp = sys.argv[1:5]
lines = open(p, encoding="utf-8").read().split("\n")
def sections(ls):
    """(start, end, header) of every section: a header line to the next header."""
    idx = [i for i, l in enumerate(ls) if re.match(r"^\[[^\]]+\]", l)]
    return [(i, (idx[k + 1] if k + 1 < len(idx) else len(ls)), ls[i].strip()) for k, i in enumerate(idx)]
drop, notes = [], []
for a, b, h in sections(lines):
    # a comment block right above the next header, with a blank line before
    # it, belongs to that section, not to this one: it stays
    e = b
    while e > a + 1 and lines[e - 1].lstrip().startswith("#"):
        e -= 1
    if a + 1 < e < b and not lines[e - 1].strip():
        b = e
    body = lines[a:b]
    if h == "[indx]":
        drop.append((a, b)); notes.append("[indx]")
    elif h == "[update_manager indx]":
        path = next((l.split(":", 1)[1].strip() for l in body if re.match(r"^path\s*:", l)), "")
        if path.rstrip("/") == repo.rstrip("/"):
            drop.append((a, b)); notes.append("[update_manager indx]")
        else:
            print("left [update_manager indx] (its path is %s, not this checkout)" % path)
if not drop:
    print("none")
    sys.exit(0)
if dry != "1":
    bk = "%s.before-uninstall-%s" % (p, stamp)
    shutil.copy2(p, bk)
    out = []
    for i, l in enumerate(lines):
        if any(a <= i < b for a, b in drop):
            continue
        out.append(l)
    # the blank line the installer put before a section goes with it
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    open(p, "w", encoding="utf-8").write(text.rstrip("\n") + "\n")
    print("removed " + ", ".join(notes) + " (backed up as %s)" % bk)
else:
    print("would remove " + ", ".join(notes))
PY
) || _res="not changed (moonraker.conf could not be read)"
    case "$_res" in
      none) echo "  moonraker.conf: nothing of INDX's in it" ;;
      *) echo "  moonraker.conf: $_res"; case "$_res" in removed*|would*) _n=$((_n + 1)) ;; esac ;;
    esac
  fi
  # 4. Mainsail's sidebar entry
  NAVI="$CONFIG_DIR/.theme/navi.json"
  if [ -f "$NAVI" ]; then
    _res=$(python3 - "$NAVI" "$DRY" <<'PY'
import json, sys
p, dry = sys.argv[1:3]
try:
    navi = json.load(open(p))
except ValueError:
    print("left (navi.json is not valid JSON)"); sys.exit(0)
if not isinstance(navi, list):
    print("none"); sys.exit(0)
keep = [e for e in navi if not (isinstance(e, dict) and e.get("title") == "INDX" and e.get("href") in ("/server/indx/web/", "/indx/"))]
if len(keep) == len(navi):
    print("none"); sys.exit(0)
if dry != "1":
    json.dump(keep, open(p, "w"), indent=2)
    print("removed the INDX entry")
else:
    print("would remove the INDX entry")
PY
) || _res="not changed"
    case "$_res" in
      none) echo "  Mainsail sidebar: no INDX entry" ;;
      *) echo "  Mainsail sidebar: $_res"; case "$_res" in removed*|would*) _n=$((_n + 1)) ;; esac ;;
    esac
  fi
  # 5. KlipperScreen.conf: the include line the installer put at the top
  KS="$CONFIG_DIR/KlipperScreen.conf"
  if [ -f "$KS" ] && grep -q '^\[include indx/KlipperScreen-indx.conf\]' "$KS"; then
    if [ "$DRY" = 1 ]; then echo "  would remove the INDX include from KlipperScreen.conf"; else
      cp "$KS" "$KS.before-uninstall-$_stamp"
      # the include line and the one blank line the installer put after it
      awk 'BEGIN{skip=0} /^\[include indx\/KlipperScreen-indx\.conf\]/ {skip=1; next} skip==1 && /^$/ {skip=0; next} {skip=0; print}' "$KS" > "$KS.indx-tmp" && mv "$KS.indx-tmp" "$KS"
      echo "  removed the INDX include from KlipperScreen.conf (backed up as $KS.before-uninstall-$_stamp)"
    fi
    _n=$((_n + 1))
  fi
  # 6. the INDX dashboard webcam (Moonraker must be running)
  _res=$(python3 - "${INDX_MOONRAKER_URL:-http://127.0.0.1:7125}" "$DRY" <<'PY'
import json, sys, urllib.request, urllib.parse
base, dry = sys.argv[1:3]
try:
    cams = json.load(urllib.request.urlopen(base + "/server/webcams/list", timeout=5))["result"]["webcams"]
    mine = [c for c in cams if c.get("name") == "INDX" and str(c.get("service", "")).lower() == "iframe"
            and "/server/indx/web/card.html" in (c.get("stream_url") or "")]
    if not mine:
        print("none")
    elif dry == "1":
        print("would remove the INDX webcam")
    else:
        req = urllib.request.Request(base + "/server/webcams/item?name=" + urllib.parse.quote("INDX"), method="DELETE")
        urllib.request.urlopen(req, timeout=5).read()
        print("removed the INDX webcam")
except Exception as e:
    print("unreachable: %s" % e)
PY
) || _res="unreachable"
  case "$_res" in
    none) echo "  webcam: no INDX card webcam" ;;
    unreachable*) echo "  webcam: not checked, Moonraker did not answer ($_res). If the INDX webcam is still in Mainsail or Fluidd, delete it under Settings, Webcams." ;;
    *) echo "  webcam: $_res"; _n=$((_n + 1)) ;;
  esac
  echo
  if [ "$DRY" = 1 ]; then
    echo "Dry run: $_n things would be removed. Nothing was changed."
  elif [ "$_n" = 0 ]; then
    echo "Nothing of INDX's was found: it is already uninstalled."
  else
    echo "Removed $_n things."
  fi
  echo "Left as they are: printer.cfg and your other .cfg files, indx/indx.cfg with your settings, your saved-variables file and the calibration in it (also the SAVE_CONFIG block in printer.cfg), backups the installer made (.before-indx-link, .before-uninstall-*, earlier indx.cfg backups), and this folder: $REPO (delete it yourself if you want it gone)."
  echo "Then restart the Moonraker and Klipper services (sudo systemctl restart moonraker klipper)."
  [ "$_stop" = 1 ] && exit 1
  exit 0
fi

# The folder a service really runs is the one that holds the klippy/klippy.py it
# starts, which is not always its WorkingDirectory [EL-SET-060]: a service can
# keep an old working directory and start another checkout through its
# environment file. Nothing from a unit or an environment file is executed or
# sourced, the files are only read. INDX_PROC_ROOT is for the tests.
_PROC_ROOT="${INDX_PROC_ROOT:-/proc}"
# the first word that is a klippy/klippy.py path, quotes and NAME= prefixes dropped
_kp_word() { tr -d "\"'" | tr ' \t' '\n\n' | sed 's/^[A-Za-z_]*\(\[\]\)\{0,1\}=//' | grep -m1 'klippy/klippy\.py$' || true; }
# a klippy.py that exists names the checkout two levels above it
_kp_try() { [ -n "${1:-}" ] && [ -f "$1" ] && _svc_dir=$(dirname "$(dirname "$1")"); }
# the environment files the unit names (a missing one is skipped, optional or not)
_kp_env() {
  local out f kp
  out=$(systemctl show -p EnvironmentFiles "$1" 2>/dev/null | sed 's/^EnvironmentFiles=//') || true
  while IFS= read -r f; do
    f=${f% (ignore_errors=*}; f=${f#-}
    [ -n "$f" ] && [ -f "$f" ] || continue
    kp=$(grep -E '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=' "$f" | sed 's/^[^=]*=//' | _kp_word) || true
    _kp_try "$kp" && return 0
  done <<EOF2
$out
EOF2
  return 1
}
# the running process's command line
_kp_proc() {
  local pid cmd
  pid=$(systemctl show -p MainPID "$1" 2>/dev/null | sed 's/^MainPID=//')
  case "$pid" in ''|0|*[!0-9]*) return 1 ;; esac
  cmd=$(tr '\0' '\n' < "$_PROC_ROOT/$pid/cmdline" 2>/dev/null | grep -m1 'klippy/klippy\.py$') || return 1
  [ -f "$cmd" ] || cmd="$(readlink -f "$_PROC_ROOT/$pid/cwd" 2>/dev/null)/$cmd"
  _kp_try "$cmd"
}
# sets _svc_dir to the folder service $1 runs (empty when it cannot tell)
_svc_klippy_dir() {
  local svc="$1" wd
  _svc_dir=
  wd=$(systemctl show -p WorkingDirectory "$svc" 2>/dev/null | sed 's/^WorkingDirectory=//; s/^!//' | xargs 2>/dev/null) || true
  _kp_try "$(systemctl show -p ExecStart "$svc" 2>/dev/null | _kp_word)" ||
    _kp_env "$svc" || _kp_proc "$svc" || true
  if [ -n "$_svc_dir" ]; then
    if [ -n "$wd" ] && [ "$(readlink -f "$wd" 2>/dev/null || echo "$wd")" != "$(readlink -f "$_svc_dir" 2>/dev/null || echo "$_svc_dir")" ]; then
      echo "The $svc service runs $_svc_dir (its working directory is $wd): using $_svc_dir."
    fi
  elif [ -n "$wd" ] && [ -f "$wd/klippy/klippy.py" ]; then
    _svc_dir="$wd"
  fi
}

# Detect the Klipper/Kalico checkout unless the caller set KLIPPER_DIR.
if [ -z "${KLIPPER_DIR:-}" ]; then
  _kd_found=
  _kd_count=0
  # 1. The folder the running klipper or kalico service runs: the klippy.py it
  #    starts (ExecStart, an environment file, the process), else its working directory.
  for _svc in klipper klipper-1 kalico kalico-1; do
    if systemctl is-active --quiet "$_svc" 2>/dev/null; then
      _svc_klippy_dir "$_svc"
      _wd="$_svc_dir"
      if [ -n "$_wd" ] && [ -f "$_wd/klippy/klippy.py" ]; then
        _rc=$(readlink -f "$_wd" 2>/dev/null || echo "$_wd")
        _already=0
        for _u in $_kd_found; do
          [ "$(readlink -f "$_u" 2>/dev/null || echo "$_u")" = "$_rc" ] && { _already=1; break; }
        done
        if [ $_already -eq 0 ]; then
          _kd_found="$_kd_found $_wd"
          _kd_count=$((_kd_count + 1))
        fi
      fi
    fi
  done
  # 2. Common checkout names when the service did not resolve it.
  if [ "$_kd_count" -eq 0 ]; then
    for _d in "$HOME/klipper" "$HOME/kalico"; do
      [ -f "$_d/klippy/klippy.py" ] || continue
      _kd_found="$_kd_found $_d"; _kd_count=$((_kd_count + 1))
    done
    for _d in "$HOME"/kalico-*; do
      [ -f "$_d/klippy/klippy.py" ] || continue
      _kd_found="$_kd_found $_d"; _kd_count=$((_kd_count + 1))
    done
  fi
  if [ "$_kd_count" -eq 0 ]; then
    echo "No Klipper or Kalico checkout found (tried common names: set KLIPPER_DIR)"; exit 1
  elif [ "$_kd_count" -gt 1 ]; then
    echo "Several Klipper/Kalico checkouts found:$_kd_found"
    echo "Set KLIPPER_DIR to pick one."; exit 1
  else
    KLIPPER_DIR=$(echo "$_kd_found" | xargs)
    echo "Detected Klipper at $KLIPPER_DIR"
  fi
fi

unlink_ours() {
  # a link into this checkout only, never a file of the user's
  local dst="$1"
  if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$REPO/$2")" ]; then
    rm "$dst"; echo "  removed $dst"
  fi
}

link() {
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then return; fi
  if [ -e "$dst" ] && [ ! -L "$dst" ]; then mv "$dst" "$dst.before-indx-link"; echo "  kept your $dst as $dst.before-indx-link"; fi
  ln -sfn "$src" "$dst"
  echo "  linked $dst"
}

[ -d "$KLIPPER_DIR/klippy/extras" ] || { echo "No Klipper at $KLIPPER_DIR (set KLIPPER_DIR)"; exit 1; }

# The full install needs Kalico. Is this folder Kalico? Decided from its content,
# never its name or remote: Kalico's src/Kconfig has the INDX heater option
# (WANT_INDX_HEATER), the code the toolboard firmware is built from; mainline
# Klipper has none, so the toolboard firmware cannot be built there.
# INDX Macros does not need it. INDX_ALLOW_MAINLINE=1 (or answering y at a
# terminal) goes on anyway.
if [ "$MODE" = full ] && ! grep -qs 'INDX_HEATER' "$KLIPPER_DIR/src/Kconfig"; then
  _kv=$(git -C "$KLIPPER_DIR" describe --tags --always 2>/dev/null || true)
  echo "This Klipper folder is not Kalico: $KLIPPER_DIR (version ${_kv:-unknown})."
  echo "The full install needs Kalico: mainline Klipper has no INDX heater code, so the INDX toolboard firmware cannot be built there."
  echo "Switch to Kalico first: the section \"If Your Printer Runs Mainline Klipper\" in $REPO/docs/beta-install.md."
  echo "INDX Macros runs on mainline Klipper: bash $REPO/install.sh --macros-only"
  if [ "${INDX_ALLOW_MAINLINE:-}" = 1 ]; then
    echo "INDX_ALLOW_MAINLINE=1 is set: going on with the full install."
  elif [ -t 0 ]; then
    printf 'Run the full install anyway? [y/N] '
    read -r _ans || _ans=
    case "$_ans" in y|Y|yes|YES) ;; *) echo "Stopped. Nothing was changed."; exit 1 ;; esac
  else
    echo "Stopped. Nothing was changed. To run the full install anyway, run it again with INDX_ALLOW_MAINLINE=1 in front of the command."
    exit 1
  fi
fi
# The modules the full install links into Klipper (the same list as further
# down); each is also the name of the printer.cfg section that loads it.
_full_modules() {
  local f
  for f in "$REPO"/klipper_extras/indx_*.py "$REPO"/klipper_extras/xy_dual_stall.py "$REPO"/klipper_extras/scanner_z_seek.py "$REPO"/klipper_extras/tmc_sg_log.py; do
    [ -e "$f" ] && basename "$f" .py
  done
}

# Is $1 a link that points into this checkout, at $2 (the test unlink_ours uses)
_is_ours() { [ -L "$1" ] && [ "$(readlink -f "$1")" = "$(readlink -f "$REPO/$2")" ]; }

# Is a full install from this checkout here? It leaves links to its Klipper
# modules (in plugins/ or extras/), a link to the Moonraker component, and [indx]
# in moonraker.conf. Sets _full_why to what was found; fails when nothing was.
_full_present() {
  local m f n=0
  _full_why=
  for m in $(_full_modules); do
    if _is_ours "$KLIPPER_DIR/klippy/plugins/$m.py" "klipper_extras/$m.py" || _is_ours "$KLIPPER_DIR/klippy/extras/$m.py" "klipper_extras/$m.py"; then
      n=$((n + 1))
    fi
  done
  [ "$n" -gt 0 ] && _full_why="$_full_why $n INDX Klipper modules,"
  for f in "$REPO"/moonraker_extras/*.py; do
    [ -e "$f" ] || continue
    if _is_ours "$MOONRAKER_DIR/moonraker/components/$(basename "$f")" "moonraker_extras/$(basename "$f")"; then
      _full_why="$_full_why the Moonraker component,"
      break
    fi
  done
  if grep -qs '^\[indx\]' "$CONFIG_DIR/moonraker.conf"; then _full_why="$_full_why [indx] in moonraker.conf,"; fi
  [ -n "$_full_why" ]
}

# The printer.cfg sections that load the full install's modules, in printer.cfg
# and the .cfg files beside it (includes are not followed). One per line:
# "[section] (file)".
_module_sections() {
  local f m
  for f in "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR"/*.cfg; do
    [ -f "$f" ] || continue
    for m in $(_full_modules); do
      if grep -qE "^\[$m([[:space:]][^]]*)?\]" "$f" 2>/dev/null; then echo "[$m] ($f)"; fi
    done
  done | sort -u
}

# The INDX LCD menu include, printed under its own sentence after the block of
# required includes [EL-SET-085]: Klipper refuses [menu] sections without a
# [display], so a pasted block must not hold it. Printed when printer.cfg (or a
# .cfg beside it) has a [display]; with printer.cfg unreadable the condition
# comes first; with a readable printer.cfg and no [display] it is not printed.
_menu_text() {
  local f found=0
  if [ ! -r "$CONFIG_DIR/printer.cfg" ]; then
    echo
    echo "Only if your printer has an LCD display ([display] in printer.cfg; the installer could not read printer.cfg), add this line as well, for the INDX LCD menu:"
    echo "  [include indx/indx_menu.cfg]"
    return 0
  fi
  for f in "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR"/*.cfg; do
    if [ -f "$f" ] && grep -qE '^\[display\]' "$f" 2>/dev/null; then found=1; fi
  done
  if [ "$found" = 1 ]; then
    echo
    echo "Your printer.cfg has a [display]. For the INDX LCD menu, add this line as well:"
    echo "  [include indx/indx_menu.cfg]"
  fi
  return 0
}

# INDX Macros over a full install is a step down: stop before anything changes
# unless --downgrade says it is meant.
if [ "$MODE" = macros ] && [ "$DOWNGRADE" != 1 ] && _full_present; then
  echo "A full install from $REPO is here (found:${_full_why%,})."
  echo "install.sh --macros-only would remove INDX's Python modules, the Moonraker component and the INDX Suite interface."
  echo "Sections in your printer.cfg that need those modules would then stop Klipper from starting."
  _sec=$(_module_sections)
  if [ -n "$_sec" ]; then
    echo "These are in your config now:"
    echo "$_sec" | sed 's/^/  /'
  else
    echo "None were found in $CONFIG_DIR/printer.cfg or the .cfg files beside it."
  fi
  echo "To go down to INDX Macros on purpose, run it again with: bash $REPO/install.sh --macros-only --downgrade"
  echo "To keep the full install, run nothing more."
  echo "Stopped. Nothing was changed."
  exit 1
fi
echo "INDX from $REPO ($([ "$MODE" = macros ] && echo "INDX Macros" || echo "full install"))"

echo "Macros -> $CONFIG_DIR/indx"
mkdir -p "$CONFIG_DIR/indx"
# ext/ is where extensions put their cfg; indx_includes.cfg includes ext/*.cfg,
# and a client that follows that include asks Moonraker for the folder (an error
# in its log when it is missing), so it exists, empty, from the first install.
mkdir -p "$CONFIG_DIR/indx/ext"
# An extension's link made from another INDX folder (the closed beta's folder,
# a renamed folder) points nowhere once that folder is gone, and
# Klipper does not start on an include it cannot read: such a link moves to
# the same extension in this folder.
for l in "$CONFIG_DIR"/indx/ext/*.cfg; do
  [ -L "$l" ] || continue
  t="$(readlink "$l")"
  case "$t" in "$REPO"/*) continue ;; esac
  for e in "$REPO"/extensions/*/"$(basename "$l")"; do
    [ -f "$e" ] || continue
    case "$t" in
      */extensions/"$(basename "$(dirname "$e")")"/"$(basename "$l")") ln -sfn "$e" "$l"; echo "  relinked $l (was $t)" ;;
    esac
  done
done
# INDX Macros has no INDX Klipper modules, so Klipper refuses the extension
# sections ([indx_extension], [indx_station], [indx_dock_sensor]) that
# indx_includes.cfg would include from ext/. A link to one of INDX's own
# extensions, or to a file with such a section, is removed (what it pointed at
# stays, and is named); a file of your own with such a section is renamed to
# <name>.full-install (or .full-install.2 and on when that name is taken),
# which ext/*.cfg no longer includes; every other file and link of yours
# stays as it is.
ext_sections() { grep -qE '^\[(indx_extension|indx_station|indx_dock_sensor)([[:space:]][^]]*)?\]' "$1" 2>/dev/null; }
if [ "$MODE" = macros ]; then
  for l in "$CONFIG_DIR"/indx/ext/*.cfg; do
    [ -e "$l" ] || [ -L "$l" ] || continue
    if [ -L "$l" ]; then
      t="$(readlink "$l")"
      ours=0
      case "$t" in "$REPO"/extensions/*|*/extensions/*/"$(basename "$l")") ours=1 ;; esac
      if [ "$ours" = 1 ] || ext_sections "$l"; then
        rm "$l"
        echo "  removed the extension link $l (it pointed at $t, which is left as it is): link it again after going back to the full install"
      fi
    elif ext_sections "$l"; then
      n="$l.full-install"; i=2
      while [ -e "$n" ] || [ -L "$n" ]; do n="$l.full-install.$i"; i=$((i + 1)); done
      mv "$l" "$n"
      if [ "$n" = "$l.full-install" ]; then
        echo "  renamed your $l to $(basename "$n"): it has extension sections INDX Macros cannot load; rename it back after going back to the full install"
      else
        echo "  renamed your $l to $(basename "$n"), since $(basename "$l").full-install is there already and is kept: it has extension sections INDX Macros cannot load; rename it back after going back to the full install"
      fi
    fi
  done
fi
for f in "$REPO"/macros/*.cfg; do
  b="$(basename "$f")"
  [ "$b" = "indx.cfg" ] && continue
  # The full install's files: indx_suite.cfg loads the INDX modules, the
  # others hold macros that only run with them (full install only).
  # indx_macros_only.cfg has M104/M109 as macros (INDX Macros only)
  case "$b" in indx_suite*.cfg|indx_ext*.cfg|indx_heat_watch*.cfg) suite=1 ;; *) suite=0 ;; esac
  if [ "$MODE" = macros ] && [ "$suite" = 1 ]; then unlink_ours "$CONFIG_DIR/indx/$b" "macros/$b"; continue; fi
  if [ "$MODE" = full ] && [ "$b" = "indx_macros_only.cfg" ]; then unlink_ours "$CONFIG_DIR/indx/$b" "macros/$b"; continue; fi
  link "$f" "$CONFIG_DIR/indx/$b"
done
if [ ! -e "$CONFIG_DIR/indx/indx.cfg" ]; then
  cp "$REPO/macros/indx.cfg" "$CONFIG_DIR/indx/indx.cfg"
  echo "  copied the indx.cfg template: set your docks and tools in it"
else
  # an older indx.cfg (INDX main, or an INDX Suite file without newer settings)
  # becomes the template with your values, after a dated backup
  if ! python3 "$REPO/tools/indx_migrate.py" "$CONFIG_DIR/indx/indx.cfg" "$REPO/macros/indx.cfg" | sed 's/^/  /'; then
    echo "  your indx.cfg was left as it is: fix what is named above, then run install.sh again"
  fi
fi

if [ "$MODE" = full ]; then
# Mainsail's sidebar: an "INDX" entry in .theme/navi.json (the INDX Suite interface is
# served by the Moonraker component: full install only) (Mainsail's own
# custom navigation), added to the user's entries, never replacing them.
# Fluidd has no such file (custom links are an open Fluidd PR, kept in
# Moonraker's database once merged).
echo "Mainsail sidebar -> $CONFIG_DIR/.theme/navi.json"
mkdir -p "$CONFIG_DIR/.theme"
python3 - "$CONFIG_DIR/.theme/navi.json" <<'PY'
import json, os, sys
p = sys.argv[1]
entry = {"title": "INDX", "href": "/server/indx/web/", "target": "_self", "position": 85,
         "icon": "M7,2H17V8H19V13H16.5L13,17H11L7.5,13H5V8H7V2M10,22H2V20H10A1,1 0 0,0 11,19V18H13V19A3,3 0 0,1 10,22Z"}
try:
    navi = json.load(open(p)) if os.path.exists(p) else []
except ValueError:
    print("  %s is not valid JSON: left as it is" % p)
    sys.exit(0)
if not isinstance(navi, list):
    navi = []
navi = [e for e in navi if not (isinstance(e, dict) and e.get("title") == "INDX" and e.get("href") == "/indx/")]
if any(isinstance(e, dict) and e.get("href") == entry["href"] for e in navi):
    print("  INDX entry already there")
else:
    navi.append(entry)
    json.dump(navi, open(p, "w"), indent=2)
    print("  added the INDX entry")
PY

# The INDX dashboard card: an "iframe" webcam named INDX (web/card.html),
# shown in Mainsail's and Fluidd's webcam panel. Through Moonraker's API, so
# Moonraker must be running; the Updates card's repair adds it otherwise.
echo "Dashboard card -> Moonraker webcam INDX"
python3 - <<'PY'
import json, urllib.request
base = "http://127.0.0.1:7125"
try:
    cams = json.load(urllib.request.urlopen(base + "/server/webcams/list", timeout=5))["result"]["webcams"]
    if any(c.get("name") == "INDX" for c in cams):
        print("  already there")
    else:
        body = json.dumps({"name": "INDX", "service": "iframe", "stream_url": "/server/indx/web/card.html",
                           "snapshot_url": "", "aspect_ratio": "16:9", "icon": "mdiPrinter3dNozzle"}).encode()
        req = urllib.request.Request(base + "/server/webcams/item", body, {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
        print("  added")
except Exception as e:
    print("  not added now (%s): the Updates card's repair adds it" % e)
PY
fi

echo "KlipperScreen menu -> $CONFIG_DIR/indx/KlipperScreen-indx.conf"
link "$REPO/klipperscreen/indx.conf" "$CONFIG_DIR/indx/KlipperScreen-indx.conf"
KS="$CONFIG_DIR/KlipperScreen.conf"
# at the top: KlipperScreen rewrites everything below its "Do not edit below
# this line" marker when a setting is changed on the screen
if ! grep -qs '^\[include indx/KlipperScreen-indx.conf\]' "$KS"; then
  { printf '[include indx/KlipperScreen-indx.conf]

'; cat "$KS" 2>/dev/null || true; } > "$KS.indx-tmp" && mv "$KS.indx-tmp" "$KS"
  echo "  included it from KlipperScreen.conf"
fi

# Kalico has klippy/plugins/ (ignored by its git, so the links do not make the
# Klipper tree "dirty" for the update manager); Klipper only has extras/. A
# module in both stops Kalico, so our old links in extras/ are removed.
MOD_DIR="$KLIPPER_DIR/klippy/extras"
[ -d "$KLIPPER_DIR/klippy/plugins" ] && MOD_DIR="$KLIPPER_DIR/klippy/plugins"
if [ "$MODE" = macros ]; then
  echo "INDX Macros: no INDX Klipper modules, no Moonraker component"
  for f in "$REPO"/klipper_extras/*.py; do
    b="$(basename "$f")"
    unlink_ours "$MOD_DIR/$b" "klipper_extras/$b"
    unlink_ours "$KLIPPER_DIR/klippy/extras/$b" "klipper_extras/$b"
  done
  if [ -d "$MOONRAKER_DIR/moonraker/components" ]; then
    for f in "$REPO"/moonraker_extras/*.py; do unlink_ours "$MOONRAKER_DIR/moonraker/components/$(basename "$f")" "moonraker_extras/$(basename "$f")"; done
  fi
  MC="$CONFIG_DIR/moonraker.conf"
  if [ -f "$MC" ]; then
    # A full install added [indx] to moonraker.conf; remove it on downgrade
    # (Moonraker would error at start: the component file is no longer linked).
    if grep -q '^\[indx\]' "$MC"; then
      cp "$MC" "$MC.before-macros-$(date +%Y%m%d)"
      python3 - "$MC" <<'PY'
import re, sys
t = open(sys.argv[1]).read()
# Remove the [indx] section: its header to the next section header or the
# end; the newline before it stays, so the file still ends with one
t = re.sub(r'(\n)\[indx\][^\[]*(?=\n\[|\Z)', r'\1', t)
open(sys.argv[1], 'w').write(t)
PY
      echo "  removed [indx] from moonraker.conf (backed up as $MC.before-macros-$(date +%Y%m%d))"
    fi
    if ! grep -q '^\[update_manager indx\]' "$MC" && git -C "$REPO" rev-parse >/dev/null 2>&1; then
      origin="$(git -C "$REPO" remote get-url origin)"
      branch="$(git -C "$REPO" rev-parse --abbrev-ref HEAD)"
      printf '
[update_manager indx]
type: git_repo
path: %s
origin: %s
primary_branch: %s
managed_services: klipper
' "$REPO" "$origin" "$branch" >> "$MC"
      echo "  added [update_manager indx] to moonraker.conf"
    fi
  fi
  cat <<EOF

Done (INDX Macros). In printer.cfg:
  [include indx/indx.cfg]
  [include indx/indx_includes.cfg]
EOF
  _menu_text
  cat <<EOF
Remove INDX module sections from printer.cfg if an earlier full install left
them, and [indx] from moonraker.conf: their modules are not linked now, so
Klipper and Moonraker would refuse them.
EOF
  _sec=$(_module_sections)
  if [ -n "$_sec" ]; then
    echo "These are in your config now. Remove them before Klipper starts:"
    echo "$_sec" | sed 's/^/  /'
  else
    echo "No module sections were found in printer.cfg or the .cfg files beside it."
  fi
  cat <<EOF
After an INDX update, run install.sh --macros-only again.
INDX Macros runs without the clog watch, frozen filament detection at the
lock, latch homing, the heater soft stop, the
add-ons and the INDX Suite interface, and their macros are not there; the console says
so at every start. The full install: run install.sh without --macros-only.
Then restart Klipper.
EOF
  exit 0
fi
echo "Klipper modules -> $MOD_DIR"
for f in "$REPO"/klipper_extras/indx_*.py "$REPO"/klipper_extras/xy_dual_stall.py "$REPO"/klipper_extras/scanner_z_seek.py "$REPO"/klipper_extras/tmc_sg_log.py; do
  b="$(basename "$f")"
  old="$KLIPPER_DIR/klippy/extras/$b"
  if [ "$MOD_DIR" != "$KLIPPER_DIR/klippy/extras" ] && [ -L "$old" ] && [ "$(readlink -f "$old")" = "$(readlink -f "$f")" ]; then
    rm "$old"; echo "  removed the old link $old"
  fi
  # A real file of the same name in extras/ belongs to the Klipper tree (a
  # local branch carrying its own copy) [EL-UI-007]: linking ours into
  # plugins/ as well would stop Kalico ("found in both extras and plugins").
  # Leave both as they are and say so.
  if [ "$MOD_DIR" != "$KLIPPER_DIR/klippy/extras" ] && [ -e "$old" ] && [ ! -L "$old" ]; then
    [ -L "$MOD_DIR/$b" ] && rm "$MOD_DIR/$b"
    echo "  skipped $b: $old is part of your Klipper tree, which keeps its own copy (remove it there to use INDX's)"
    continue
  fi
  link "$f" "$MOD_DIR/$b"
done

if [ -d "$MOONRAKER_DIR/moonraker/components" ]; then
  echo "Moonraker extension -> $MOONRAKER_DIR/moonraker/components"
  for f in "$REPO"/moonraker_extras/*.py; do link "$f" "$MOONRAKER_DIR/moonraker/components/$(basename "$f")"; done
  MC="$CONFIG_DIR/moonraker.conf"
  if [ -f "$MC" ]; then
    grep -q '^\[indx\]' "$MC" || { printf '\n[indx]\n# INDX Suite interface: toolhead firmware, updates (INDX moonraker_extras/indx.py)\n' >> "$MC"; echo "  added [indx] to moonraker.conf"; }
    if ! grep -q '^\[update_manager indx\]' "$MC" && git -C "$REPO" rev-parse >/dev/null 2>&1; then
      origin="$(git -C "$REPO" remote get-url origin)"
      branch="$(git -C "$REPO" rev-parse --abbrev-ref HEAD)"
      printf '\n[update_manager indx]\ntype: git_repo\npath: %s\norigin: %s\nprimary_branch: %s\nmanaged_services: klipper moonraker\n' "$REPO" "$origin" "$branch" >> "$MC"
      echo "  added [update_manager indx] to moonraker.conf"
    fi
  fi
fi

cat <<EOF

Done (full install). In printer.cfg:
  [include indx/indx.cfg]
  [include indx/indx_includes.cfg]
EOF
_menu_text
cat <<EOF
indx_includes.cfg loads the INDX modules (indx_suite.cfg): clog watch,
support log, preflight, latch homing and the force lock, the heater soft
stop. Their options go into printer.cfg under the same section names.
Hardware add-ons, only where they fit: [scanner_z_seek], [indx_tool_align],
[xy_dual_stall], [indx_dock_sensor].
The INDX Suite interface: http://<printer>/server/indx/web/ (served by Moonraker, no nginx change),
and INDX in Mainsail's sidebar. Optional, a shorter address: an nginx
"location /indx/ { alias $REPO/web/; }".
Then restart the Moonraker and Klipper services (sudo systemctl restart moonraker klipper).
RESTART and FIRMWARE_RESTART do not load new INDX modules.
EOF
