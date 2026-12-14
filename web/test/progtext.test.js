// Tests for web/js/progtext.js and its wiring. Run: node web/test/progtext.test.js
// The progress dialog of a routine that sent no progress messages (G28,
// for one) said "Finished." over an empty step list that still read
// "Waiting for the first message…" [EL-UI-050].
'use strict';
var P = require('../js/progtext.js');
var assert = require('assert');
var fs = require('fs');
var path = require('path');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(p) { return fs.readFileSync(path.join(__dirname, '..', p), 'utf8').replace(/\r\n/g, '\n'); }

var WAIT = 'Waiting for the first message…';

test('while it runs, the empty list waits for the first message', function () {
  ['pending', 'running', 'ending'].forEach(function (s) {
    assert.strictEqual(P.emptyLog(s, false), WAIT, s);
    assert.strictEqual(P.emptyLog(s, true), WAIT, s + ', connection lost');
  });
});

test('once it has ended, the empty list never waits', function () {
  ['done', 'error'].forEach(function (s) {
    [false, true].forEach(function (lost) {
      var t = P.emptyLog(s, lost);
      assert.ok(t && !/Waiting/.test(t), s + ' ' + lost + ': ' + t);
    });
  });
  assert.ok(/Console tab/.test(P.emptyLog('done', false)), 'says where its output is');
  assert.ok(/connection dropped/.test(P.emptyLog('done', true)));
  assert.ok(/stopped before/.test(P.emptyLog('error', false)));
});

test('after an error: "listed below" only when something is listed', function () {
  assert.ok(/listed below/.test(P.errorNow(3)));
  assert.ok(!/listed/.test(P.errorNow(0)) && /shown below/.test(P.errorNow(0)));
});

test('plain text: no em dash, no HTML', function () {
  ['pending', 'done', 'error'].forEach(function (s) {
    [false, true].forEach(function (lost) {
      var t = P.emptyLog(s, lost);
      assert.ok(t.indexOf('—') < 0 && !/[<>]/.test(t), t);
    });
  });
});

test('wired: app.js sets data-empty on every draw, the CSS shows it, the page loads it before app.js', function () {
  var app = src('js/app.js'), css = src('css/indx.css'), html = src('index.html');
  var draw = app.slice(app.indexOf('function progDraw()'), app.indexOf('function progShow('));
  assert.ok(/\$\('prog-log'\)\.setAttribute\('data-empty', PT\.emptyLog\(st, prog\.lost\)\)/.test(draw), 'progDraw sets data-empty');
  assert.ok(/PT\.errorNow\(prog\.lines\.length\)/.test(draw), 'progDraw asks for the error line');
  assert.ok(/\.prog-log:empty::before \{ content: attr\(data-empty\);/.test(css), 'css reads data-empty');
  assert.ok(css.indexOf('Waiting for the first message') < 0, 'no fixed text left in the css');
  assert.ok(html.indexOf('data-empty="' + WAIT + '"') > 0, 'the page starts waiting');
  var i = html.indexOf('<script src="js/progtext.js">');
  assert.ok(i > 0 && i < html.indexOf('<script src="js/app.js">'));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
