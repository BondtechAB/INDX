# INDX in Moonraker: the toolboard firmware and INDX's own updates.
#
# UPDATES: INDX (this repository: the interface, the macros, the Klipper modules
# and this component) updates through Moonraker's update manager as a git
# repository. GET /server/indx/update/status says whether INDX is a git
# checkout, its version, whether [update_manager indx] is set up and whether
# every part is linked into place (install.sh links them); POST
# /server/indx/update/repair re-links (an update can bring a new file) and
# restarts Klipper when a Klipper module or macro file changed, only when
# Klipper is verifiably idle (else it reports that a restart is needed). The
# repair also brings an older indx.cfg up to the INDX Suite template, keeping the
# machine's values, after a dated backup (tools/indx_migrate.py; the status
# says when it would); POST
# /server/indx/update/setup adds [update_manager indx] to moonraker.conf and
# restarts Moonraker. The update itself is Moonraker's
# (POST /machine/update/upgrade?name=indx).
#
# FIRMWARE: a Moonraker component (flashing needs Klipper stopped, so it cannot run
# inside Klipper). It builds Klipper/Kalico firmware for the INDX toolboard
# (SAME51 over USB) from the printer's own Klipper checkout, so the firmware
# always matches the host, asks the board for its bootloader (the USB
# 1200 baud request, no jumper) and flashes it with Klipper's own make flash.
# It starts, and stops Klipper, only when Klipper is verifiably idle.
# Based on the procedure in https://gist.github.com/wouldja/cdded5c8384a68f8835b0e6c56b84a9c
#
# It works on any machine that has: a Klipper or Kalico checkout whose
# flasher knows SAME5x boards, make, arm-none-eabi-gcc and its C++ library, the
# INDX toolboard on USB (exactly one /dev/serial/by-id/usb-Bondtech_INDX*, the one
# [mcu indxmcu] uses), and passwordless sudo (Klipper's flasher runs
# sudo dfu-util, and creates /dev/serial/by-path when missing). GET /server/indx/flash/check says whether all of that holds and why
# not; the INDX Suite interface only shows the firmware card when it does (a Sovol SV08
# with an INDX head qualifies like a Voron).
#
#   [indx]
#   #klipper_path:              default: the Klipper Moonraker runs
#   #config:                    default: firmware/bondtech_indx_usb.config
#                               next to this file in the INDX repository
#   #mcu: indxmcu
#
# Endpoints: GET /server/indx/flash/check, POST /server/indx/flash/start,
# GET /server/indx/flash/status (state, log), and the update ones above.
#
# BED SOAK: POST /server/indx/soak/skip (JSON-RPC server.indx.soak.skip) ends
# the bed soak of a running INDX_PRINT_START, through the indx_clog module's
# Klippy endpoint indx/soak_skip, which acts while the macro still runs.
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
from __future__ import annotations
import asyncio
import glob
import json
import logging
import os
import pathlib
import re
import shlex
import shutil
import sys
import tempfile
import time
from ..common import RequestType

# Linked only by install.sh --macros-only (INDX Macros: M104/M109 as
# macros); the full install removes its link [EL-UI-008]
MACROS_ONLY_CFG = "indx_macros_only.cfg"
# The compiler's C++ library is a package of its own, which gcc-arm-none-eabi
# does not depend on. Preprocessed by the compiler itself (_no_cxx_library),
# this says whether one of its headers is there. A compiler older than 10
# cannot build the board's C++ at all: not judged here.
CXX_PROBE = """#if __GNUC__ >= 10 && !__has_include(<cstdint>)
INDX_CXX_LIBRARY_MISSING
#endif
"""
# Moonraker's words for Klipper (KlippyState in its common.py)
KLIPPY_STATES = ("disconnected", "startup", "ready", "error", "shutdown")
STATES = ("idle", "checking", "building", "flashing", "restarting", "done", "failed")

# A build from a Klipper tree with changed files ("-dirty") carries the build
# time and the host's name after the version (scripts/buildcommands.py), and
# Klipper itself reports the version without them. Compared as strings the
# two never matched on such a tree: a tester's page said "They differ" with
# the toolboard on a build of that same tree. [EL-UI-044]
_DIRTY_BUILD_RE = re.compile(r"^-\d{8}_\d{6}-.+$")


def fw_same(toolboard, host):
    """the toolboard's firmware is a build of the Klipper version HOST reports"""
    if not toolboard or not host:
        return False
    if toolboard == host:
        return True
    return host.endswith("-dirty") and toolboard.startswith(host) and bool(_DIRTY_BUILD_RE.match(toolboard[len(host):]))


