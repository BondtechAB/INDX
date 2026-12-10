// The Help steps that pick up a tool and then need Z [EL-TC-153]: a tool
// change on a printer that is not homed homes only X and Y, so a step that
// primes or taps after its pickup asks the change for a full G28 (HOME=all)
// and runs INDX's own change, never CHANGE_TOOL (a tool manager may own that
// name) or a bare T<n>. The source is read as text.
// Run: node web/test/helpcmds.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var assert = require('assert');
var failed = 0, passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(f) { return fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n'); }
var hj = src('js/help.js'), uj = src('js/use.js');

// every step command of the troubleshooter, as written ({t} and {ref} unfilled)
var CMDS = [];
hj.replace(/\bcmd: '((?:[^'\\]|\\.)*)'/g, function (m, c) { CMDS.push(c.replace(/\\n/g, '\n')); return m; });
// the commands that refuse with Z not homed
var NEEDS_Z = /^(INDX_PRIME_TEST|TOOL_Z_MEASURE|PRIME_CLEAN|INDX_CAL_TRIGGER)\b/;
var CHANGE = /^(T\{t\}|T\{ref\}|T\d+|CHANGE_TOOL\b|_INDX_CHANGE_TOOL\b)/;
var cmdFor = function (c, t, ref) { return c.replace(/\{t\}/g, t).replace(/\{ref\}/g, ref); };

test('the troubleshooter has its step commands (found ' + CMDS.length + ')', function () {
  assert.ok(CMDS.length > 30, CMDS.length);
});

test('a step that changes tools and then needs Z runs _INDX_CHANGE_TOOL with HOME=all', function () {
  var pairs = CMDS.filter(function (c) { var l = c.split('\n'); return l.length > 1 && CHANGE.test(l[0]) && l.slice(1).some(function (x) { return NEEDS_Z.test(x); }); });
  assert.strictEqual(pairs.length, 3, pairs.join(' | '));
  pairs.forEach(function (c) { assert.strictEqual(c.split('\n')[0], '_INDX_CHANGE_TOOL TOOL={t} HOME=all', c); });
});

test('the prime tests and the Z check of one tool, as sent', function () {
  assert.strictEqual(CMDS.filter(function (c) { return c === '_INDX_CHANGE_TOOL TOOL={t} HOME=all\nINDX_PRIME_TEST'; }).length, 2);
  assert.strictEqual(CMDS.filter(function (c) { return c === '_INDX_CHANGE_TOOL TOOL={t} HOME=all\nTOOL_Z_MEASURE'; }).length, 1);
  assert.strictEqual(cmdFor('_INDX_CHANGE_TOOL TOOL={t} HOME=all\nTOOL_Z_MEASURE', 2, 0), '_INDX_CHANGE_TOOL TOOL=2 HOME=all\nTOOL_Z_MEASURE');
  assert.ok(/function cmdFor\(s\) \{ return s\.cmd\.replace\(\/\\\{t\\\}\/g, tool\)/.test(hj), 'help.js fills {t} as this test does');
});

test('no step sends a bare T<n> or CHANGE_TOOL', function () {
  CMDS.forEach(function (c) {
    c.split('\n').forEach(function (l) { assert.ok(!/^(T\{t\}|T\{ref\}|T\d+|CHANGE_TOOL\b)/.test(l), c); });
  });
});

test('their moves say the tool change homes all axes first if needed', function () {
  [/'Prime test in the purge lane'[^\n]*moves: 'Picks up the tool \(homes all axes first if needed\)/, /'Check that tool against its saved Z'[^\n]*moves: 'Picks up the tool \(homes all axes first if needed\)/,
    /'Prime test', cmd[^\n]*moves: 'Picks up the tool \(homes all axes first if needed\)/].forEach(function (re) { assert.ok(re.test(hj), re); });
});

test('the Z homing spot on the machine map: T<ref> before TOOL_Z_MEASURE only when all axes are homed', function () {
  var i = uj.indexOf("'T' + ref + '\\n') + 'TOOL_Z_MEASURE'");
  assert.ok(i > 0, 'the Z check of the map');
  var blk = uj.slice(uj.lastIndexOf("} else if (id === 'zhome') {", i), i);
  assert.ok(/if \(!homed\) a = \{[^\n]*cmd: 'G28'/.test(blk), 'unhomed: G28');
  var hl = uj.slice(uj.lastIndexOf('function ', uj.lastIndexOf("} else if (id === 'zhome') {", i)), i);
  assert.ok(/homed = \/x\/\.test[^\n]*\/y\/\.test[^\n]*\/z\/\.test/.test(hl), 'homed means X, Y and Z');
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
