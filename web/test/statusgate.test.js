// Tests for web/js/statusgate.js. Run: node web/test/statusgate.test.js
// The interface's INDX_STATUS QUIET=1 never goes into a moving printer: held
// while idle_timeout reads Printing, sent once it does not, never dropped.
// [EL-PY-025]
'use strict';
var G = require('../js/statusgate.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

function st(idle, extra) {
  var s = { webhooks: { state: 'ready' }, 'gcode_macro _TOOLCHANGE_VARS': { init_done: 1 } };
  if (idle !== undefined) s.idle_timeout = { state: idle };
  Object.keys(extra || {}).forEach(function (k) { s[k] = extra[k]; });
  return s;
}

test('standing still (Ready or Idle): sent', function () {
  assert.strictEqual(G.decide(st('Ready')), 'send');
  assert.strictEqual(G.decide(st('Idle')), 'send');
});

test('moving or running commands (Printing): held, a Refresh click too', function () {
  assert.strictEqual(G.decide(st('Printing')), 'hold');
  assert.strictEqual(G.decide(st('Printing'), true), 'hold');
});

test('idle_timeout not subscribed yet: sent, as before', function () {
  assert.strictEqual(G.decide(st()), 'send');
});

test('Klipper not ready, or INDX not started: not sent (a Refresh click skips the start wait, as before)', function () {
  assert.strictEqual(G.decide(st('Ready', { webhooks: { state: 'startup' } })), 'skip');
  assert.strictEqual(G.decide(st('Ready', { webhooks: { state: 'shutdown' } }), true), 'skip');
  var s = st('Ready', { 'gcode_macro _TOOLCHANGE_VARS': { init_done: 0 } });
  assert.strictEqual(G.decide(s), 'skip');
  assert.strictEqual(G.decide(s, true), 'send');
});

test('the report: a job ends right as G28 returns, its last move still running', function () {
  var g = G.gate();
  var s = st('Printing');
  // run() resolved, the 300 ms timer fires: still Printing
  assert.strictEqual(g.check(s, false), 'hold');
  assert.strictEqual(g.held(), true);
  // status updates while the last move runs: nothing goes
  assert.strictEqual(g.release(s), null);
  assert.strictEqual(g.release(st('Printing')), null);
  // the move is done, idle_timeout goes Ready: the held request goes, once
  var r = g.release(st('Ready'));
  assert.deepStrictEqual(r, { force: false });
  assert.strictEqual(g.release(st('Ready')), null);
  assert.strictEqual(g.held(), false);
});

test('a Refresh click held in a print stays a Refresh click until the print ends', function () {
  var g = G.gate();
  assert.strictEqual(g.check(st('Printing'), true), 'hold');
  // a plain request held after it does not take the click away
  assert.strictEqual(g.check(st('Printing'), false), 'hold');
  for (var i = 0; i < 100; i++) assert.strictEqual(g.release(st('Printing')), null);
  // INDX not started does not stop a click (it skips that wait)
  var r = g.release(st('Ready', { 'gcode_macro _TOOLCHANGE_VARS': { init_done: 0 } }));
  assert.deepStrictEqual(r, { force: true });
});

test('never dropped: held over a Klipper restart, sent once Klipper is ready and still', function () {
  var g = G.gate();
  g.check(st('Printing'), false);
  assert.strictEqual(g.release(st('Ready', { webhooks: { state: 'shutdown' } })), null);
  assert.strictEqual(g.release(st('Ready', { webhooks: { state: 'startup' } })), null);
  assert.strictEqual(g.held(), true);
  assert.deepStrictEqual(g.release(st('Ready')), { force: false });
});

test('sent at once when the printer stands still; nothing held after', function () {
  var g = G.gate();
  assert.strictEqual(g.check(st('Ready'), false), 'send');
  assert.strictEqual(g.held(), false);
  assert.strictEqual(g.release(st('Ready')), null);
});

test('a request sent while one was held clears the hold', function () {
  var g = G.gate();
  g.check(st('Printing'), true);
  assert.strictEqual(g.check(st('Ready'), false), 'send');
  assert.strictEqual(g.release(st('Ready')), null);
});

// ---- the firmware check and the config read [EL-API-009] ----
var fs = require('fs'), path = require('path');
function src(f) { return fs.readFileSync(path.join(__dirname, '..', 'js', f), 'utf8'); }

test('firmware check: due while the printer moves, sent when it stands still, once', function () {
  var w = G.waiter(false);
  assert.strictEqual(w.ask(st('Printing')), false);
  assert.strictEqual(w.due(), true);
  for (var i = 0; i < 50; i++) assert.strictEqual(w.release(st('Printing')), false);
  assert.strictEqual(w.release(st('Ready')), true);
  assert.strictEqual(w.release(st('Ready')), false);
  assert.strictEqual(w.ask(st('Idle')), true);
});

test('firmware check: goes while Klipper is not ready (a firmware mismatch halts it; nothing moves then)', function () {
  var w = G.waiter(false);
  assert.strictEqual(w.ask(st('Printing', { webhooks: { state: 'error' } })), true);
  assert.strictEqual(w.ask(st('Printing', { webhooks: { state: 'shutdown' } })), true);
  assert.strictEqual(w.ask(st()), true);
  // a check held in a print goes when Klipper shuts down
  w.ask(st('Printing'));
  assert.strictEqual(w.release(st('Printing', { webhooks: { state: 'shutdown' } })), true);
});

test('config read: waits for Klipper ready and for idle_timeout, and while Printing', function () {
  var w = G.waiter(true);
  assert.strictEqual(w.ask({}), false);
  assert.strictEqual(w.release(st('Ready', { webhooks: { state: 'startup' } })), false);
  assert.strictEqual(w.release(st()), false);
  assert.strictEqual(w.release(st('Printing')), false);
  assert.strictEqual(w.due(), true);
  assert.strictEqual(w.release(st('Idle')), true);
  assert.strictEqual(w.due(), false);
  assert.strictEqual(w.ask(st('Ready')), true);
});

test('extras.js: the 10 minute firmware check asks the gate, and a held one goes on a status update', function () {
  var s = src('extras.js');
  var body = s.slice(s.indexOf('function fwCheck()'), s.indexOf('function fwShow()'));
  assert.ok(/waiter\(false\)/.test(s), 'fwWait made with waiter(false)');
  assert.ok(body.indexOf('fwWait.ask(INDX.state)') >= 0 && body.indexOf('fwWait.ask') < body.indexOf('/server/indx/flash/check'), 'asks before the request');
  assert.ok(/setInterval\(fwCheck, 10 \* 60 \* 1000\)/.test(s), 'the timer calls fwCheck itself');
  assert.ok(/fwWait\.release\(state\)\) fwCheck\(\)/.test(s), 'released on a status update');
});