class Indx:
    def __init__(self, config):
        self.server = config.get_server()
        here = pathlib.Path(os.path.realpath(__file__)).parent
        self.repo = here.parent                      # the INDX checkout this file lives in
        self.components = pathlib.Path(os.path.abspath(__file__)).parent
        self.cfg_path = config.get("config", str(here.parent / "firmware" / "bondtech_indx_usb.config"))
        self.kpath_opt = config.get("klipper_path", None)
        self.mcu = config.get("mcu", "indxmcu")
        self.state = "idle"
        self.log = []
        self.error = ""
        self.started = 0.0
        self.task = None
        # [EL-API-009] the toolboard's [mcu] serial and canbus_uuid, read once
        # per Klipper start (None: not read since the last start)
        self.mcu_cfg = None
        self.mcu_gen = 0
        self.state_failed = False
        for ev in ("server:klippy_ready", "server:klippy_shutdown", "server:klippy_disconnect"):
            self.server.register_event_handler(ev, self._mcu_forget)
        for path, rt, fn in (("/server/indx/flash/check", RequestType.GET, self._h_check),
                             ("/server/indx/flash/start", RequestType.POST, self._h_start),
                             ("/server/indx/flash/status", RequestType.GET, self._h_status),
                             ("/server/indx/update/status", RequestType.GET, self._h_up_status),
                             ("/server/indx/update/repair", RequestType.POST, self._h_up_repair),
                             ("/server/indx/update/setup", RequestType.POST, self._h_up_setup),
                             ("/server/indx/soak/skip", RequestType.POST, self._h_soak_skip)):
            self.server.register_endpoint(path, rt, fn)
        self._register_web()

    # ---- helpers ----
    def _say(self, line):
        line = line.rstrip()
        if line:
            self.log = (self.log + [line[:300]])[-400:]

    def _klipper_path(self):
        if self.kpath_opt:
            return pathlib.Path(os.path.expanduser(self.kpath_opt))
        # Moonraker's klippy_connection knows the actual Klipper working tree
        # (the same source the service runs from).
        try:
            kconn = self.server.lookup_component("klippy_connection")
            p = kconn.path
            if p:
                return pathlib.Path(p)
        except Exception:
            pass
        # The folder the klipper service runs, as install.sh finds it: the
        # klippy.py its unit starts [EL-SET-060], not its working directory.
        d = self._service_klipper_dir(self._service())
        if d:
            return d
        # Fallback: search common checkout names. Prefer kalico-* (the fork
        # INDX targets) over klipper. If exactly one exists, pick it; if
        # several exist, prefer the one that matches ~/klipper or ~/kalico.
        home = pathlib.Path.home()
        candidates = []
        for name in ("klipper", "kalico"):
            d = home / name
            if (d / "klippy" / "klippy.py").exists():
                candidates.append(d)
        for d in sorted(home.glob("kalico-*")):
            if (d / "klippy" / "klippy.py").exists():
                candidates.append(d)
        if len(candidates) == 1:
            return candidates[0]
        # Multiple or none: fall back to ~/klipper (preserves the old default)
        return home / "klipper"

    @staticmethod
    def _service_klipper_dir(unit):
        """The checkout a service runs: the folder two levels above the klippy.py
        it starts, from ExecStart, then the environment files the unit names
        (read as data, never sourced), then the running process, then the
        working directory. Same order as install.sh. None when it cannot tell."""
        import subprocess

        def show(prop):
            try:
                r = subprocess.run(["systemctl", "show", "-p", prop, unit], capture_output=True,
                                   text=True, timeout=5)
                return r.stdout.strip() if r.returncode == 0 else ""
            except Exception:
                return ""

        def kp_in(words):
            for w in words:
                for pre in ("argv[]=", "path="):
                    if w.startswith(pre):
                        w = w[len(pre):]
                if w.endswith("klippy/klippy.py") and os.path.isfile(w):
                    return pathlib.Path(w).parent.parent
            return None

        def split(s):
            try:
                return shlex.split(s)
            except ValueError:
                return s.split()

        d = kp_in(split(show("ExecStart").replace(";", " ")))
        if d:
            return d
        for ln in show("EnvironmentFiles").splitlines():
            ln = ln.split("=", 1)[1] if ln.startswith("EnvironmentFiles=") else ln
            f = ln.rsplit(" (ignore_errors", 1)[0].strip().lstrip("-")
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    lines = fh.read().splitlines()
            except OSError:
                continue
            for raw in lines:
                raw = raw.strip()
                if raw.startswith(("#", ";")) or "=" not in raw:
                    continue
                v = raw.split("=", 1)[1].strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]  # KLIPPER_ARGS="a b c": the arguments are the words inside
                d = kp_in(split(v))
                if d:
                    return d
        pid = show("MainPID").partition("=")[2].strip()
        if pid.isdigit() and int(pid) > 0:
            try:
                with open("/proc/%s/cmdline" % pid, "rb") as fh:
                    d = kp_in(fh.read().decode("utf-8", "replace").split("\0"))
                if d:
                    return d
            except OSError:
                pass
        wd = show("WorkingDirectory").partition("=")[2].strip().lstrip("!")
        if wd and os.path.isfile(os.path.join(wd, "klippy", "klippy.py")):
            return pathlib.Path(wd)
        return None

    def _service(self):
        try:
            return self.server.lookup_component("klippy_connection").unit_name
        except Exception:
            return "klipper"

    async def _query(self, objs):
        kapis = self.server.lookup_component("klippy_apis")
        try:
            return await kapis.query_objects(objs)
        except Exception:
            return {}

    def _klippy_state(self):
        """Klipper's state as Moonraker has it, one of KLIPPY_STATES, or ""
        when it cannot be told: never "ready" or "error" by mistake. The state
        is klippy_connection's, an enum whose str() is the lower-case name, or
        the plain word in an older Moonraker."""
        try:
            state = str(self.server.lookup_component("klippy_connection").state).lower()
            if state in KLIPPY_STATES:
                return state
            raise ValueError("unknown state %s" % state)
        except Exception:
            # said once: the page asks again and again
            if not self.state_failed:
                logging.exception("indx: Klipper's state cannot be read from Moonraker")
            self.state_failed = True
            return ""

    def _klippy_ready(self):
        return self._klippy_state() == "ready"

    async def _busy(self):
        # Why Klipper may not be restarted or stopped now, or "" when it is
        # verifiably idle: no print, nothing moving (a console CHANGE_TOOL or
        # a calibration keeps print_stats at standby), no INDX homing. A
        # failed query or a missing state counts as busy.
        # Klippy halted on a config error never started, so nothing moves
        # (after an update that brought a new file, the restart is what
        # fixes it). Klipper says "error" only then: a stop after its start is
        # a shutdown, and for that one its state is read first.
        if self._klippy_state() == "error":
            return ""
        kapis = self.server.lookup_component("klippy_apis")
        try:
            res = await kapis.query_objects({"print_stats": ["state"], "idle_timeout": ["state"],
                                             "gcode_macro _TOOLCHANGE_VARS": ["homing_busy"]})
        except Exception as e:
            return "Klipper did not answer (%s)" % e
        ps = (res.get("print_stats") or {}).get("state")
        if ps not in ("standby", "complete", "cancelled", "error"):
            return "the print state is %s" % (ps or "unknown")
        it = (res.get("idle_timeout") or {}).get("state")
        if it is None or it == "Printing":
            return "Klipper is %s" % ("moving the printer" if it else "in an unknown state")
        hb = (res.get("gcode_macro _TOOLCHANGE_VARS") or {}).get("homing_busy")
        try:
            if int(hb) != 0:
                return "INDX is homing"
        except (TypeError, ValueError):
            return "the INDX homing state is unknown"
        return ""

    def _mcu_forget(self, *args):
        # [EL-API-009] Klipper started, stopped or went away: its config may
        # be another one now
        self.mcu_cfg = None
        self.mcu_gen += 1

    async def _mcu_serial(self):
        # The toolboard's serial and canbus_uuid, or a reason why they cannot
        # be read now. [EL-API-009] They live in configfile's settings, and
        # Klipper serialises the whole config on its main thread to answer
        # that (more than a MB on a big printer.cfg): on a slow host that
        # starved a load cell probe's steps, "Timer too close". They cannot
        # change while Klipper runs, so they are read once per Klipper start,
        # and never while the printer moves.
        if self.mcu_cfg is not None:
            return self.mcu_cfg + ("",)
        # Klipper stopped, shut down or halted on an error such as a firmware
        # mismatch: nothing moves, and the query answers or fails at once.
        # "startup" is not one of them: Moonraker says it too while it connects
        # to a Klipper that prints, after a restart of Moonraker alone.
        still = self._klippy_state() in ("disconnected", "error", "shutdown")
        busy = "" if still else await self._busy()
        if busy:
            return None, None, "not available now: %s" % busy
        gen = self.mcu_gen
        res = await self._query({"configfile": ["settings"]})
        settings = (res.get("configfile") or {}).get("settings")
        sec = (settings or {}).get("mcu " + self.mcu) or {}
        got = (sec.get("serial"), sec.get("canbus_uuid"))
        # kept only when Klipper answered and did not restart meanwhile
        if settings is not None and gen == self.mcu_gen:
            self.mcu_cfg = got
        return got + ("",)

    async def _versions(self):
        res = await self._query({"mcu " + self.mcu: ["mcu_version"]})
        tb = (res.get("mcu " + self.mcu) or {}).get("mcu_version")
        host = None
        try:
            kapis = self.server.lookup_component("klippy_apis")
            info = await kapis.get_klippy_info() if hasattr(kapis, "get_klippy_info") else None
            if info:
                host = info.get("software_version")
        except Exception:
            pass
        return tb, host

    async def _check(self):
        why = []
        kp = self._klipper_path()
        if not (kp / "Makefile").exists() or not (kp / "scripts" / "flash_usb.py").exists():
            why.append("no Klipper checkout with a Makefile at %s" % kp)
        else:
            try:
                fu = (kp / "scripts" / "flash_usb.py").read_text()
                if '"same5"' not in fu:
                    why.append("this Klipper's flasher does not know SAME5x boards (update Klipper/Kalico)")
            except Exception:
                why.append("cannot read scripts/flash_usb.py")
        cfg = pathlib.Path(self.cfg_path)
        if not cfg.exists():
            alt = kp / "board_configs" / "bondtech_indx_usb.config"
            if alt.exists():
                cfg = alt
            else:
                why.append("no INDX toolboard build config (%s)" % self.cfg_path)
        if cfg.exists():
            txt = cfg.read_text()
            if 'CONFIG_MCU="same51' not in txt or "CONFIG_USBSERIAL=y" not in txt:
                why.append("the build config is not for the INDX toolboard over USB")
        for tool in ("make", "arm-none-eabi-gcc"):
            if not shutil.which(tool):
                why.append("%s is not installed (sudo apt install %s)" % (tool, "gcc-arm-none-eabi libstdc++-arm-none-eabi-dev" if tool != "make" else "make"))
        if await self._no_cxx_library():
            why.append("the C++ library of arm-none-eabi-gcc is not installed (sudo apt install libstdc++-arm-none-eabi-dev)")
        devs = sorted(glob.glob("/dev/serial/by-id/usb-Bondtech_INDX*"))
        serial, can, later = await self._mcu_serial()
        dev = None
        if later:
            why.append(later)
        elif can:
            why.append("the toolboard is connected over CAN; flashing here is for USB")
        elif len(devs) != 1:
            why.append("%s INDX toolboard on USB found (needs exactly one)" % ("no" if not devs else "more than one"))
        else:
            dev = devs[0]
            if serial and os.path.realpath(serial) != os.path.realpath(dev):
                why.append("[mcu %s] uses %s, not the INDX board %s" % (self.mcu, serial, dev))
        # Klipper's flasher runs "sudo dfu-util" for SAME5x boards, so the flash
        # needs passwordless sudo whatever /dev/serial/by-path holds. Without it
        # the board is put in its bootloader and then cannot be flashed.
        sudo = shutil.which("sudo") is not None and (await self._run("sudo -n true", quiet=True))
        if not sudo:
            why.append("no passwordless sudo (Klipper's flasher runs sudo dfu-util for this board)")
        tb, host = await self._versions()
        return {"available": not why, "reasons": why, "device": dev, "klipper_path": str(kp), "config": str(cfg),
                "service": self._service(), "toolboard_version": tb, "host_version": host,
                "match": fw_same(tb, host), "state": self.state}

    async def _no_cxx_library(self):
        # True only when the compiler ran and said so: no compiler (reported
        # on its own), a timeout or an error is not a missing library
        if not shutil.which("arm-none-eabi-gcc"):
            return False
        try:
            sc = self.server.lookup_component("shell_command")
            scmd = sc.build_shell_command("arm-none-eabi-gcc -E -P -x c++ -")
            out = await scmd.run_with_response(timeout=10., log_complete=False, proc_input=CXX_PROBE)
        except Exception:
            return False
        return "INDX_CXX_LIBRARY_MISSING" in out.split()

    async def _run(self, cmd, cwd=None, timeout=900.0, quiet=False):
        sc = self.server.lookup_component("shell_command")
        cb = None if quiet else (lambda data: self._say(data.decode(errors="replace") if isinstance(data, bytes) else str(data)))
        scmd = sc.build_shell_command(cmd, callback=cb, std_err_callback=cb, cwd=cwd)
        try:
            return await scmd.run(timeout=timeout, verbose=not quiet, log_complete=False)
        except Exception as e:
            if not quiet:
                self._say("error: %s" % e)
            return False

    # ---- the flash ----
    async def _flash(self):
        machine = self.server.lookup_component("machine")
        svc = self._service()
        stopped = False
        tmpdir = tempfile.mkdtemp(prefix="indx_flash_")
        try:
            self.state = "checking"
            chk = await self._check()
            if not chk["available"]:
                raise Exception("; ".join(chk["reasons"]))
            busy = await self._busy()
            if busy:
                raise Exception("Klipper is not idle: %s" % busy)
            kp = pathlib.Path(chk["klipper_path"])
            cfg = os.path.join(tmpdir, "indx.config")
            shutil.copyfile(chk["config"], cfg)
            out = os.path.join(tmpdir, "out") + "/"
            mk = 'make KCONFIG_CONFIG="%s" OUT="%s"' % (cfg, out)
            self._say("Klipper %s at %s, toolboard firmware now %s" % (chk["host_version"], kp, chk["toolboard_version"]))
            self.state = "building"
            if not await self._run(mk + " olddefconfig", cwd=str(kp), timeout=120):
                raise Exception("make olddefconfig failed")
            if not await self._run(mk + " -j2", cwd=str(kp), timeout=900):
                raise Exception("the build failed")
            if not os.path.isdir("/dev/serial/by-path"):
                await self._run("sudo -n mkdir -p /dev/serial/by-path", timeout=10)
            self.state = "flashing"
            # the build took minutes: idle again before Klipper stops
            busy = await self._busy()
            if busy:
                raise Exception("Klipper is not idle: %s; not stopped, flash again when it is" % busy)
            self._say("Stopping %s" % svc)
            await machine.do_service_action("stop", svc)
            stopped = True
            await asyncio.sleep(2.0)
            if not await self._run(mk + ' flash FLASH_DEVICE="%s"' % chk["device"], cwd=str(kp), timeout=300):
                raise Exception("make flash failed")
            self._say("Flashed.")
        except Exception as e:
            self.error = str(e)
            self._say("FAILED: %s" % e)
        finally:
            if stopped:
                self.state = "restarting"
                self._say("Starting %s" % svc)
                try:
                    await machine.do_service_action("start", svc)
                except Exception as e:
                    self._say("could not start %s: %s" % (svc, e))
            shutil.rmtree(tmpdir, ignore_errors=True)
        if not self.error:
            # wait for the toolboard to report its new version
            for _ in range(60):
                await asyncio.sleep(2.0)
                tb, host = await self._versions()
                if tb:
                    self._say("Toolboard firmware %s, Klipper %s" % (tb, host))
                    break
            self.state = "done"
        else:
            self.state = "failed"

    # ---- endpoints ----
    async def _h_check(self, web_request):
        return await self._check()

    async def _h_start(self, web_request):
        if self.task is not None and not self.task.done():
            raise self.server.error("a flash is already running", 409)
        busy = await self._busy()
        if busy:
            raise self.server.error("Klipper is not idle: %s. Flash when it is." % busy, 409)
        self.log, self.error, self.started = [], "", time.time()
        self.task = asyncio.create_task(self._flash())
        return {"started": True}

    async def _h_status(self, web_request):
        return {"state": self.state, "error": self.error, "started": self.started, "log": list(self.log)}

    # ---- the print start bed soak ----
    async def _h_soak_skip(self, web_request):
        # Klippy's own endpoint (indx_clog), not a gcode command: INDX_PRINT_START
        # holds the gcode mutex while it soaks, and webhooks do not wait for it
        kapis = self.server.lookup_component("klippy_apis")
        try:
            return await kapis._send_klippy_request("indx/soak_skip", {})
        except Exception as e:
            raise self.server.error("cannot skip the soak: %s (is the indx_clog module loaded?)" % e, 400)


    # ---- INDX updates ----
    def _config_dir(self):
        try:
            return pathlib.Path(self.server.lookup_component("file_manager").get_directory("config"))
        except Exception:
            return pathlib.Path(os.path.expanduser("~/printer_data/config"))

    def _klipper_modules(self):
        kx = self.repo / "klipper_extras"
        return sorted(kx.glob("indx_*.py")) + [kx / n for n in ("xy_dual_stall.py", "scanner_z_seek.py", "tmc_sg_log.py")
                                                if (kx / n).exists()]

    def _module_dir(self):
        # Kalico's klippy/plugins/ is ignored by its git, so the links do not
        # make the Klipper tree "dirty"; Klipper only has extras/
        k = self._klipper_path() / "klippy"
        return k / "plugins" if (k / "plugins").is_dir() else k / "extras"

    def _wanted_links(self):
        # (part, source in the repository, link) for every file install.sh links
        cfg = self._config_dir() / "indx"
        out = []
        for f in sorted((self.repo / "macros").glob("*.cfg")):
            # this component runs only with the full install: every macro file
            # (the full install's own too, EL-UI-013), never the INDX Macros
            # file (its M104/M109 macros would replace INDX's own)
            if f.name not in ("indx.cfg", MACROS_ONLY_CFG):
                out.append(("macro", f, cfg / f.name))
        for f in self._klipper_modules():
            out.append(("klipper", f, self._module_dir() / f.name))
        for f in sorted((self.repo / "moonraker_extras").glob("*.py")):
            out.append(("moonraker", f, self.components / f.name))
        ks = self.repo / "klipperscreen" / "indx.conf"
        if ks.exists():
            out.append(("klipperscreen", ks, cfg / "KlipperScreen-indx.conf"))
        return out

    async def _git(self, args):
        sc = self.server.lookup_component("shell_command")
        try:
            out = await sc.exec_cmd("git -C %s %s" % (str(self.repo), args), timeout=10.)
            return out.strip()
        except Exception:
            return None

    def _moonraker_conf(self):
        try:
            return pathlib.Path(self.server.get_app_args().get("config_file"))
        except Exception:
            return self._config_dir() / "moonraker.conf"

    def _linked(self, src, dst):
        return dst.is_symlink() and os.path.realpath(str(dst)) == os.path.realpath(str(src))

    WEB_HREF = "/server/indx/web/"
    NAVI_ENTRY = {"title": "INDX", "href": WEB_HREF, "target": "_self", "position": 85,
                  "icon": "M7,2H17V8H19V13H16.5L13,17H11L7.5,13H5V8H7V2M10,22H2V20H10A1,1 0 0,0 11,19V18H13V19A3,3 0 0,1 10,22Z"}

    def _register_web(self):
        """Serve the INDX Suite interface (web/) at /server/indx/web/ through Moonraker.

        Every stock Mainsail and Fluidd nginx setup already passes /server/ to
        Moonraker, so the interface needs no nginx change. Moonraker's own
        register_static_file_handler marks files as downloads (Content-
        Disposition: attachment); its AuthorizedFileHandler underneath serves
        them as pages and keeps Moonraker's authorization (trusted clients,
        API keys) like every other request."""
        web = self.repo / "web"
        if not web.is_dir():
            return
        try:
            from .application import AuthorizedFileHandler

            class IndxPageHandler(AuthorizedFileHandler):
                def set_extra_headers(self, path):
                    self.set_header("Cache-Control", "no-store, no-cache, must-revalidate")

            app = self.server.lookup_component("application")
            prefix = getattr(app, "_route_prefix", "")
            app.mutable_router.add_handler(
                "%s%s(.*)" % (prefix, self.WEB_HREF), IndxPageHandler,
                {"path": str(web), "default_filename": "index.html"})
        except Exception:
            logging.exception("indx: could not serve the INDX Suite interface at %s", self.WEB_HREF)

    # The INDX dashboard card: an "iframe" webcam named INDX showing
    # web/card.html. Mainsail (2.19+) and Fluidd show iframe webcams in their
    # webcam panel, and webcams live in Moonraker, so one entry reaches both.
    CARD = {"name": "INDX", "service": "iframe", "urlStream": "/server/indx/web/card.html",
            "urlSnapshot": "", "aspectRatio": "16:9", "icon": "mdiPrinter3dNozzle",
            "enabled": True, "location": "printer"}

    def _card_ok(self):
        wm = self.server.lookup_component("webcam", None)
        if wm is None:
            return False
        return any(c.name == "INDX" and c.service == "iframe" for c in wm.get_webcams().values())

    async def _card_fix(self):
        from .webcam import WebCam
        wm = self.server.lookup_component("webcam")
        cam = WebCam.from_database(self.server, dict(self.CARD, uid=wm._get_guaranteed_uuid()))
        await wm._save_cam(cam)

    def _navi_path(self):
        # Mainsail's custom sidebar entries (Fluidd has no such file)
        return self._config_dir() / ".theme" / "navi.json"

    def _navi_ok(self):
        try:
            navi = json.loads(self._navi_path().read_text())
        except Exception:
            return False
        return isinstance(navi, list) and any(isinstance(e, dict) and e.get("href") == self.WEB_HREF for e in navi)

    def _navi_fix(self):
        """Add the INDX entry to Mainsail's navi.json, keeping the user's own."""
        p = self._navi_path()
        navi = []
        if p.exists():
            try:
                navi = json.loads(p.read_text())
            except Exception:
                raise RuntimeError("%s is not valid JSON: left as it is" % p)
            if not isinstance(navi, list):
                navi = []
        # an older INDX entry pointing at /indx/ (needs an nginx block) goes
        navi = [e for e in navi if not (isinstance(e, dict) and e.get("title") == "INDX" and e.get("href") == "/indx/")]
        navi.append(dict(self.NAVI_ENTRY))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(navi, indent=2))

    async def _cfg_migrate(self, dry_run):
        # tools/indx_migrate.py on the machine's indx.cfg: its JSON answer
        # (ok, changed, message, backup), or None without an indx.cfg
        cfg = self._config_dir() / "indx" / "indx.cfg"
        tool = self.repo / "tools" / "indx_migrate.py"
        if not cfg.exists() or not tool.exists():
            return None
        cmd = " ".join(shlex.quote(str(x)) for x in [sys.executable, tool, "--json"] + (["--dry-run"] if dry_run else [])
                       + [cfg, self.repo / "macros" / "indx.cfg"])
        sc = self.server.lookup_component("shell_command")
        try:
            out = await sc.exec_cmd(cmd, timeout=30.)
        except Exception as e:
            # exit code 2: the file does not parse, and the answer says where
            out = getattr(e, "stdout", None) or ""
            if not out.strip():
                return {"ok": False, "changed": False, "message": "indx_migrate.py did not run: %s" % e}
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        try:
            return json.loads(out.strip().splitlines()[-1])
        except Exception:
            return {"ok": False, "changed": False, "message": out.strip()[-300:] or "no answer from indx_migrate.py"}

    async def _h_up_status(self, web_request):
        links = []
        for part, src, dst in self._wanted_links():
            links.append({"part": part, "file": src.name, "ok": self._linked(src, dst),
                          "exists": dst.exists() or dst.is_symlink()})
        git = (self.repo / ".git").exists()
        try:
            um = "[update_manager indx]" in self._moonraker_conf().read_text()
        except Exception:
            um = False
        return {"repo": str(self.repo), "git": git, "update_manager": um,
                "branch": await self._git("rev-parse --abbrev-ref HEAD") if git else None,
                "commit": await self._git("log -1 --format=%h_%cs") if git else None,
                "origin": await self._git("remote get-url origin") if git else None,
                "links": links, "missing": sum(1 for l in links if not l["ok"]),
                "indx_cfg": await self._cfg_migrate(True),
                "mainsail_sidebar": self._navi_ok(), "dashboard_card": self._card_ok()}

    async def _h_up_repair(self, web_request):
        changed = []
        # links moved to plugins/: a module in both stops Kalico, so our old
        # links in extras/ go
        extras = self._klipper_path() / "klippy" / "extras"
        if self._module_dir() != extras:
            for src in self._klipper_modules():
                old = extras / src.name
                if self._linked(src, old):
                    try:
                        old.unlink()
                        changed.append({"part": "klipper", "file": src.name + " (old link in extras removed)"})
                    except Exception as e:
                        changed.append({"part": "klipper", "file": src.name, "error": str(e)})
        # an INDX Macros install upgraded to the full install: its M104/M109
        # macros would take the place of indx_api's
        mo_src = self.repo / "macros" / MACROS_ONLY_CFG
        mo_dst = self._config_dir() / "indx" / MACROS_ONLY_CFG
        if self._linked(mo_src, mo_dst):
            try:
                mo_dst.unlink()
                changed.append({"part": "macro", "file": MACROS_ONLY_CFG + " (the INDX Macros file, removed)"})
            except Exception as e:
                changed.append({"part": "macro", "file": MACROS_ONLY_CFG, "error": str(e)})
        extras = self._klipper_path() / "klippy" / "extras"
        for part, src, dst in self._wanted_links():
            if self._linked(src, dst):
                continue
            # A real file of the same name in extras/ belongs to the Klipper
            # tree; linking ours into plugins/ as well would stop Kalico
            # ("found in both extras and plugins"). Mirror install.sh line 214.
            if part == "klipper" and self._module_dir() != extras:
                real = extras / src.name
                if real.exists() and not real.is_symlink():
                    if dst.is_symlink():
                        try:
                            dst.unlink()
                        except Exception:
                            pass
                    changed.append({"part": part, "file": src.name,
                                    "error": "a real file in %s would shadow the plugins link; "
                                             "remove it there or use install.sh" % real})
                    continue
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.is_symlink():
                    dst.unlink()
                elif dst.exists():
                    dst.rename(dst.with_name(dst.name + ".before-indx-link"))
                dst.symlink_to(src)
                changed.append({"part": part, "file": src.name})
            except Exception as e:
                changed.append({"part": part, "file": src.name, "error": str(e)})
        if not self._navi_ok():
            try:
                self._navi_fix()
                changed.append({"part": "mainsail", "file": ".theme/navi.json (INDX in the sidebar)"})
            except Exception as e:
                changed.append({"part": "mainsail", "file": ".theme/navi.json", "error": str(e)})
        if not self._card_ok() and self.server.lookup_component("webcam", None) is not None:
            try:
                await self._card_fix()
                changed.append({"part": "webcam", "file": "INDX dashboard card (an iframe webcam)"})
            except Exception as e:
                changed.append({"part": "webcam", "file": "INDX dashboard card", "error": str(e)})
        cfg = self._config_dir() / "indx" / "indx.cfg"
        if not cfg.exists() and (self.repo / "macros" / "indx.cfg").exists():
            shutil.copyfile(str(self.repo / "macros" / "indx.cfg"), str(cfg))
            changed.append({"part": "macro", "file": "indx.cfg (the template: set your docks)"})
        elif cfg.exists():
            mig = await self._cfg_migrate(False)
            if mig and mig.get("changed"):
                changed.append({"part": "config", "file": "indx.cfg (now the INDX Suite template with your values; the old one is %s)"
                                % mig.get("backup")})
            elif mig and not mig.get("ok"):
                changed.append({"part": "config", "file": "indx.cfg", "error": mig.get("message", "")})
        machine = self.server.lookup_component("machine")
        if any(c["part"] in ("klipper", "macro", "config") and "error" not in c for c in changed):
            busy = await self._busy()
            if busy:
                # never cut a tool change or calibration short: the person
                # restarts once it is done
                changed.append({"part": "restart", "file": "Klipper restart",
                                "error": "needed, not done (%s): restart the Klipper service when it is idle (the power menu's Services, not RESTART)" % busy})
            else:
                await machine.do_service_action("restart", self._service())
        if any(c["part"] == "moonraker" and "error" not in c for c in changed):
            loop = asyncio.get_running_loop()
            loop.call_later(1.0, lambda: asyncio.ensure_future(machine.do_service_action("restart", "moonraker")))
        return {"changed": changed}

    async def _h_up_setup(self, web_request):
        if not (self.repo / ".git").exists():
            raise self.server.error("INDX at %s is not a git checkout: install it with git clone and install.sh" % self.repo, 400)
        conf = self._moonraker_conf()
        try:
            text = conf.read_text()
        except Exception as e:
            raise self.server.error("cannot read moonraker.conf (%s): %s" % (conf, e), 500)
        if "[update_manager indx]" in text:
            return {"added": False}
        origin = await self._git("remote get-url origin")
        branch = await self._git("rev-parse --abbrev-ref HEAD")
        if not origin or not branch:
            raise self.server.error("cannot read the INDX checkout's origin and branch", 400)
        try:
            with open(str(conf), "a") as fh:
                fh.write("\n[update_manager indx]\ntype: git_repo\npath: %s\norigin: %s\nprimary_branch: %s\nmanaged_services: klipper moonraker\n"
                         % (self.repo, origin, branch))
        except Exception as e:
            raise self.server.error("cannot write moonraker.conf (%s): %s" % (conf, e), 500)
        machine = self.server.lookup_component("machine")
        loop = asyncio.get_running_loop()
        loop.call_later(1.0, lambda: asyncio.ensure_future(machine.do_service_action("restart", "moonraker")))
        return {"added": True}


def load_component(config):
    return Indx(config)
