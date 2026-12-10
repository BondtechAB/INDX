// Tests for web/js/upcheck.js and its wiring in js/extras.js. Run: node web/test/upcheck.test.js
// A check for updates says it is checking until Moonraker's refresh has
// finished, never "up to date" while it runs, and ends with the time of the
// check, the updates waiting, or what went wrong.
'use strict';
var U = require('../js/upcheck.js');
var assert = require('assert');
var fs = require('fs');
var path = require('path');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(p) { return fs.readFileSync(path.join(__dirname, '..', p), 'utf8'); }
var NOW = 1e12;

test('while it checks: the version and "checking", never up to date or an update count', function () {
  [0, 3].forEach(function (behind) {
    var t = U.stateText({ version: 'v1.0-12', behind: behind, remote: 'v1.0-15', phase: 'checking', checkedAt: NOW - 5000, now: NOW });
    assert.strictEqual(t, 'INDX Suite v1.0-12, checking for updates…');
    assert.ok(!/up to date|update to|updates to/.test(t), t);
  });
});

test('after the check: up to date, checked just now, and older as time goes', function () {
  var o = { version: 'v1.0-12', behind: 0, phase: 'done', checkedAt: NOW };
  assert.strictEqual(U.stateText(Object.assign({ now: NOW + 2000 }, o)), 'INDX Suite v1.0-12, up to date, checked just now.');
  assert.strictEqual(U.stateText(Object.assign({ now: NOW + 61000 }, o)), 'INDX Suite v1.0-12, up to date, checked 1 minute ago.');
  assert.strictEqual(U.stateText(Object.assign({ now: NOW + 3 * 3600e3 }, o)), 'INDX Suite v1.0-12, up to date, checked 3 hours ago.');
});

test('after the check: the updates waiting, and the print note only with updates', function () {
  var t = U.stateText({ version: 'v1.0-12', behind: 2, remote: 'v1.0-14', phase: 'done', checkedAt: NOW, now: NOW, printing: true });
  assert.strictEqual(t, 'INDX Suite v1.0-12: 2 updates to v1.0-14, checked just now. Updating waits until the print has finished.');
  assert.strictEqual(U.stateText({ version: 'v1', behind: 1, phase: 'done', checkedAt: NOW, now: NOW }), 'INDX Suite v1: 1 update to the latest, checked just now.');
  assert.ok(!/waits/.test(U.stateText({ version: 'v1', behind: 0, phase: 'done', checkedAt: NOW, now: NOW, printing: true })));
});

test('read from Moonraker without a check from this page: no time claimed', function () {
  assert.strictEqual(U.stateText({ version: 'v1', behind: 0, phase: 'idle' }), 'INDX Suite v1, up to date at the last check.');
});

test('a failed or timed-out check says so, and not up to date', function () {
  var t = U.stateText({ version: 'v1', behind: 0, phase: 'failed', error: 'timeout' });
  assert.ok(/check for updates failed/.test(t) && /did not finish within 2 minutes/.test(t) && !/up to date/.test(t), t);
  var f = U.stateText({ version: 'v1', behind: 0, phase: 'failed', error: 'Git fetch failed.' });
  assert.ok(/Moonraker answered: Git fetch failed\)/.test(f) && !/up to date/.test(f), f);
  assert.ok(/no answer from Moonraker/.test(U.stateText({ version: 'v1', phase: 'failed' })));
});

test('ago: minutes, hours, days', function () {
  assert.strictEqual(U.ago(0), 'just now');
  assert.strictEqual(U.ago(59e3), 'just now');
  assert.strictEqual(U.ago(120e3), '2 minutes ago');
  assert.strictEqual(U.ago(3600e3), '1 hour ago');
  assert.strictEqual(U.ago(2 * 86400e3), '2 days ago');
});

test('a refresh that fails: an older Moonraker, a busy update manager, or a real failure', function () {
  assert.strictEqual(U.onError(404, 'Not Found'), 'old');
  assert.strictEqual(U.onError(405, ''), 'old');
  assert.strictEqual(U.onError(503, 'Server is busy, cannot perform refresh'), 'busy');
  assert.strictEqual(U.onError(400, 'Update Refresh in progress'), 'busy');
  assert.strictEqual(U.onError(500, 'Git fetch failed'), 'fail');
  assert.strictEqual(U.onError(undefined, 'Failed to fetch'), 'fail');
});

test('extras.js: the check waits for the refresh, has a timeout, a busy button, and no 1.5 s message', function () {
  var ex = src('js/extras.js'), html = src('index.html'), css = src('css/indx.css');
  assert.ok(/'POST', '\/machine\/update\/refresh\?name=indx'/.test(ex), 'asks Moonraker to refresh');
  assert.ok(/mr\.on\('notify_update_refreshed'/.test(ex), 'listens for the end of a refresh');
  assert.ok(/UC\.TIMEOUT \* 1000/.test(ex), 'a timeout');
  assert.ok(/r && !r\.busy/.test(ex), 'waits while the update manager is busy');
  assert.ok(/b\.disabled = checking/.test(ex) && /setAttribute\('aria-busy', 'true'\)/.test(ex));
  assert.ok(!/setTimeout\(function \(\) \{ \$\('up-msg'\)\.textContent = ''; \}, 1500\)/.test(ex), 'the message that vanished after 1.5 s');
  assert.ok(!/', up to date\.'/.test(ex), 'up to date said outside upcheck.js');
  assert.ok(html.indexOf('<script src="js/upcheck.js">') > 0 && html.indexOf('<script src="js/upcheck.js">') < html.indexOf('<script src="js/extras.js">'));
  assert.ok(/<p id="up-state" aria-live="polite">/.test(html));
  assert.ok(/#up-refresh\[aria-busy="true"\]::before/.test(css));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