test('app.js: the whole config is read in one place, behind the gate, and after the state is in', function () {
  var s = src('app.js');
  var n = s.split("configfile: ['settings']").length - 1;
  assert.strictEqual(n, 1, 'one configfile query');
  var body = s.slice(s.indexOf('function readFullConfig()'), s.indexOf("configfile: ['settings']"));
  assert.ok(body.indexOf('cfgWait.ask(state)') >= 0, 'asks the gate first');
  assert.ok(/waiter\(true\)/.test(s), 'cfgWait made with waiter(true)');
  assert.ok(/cfgWait\.release\(state\)\) readFullConfig\(\)/.test(s), 'released on a status update');
  assert.ok(s.indexOf("'gcode_macro _INDX_CFG': ['s', 'r']") >= 0, 'reads INDX\'s copy first');
  assert.strictEqual(s.split('readConfig();').length - 1, 2, 'read at two places');
  assert.ok(/render\(\); readConfig\(\); \}\);/.test(s) && /\/\/ \[EL-API-009\] after the state[^\n]*\n\s*readConfig\(\);/.test(s),
    'both after the subscription merged the state');
  assert.ok(!/configfile/.test(s.replace(/\/\/.*$/mg, '').replace("configfile: ['settings']", '').replace(/r\.status\.configfile(\.settings)?/g, '')),
    'no other configfile request');
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
