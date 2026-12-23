// The scanner as INDX sees it: the one answer INDX works out from printer.cfg
// at every start (_INDX_CFG_LOAD, d.scanner of _INDX_CFG): an INDX eddy
// scanner, a Beacon, a Cartographer (the current plugin), the older
// Cartographer module (there, but it cannot run beside INDX), or none. The
// page reads that answer instead of looking at printer.cfg itself, so the
// page and the macros never disagree. [EL-SET-056]
//
// info() has no DOM: the tests run it in Node (test/scanner.test.js).
(function (root) {
  'use strict';

  var NAMES = { indx: 'INDX eddy scanner', beacon: 'Beacon', cartographer: 'Cartographer', cartographer_gen1: 'Cartographer (older module)' };
  var USABLE = { indx: 1, beacon: 1, cartographer: 1 };

  // entry: d.scanner of _INDX_CFG. undefined: not known yet (INDX reads
  // printer.cfg half a second after a start); null: no scanner; else what
  // the interface shows
  function info(entry) {
    if (!entry || typeof entry !== 'object') return undefined;
    var kind = String(entry.kind || '');
    if (!kind) return null;
    var usable = !!USABLE[kind];
    var name = String(entry.name || '');
    return {
      kind: kind, name: name, label: NAMES[kind] || kind, usable: usable,
      why: usable ? '' : 'the older Cartographer module ([' + name + ']) always registers itself as the printer\'s probe, and INDX\'s load cell has to be the probe: it cannot run beside INDX as it is. The current Cartographer plugin can.'
    };
  }

  // The twist map on the Print start card. maps: the probes with one in
  // printer.cfg (cfgread.js), undefined while not read; probe: d.scanner's.
  // '' when not known. [EL-CAL-034]
  function twist(probe, maps) {
    if (!probe || !maps) return '';
    return maps.indexOf(probe) >= 0 ? 'Twist map: measured.'
      : 'Twist map: none in printer.cfg, the first layer can be off by up to about 0.2 mm toward the edges. INDX_CAL_SCANNER_TWIST measures it once.';
  }

  var api = { info: info, twist: twist };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.IndxScanner = api;
  var INDX = root.INDX;
  if (!INDX || !INDX.watch) return;
  INDX.watch('_INDX_CFG', 'd');
  INDX.scanner = function () { return info((INDX.macro('_INDX_CFG').d || {}).scanner); };
  INDX.scannerTwist = function () { return twist(((INDX.macro('_INDX_CFG').d || {}).scanner || {}).probe, (INDX.cfg || {}).twistMaps); };
  // The link to the INDX Eddy Current Scanner only without any scanner
  INDX.scannerShow = function () {
    var el = document.getElementById('scanner-buy');
    var s = INDX.scanner();
    if (!el || s === undefined) return;
    el.hidden = !!s;
  };
  INDX.onStatus(INDX.scannerShow);
})(typeof self !== 'undefined' ? self : this);
