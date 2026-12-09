// Tests for web/js/prereq.js and its wiring. Run: node web/test/prereq.test.js
// In the INDX Suite interface the Start buttons of the tool change test, the heater
// model and the hot clean stay off until their prerequisites are ticked;
// every other step is unchanged, and the ticks are never saved or sent.
// Also the interface's other setup and header items of the same round: the mark
// done by hand button (_INDX_STATE hand_ok), the sticky top, the camera power
// line and the nozzle taps' Experimental badge. [EL-UI-042] [EL-SET-067]
'use strict';
var fs = require('fs');
var path = require('path');
var assert = require('assert');
var P = require('../js/prereq.js');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(f) { return fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n'); }
var setup = fs.readFileSync(path.join(__dirname, '..', '..', 'macros', 'indx_setup.cfg'), 'utf8').replace(/\r\n/g, '\n');
// the _INDX_STEPS table: key, cmd and needs of each step
var STEPS = (function () {
  var a = setup.indexOf('[gcode_macro _INDX_STEPS]'), b = setup.indexOf('[gcode_macro _INDX_STEP_GROUPS]');
  var out = {}, re = /\{"key": "([a-z_]+)", "label": "[^"]*", "cmd": "([^"]*)", "needs": "([^"]*)", "moves": "([^"]*)"/g, m;
  var seg = setup.slice(a, b);
  while ((m = re.exec(seg))) out[m[1]] = { cmd: m[2], needs: m[3], moves: m[4] };
  return out;
})();

test('the step table is read (sanity)', function () {
  assert.ok(Object.keys(STEPS).length >= 14, Object.keys(STEPS).join(','));
});

test('exactly three steps are gated: the tool change test, the heater model, the hot clean', function () {
  assert.deepStrictEqual(P.keys().sort(), ['clean', 'heater', 'test']);
  assert.strictEqual(STEPS.test.cmd, 'INDX_TEST_ALL_TOOLS SETUP=1');
  assert.strictEqual(STEPS.heater.cmd, 'INDX_CAL_HEATER');
  assert.strictEqual(STEPS.clean.cmd, 'INDX_CAL_CLEAN');
  Object.keys(STEPS).forEach(function (k) {
    if (['test', 'heater', 'clean'].indexOf(k) < 0) {
      assert.ok(!P.gated(k), k + ' is gated');
      assert.deepStrictEqual(P.items(k), []);
    }
  });
});

test('each gated step has two or three boxes, plain sentences, no em dash', function () {
  P.keys().forEach(function (k) {
    var l = P.items(k);
    assert.ok(l.length >= 2 && l.length <= 3, k + ': ' + l.length);
    l.forEach(function (t) {
      assert.ok(/^[A-Z].*\.$/.test(t), t);
      assert.ok(t.indexOf('—') < 0 && !/hotend/i.test(t), t);
    });
  });
});

test('the boxes come from the steps\' own needs and moves in _INDX_STEPS', function () {
  assert.ok(/all tools empty \(no filament\)/.test(STEPS.test.needs) && /the bed clear/.test(STEPS.test.needs));
  assert.ok(/empty: no filament/.test(P.items('test')[0]) && /bed is clear/.test(P.items('test')[1]));
  assert.ok(/the tool empty/.test(STEPS.heater.needs) && /in the air/.test(STEPS.heater.moves) && /spare purge lane slot/.test(STEPS.heater.moves));
  assert.ok(/is empty/.test(P.items('heater')[0]) && /in the air/.test(P.items('heater')[1]) && /spare purge lane slot/.test(P.items('heater')[1]));
  assert.ok(/every tool empty/.test(STEPS.clean.needs) && /purge lane/.test(STEPS.clean.moves) && /Z homing spot/.test(STEPS.clean.moves));
  assert.ok(/is empty/.test(P.items('clean')[0]) && /purge lane and the Z homing spot/.test(P.items('clean')[1]));
});

test('the enable rule: off until every box is ticked, and only while the printer is ready', function () {
  P.keys().forEach(function (k) {
    var t = {}, n = P.items(k).length, i;
    assert.strictEqual(P.canStart(k, true, t), false, k + ' none ticked');
    for (i = 0; i < n - 1; i++) P.tick(t, k, i, true);
    assert.strictEqual(P.canStart(k, true, t), false, k + ' one short');
    P.tick(t, k, n - 1, true);
    assert.strictEqual(P.canStart(k, true, t), true, k + ' all ticked');
    assert.strictEqual(P.canStart(k, false, t), false, k + ' not ready');
    P.tick(t, k, 0, false);
    assert.strictEqual(P.canStart(k, true, t), false, k + ' one cleared again');
  });
});

test('the ticks of one step do not open another', function () {
  var t = {};
  P.tick(t, 'test', 0, true); P.tick(t, 'test', 1, true);
  assert.strictEqual(P.canStart('test', true, t), true);
  assert.strictEqual(P.canStart('heater', true, t), false);
  assert.strictEqual(P.canStart('clean', true, t), false);
});

test('every other step is as before: on whenever the printer is ready', function () {
  Object.keys(STEPS).filter(function (k) { return !P.gated(k); }).forEach(function (k) {
    assert.strictEqual(P.canStart(k, true, {}), true, k);
    assert.strictEqual(P.canStart(k, false, {}), false, k);
    assert.strictEqual(P.allTicked(k, undefined), true, k);
  });
  assert.strictEqual(P.allTicked('', {}), true, 'no next step');
});

test('a tick out of range or for another step changes nothing', function () {
  var t = {};
  P.tick(t, 'test', 5, true); P.tick(t, 'lc', 0, true); P.tick(t, 'test', -1, true);
  assert.deepStrictEqual(t, {});
});

test('the ticks are never saved or sent: no storage, no command in prereq.js', function () {
  var s = src('js/prereq.js');
  assert.ok(!/localStorage|sessionStorage|indexedDB|SAVE_VARIABLE|gcode|fetch\(|XMLHttpRequest/.test(s));
});

var app = src('js/app.js'), html = src('index.html'), css = src('css/indx.css');

test('app.js: the routine buttons and the next card\'s Start follow IndxPrereq; the boxes are per page load', function () {
  assert.ok(/btn\.setAttribute\('data-prereq', s\.key\)/.test(app));
  assert.ok(/btn\.disabled = !IndxPrereq\.canStart\(s\.key, ready, prereqTicks\)/.test(app));
  assert.ok(/nb\.disabled = !\(prereqReady && st\.next_cmd && IndxPrereq\.allTicked\(st\.next, prereqTicks\)\)/.test(app));
  assert.ok(/var prereqTicks = \{\}/.test(app));
  // the gate runs after the print lock, and never lifts a print lock
  assert.ok(/lockSync\(\);\n    prereqGate\(\);/.test(app));
  assert.ok(/if \(b\.getAttribute\('data-plocked'\) === '1'\) return;/.test(app));
  var a = app.indexOf('function prereqBox'), b = app.indexOf('var lastSig');
  assert.ok(a > 0 && b > a && !/localStorage|sessionStorage|mr\.gcode|run\(/.test(app.slice(a, b)));
});

test('the bell does not start a gated step: it opens the Setup tab, where the boxes are', function () {
  var nj = src('js/notify.js');
  var m = nj.match(/actions: ticks \? \[\{ label: 'Open Setup', go: \['tab-setup'\] \}\] : \[\{ label: next \? 'Start it' : 'Run it', cmd: cmd \}/g) || [];
  assert.strictEqual(m.length, 2, 'both the step and the older routine notifications');
  assert.ok(/var gk = next && st\.next_cmd \? st\.next : \(rs\[0\] \? rs\[0\]\.key : ''\);/.test(nj));
});

test('index.html: prereq.js loads before app.js; the next card has its box', function () {
  assert.ok(html.indexOf('<script src="js/prereq.js">') > 0 && html.indexOf('<script src="js/prereq.js">') < html.indexOf('<script src="js/app.js">'));
  assert.ok(/<div id="next-prereq" hidden><\/div>/.test(html));
  assert.ok(/\.step-prereq \{/.test(css));
});

test('mark done by hand: only the XY, Z and hot clean rows, only while to do or redo and in hand_ok, through INDX_SETUP_MARK_DONE', function () {
  assert.ok(/if \(window\.IndxPrereq && IndxPrereq\.markShown\(s\.key, sstate, st\)\)/.test(app));
  ['xy', 'z', 'clean'].forEach(function (k) {
    assert.ok(P.markShown(k, 'todo', { hand_ok: [k] }) && P.markShown(k, 'redo', { hand_ok: [k] }), k);
    assert.ok(!P.markShown(k, 'ok', { hand_ok: [k] }) && !P.markShown(k, 'todo', { hand_ok: [] }) && !P.markShown(k, 'todo', {}), k);
  });
  assert.ok(!P.markShown('lc', 'todo', { hand_ok: ['lc'] }) && !P.markShown('heater', 'todo', { hand_ok: ['heater'] }));
  assert.ok(/'Tools already clean: mark done'/.test(app));
  assert.ok(/mark\.setAttribute\('data-cmd', 'INDX_SETUP_MARK_DONE STEP=' \+ s\.key\)/.test(app));
  // a change of hand_ok or of the running step redraws the steps
  assert.ok(/var sig = JSON\.stringify\(\[[^\]]*st\.hand_ok, st\.running\]\)/.test(app));
  assert.ok(/variable_hand_ok: \[\]/.test(setup));
});

// [EL-SET-074] a mark is refused while a setup step runs (its hand-over to
// the guide would cut a chain off): the interface's button is off then
test('mark done by hand: off while a setup step runs (_INDX_STATE running), on when ready and nothing runs', function () {
  assert.strictEqual(P.markEnabled(true, { running: '' }), true);
  assert.strictEqual(P.markEnabled(true, {}), true);
  assert.strictEqual(P.markEnabled(true, { running: 'Hot clean' }), false);
  assert.strictEqual(P.markEnabled(false, { running: '' }), false);
  assert.ok(/mark\.disabled = !IndxPrereq\.markEnabled\(ready, st\);/.test(app));
  assert.ok(/\{% elif run %\}[\s\S]{0,400}INDX_SETUP_MARK_DONE: %s is running/.test(setup));
});

test('the sticky top: header and status line in one sticky block, the tabs outside it', function () {
  var a = html.indexOf('<div id="top-sticky" class="top-sticky">'), e = html.indexOf('</div>', html.indexOf('id="status-line"'));
  assert.ok(a > 0 && e > a);
  var block = html.slice(a, e);
  ['<header class="top">', 'id="offline"', 'id="notify-panel"', 'id="bundle-panel"', 'id="status-line"'].forEach(function (s) { assert.ok(block.indexOf(s) > 0, s); });
  assert.ok(block.indexOf('class="tabs-wrap"') < 0 && html.indexOf('class="tabs-wrap"') > e);
  assert.ok(/\.top-sticky \{ position: sticky; top: 0;/.test(css));
  assert.ok(/\.top-sticky #offline \{ position: static; \}/.test(css));
  assert.ok(/\.top-sticky \.notify-panel \{ max-height: 60vh; overflow-y: auto;/.test(css));
});

test('the camera power line: on the Camera tab, conditional on cam_power_device as the macros are', function () {
  assert.ok(/With cam_power_device set in indx\.cfg, the camera is only on while in use/.test(html));
  var cal = fs.readFileSync(path.join(__dirname, '..', '..', 'macros', 'indx-cal.cfg'), 'utf8');
  assert.ok(/\{% if dev and me\.want\|int != on/.test(cal), 'the switch only acts with a device');
});

test('nozzle taps: the hot cleaning taps carry the Experimental badge', function () {
  assert.ok(/<span class="badge-exp">Experimental<\/span> At the printer, tap the nozzle 3 times/.test(html));
  assert.ok(/<span id="u-clean-exp" class="badge-exp" hidden>Experimental<\/span>/.test(html));
  assert.ok(/\.badge-exp \{/.test(css));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
