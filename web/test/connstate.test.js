// Tests for web/js/connstate.js and its wiring. Run: node web/test/connstate.test.js
// The connection label in the top bar: its words and its dot's colour come
// from one answer, green only while Klipper is ready.
'use strict';
var C = require('../js/connstate.js');
var assert = require('assert');
var fs = require('fs');
var path = require('path');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(p) { return fs.readFileSync(path.join(__dirname, '..', p), 'utf8'); }

test('green only with Moonraker connected and Klipper ready', function () {
  assert.deepStrictEqual(C.of('open', 'ready', true), { level: 'ok', text: 'Connected' });
  ['startup', 'shutdown', 'error', 'disconnected', '', undefined, 'whatever'].forEach(function (k) {
    assert.notStrictEqual(C.of('open', k, true).level, 'ok', String(k));
  });
  ['connecting', 'closed'].forEach(function (ws) {
    assert.notStrictEqual(C.of(ws, 'ready', true).level, 'ok', ws + ' with a stale ready');
  });
});

test('orange: Klipper stopped, starting or not known yet, with words that say so', function () {
  assert.deepStrictEqual(C.of('open', 'disconnected', true), { level: 'warn', text: 'Klipper stopped' });
  assert.deepStrictEqual(C.of('open', 'startup', true), { level: 'warn', text: 'Klipper starting' });
  assert.deepStrictEqual(C.of('open', '', false), { level: 'warn', text: 'Waiting for Klipper' });
});

test('red: Klipper shut down or failed to start, or no connection to Moonraker', function () {
  assert.deepStrictEqual(C.of('open', 'shutdown', true), { level: 'stop', text: 'Klipper shut down' });
  assert.deepStrictEqual(C.of('open', 'error', true), { level: 'stop', text: 'Klipper error' });
  assert.deepStrictEqual(C.of('closed', '', true), { level: 'stop', text: 'Connection lost' });
  assert.deepStrictEqual(C.of('closed', '', false), { level: 'stop', text: 'Not connected' });
  assert.deepStrictEqual(C.of('connecting', '', true), { level: 'stop', text: 'Reconnecting…' });
  assert.deepStrictEqual(C.of('connecting', '', false), { level: 'stop', text: 'Connecting…' });
});

test('the words never say Connected unless the dot is green', function () {
  ['open', 'connecting', 'closed'].forEach(function (ws) {
    ['ready', 'startup', 'shutdown', 'error', 'disconnected', ''].forEach(function (k) {
      [true, false].forEach(function (e) {
        var r = C.of(ws, k, e);
        assert.ok(r.text && r.text.length > 3, 'words for ' + ws + '/' + k);
        assert.strictEqual(r.text === 'Connected', r.level === 'ok', ws + '/' + k);
      });
    });
  });
});

test('app.js sets the label only through connstate.js; the CSS colours each level', function () {
  var app = src('js/app.js'), css = src('css/indx.css'), html = src('index.html');
  assert.ok(!/\$\('conn'\)\.textContent\s*=\s*'/.test(app), 'a fixed text set on #conn outside connShow');
  assert.ok(/IndxConnState\.of\(/.test(app));
  // shutdown and disconnect both go through klippyGone, which draws the label
  assert.ok(/notify_klippy_shutdown', function \(\) \{ klippyGone\('shutdown'\)/.test(app));
  assert.ok(/notify_klippy_disconnected', function \(\) \{ klippyGone\('disconnected'\)/.test(app));
  assert.ok(/function klippyGone\(ks\) \{[\s\S]{0,300}renderStatusLine\(\)/.test(app));
  assert.ok(/function renderStatusLine\(\) \{\s*connShow\(\);/.test(app));
  assert.ok(/\.conn\[data-level="ok"\]::before/.test(css) && /\.conn\[data-level="warn"\]::before/.test(css));
  assert.ok(!/\.conn\[data-state=/.test(css), 'colour still keyed to the socket state');
  assert.ok(html.indexOf('<script src="js/connstate.js">') > 0 && html.indexOf('<script src="js/connstate.js">') < html.indexOf('<script src="js/app.js">'));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
