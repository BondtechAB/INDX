// The Settings tab reads every setting back from its macro's variables, so
// the interface has to subscribe to each of them [EL-UI-031]. Before, 30 settings
// of 9 macros (all of Park Cooling among them) were not in the list: their
// controls stayed empty or Off whatever was saved.
// Run: node web/test/watch.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var vm = require('vm');
var assert = require('assert');
var failed = 0, passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
var app = fs.readFileSync(path.join(__dirname, '..', 'js', 'app.js'), 'utf8');
var set = fs.readFileSync(path.join(__dirname, '..', 'js', 'settings.js'), 'utf8');

// the interface's own code, cut out of its files and run as it is
function cut(src, from, to) {
  var i = src.indexOf(from);
  assert.ok(i >= 0, 'not found: ' + from);
  var j = src.indexOf(to, i);
  assert.ok(j > i, 'not found after it: ' + to);
  return src.slice(i, j + to.length);
}
var subs = [], timers = [];
var box = {
  INDX: {}, state: {}, renders: 0,
  merge: function (d, s) { Object.keys(s).forEach(function (k) { d[k] = s[k]; }); },
  render: function () { box.renders++; },
  setTimeout: function (fn) { timers.push(fn); return timers.length; },
  mr: { subscribe: function (o) { subs.push(JSON.parse(JSON.stringify(o))); return { then: function (ok) { ok({ status: { got: 1 } }); } }; } }
};
vm.createContext(box);
vm.runInContext(cut(app, '  var SUBSCRIBE = {', '\n  };') + '\n' + cut(app, '  var subscribed = false, watchTimer = null;', '\n  };') + '\nthis.SUBSCRIBE = SUBSCRIBE; this.setSubscribed = function (v) { subscribed = v; };', box);
vm.runInContext(cut(set, '  var SETTINGS = [', '\n  ];') + '\nfunction stationOpts() { return []; }\n' + cut(set, '  SETTINGS.forEach(function (g) {\n    g.items.forEach(function (it) {\n      INDX.watch', '\n  });') + '\nthis.SETTINGS = SETTINGS;', box);

var items = [];
box.SETTINGS.forEach(function (g) { g.items.forEach(function (it) { items.push(it); }); });

test('the settings list is read (more than 60 settings in more than 15 macros)', function () {
  var macros = {};
  items.forEach(function (it) { macros[it.m] = 1; });
  assert.ok(items.length > 60 && Object.keys(macros).length > 15, items.length + ' in ' + Object.keys(macros).length);
});
test('every setting on the Settings tab is watched: its macro whole, or the variable by name', function () {
  var miss = items.filter(function (it) {
    var s = box.SUBSCRIBE['gcode_macro ' + it.m];
    return s !== null && (!s || s.indexOf(it.v) < 0);
  }).map(function (it) { return it.m + '.' + it.v; });
  assert.deepStrictEqual(miss, []);
});
test('and the setting a row depends on (when)', function () {
  var miss = items.filter(function (it) {
    if (!it.when) return false;
    var s = box.SUBSCRIBE['gcode_macro ' + it.m];
    return s !== null && (!s || s.indexOf(it.when.v) < 0);
  }).map(function (it) { return it.m + '.' + it.when.v; });
  assert.deepStrictEqual(miss, []);
});
test('Park Cooling, the group a tester saw empty: switch, how, where and settle time', function () {
  var s = box.SUBSCRIBE['gcode_macro _INDX_PARK_COOL'];
  ['enabled', 'mode', 'where', 'settle_ms', 'blast_s'].forEach(function (v) { assert.ok(s.indexOf(v) >= 0, v); });
});
test('before the first subscription a watch only adds to the list', function () {
  assert.strictEqual(subs.length, 0);
  assert.strictEqual(timers.length, 0);
});
test('a macro the interface watches whole stays whole', function () {
  assert.strictEqual(box.SUBSCRIBE['gcode_macro _INDX_STATE'], null);
  box.INDX.watch('_INDX_STATE', 'anything');
  assert.strictEqual(box.SUBSCRIBE['gcode_macro _INDX_STATE'], null);
});
test('after it: a new variable is subscribed at once, once for several, and the interface draws again', function () {
  box.setSubscribed(true);
  box.INDX.watch('_NEW_MACRO', 'a');
  box.INDX.watch('_NEW_MACRO', 'b');
  box.INDX.watch('_NEW_MACRO', 'a');
  assert.strictEqual(timers.length, 1);
  timers[0]();
  assert.strictEqual(subs.length, 1);
  assert.deepStrictEqual(subs[0]['gcode_macro _NEW_MACRO'], ['a', 'b']);
  assert.strictEqual(box.state.got, 1);
  assert.strictEqual(box.renders, 1);
  box.INDX.watch('_NEW_MACRO', 'b');
  assert.strictEqual(timers.length, 1, 'a variable watched already asks for nothing');
});
test('the first subscription marks the interface as subscribed', function () {
  assert.ok(/mr\.subscribe\(SUBSCRIBE\); \}\)\.then\(function \(r\) \{\s*subscribed = true;/.test(app));
});

console.log(passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
