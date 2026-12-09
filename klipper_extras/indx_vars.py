# INDX saved variables for templates at the cost of what they read [EL-PY-031]
#
# Kalico hands a template copy.deepcopy(an object's whole status) the first
# time the template touches printer["<object>"] in a render
# (gcode_macro.py, GetStatusWrapperJinja.__getitem__). The status of
# [save_variables] is the whole dictionary of saved variables: every tool's
# calibration, offsets, dock positions, names and learned records, the tool
# library and the archive. A render that reads one value of it copies all of
# it, and a tool change runs dozens of such renders back to back.
#
# printer.indx_vars.variables is the same dictionary, read live: its
# get_status takes the current dictionary of [save_variables] at each call
# (nothing is kept here, so nothing can go stale), and the deep copy Kalico
# makes of it is a reader that deep-copies a value the first time the
# template reads it, from that same dictionary. A template gets the same
# value for every key as from printer.save_variables.variables (a key that
# is not saved is missing in both), at the cost of the keys it reads.
#
# Macros read it as
#   (printer.indx_vars if "indx_vars" in printer else printer.save_variables).variables
# so INDX Macros (no INDX Python) and a printer without this module read
# [save_variables] as before. SAVE_VARIABLE and the variables file are
# Klipper's own and unchanged: SAVE_VARIABLE writes the file and reads it
# back into a new dictionary, which the next get_status here hands on.
#
# Loaded by [indx_api] (full install); no section of its own, no options.
#
# The same reader serves the statuses of INDX's own modules [EL-PY-032]:
# Status (a dict built as before, whose deep copy is the reader) and
# LazyStatus (a dict built key by key, when a key is first read). Both are
# real dicts for Moonraker, Klipper's status polling and Python callers; a
# template that reads one field of them copies (and builds) that field only,
# and a template that only tests "<module>" in printer copies nothing.
# The modules import this file (status_types()); without it they hand out
# plain dicts as before.
import copy
import logging
from collections.abc import Mapping


class Status(dict):
    """A status built as before (a plain dict for every reader); its deep
    copy, the one Kalico makes for a template, is a reader that copies a
    value the first time the template reads it."""
    __slots__ = ()

    def __deepcopy__(self, memo):
        return LazyVars(self)


class SavedVars(Status):
    """What get_status hands out: the saved variables (their top level taken
    at that moment, the values themselves not copied). A client of Moonraker
    and anything else that reads it as a dict sees the saved variables; a
    template (Kalico deep-copies the status first) gets a LazyVars."""
    __slots__ = ()


class Missing(KeyError):
    """Raised by a LazyStatus builder: the key is not in this status (the
    status of an error, which has fewer keys)."""


