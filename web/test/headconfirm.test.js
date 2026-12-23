// The confirm of a tool held on the head without proof [EL-TC-156]:
// web/js/headconfirm.js (when it shows and what it says), and its wiring in
// index.html, use.js, app.js and help.js (read as text).
// Run: node web/test/headconfirm.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var assert = require('assert');
var failed = 0, passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(f) { return fs.readFileSync(path.join(__dirname, '..', f), 'utf8'); }

var HC = require('../js/headconfirm.js');

test('a tool on the head held without proof: shown, for that tool', function () {
  var v = HC.view({ active_tool: 0, tool_unverified: 1 });
  assert.strictEqual(v.show, true);
  assert.strictEqual(v.cmd, 'INDX_CONFIRM_TOOL TOOL=0');
  assert.strictEqual(v.status, 'T0 on the head, not confirmed.');
});
test('saved variables as strings (as Moonraker can give them): the same', function () {
  var v = HC.view({ active_tool: '3', tool_unverified: '1' });
  assert.strictEqual(v.show, true);
  assert.strictEqual(v.cmd, 'INDX_CONFIRM_TOOL TOOL=3');
});
test('a proven tool: not shown', function () {
  assert.strictEqual(HC.view({ active_tool: 0, tool_unverified: 0 }).show, false);
  assert.strictEqual(HC.view({ active_tool: 0 }).show, false);
});
test('nothing on the head (the flag left over): not shown, no command', function () {
  var v = HC.view({ active_tool: -1, tool_unverified: 1 });
  assert.strictEqual(v.show, false);
  assert.strictEqual(v.cmd, undefined);
  assert.strictEqual(HC.view({}).show, false);
  assert.strictEqual(HC.view(null).show, false);
});
test('the dialog: a title of at most 28 characters, says what the person confirms', function () {
  [0, 9, 10, 99].forEach(function (t) {
    var d = HC.view({ active_tool: t, tool_unverified: 1 }).dialog;
    assert.ok(d.title.length <= 28, d.title + ' is ' + d.title.length + ' characters');
    assert.ok(/looked/.test(d.text) && /fully and firmly on the head/.test(d.text) && /Nothing moves/.test(d.text), d.text);
    assert.ok(/take it off instead/.test(d.text), d.text);
  });
});
test('the card line and the button line say what it is for', function () {
  var v = HC.view({ active_tool: 2, tool_unverified: 1 });
  assert.ok(/T2 is not confirmed/.test(v.head) && v.head.indexOf(HC.LABEL) >= 0, v.head);
  assert.ok(/I have looked: T2 sits fully and firmly on the head/.test(v.sub), v.sub);
});
test('the texts have no em dash', function () {
  var v = HC.view({ active_tool: 1, tool_unverified: 1 });
  [v.status, v.head, v.sub, v.dialog.title, v.dialog.text, v.dialog.ok].forEach(function (s) { assert.ok(s.indexOf('—') < 0, s); });
});

