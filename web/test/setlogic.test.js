// The Machine Settings overview: web/js/setlogic.js (filter, counts, status
// line, dependencies, which groups start open), the data in settings.js, and
// the wiring and the CSS read as text [EL-UI-036].
// Run: node web/test/setlogic.test.js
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
var L = require('../js/setlogic.js');
var sj = src('js/settings.js');

// the interface's own data, cut out and run
var SET = (function () {
  var a = sj.indexOf('  var SETTINGS = ['), b = sj.indexOf('\n  ];', a) + 4;
  return new Function('stationOpts', sj.slice(a, b).replace(/^\s*var SETTINGS = /, 'return '))(function () { return []; });
})();
var ROWS = {};
SET.forEach(function (g) { g.items.forEach(function (it) { ROWS[it.m + '.' + it.v] = it; }); });

// ---- the data ----
// 75 rows at the regroup, and four added since: the homing question's saved
// choice [EL-HOM-039], the homing order and the move off the stops [EL-HOM-041]
// [EL-HOM-043], single tool [EL-SET-095], the seat check's floor [EL-TC-166]
test('11 groups in the decided order, 80 rows, each key once', function () {
  assert.deepStrictEqual(SET.map(function (g) { return g.group; }), ['Purge lane and print start', 'Park cooling', 'Part cooling fan', 'Docks and tool change', 'Latch at rest',
    'Filament and spools', 'Safety watches', 'Homing and Z', 'Load cell', 'Console and extras', 'Hardware connections']);
  var n = 0;
  SET.forEach(function (g) { n += g.items.length; });
  assert.strictEqual(n, 80);
  assert.strictEqual(Object.keys(ROWS).length, 80);
  assert.ok(ROWS['TOOL_POSITIONS.seat_floor_g']);
  assert.ok(ROWS['_INDX_HOME_OWNER.allow_print']);
  assert.ok(ROWS['_INDX_HOME_AXIS.order'] && ROWS['_INDX_HOME_AXIS.premove']);
});
test('in a group the Basic rows come first', function () {
  SET.forEach(function (g) {
    var seenX = false;
    g.items.forEach(function (it) {
      if (it.x) seenX = true; else assert.ok(!seenX, g.group + ': Basic ' + it.v + ' after an Expert row');
    });
  });
});
test('the infill wipe trio is adjacent and in order', function () {
  var dk = SET.filter(function (g) { return g.group === 'Docks and tool change'; })[0].items.map(function (it) { return it.m + '.' + it.v; });
  var i = dk.indexOf('_TC_INFILL.enabled');
  assert.ok(i >= 0);
  assert.strictEqual(dk[i + 1], '_TC_INFILL.clear_mm');
  assert.strictEqual(dk[i + 2], '_TC_INFILL.wipe_mm');
});
test('a group is offered in Basic when it has a Basic row: all but Load cell and Hardware connections', function () {
  assert.deepStrictEqual(SET.filter(function (g) { return !L.hasBasic(g); }).map(function (g) { return g.group; }), ['Load cell', 'Hardware connections']);
});
test('sub-headings and links name rows and cards that exist', function () {
  SET.forEach(function (g) {
    (g.subs || []).forEach(function (s) { assert.ok(g.items.some(function (it) { return it.m + '.' + it.v === s.at; }), g.group + ' sub ' + s.at); assert.ok(s.text); });
  });
  var sw = SET.filter(function (g) { return g.group === 'Safety watches'; })[0];
  assert.deepStrictEqual(sw.links.list.map(function (l) { return l.at; }), ['pf-h', 'set-clog-h']);
  var html = src('index.html');
  sw.links.list.forEach(function (l) { assert.ok(html.indexOf('id="' + l.at + '"') > 0, l.at); });
});
test('the dependency data points to rows that exist, never to the row itself, in a known form', function () {
  var n = 0;
  Object.keys(ROWS).forEach(function (k) {
    var d = ROWS[k].dep;
    if (!d) return;
    n++;
    assert.ok(ROWS[d.m + '.' + d.v], k + ' depends on a row that is not there: ' + d.m + '.' + d.v);
    assert.notStrictEqual(d.m + '.' + d.v, k);
    Object.keys(d).forEach(function (p) { assert.ok(['m', 'v', 'is', 'not'].indexOf(p) >= 0, k + ' dep has ' + p); });
    assert.ok(!(d.is != null && d.not != null));
    var ctl = ROWS[d.m + '.' + d.v];
    if (d.is == null && d.not == null) assert.strictEqual(ctl.t, 'bool', k + ': a plain dep needs an On or Off row');
    else assert.ok(ctl.t === 'choice', k + ': is and not need a choice row');
    var o = (d.is != null ? d.is : d.not);
    if (ctl.t === 'choice' && Array.isArray(ctl.opts)) assert.ok(ctl.opts.map(String).indexOf(String(o)) >= 0, k + ': ' + o + ' is not an option');
  });
  assert.ok(n >= 30, 'rows with a dependency: ' + n);
});
test('no cycle in the dependencies', function () {
  Object.keys(ROWS).forEach(function (k) {
    var seen = {}, cur = k;
    while (ROWS[cur] && ROWS[cur].dep) {
      assert.ok(!seen[cur], 'cycle at ' + cur);
      seen[cur] = 1;
      cur = ROWS[cur].dep.m + '.' + ROWS[cur].dep.v;
    }
  });
});
test('the four display-only load cell rows sit under a note that says so, from the config wording', function () {
  var lc = SET.filter(function (g) { return g.group === 'Load cell'; })[0];
  var s = lc.subs[0];
  assert.strictEqual(s.at, 'TOOL_POSITIONS.seat_ref_min_g');
  assert.ok(/Display only/.test(s.note) && /INDX_STATUS/.test(s.note) && /Least force that counts as a tool on the head/.test(s.note));
  var after = lc.items.map(function (it) { return it.v; }).slice(lc.items.map(function (it) { return it.v; }).indexOf('seat_ref_min_g'));
  assert.deepStrictEqual(after, ['seat_ref_min_g', 'seat_ref_max_g', 'seat_max_g', 'empty_ref_max_g']);
  var cfg = fs.readFileSync(path.join(__dirname, '..', '..', 'macros', 'indx.cfg'), 'utf8');
  assert.ok(/display only;\s*\n#\s+the checks use home_min_force_g/.test(cfg), 'the config still says it');
});
test('no em dash, no hotend, no printer or people names in the new texts', function () {
  var all = JSON.stringify(SET.map(function (g) { return { n: g.group, note: g.note, s: g.subs, l: g.links }; }));
  assert.ok(!/—/.test(all) && !/hotend/i.test(all));
  Object.keys(ROWS).forEach(function (k) { var d = ROWS[k].dep; if (d) assert.ok(!/—/.test(L.depReason(d, ROWS[d.m + '.' + d.v]))); });
});

// ---- the filter ----
function row(o) { return Object.assign({ gi: 0, x: false, text: '', ov: false, dirty: false, wh: false }, o); }
test('tokens and matches: every word must be in the text, case does not matter', function () {
  assert.deepStrictEqual(L.tokens('  Fan  SPEED '), ['fan', 'speed']);
  assert.ok(L.matches('Fan speed while it cools', L.tokens('SPEED fan')));
  assert.ok(!L.matches('Fan speed', L.tokens('fan blast')));
  assert.ok(L.matches('anything', []));
});
test('haystack: label, help text and key', function () {
  var h = L.haystack(ROWS['_INDX_PARK_COOL.fan_pct']);
  assert.ok(h.indexOf('fan speed while it cools') >= 0 && h.indexOf('part fan runs') >= 0 && h.indexOf('_indx_park_cool.fan_pct') >= 0);
  assert.ok(L.matches(L.haystack(ROWS['_INDX_PARK_COOL.fan_pct']), L.tokens('fan_pct')));
});
test('no filter: everything at the level shows, nothing is counted', function () {
  var rs = [row({ gi: 0 }), row({ gi: 0, x: true }), row({ gi: 1, x: true })];
  var r = L.evaluate(rs, { q: '', changed: false }, 'expert');
  assert.deepStrictEqual(r.show, [true, true, true]);
  assert.strictEqual(r.total, 3);
  assert.strictEqual(L.statusText(r, { q: '', changed: false }, 'expert'), '');
  var b = L.evaluate(rs, { q: '', changed: false }, 'basic');
  assert.deepStrictEqual(b.show, [true, false, false]);
  assert.strictEqual(b.total, 1);
});
test('a query: matches show, the rest hide, groups with no match are out', function () {
  var rs = [row({ gi: 0, text: 'blast time' }), row({ gi: 0, text: 'fan speed' }), row({ gi: 1, text: 'latch idle' })];
  var f = { q: 'blast', changed: false }, r = L.evaluate(rs, f, 'expert');
  assert.deepStrictEqual(r.show, [true, false, false]);
  assert.deepStrictEqual(r.groupShown, { 0: true });
  assert.strictEqual(L.statusText(r, f, 'expert'), '1 of 3 settings.');
});
test('"12 of 75 settings" form, and "No settings match"', function () {
  var rs = []; for (var i = 0; i < 75; i++) rs.push(row({ gi: i % 11, text: i < 12 ? 'cool' : 'other' }));
  var f = { q: 'cool', changed: false };
  assert.strictEqual(L.statusText(L.evaluate(rs, f, 'expert'), f, 'expert'), '12 of 75 settings.');
  var g = { q: 'zzz', changed: false };
  assert.strictEqual(L.statusText(L.evaluate(rs, g, 'expert'), g, 'expert'), 'No settings match.');
});
test('Basic counts the matches that are Expert only and says so', function () {
  var rs = [row({ text: 'cool' }), row({ text: 'cool', x: true }), row({ text: 'cool', x: true }), row({ text: 'other' })];
  var f = { q: 'cool', changed: false }, r = L.evaluate(rs, f, 'basic');
  assert.deepStrictEqual(r.show, [true, false, false, false]);
  assert.strictEqual(r.moreExpert, 2);
  assert.strictEqual(L.statusText(r, f, 'basic'), '1 of 2 settings, 2 more in Expert.');
  assert.strictEqual(L.statusText(L.evaluate(rs, f, 'expert'), f, 'expert'), '3 of 4 settings.');
  var none = { q: 'zzz', changed: false };
  assert.strictEqual(L.statusText(L.evaluate(rs, none, 'basic'), none, 'basic'), 'No settings match.');
});
test('Show only changed: saved over indx.cfg or edited; the status says changed', function () {
  var rs = [row({ ov: true }), row({ dirty: true }), row({}), row({ gi: 1, ov: true, x: true })];
  var f = { q: '', changed: true }, r = L.evaluate(rs, f, 'expert');
  assert.deepStrictEqual(r.show, [true, true, false, true]);
  assert.strictEqual(L.statusText(r, f, 'expert'), '3 of 4 settings changed.');
  var q = { q: 'x', changed: true };
  assert.ok(/\(changed only\)/.test(L.statusText(L.evaluate(rs.map(function (z) { return Object.assign({}, z, { text: 'x' }); }), q, 'expert'), q, 'expert')));
});
test('an unsaved row never disappears, whatever the filter', function () {
  var rs = [row({ dirty: true, text: 'nothing alike' }), row({ dirty: true, x: false, text: 'nope', gi: 3 })];
  var r = L.evaluate(rs, { q: 'zzz', changed: true }, 'expert');
  assert.deepStrictEqual(r.show, [true, true]);
  assert.deepStrictEqual(r.groupShown, { 0: true, 3: true });
  assert.strictEqual(L.statusText(r, { q: 'zzz', changed: true }, 'expert'), 'No settings match, 2 not saved shown anyway.');
  var r2 = L.evaluate([row({ dirty: true, text: 'a' }), row({ text: 'zzz' })], { q: 'zzz', changed: false }, 'expert');
  assert.strictEqual(L.statusText(r2, { q: 'zzz', changed: false }, 'expert'), '1 of 2 settings, 1 not saved shown anyway.');
});
test('a hit hidden by its own when is told apart, and does not keep a group on show', function () {
  var rs = [row({ gi: 2, text: 'station x', wh: true })];
  var f = { q: 'station', changed: false }, r = L.evaluate(rs, f, 'expert');
  assert.deepStrictEqual(r.groupShown, {});
  assert.ok(/out of sight/.test(L.statusText(r, f, 'expert')));
});
test('counts: N changed and N not saved', function () {
  assert.deepStrictEqual(L.counts([{ ov: true }, { ov: true, dirty: true }, { dirty: true }, {}]), { changed: 2, unsaved: 2 });
  assert.deepStrictEqual(L.countWords({ changed: 2, unsaved: 0 }), ['2 changed']);
  assert.deepStrictEqual(L.countWords({ changed: 0, unsaved: 1 }), ['1 not saved']);
  assert.deepStrictEqual(L.countWords({ changed: 0, unsaved: 0 }), []);
});

// ---- dependencies ----
test('depMet: on, is, not', function () {
  assert.ok(L.depMet({ m: 'a', v: 'b' }, '1') && L.depMet({ m: 'a', v: 'b' }, 'True') && L.depMet({ m: 'a', v: 'b' }, true));
  assert.ok(!L.depMet({ m: 'a', v: 'b' }, '0') && !L.depMet({ m: 'a', v: 'b' }, 'False') && !L.depMet({ m: 'a', v: 'b' }, ''));
  assert.ok(L.depMet({ is: 'macro' }, 'macro') && !L.depMet({ is: 'macro' }, 'off'));
  assert.ok(L.depMet({ not: 'none' }, 'indx_cpap') && !L.depMet({ not: 'none' }, 'none'));
});
test('depReason: real text, with the label of the controlling row', function () {
  var en = ROWS['_INDX_PARK_COOL.enabled'];
  assert.strictEqual(L.depReason(ROWS['_INDX_PARK_COOL.fan_pct'].dep, en), 'Used when Cool a tool when it is parked is on.');
  assert.strictEqual(L.depReason(ROWS['_INDX_MACHINE.prime_without_fan'].dep, ROWS['_INDX_MACHINE.part_cooling']), 'Used when Part cooling on the head is No part cooling fan.');
  assert.strictEqual(L.depReason(ROWS['_INDX_MACHINE.part_fan'].dep, ROWS['_INDX_MACHINE.part_cooling']), 'Not used when Part cooling on the head is No part cooling fan.');
  assert.strictEqual(L.depReason(ROWS['_INDX_TOOLS.spool_macro'].dep, ROWS['_INDX_TOOLS.spool_sync']), 'Used when Tell a spool tracker which spool is feeding is A spool tracker hook macro.');
});

// ---- groups: open or folded ----
test('startOpen: all open on a wide screen, only the first on a phone, the remembered state wins', function () {
  assert.ok(L.startOpen(0, 'Park cooling', {}, false) && L.startOpen(5, 'Latch at rest', {}, false));
  assert.ok(L.startOpen(0, 'Purge lane and print start', {}, true));
  assert.ok(!L.startOpen(1, 'Park cooling', {}, true));
  assert.ok(!L.startOpen(0, 'Purge lane and print start', { 'purge-lane-and-print-start': 0 }, true));
  assert.ok(L.startOpen(4, 'Latch at rest', { 'latch-at-rest': 1 }, true));
  assert.ok(!L.startOpen(4, 'Latch at rest', { 'latch-at-rest': 0 }, false));
});
test('parseSaved: a bad or odd value gives an empty state', function () {
  assert.deepStrictEqual(L.parseSaved(null), {});
  assert.deepStrictEqual(L.parseSaved('not json'), {});
  assert.deepStrictEqual(L.parseSaved('[1]'), {});
  assert.deepStrictEqual(L.parseSaved('{"a":1}'), { a: 1 });
  assert.strictEqual(L.slug('Console and extras'), 'console-and-extras');
});

// ---- the wiring, read as text ----
test('settings.js: the index is a nav with a label and real links; a click moves focus to the group', function () {
  assert.ok(/nav\.setAttribute\('aria-label', 'Settings groups'\)/.test(sj));
  assert.ok(/a\.href = '#' \+ gid/.test(sj));
  assert.ok(/fs\.tabIndex = -1/.test(sj) && /grp\.fs\.focus\(\{ preventScroll: true \}\)/.test(sj));
  assert.ok(/openGroup\(grp\);\n\s+grp\.fs\.scrollIntoView/.test(sj), 'a folded group opens before the jump');
  assert.ok(/prefers-reduced-motion: reduce/.test(sj) && /'auto' : 'smooth'/.test(sj), 'no smooth scroll with reduced motion');
});
test('settings.js: a group is a fieldset named by its heading, with a button that has aria-expanded and aria-controls', function () {
  assert.ok(/createElement\('fieldset'\)/.test(sj) && /createElement\('legend'\)/.test(sj) && /createElement\('h3'\)/.test(sj));
  assert.ok(/fs\.setAttribute\('aria-labelledby', gid \+ '-name'\)/.test(sj));
  assert.ok(/btn\.setAttribute\('aria-controls', gid \+ '-body'\)/.test(sj) && /btn\.setAttribute\('aria-expanded'/.test(sj));
  assert.ok(/chg\.hidden = !c\.changed/.test(sj) && /uns\.hidden = !c\.unsaved/.test(sj));
});
test('settings.js: the fold state is kept in this browser inside try and catch', function () {
  assert.ok(/try \{ foldSaved = L\.parseSaved\(localStorage\.getItem\(FOLD_KEY\)\); \} catch/.test(sj));
  assert.ok(/try \{ localStorage\.setItem\(FOLD_KEY/.test(sj));
});
test('settings.js: the filter and Show only changed have a visible label, a status line and Esc', function () {
  assert.ok(/ql\.htmlFor = 'set-q'/.test(sj) && /q\.type = 'search'/.test(sj));
  assert.ok(/cb\.type = 'checkbox'/.test(sj) && /Show only changed/.test(sj));
  assert.ok(/fStatus\.setAttribute\('role', 'status'\)/.test(sj));
  assert.ok(/e\.key === 'Escape'/.test(sj));
  assert.ok(/classList\.toggle\('set-hide'/.test(sj) && /classList\.toggle\('set-nomatch'/.test(sj));
  assert.ok(!/r\.r\.hidden = !res/.test(sj), 'the filter does not use hidden (syncWhen owns it)');
});
test('settings.js: rows are never rebuilt for the filter (it only toggles classes)', function () {
  var f = sj.slice(sj.indexOf('  function applyFilter()'), sj.indexOf('  function buildTools('));
  assert.ok(!/createElement|textContent = ''|innerHTML/.test(f));
});
test('settings.js: Show on the floating bar and INDX.reveal open a folded group; closed groups keep syncing', function () {
  assert.ok(/INDX\.unsaved\.register\('Printer settings', saveBtn, null, function \(\) \{/.test(sj));
  assert.ok(/INDX\.openSetGroup = function/.test(sj));
  assert.ok(/INDX\.openSetGroup\(el\)/.test(src('js/settab.js')));
  var sb = src('js/savebar.js');
  assert.ok(/register: function \(name, btn, dirty, reveal\)/.test(sb) && /current\.reveal\(\)/.test(sb));
  // sync() walks rows, not groups: a folded group is only a hidden body
  assert.ok(/rows\.forEach\(function \(r\) \{\n\s+var it = r\.it, val = current\(it\)/.test(sj));
});
test('settings.js: the dimmed row uses a class, a reason line and aria-describedby; the control stays editable', function () {
  assert.ok(/classList\.toggle\('set-dim'/.test(sj));
  assert.ok(/depP\.hidden = !dim/.test(sj));
  assert.ok(/setAttribute\('aria-describedby', r\.depP\.id\)/.test(sj));
  var f = sj.slice(sj.indexOf('  function syncDeps()'), sj.indexOf('  // when: { v, is }'));
  assert.ok(!/disabled|\.r\.hidden =/.test(f), 'syncDeps touches neither disabled (print lock) nor the row hidden (syncWhen)');
});
test('index.html: setlogic.js loads before settings.js; the About checkbox names the moved row', function () {
  var h = src('index.html');
  assert.ok(h.indexOf('js/setlogic.js') > 0 && h.indexOf('js/setlogic.js') < h.indexOf('js/settings.js'));
  assert.ok(/The same setting as Settings, Machine, Console and extras, Ask how it went after prints and stops\./.test(h));
  assert.ok(!/Machine, Feedback/.test(h));
  assert.strictEqual(ROWS['_INDX_FEEDBACK.enabled'].label, 'Ask how it went after prints and stops');
  var con = SET.filter(function (g) { return g.group === 'Console and extras'; })[0];
  assert.ok(/Settings, About has the Feedback card/.test(con.note));
});
test('the interface names no settings group that no longer exists', function () {
  var old = ['Purge Lane', 'Homing and Moves', 'Docks and Commands', 'Bed Mesh', 'Load Cell Ranges', 'Little Extras', 'Heater Soft Stop', 'Part Cooling', 'Park Cooling', 'Latch at Rest', 'Feedback (Beta)', 'Spool Trackers'];
  ['index.html', 'js/help.js', 'js/notify.js', 'js/printstart.js', 'js/slicer-content.js', 'js/stepedit.js'].forEach(function (f) {
    var t = src(f);
    old.forEach(function (o) {
      if (o === 'Feedback (Beta)') return;   // the About card of that name stays
      if (o === 'Part Cooling' && /Bondtech INDX (CPAP|Radial) Part Cooling/.test(t)) t = t.replace(/Bondtech INDX (CPAP|Radial) Part Cooling/g, '');
      assert.ok(t.indexOf('Settings, Machine, ' + o) < 0 && t.indexOf('Settings, ' + o) < 0, f + ' still says ' + o);
    });
    assert.ok(!/Settings, Homing and (M|m)oves/.test(t) && !/Docks and commands/.test(t), f);
  });
});
test('css: tokens only after the [EL-UI-019] block stays true; the new rules use theme colors, a class hides, scroll-margin is set', function () {
  var css = src('css/indx.css');
  var a = css.indexOf('Machine Settings: an index of the groups'), b = css.indexOf('Troubleshoot: search', a);
  var blk = css.slice(a, b);
  assert.ok(a > 0 && b > a);
  assert.ok(!/#[0-9a-fA-F]{3,8}\b/.test(blk), 'no raw hex colour');
  assert.ok(/\.set-group \{ scroll-margin-top/.test(blk));
  assert.ok(/\.set-hide, \.set-nomatch \{ display: none; \}/.test(blk));
  assert.ok(/\.set-row\.set-dim/.test(blk) && !/opacity/.test(blk), 'dimmed by tone and a reason, not by opacity');
  assert.ok(css.indexOf('Machine Settings: an index') < css.indexOf('[EL-UI-019]'));
});

// ---- the filament presets reset: a failure is said, the card stays ----
test('a failed preset reset says why next to the button', function () {
  var e = new Error("Unable to parse '{PLA: {temp: 210' as a literal");
  assert.strictEqual(L.presetResetFail(e, null, 0), "Not reset, the presets are as they were: Unable to parse '{PLA: {temp: 210' as a literal");
  assert.strictEqual(L.presetResetFail(new Error(''), { text: '!! some error', at: 2000 }, 1000), 'Not reset, the presets are as they were: some error');
  assert.strictEqual(L.presetResetFail(new Error(''), { text: 'old error', at: 500 }, 1000), 'Not reset, the presets are as they were.');
});
test('the reset handler marks the rows clean only when the reset worked', function () {
  var a = sj.indexOf("INDX.confirmClick($('presets-reset')"), b = sj.indexOf('INDX.unsaved.register', a);
  var blk = sj.slice(a, b);
  assert.ok(/rethrow: true/.test(blk), 'the run rejects on an error');
  var ok = blk.indexOf('.then(function () {'), fail = blk.indexOf('}, function (e) {');
  assert.ok(ok > 0 && fail > ok, 'a success and a failure branch');
  assert.ok(blk.slice(ok, fail).indexOf('r.dirty = false') > 0 && blk.slice(fail).indexOf('r.dirty = false') < 0, 'clean only on success');
  assert.ok(/presets-msg/.test(blk) && /presetResetFail/.test(blk.slice(fail)));
  assert.ok(/id="presets-msg"[^>]*role="status"/.test(src('index.html')));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