class LazyStatus(dict):
    """A module's status built key by key. table: {key: fn(obj, st)} in the
    order the status had its keys; fn returns the value as the module's
    get_status built it, or raises Missing when the key is not there. st is
    this status: st.eventtime, and st.shared(name, fn) for a part several
    keys share (built once per status). A value is built the first time it
    is read and kept: every value of one status comes from the moment it was
    first read, as each get_status call before built all of them at once.

    For Python, Moonraker and Klipper's status polling it is the dict the
    module built before: [], .get, in, keys (only the keys that are there),
    items, values, iteration, len, ==, repr, dict(), json (the first key's
    place is held from the start, so json's empty-dict shortcut never sees
    it empty). A subscription to some fields (the INDX Suite interface's) builds those
    fields only; a read that starts at the first key (Klipper's status
    polling of the whole object) builds it whole at once, with the module's
    own whole builder when it has one. Its deep copy (a template's) is a
    LazyVars over it."""
    __slots__ = ("_obj", "_table", "_whole", "eventtime", "_shared", "_full", "_first")

    def __init__(self, obj, eventtime, table, whole=None):
        self._obj = obj
        self._table = table
        # whole(obj, st): every key at once, as the table builds them, the
        # module's own get_status code: a reader of the whole status (a
        # client subscribed to all of it) pays what it paid before
        self._whole = whole
        self.eventtime = eventtime
        self._shared = None
        self._full = False
        self._first = None
        for k in table:
            # the first key's place held (not built): never empty to C code
            # that looks at the dict's own size (json's shortcut); every
            # read of it goes through this class, which builds it
            _dset(self, k, _UNSET)
            self._first = k
            break

    def shared(self, name, fn):
        """a part several keys share, built once for this status"""
        if self._shared is None:
            self._shared = {}
        try:
            return self._shared[name]
        except KeyError:
            v = self._shared[name] = fn()
            return v

    def _get(self, k):
        """the value, or Missing (built and kept the first time)"""
        v = _dget(self, k, _UNSET)
        if v is not _UNSET:
            return v
        fn = self._table.get(k)
        if fn is None or self._full:
            raise Missing(k)
        if k == self._first and self._whole is not None and dict.__len__(self) == 1:
            # a read that starts at the first key, nothing read before: a
            # client of the whole status (Klipper's status polling asks for
            # every key in this order), built whole at once as before
            self._fill()
            v = _dget(self, k, _UNSET)
            if v is _UNSET:
                raise Missing(k)
            return v
        v = fn(self._obj, self)
        dict.__setitem__(self, k, v)
        return v

    def _fill(self):
        """every key, in the table's order; from then on it is a plain dict
        (Built: the dict's own methods, as fast as before)"""
        if not self._full:
            if self._whole is not None:
                out = self._whole(self._obj, self)
                if dict.__len__(self) > 1 or _dget(self, self._first, _UNSET) is not _UNSET:
                    # a value read before keeps its object
                    for k, v in dict.items(self):
                        if v is not _UNSET and k in out:
                            out[k] = v
            else:
                out = []
                obj = self._obj
                for k, fn in self._table.items():
                    v = _dget(self, k, _UNSET)
                    if v is _UNSET:
                        try:
                            v = fn(obj, self)
                        except Missing:
                            continue
                    out.append((k, v))
            dict.clear(self)
            dict.update(self, out)
            self._full = True
            self.__class__ = Built

    def __getitem__(self, k):
        try:
            return self._get(k)
        except Missing:
            raise KeyError(k)

    def get(self, k, default=None):
        v = _dget(self, k, _UNSET)
        if v is not _UNSET:
            return v
        try:
            return self._get(k)
        except Missing:
            return default

    def __contains__(self, k):
        try:
            self._get(k)
            return True
        except Missing:
            return False

    def __iter__(self):
        self._fill()
        return dict.__iter__(self)

    def __len__(self):
        self._fill()
        return dict.__len__(self)

    def keys(self):
        self._fill()
        return dict.keys(self)

    def values(self):
        self._fill()
        return dict.values(self)

    def items(self):
        self._fill()
        return dict.items(self)

    def __eq__(self, other):
        self._fill()
        if isinstance(other, LazyStatus):
            other._fill()
        return dict.__eq__(self, other)

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    __hash__ = None

    def __repr__(self):
        self._fill()
        return dict.__repr__(self)

    __str__ = __repr__

    def copy(self):
        self._fill()
        return dict(dict.items(self))

    __copy__ = copy

    def __reduce_ex__(self, proto):
        return (dict, (self.copy(),))

    def __deepcopy__(self, memo):
        return LazyVars(self)


class Built(LazyStatus):
    """A LazyStatus with every key built: the dict's own methods again (a
    subscription to a whole object reads every key at the dict's speed);
    its deep copy is still a reader"""
    __slots__ = ()
    __getitem__ = dict.__getitem__
    get = dict.get
    __contains__ = dict.__contains__
    __iter__ = dict.__iter__
    __len__ = dict.__len__
    keys = dict.keys
    values = dict.values
    items = dict.items
    __eq__ = dict.__eq__
    __ne__ = dict.__ne__
    __repr__ = dict.__repr__
    __str__ = dict.__repr__

    def copy(self):
        return dict(self)

    __copy__ = copy


_UNSET = object()
_dget = dict.get
_dset = dict.__setitem__


def status_types():
    """(Status, LazyStatus) for a module's get_status"""
    return Status, LazyStatus


# A module imports this file next to it (Klipper's extras/ or Kalico's
# plugins/, or the INDX checkout a link points to) with:
#
#   def _status_types():
#       try:
#           from . import indx_vars
#       except Exception:
#           import importlib.util
#           path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_vars.py")
#           spec = importlib.util.spec_from_file_location("indx_vars", path)
#           indx_vars = importlib.util.module_from_spec(spec)
#           spec.loader.exec_module(indx_vars)
#       return indx_vars.status_types()


_ATOMS = frozenset((int, float, str, bool, type(None)))
_deepcopy = copy.deepcopy


def copy_value(v, memo):
    """copy.deepcopy(v, memo), a few times faster for what a status holds
    [EL-PY-033]: a plain dict or list is copied here, item by item, with the
    memo as copy.deepcopy keeps it (a dict or list met twice is copied once
    and shared, the original kept alive in the memo), an int, float, str,
    bool or None is itself (copy.deepcopy hands those back too), and
    anything else (a tuple, a set, a subclass of dict or list, an object
    with its own __deepcopy__) goes to copy.deepcopy with the same memo.
    The result is equal to copy.deepcopy's, of the same types, sharing
    nothing with the original that copy.deepcopy would not share."""
    t = type(v)
    if t in _ATOMS:
        return v
    if t is dict:
        i = id(v)
        c = memo.get(i)
        if c is not None:
            return c
        c = memo[i] = {}
        memo.setdefault(id(memo), []).append(v)
        for k, x in v.items():
            if type(k) not in _ATOMS:
                k = _deepcopy(k, memo)
            c[k] = x if type(x) in _ATOMS else copy_value(x, memo)
        return c
    if t is list:
        i = id(v)
        c = memo.get(i)
        if c is not None:
            return c
        c = memo[i] = []
        memo.setdefault(id(memo), []).append(v)
        for x in v:
            c.append(x if type(x) in _ATOMS else copy_value(x, memo))
        return c
    return _deepcopy(v, memo)


