# INDX: what is left of the pickup position check
#
# The pickup position check judged each pickup's clamp onset against its
# dock's learned history and could stop a print for lost X/Y steps. It is
# gone [EL-TC-167]: its stops came from the latch and the tool far more
# often than from the head, and a head that lost X/Y steps also shows at the
# seat check (a tool that did not seat) and in the print. The seat check
# still logs where each pickup's clamp started (ONSET in the support log's
# pickup line), for the data only.
#
# This module stays so that a printer.cfg with an [indx_pickup_pos] section
# (with any of its old options) still loads, and so that the history the
# check saved per dock (t<n>_pos_hist) leaves the variables file once:
# at start-up it is dropped from memory, and the next save of any variable
# writes the file without it. Loaded by [tmc_sg_log] (the full install);
# INDX Macros never had it.
#
#   [indx_pickup_pos]          # optional, no options used any more
#
# Loaded with or without the section: [tmc_sg_log] loads it for every full
# install, and a section left in printer.cfg loads it first.
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import logging
import re

_OLD = re.compile(r"^t\d+_pos_hist$")


def prune(variables):
    """The variables without the old pickup position histories, and how many
    were dropped. Bounded: one pass over the saved variables, at start-up
    only."""
    keep = {k: v for k, v in variables.items() if not _OLD.match(str(k))}
    return keep, len(variables) - len(keep)


class PickupPosGone:
    def __init__(self, config):
        self.printer = config.get_printer()
        # a section left in printer.cfg loads, whatever old options it has.
        # Without the section (the usual case) [tmc_sg_log] loads this
        # through load_object, whose config has no section to list options
        # of: Klipper's get_prefix_options() raises there, so ask first
        # [EL-PY-043]
        if config.has_section(config.get_name()):
            for opt in config.get_prefix_options(""):
                config.get(opt, None)
        self.printer.register_event_handler("klippy:connect", self._connect)

    def _connect(self):
        sv = self.printer.lookup_object("save_variables", None)
        if sv is None or not isinstance(getattr(sv, "allVariables", None), dict):
            return
        keep, n = prune(sv.allVariables)
        if not n:
            return
        # a new dictionary, as every save does: nothing holds the old one
        # in place [EL-PY-032]
        sv.allVariables = keep
        logging.info("INDX: dropped %d old pickup position histories (t<n>_pos_hist); the next save writes the file without them", n)


def load_config(config):
    return PickupPosGone(config)
