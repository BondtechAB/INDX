// Tests for web/js/scanner.js. Run: node web/test/scanner.test.js
// The interface names the scanner INDX found in printer.cfg (d.scanner of
// _INDX_CFG): any scanner INDX meshes with counts, the older Cartographer
// module is there but not usable, the INDX scanner is suggested only
// without any scanner. [EL-SET-056]
'use strict';
var S = require('../js/scanner.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

test('not known yet (INDX has not read printer.cfg): undefined, the interface leaves the link as it is', function () {
  assert.strictEqual(S.info(undefined), undefined);
  assert.strictEqual(S.info(null), undefined);
});

test('no scanner: null (the link to the INDX scanner shows)', function () {
  assert.strictEqual(S.info({ kind: '', name: '', probe: '' }), null);
});

test('each scanner INDX meshes with: usable, named', function () {
  var cases = { indx: 'INDX eddy scanner', beacon: 'Beacon', cartographer: 'Cartographer' };
  Object.keys(cases).forEach(function (k) {
    var i = S.info({ kind: k, name: k === 'indx' ? 'probe_eddy_current scanner' : k });
    assert.strictEqual(i.usable, true, k);
    assert.strictEqual(i.label, cases[k], k);
    assert.strictEqual(i.why, '', k);
  });
});

test('the older Cartographer module: there, not usable, the reason names its section and the plugin', function () {
  var i = S.info({ kind: 'cartographer_gen1', name: 'scanner' });
  assert.strictEqual(i.usable, false);
  assert.ok(/\[scanner\]/.test(i.why) && /registers itself as the printer's probe/.test(i.why) && /current Cartographer plugin can/.test(i.why), i.why);
});

test('the twist map: measured, none, or nothing said while not known', function () {
  assert.strictEqual(S.twist('scanner', ['scanner']), 'Twist map: measured.');
  assert.ok(/none in printer\.cfg.*0\.2 mm.*INDX_CAL_SCANNER_TWIST/.test(S.twist('scanner', ['beacon_proximity'])));
  assert.strictEqual(S.twist('scanner', undefined), '');
  assert.strictEqual(S.twist('', []), '');
});

test('the interface reads the macros\' answer, not printer.cfg itself', function () {
  var fs = require('fs');
  var path = require('path');
  var app = fs.readFileSync(path.join(__dirname, '..', 'js', 'app.js'), 'utf8');
  var ps = fs.readFileSync(path.join(__dirname, '..', 'js', 'printstart.js'), 'utf8');
  var html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  assert.ok(!/probe_eddy_current/.test(app) && !/probe_eddy_current/.test(ps), 'no section test of its own');
  assert.ok(!/scanner_z_seek \?/.test(ps) && /INDX\.scanner\(\)/.test(ps), 'the Print start card asks scanner.js');
  assert.ok(html.indexOf('<script src="js/app.js"></script>\n<script src="js/scanner.js"></script>') >= 0, 'loaded right after app.js');
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