class LazyVars(Mapping):
    """A deep copy of the saved variables made key by key: a value is
    deep-copied the first time it is read and the same copy is returned
    after that, one memo for all of them (as one copy.deepcopy of the whole
    dictionary would). Read-only like a template's use of a dict status;
    a template that changes a value it read changes its own copy."""
    __slots__ = ("_src", "_got", "_memo")

    def __init__(self, src):
        self._src = src
        self._got = {}
        self._memo = {}

    def __getitem__(self, key):
        try:
            return self._got[key]
        except KeyError:
            pass
        v = self._got[key] = copy_value(self._src[key], self._memo)
        return v

    def __contains__(self, key):
        return key in self._src

    def __iter__(self):
        return iter(self._src)

    def __len__(self):
        return len(self._src)

    def copy(self):
        # dict.copy(): a new dict of the same values
        return dict(self.items())

    def __repr__(self):
        # as the dict would print (a template that writes it out)
        return repr(dict(self.items()))

    __str__ = __repr__

    def __deepcopy__(self, memo):
        return LazyVars(self._src)


# printer.indx_macros: a gcode_macro's variables at the cost of what a
# template reads [EL-PY-033]
#
# printer["gcode_macro X"] hands a template copy.deepcopy(X.variables), all
# of them, once per render that touches it; the tool table (TOOL_POSITIONS),
# the constants and the config chunks are read by dozens of renders of a
# tool change, each for a value or two. printer.indx_macros["gcode_macro X"]
# is the same macro's variables as a LazyVars: in the render, the macro is
# looked up by that name and its get_status taken (the variables dictionary
# Kalico holds at that moment) the first time the template reads it, and a
# value is copied the first time the template reads that value. Nothing is
# kept between renders: SET_GCODE_VARIABLE puts a new dictionary on the
# macro (GCodeMacro.cmd_SET_GCODE_VARIABLE: v = dict(self.variables) ...
# self.variables = v), and the next render looks the macro up again and
# reads that one. A name that is not a gcode_macro is missing, as a macro
# that is not there is missing from printer.
#
# Macros read it as
#   (printer.indx_macros if "indx_macros" in printer else printer)["gcode_macro X"]
# so INDX Macros (no INDX Python) and a printer without this module read
# printer["gcode_macro X"] as before.
#
# For Moonraker and Klipper's status polling the status is an empty dict:
# a client that subscribes to every object gets no macro's variables a
# second time and costs a get_status call (no copy) per poll. Its deep copy,
# the one Kalico makes for a template, is the MacroReader.
class MacroStatus(dict):
    """printer.indx_macros as get_status hands it: empty as a dict; its deep
    copy is a reader of every gcode_macro's variables"""
    __slots__ = ("_printer", "_eventtime")

    def __init__(self, printer, eventtime):
        self._printer = printer
        self._eventtime = eventtime

    def __deepcopy__(self, memo):
        return MacroReader(self._printer, self._eventtime)


class MacroReader(Mapping):
    """A template's printer.indx_macros: "gcode_macro X" gives X's variables
    as a LazyVars (the same one for the rest of the render, as Kalico keeps
    the copy of printer["gcode_macro X"] for the render), any other name is
    missing"""
    __slots__ = ("_printer", "_eventtime", "_got")

    def __init__(self, printer, eventtime):
        self._printer = printer
        self._eventtime = eventtime
        self._got = {}

    def __getitem__(self, key):
        # the name as Kalico's wrapper takes it (str, stripped)
        name = str(key).strip()
        try:
            return self._got[name]
        except KeyError:
            pass
        if not name.startswith("gcode_macro "):
            raise KeyError(key)
        po = self._printer.lookup_object(name, None)
        if po is None or not hasattr(po, "get_status"):
            raise KeyError(key)
        st = po.get_status(self._eventtime)
        # a gcode_macro's status is its variables dictionary; anything else
        # is deep-copied as Kalico would
        v = LazyVars(st) if type(st) is dict else _deepcopy(st)
        self._got[name] = v
        return v

    def __contains__(self, key):
        try:
            self[key]
        except KeyError:
            return False
        return True

    def _names(self):
        return [n for n, o in self._printer.lookup_objects("gcode_macro") if hasattr(o, "get_status")]

    def __iter__(self):
        return iter(self._names())

    def __len__(self):
        return len(self._names())

    def __repr__(self):
        return repr(dict(self.items()))

    __str__ = __repr__

    def __deepcopy__(self, memo):
        return MacroReader(self._printer, self._eventtime)