var html = src('index.html'), use = src('js/use.js'), app = src('js/app.js'), help = src('js/help.js'), mac = fs.readFileSync(path.join(__dirname, '..', '..', 'macros', 'homing.cfg'), 'utf8');
test('index.html: the row is in Head: by hand, first, hidden until it applies, with the label the refusals name', function () {
  var card = html.slice(html.indexOf('id="head-hand"'), html.indexOf('</section>', html.indexOf('id="head-hand"')));
  var i = card.indexOf('id="u-confirm-item"');
  assert.ok(i >= 0 && i < card.indexOf('INDX_RELEASE_TOOL_BY_HAND'), 'first in the card');
  assert.ok(/id="u-confirm-item" hidden/.test(card), 'hidden by default');
  assert.ok(card.indexOf('<b>' + HC.LABEL + '</b>') >= 0, 'the label');
  assert.ok(/id="u-confirm" data-plock="cmd:INDX_CONFIRM_TOOL"/.test(card), 'locked in a print as the macros lock INDX_CONFIRM_TOOL');
  assert.ok(html.indexOf('<script src="js/headconfirm.js"></script>') >= 0 && html.indexOf('<script src="js/headconfirm.js">') < html.indexOf('<script src="js/app.js">'), 'loaded before app.js');
});
test('use.js: shows the row from the saved variables and asks in a dialog before it runs', function () {
  assert.ok(/IndxHeadConfirm\.view\(INDX\.sv\(\)\)/.test(use));
  assert.ok(/item\.hidden = !confirmView\.show/.test(use));
  assert.ok(/INDX\.confirmClick\(\$\('u-confirm'\)[\s\S]{0,120}INDX\.run\(confirmView\.cmd\)[\s\S]{0,120}dialog: function/.test(use));
});
test('app.js: the status line and the card line say the tool is not confirmed', function () {
  assert.ok(/hc\.show \? hc\.status/.test(app) && /if \(hc\.show\) level = 'warn'/.test(app));
  assert.ok(/hConf\.show \? ' ' \+ hConf\.head/.test(app));
});
test('help.js: the head problem offers INDX_CONFIRM_TOOL, and its branches still point at the right steps', function () {
  var i = help.indexOf("{ id: 'head',"), body = help.slice(i, help.indexOf('] },', i));
  var steps = body.split('\n').filter(function (l) { return /^\s+\{ t: '/.test(l); });
  var at = function (re) { return steps.findIndex(function (l) { return re.test(l); }); };
  assert.ok(/cmd: 'INDX_CONFIRM_TOOL TOOL=\{t\}'/.test(steps[1]), steps[1]);
  assert.ok(steps[0].indexOf("ask: ['Is a tool on the head?', 1, " + at(/INDX_FORGET_TOOL'/) + ']') >= 0, steps[0]);
  var rel = steps[at(/cmd: 'INDX_RELEASE_TOOL_BY_HAND'/)];
  assert.ok(rel.indexOf("ask: ['Did the latch open?', " + at(/INDX_FORGET_TOOL'/) + ', ' + at(/jump: 'stuck'/) + ']') >= 0, rel);
});
test('the refusals of G28 and of a tool change name the button by its label', function () {
  assert.ok(mac.split('Head: by hand, ' + HC.LABEL).length - 1 >= 3);
});

// [EL-HOM-049] the confirm of an empty head
test('no tool recorded: the empty-head confirm shows, runs INDX_CONFIRM_EMPTY', function () {
  var v = HC.viewEmpty({ active_tool: -1 });
  assert.strictEqual(v.show, true);
  assert.strictEqual(v.cmd, 'INDX_CONFIRM_EMPTY');
  assert.strictEqual(HC.viewEmpty({ active_tool: '-1' }).show, true);
  assert.strictEqual(HC.viewEmpty({}).show, true);
});
test('a tool recorded: the empty-head confirm is not shown', function () {
  assert.strictEqual(HC.viewEmpty({ active_tool: 0 }).show, false);
  assert.strictEqual(HC.viewEmpty({ active_tool: '2' }).show, false);
});
test('the empty-head dialog: short title, a look first, once, nothing stored, no em dash', function () {
  var v = HC.viewEmpty({ active_tool: -1 }), d = v.dialog;
  assert.ok(d.title.length <= 28, d.title);
  assert.ok(/looked/.test(d.text) && /once/.test(d.text) && /stores nothing/.test(d.text) && /10 minutes/.test(d.text), d.text);
  [v.sub, d.title, d.text, d.ok].forEach(function (s) { assert.ok(s.indexOf('\u2014') < 0, s); });
});
test('index.html, use.js and help.js wire the empty-head confirm', function () {
  var card = html.slice(html.indexOf('id="head-hand"'), html.indexOf('</section>', html.indexOf('id="head-hand"')));
  assert.ok(/id="u-empty-item" hidden/.test(card) && card.indexOf('<b>' + HC.LABEL_EMPTY + '</b>') >= 0);
  assert.ok(/id="u-confirm-empty" data-plock="cmd:INDX_CONFIRM_EMPTY"/.test(card));
  assert.ok(/IndxHeadConfirm\.viewEmpty\(INDX\.sv\(\)\)/.test(use) && /INDX\.confirmClick\(\$\('u-confirm-empty'\)[\s\S]{0,120}INDX\.run\(emptyView\.cmd\)/.test(use));
  assert.ok(/cmd: 'INDX_CONFIRM_EMPTY'/.test(help));
});
test('the refusal names the button by its label', function () {
  assert.ok(mac.indexOf('Head: by hand, ' + HC.LABEL_EMPTY) >= 0);
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