# |tojson on a whole reader [EL-PY-034]
#
# Jinja's tojson is json.dumps with the environment's policy keyword
# arguments, and json.dumps takes only dicts, lists and plain values: a
# Mapping that is not a dict (the readers above) raised TypeError, where
# printer.save_variables.variables, a dict, serialised. A dict subclass would
# be worse than the error: the encoder reads a dict's own storage, which a
# reader that copies a value only when it is read keeps empty ("{}" for
# every saved key, silently). What json does offer is a default function,
# called for exactly the objects it cannot serialise: the readers get one
# through the policy of Kalico's Jinja environment (a new keyword dict for
# that environment alone, not Jinja's shared one). It is called only when a
# reader is serialised, so a reader that is only read costs nothing more,
# and then it copies the whole mapping, as a dict status did.
def reader_json_default(o):
    """json.dumps(default=...) for a reader: every key and value, as a dict"""
    if isinstance(o, (LazyVars, MacroReader)):
        return dict(o.items())
    raise TypeError("Object of type %s is not JSON serializable" % type(o).__name__)


def add_tojson(env):
    """Let |tojson in this Jinja environment serialise the readers; True when
    it does. A default function of its own that the environment already has
    keeps serialising what it did."""
    policies = getattr(env, "policies", None)
    if not isinstance(policies, dict):
        return False
    kwargs = dict(policies.get("json.dumps_kwargs") or {})
    prev = kwargs.get("default")
    if getattr(prev, "indx_readers", False):
        return True

    def default(o):
        if isinstance(o, (LazyVars, MacroReader)) or prev is None:
            return reader_json_default(o)
        return prev(o)

    default.indx_readers = True
    kwargs["default"] = default
    policies["json.dumps_kwargs"] = kwargs
    return True


class IndxMacros:
    """printer.indx_macros (no section of its own: added by indx_vars)"""

    def __init__(self, printer):
        self.printer = printer

    def get_status(self, eventtime=None):
        return MacroStatus(self.printer, eventtime)


class IndxVars:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.sv = None
        self.printer.register_event_handler("klippy:connect", self._connect)
        self.printer.register_event_handler("klippy:connect", self._tojson)
        # printer.indx_macros [EL-PY-033]: a printer without it (an older
        # Klipper, the name taken) reads printer["gcode_macro X"] as before
        add = getattr(self.printer, "add_object", None)
        try:
            if add is not None and self.printer.lookup_object("indx_macros", None) is None:
                add("indx_macros", IndxMacros(self.printer))
        except Exception:
            logging.exception("indx_vars: printer.indx_macros not added")

    def _tojson(self):
        # Kalico's template environment (the gcode_macro object's): |tojson
        # of a whole reader [EL-PY-034]
        try:
            gm = self.printer.lookup_object("gcode_macro", None)
            env = getattr(gm, "env", None)
            if env is not None:
                add_tojson(env)
        except Exception:
            logging.exception("indx_vars: |tojson of a reader not added")

    def _connect(self):
        self.sv = self.printer.lookup_object("save_variables", None)
        if self.sv is not None:
            # without [save_variables] there is no status: "indx_vars" in
            # printer is false and the macros read printer.save_variables
            # as before
            self.get_status = self._get_status

    def _get_status(self, eventtime=None):
        return SavedStatus(self.sv.allVariables, eventtime, _SAVED_TABLE)


def _saved_variables(src, st):
    return SavedVars(src)


_SAVED_TABLE = {"variables": _saved_variables}


class SavedStatus(LazyStatus):
    """printer.indx_vars as get_status hands it [EL-PY-033]: for Moonraker
    and Python {"variables": <the saved variables>}, their top level taken
    when a reader first reads it (a LazyStatus); for a template (Kalico's
    deep copy) {"variables": a LazyVars over the saved dictionary itself}:
    no copy of the top level, which cost a render about as much as the
    reader saved (352 keys: about 4 us here). The dictionary is the one
    [save_variables] holds at this get_status; a template reads its values
    when it reads them, in the same render, so a SAVE_VARIABLE or a value
    changed in place is what the next render reads, as before."""
    __slots__ = ()

    def __deepcopy__(self, memo):
        return {"variables": LazyVars(self._obj)}


def load_config(config):
    return IndxVars(config)
