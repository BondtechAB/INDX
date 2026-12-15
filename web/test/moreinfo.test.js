// The More information pattern: web/js/moreinfo.js (the pure parts and the
// dialog against a small fake DOM), the short texts in settings.js,
// slicer-content.js and index.html, and the wiring read as text [EL-UI-035].
// Run: node web/test/moreinfo.test.js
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
function src(f) { return fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n'); }

var MI = require('../js/moreinfo.js');

// ---- the pure parts ----
test('blocks: paragraphs on a blank line, a list from "- " lines', function () {
  assert.deepStrictEqual(MI.blocks('One.\n\nTwo.'), [{ p: 'One.' }, { p: 'Two.' }]);
  assert.deepStrictEqual(MI.blocks('Lead\n- a\n- b'), [{ p: 'Lead - a - b' }]);
  assert.deepStrictEqual(MI.blocks('- a\n- b\n\nEnd.'), [{ ul: ['a', 'b'] }, { p: 'End.' }]);
  assert.deepStrictEqual(MI.blocks(''), []);
  assert.deepStrictEqual(MI.blocks(null), []);
  assert.deepStrictEqual(MI.blocks('one\ntwo'), [{ p: 'one two' }]);
});
test('isLonger and needsMore: a button only when there is something behind it', function () {
  assert.ok(MI.isLonger('A. B.', 'A.'));
  assert.ok(!MI.isLonger('A.  B', 'A. B'), 'white space does not count');
  assert.ok(MI.needsMore('', 'Everything.'), 'an empty short text hides it all');
  assert.ok(!MI.needsMore(null, 'Text.'), 'no short text: the text shows as it is');
  assert.ok(!MI.needsMore('Text.', 'Text.'));
  assert.ok(!MI.needsMore('Short.', ''));
});
test('label: the subject is in the accessible name', function () {
  assert.strictEqual(MI.label('Park Cooling'), 'More information about Park Cooling', 'a Title Case name keeps its casing');
  assert.strictEqual(MI.label('Your Slicer'), 'More information about Your Slicer');
  assert.strictEqual(MI.label('Backup'), 'More information about backup');
  assert.strictEqual(MI.label('Sharing the log with Bondtech'), 'More information about sharing the log with Bondtech');
  assert.strictEqual(MI.label('Feedback (Beta)'), 'More information about Feedback (Beta)');
  assert.strictEqual(MI.label('Park cooling'), 'More information about park cooling');
  assert.strictEqual(MI.label('INDX_PRINT_START'), 'More information about INDX_PRINT_START');
  assert.ok(/^More information/.test(MI.label('x')), 'the visible words start the name');
});
test('inOrder: a short text only cuts, it never adds a word', function () {
  var full = 'Off (the default): only the reference tool is cleaned. On: every tool is cleaned, which takes longer.';
  assert.ok(MI.inOrder('Off (the default): only the reference tool is cleaned.', full));
  assert.ok(MI.inOrder('On: every tool is cleaned, which takes longer.', full));
  assert.ok(!MI.inOrder('Every tool is cleaned always.', full));
  assert.ok(!MI.inOrder('which takes longer. Off.', full), 'order counts');
  assert.ok(MI.inOrder('', full));
});
test('findOpener: by key after a redraw, else the element, else nothing', function () {
  var fresh = { id: 'fresh' };
  var doc = { querySelector: function (q) { return q === '[data-more-id="k1"]' ? fresh : null; } };
  assert.strictEqual(MI.findOpener(doc, 'k1', { isConnected: false }), fresh);
  var alive = { isConnected: true };
  assert.strictEqual(MI.findOpener(doc, 'nope', alive), alive);
  assert.strictEqual(MI.findOpener(doc, 'nope', { isConnected: false }), null);
  assert.strictEqual(MI.findOpener(doc, '', null), null);
});

// ---- the dialog, against a small fake DOM ----
function El(tag, doc) {
  this.tag = tag; this.doc = doc; this.children = []; this.attrs = {}; this.listeners = {}; this._text = ''; this.connected = true;
  var self = this;
  this.classes = {};
  this.classList = { add: function (c) { self.classes[c] = 1; }, remove: function (c) { delete self.classes[c]; }, contains: function (c) { return !!self.classes[c]; } };
}
El.prototype = {
  get textContent() { return this._text + this.children.map(function (c) { return c.textContent; }).join(''); },
  set textContent(v) { this._text = String(v); this.children = []; },
  get isConnected() { return this.connected; },
  appendChild: function (c) { this.children.push(c); return c; },
  setAttribute: function (k, v) { this.attrs[k] = String(v); if (k === 'class') this.className = v; },
  getAttribute: function (k) { return k in this.attrs ? this.attrs[k] : (k === 'id' ? (this.id || null) : null); },
  addEventListener: function (t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
  fire: function (t, e) { (this.listeners[t] || []).forEach(function (f) { f(e || {}); }); },
  focus: function () { this.doc.activeElement = this; },
  showModal: function () { this.open = true; },
  close: function () { if (!this.open) return; this.open = false; this.fire('close'); },
  closest: function () { return this; },
  cloneNode: function () { return this; }
};
function world() {
  var all = [];
  var doc = {
    activeElement: null,
    listeners: {},
    createElement: function (t) { var e = new El(t, doc); all.push(e); return e; },
    getElementById: function (id) { return all.filter(function (e) { return e.id === id && e.connected; })[0] || null; },
    querySelector: function (q) {
      var m = /^\[data-more-id="(.*)"\]$/.exec(q);
      return m ? all.filter(function (e) { return e.attrs['data-more-id'] === m[1] && e.connected; })[0] || null : null;
    },
    querySelectorAll: function () { return []; },
    addEventListener: function (t, f) { (doc.listeners[t] = doc.listeners[t] || []).push(f); }
  };
  doc.documentElement = new El('html', doc);
  ['info-dlg', 'info-title', 'info-body', 'info-close'].forEach(function (id) { var e = doc.createElement('div'); e.id = id; });
  var ctx = { document: doc, INDX: {} };
  ctx.self = ctx;
  vm.createContext(ctx);
  vm.runInContext(src('js/moreinfo.js'), ctx);
  return { doc: doc, all: all, INDX: ctx.INDX, dlg: doc.getElementById('info-dlg'), title: doc.getElementById('info-title'), body: doc.getElementById('info-body'), close: doc.getElementById('info-close') };
}
test('the interface object gets moreInfo, moreButton and moreHint', function () {
  var w = world();
  assert.ok(typeof w.INDX.moreInfo === 'function' && typeof w.INDX.moreButton === 'function' && typeof w.INDX.moreHint === 'function');
});
test('moreButton: a real button with the subject in its name, haspopup dialog', function () {
  var w = world();
  var b = w.INDX.moreButton({ title: 'Park cooling', text: 'Full text.', id: 'more-x' });
  assert.strictEqual(b.tag, 'button');
  assert.strictEqual(b.type, 'button');
  assert.strictEqual(b.textContent, 'More information');
  assert.strictEqual(b.attrs['aria-haspopup'], 'dialog');
  assert.strictEqual(b.attrs['aria-label'], 'More information about park cooling');
  assert.strictEqual(b.attrs['data-more-id'], 'more-x');
  assert.strictEqual(b.attrs['data-more-text'], 'Full text.');
});
test('moreHint: the short text stays, the full text is behind the button', function () {
  var w = world(), p = w.doc.createElement('p');
  assert.ok(w.INDX.moreHint(p, 'Short.', 'Short. And more.', 'Row', 'more-r'));
  assert.strictEqual(p._text, 'Short.');
  assert.strictEqual(p.children.length, 1);
  assert.strictEqual(p.children[0].attrs['data-more-text'], 'Short. And more.');
  var q = w.doc.createElement('p');
  assert.ok(!w.INDX.moreHint(q, null, 'All of it.', 'Row', 'more-q'));
  assert.strictEqual(q.textContent, 'All of it.');
  assert.strictEqual(q.children.length, 0);
  var m = w.doc.createElement('p');
  assert.ok(w.INDX.moreHint(m, '', 'Moved.', 'Row', 'more-m'));
  assert.strictEqual(m._text, '');
  assert.strictEqual(m.children.length, 1);
});
test('open: heading and paragraphs, page scroll locked, focus on the heading', function () {
  var w = world(), op = w.INDX.moreButton({ title: 'Row', text: 'One.\n\nTwo.', id: 'more-o' });
  w.doc.activeElement = op;
  w.INDX.moreInfo({ title: 'Row', text: 'One.\n\nTwo.', opener: op });
  assert.ok(w.dlg.open);
  assert.strictEqual(w.title.textContent, 'Row');
  assert.strictEqual(w.body.children.length, 2);
  assert.ok(w.body.children.every(function (c) { return c.tag === 'p'; }));
  assert.ok(w.doc.documentElement.classList.contains('more-open'));
  assert.strictEqual(w.doc.activeElement, w.title);
});
test('close: focus returns to the opener, also when the view was rebuilt meanwhile', function () {
  var w = world(), op = w.INDX.moreButton({ title: 'Row', text: 'Text.', id: 'more-o' });
  w.INDX.moreInfo({ title: 'Row', text: 'Text.', opener: op });
  // the view draws itself again: the old button is gone, a new one has the same id
  op.connected = false;
  var again = w.INDX.moreButton({ title: 'Row', text: 'Text.', id: 'more-o' });
  w.close.fire('click');
  assert.ok(!w.dlg.open);
  assert.ok(!w.doc.documentElement.classList.contains('more-open'));
  assert.strictEqual(w.doc.activeElement, again);
});
test('close: focus returns to the same button when it is still there', function () {
  var w = world(), op = w.INDX.moreButton({ title: 'Row', text: 'Text.' });
  w.INDX.moreInfo({ title: 'Row', text: 'Text.', opener: op });
  w.dlg.close();
  assert.strictEqual(w.doc.activeElement, op);
});
test('backdrop: a click outside the box closes, a click inside does not', function () {
  var w = world(), op = w.INDX.moreButton({ title: 'Row', text: 'Text.' });
  w.dlg.getBoundingClientRect = function () { return { left: 100, right: 500, top: 100, bottom: 400 }; };
  w.INDX.moreInfo({ title: 'Row', text: 'Text.', opener: op });
  w.dlg.fire('click', { target: w.dlg, clientX: 200, clientY: 200 });
  assert.ok(w.dlg.open, 'inside the padding');
  w.dlg.fire('click', { target: {}, clientX: 10, clientY: 10 });
  assert.ok(w.dlg.open, 'a click on something inside');
  w.dlg.fire('click', { target: w.dlg, clientX: 10, clientY: 10 });
  assert.ok(!w.dlg.open, 'the backdrop');
});
test('Esc in the dialog does not reach the page behind', function () {
  var w = world(), stopped = false;
  w.INDX.moreInfo({ title: 't', text: 'x', opener: w.INDX.moreButton({ title: 't', text: 'x' }) });
  w.dlg.fire('keydown', { key: 'Escape', stopPropagation: function () { stopped = true; } });
  assert.ok(stopped);
});
test('the text is set as text: markup in it stays text', function () {
  var w = world(), op = w.INDX.moreButton({ title: 'x', text: 'y' });
  w.INDX.moreInfo({ title: '<b>t</b>', text: '<img src=x onerror=1>', opener: op });
  assert.strictEqual(w.title.textContent, '<b>t</b>');
  assert.strictEqual(w.body.children[0].textContent, '<img src=x onerror=1>');
});

// ---- settings.js: the rows ----
var sj = src('js/settings.js');
var SET = (function () {
  var a = sj.indexOf('var SETTINGS = ['), b = sj.indexOf('\n  ];', a) + 5;
  var lit = sj.slice(a, b).replace(/^var SETTINGS = /, 'return ');
  return new Function('stationOpts', lit)(function () { return []; });
})();
var ROWS = {};
SET.forEach(function (g) { g.items.forEach(function (it) { ROWS[it.m + '.' + it.v] = it; }); });
function key(k) { assert.ok(ROWS[k], 'row ' + k); return ROWS[k]; }

test('every row with a short text still carries its full text, and the short one only cuts it', function () {
  var n = 0;
  Object.keys(ROWS).forEach(function (k) {
    var it = ROWS[k];
    if (it.short == null) return;
    n++;
    assert.ok(it.help, k + ' has short but no help');
    assert.ok(MI.needsMore(it.short, it.help), k + ': the short text says all there is');
    assert.ok(MI.inOrder(it.short, it.help), k + ': the short text has words the full one has not');
  });
  assert.ok(n >= 30, 'rows with a short text: ' + n);
});
test('every group note with a short text still carries its full text', function () {
  var n = 0;
  SET.forEach(function (g) {
    if (g.noteShort == null) return;
    n++;
    assert.ok(MI.needsMore(g.noteShort, g.note), g.group);
    assert.ok(MI.inOrder(g.noteShort, g.note), g.group);
  });
  assert.strictEqual(n, 5);
});
test('KEEP rows have no short text: a warning, a range or what Off does stays whole', function () {
  ['TOOL_POSITIONS.prime_enabled', '_PRIME_SETTINGS.z_check_limit', '_INDX_MACHINE.part_fan', '_INDX_MACHINE.prime_without_fan', '_INDX_HEAT_WATCH.enabled',
    'TOOL_POSITIONS.tool_clearance_depth', '_INDX_PARK_COOL.enabled', '_INDX_PARK_COOL.blast_s', '_INDX_PARK_COOL.chamber', '_INDX_PARK_COOL.sensor',
    '_INDX_HEAT_WATCH.hold_s', '_INDX_TOOLS.spool_macro', 'TOOL_POSITIONS.home_z_cmd', '_TC_INFILL.clear_mm', '_TC_INFILL.wipe_mm', 'TOOL_POSITIONS.cam_power_device'].forEach(function (k) {
    assert.ok(key(k).short == null, k + ' must stay whole');
    assert.ok(key(k).help, k + ' keeps its help');
  });
  ['Purge lane and print start', 'Docks and tool change', 'Hardware connections', 'Load cell'].forEach(function (g) {
    var grp = SET.filter(function (x) { return x.group === g; })[0];
    assert.ok(grp.noteShort == null, g + ' note stays whole');
  });
});
test('the consequence sentences of the longest texts stay visible', function () {
  var z = key('_PRIME_SETTINGS.bed_z_check').short;
  assert.ok(/prints its first layer off by that much/.test(z) && /which takes longer/.test(z), 'bed_z_check');
  assert.ok(/Off \(the default\): only the reference tool is cleaned and Z-checked/.test(z));
  var pc = SET.filter(function (g) { return g.group === 'Park cooling'; })[0].noteShort;
  assert.ok(/Every tool change gets longer by the blast/.test(pc) && /not without a part cooling fan/.test(pc) && /never for a dock with an ooze stopper/.test(pc), 'park cooling');
  var lv = key('_INDX_LEVEL.enabled').short;
  assert.ok(/G28 only homes/.test(lv) && /reads the bed up to 1 mm off/.test(lv), 'level');
  var lt = key('_INDX_IDLE_LATCH.enabled').short;
  assert.ok(/magnet on the activation button/.test(lt) && /three to four seconds/.test(lt), 'latch');
  assert.ok(/The heater stays as the pause leaves it/.test(SET.filter(function (g) { return g.group === 'Safety watches'; })[0].noteShort), 'heater');
  assert.ok(/Needs the full install/.test(key('_PRIME_SETTINGS.dated_tunes').short), 'a requirement stays');
  assert.ok(/Needs the full install; on INDX Macros it does nothing/.test(SET.filter(function (g) { return g.group === 'Latch at rest'; })[0].noteShort));
});
test('rendered: a row shows its short text and the button holds the full help', function () {
  var w = world();
  ['_PRIME_SETTINGS.bed_z_check', '_INDX_LEVEL.enabled', '_INDX_PARK_COOL.mode'].forEach(function (k) {
    var it = key(k), p = w.doc.createElement('p');
    w.INDX.moreHint(p, it.short, it.help, it.label, 'more-set-' + it.v);
    assert.strictEqual(p._text, it.short, k);
    assert.strictEqual(p.children[0].attrs['data-more-text'], it.help, k);
    assert.strictEqual(p.children[0].attrs['aria-label'], MI.label(it.label), k);
  });
});
test('the item lines keep m, v, t first and ap last; short sits between help and ap', function () {
  var lines = sj.split('\n').filter(function (l) { return /^\s+\{ (x: 1, )?m: '/.test(l); });
  assert.ok(lines.length > 70);
  lines.forEach(function (l) {
    assert.ok(/m: '[^']+', v: '[^']+', /.test(l), l.slice(0, 80));
    if (/short:/.test(l)) {
      assert.ok(l.indexOf('help:') < l.indexOf('short:'), 'short after help: ' + l.slice(0, 80));
      if (/ap: '/.test(l)) assert.ok(l.indexOf('short:') < l.indexOf(', ap: '), 'short before ap');
    }
  });
});
test('settings.js builds the hint with the helper, and the button is inside the row', function () {
  assert.ok(/INDX\.moreHint\(p, short, full, subject, id\)/.test(sj));
  assert.ok(/withMore\(help, it\.short, it\.help \|\| '', it\.label, 'more-' \+ id\)/.test(sj));
  assert.ok(/withMore\(n, g\.noteShort, g\.note, g\.group/.test(sj));
});

// ---- slicer-content.js ----
var box = {};
box.window = box;
vm.createContext(box);
vm.runInContext(src('js/slicer-content.js'), box);
var D = box.INDX_SLICER;
test('slicer: every block, note and macro with a short text still carries the full one', function () {
  ['start', 'toolchange', 'end'].forEach(function (b) {
    assert.ok(MI.needsMore(D.blocksShort[b], D.blocks[b]), b);
    assert.ok(MI.inOrder(D.blocksShort[b], D.blocks[b]), b);
  });
  D.order.forEach(function (k) {
    var s = D.slicers[k];
    assert.ok(MI.needsMore(s.noteShort, s.note) && MI.inOrder(s.noteShort, s.note), k + ' note');
  });
  var withShort = D.macros.filter(function (x) { return x[2] != null; });
  assert.ok(withShort.length >= 1);
  withShort.forEach(function (x) { assert.ok(MI.needsMore(x[2], x[1]) && MI.inOrder(x[2], x[1]), x[0]); });
  assert.ok(D.extras[0][2] === '' && /^SOAK/.test(D.extras[0][0]));
});
test('slicer: the paste-safety sentences stay visible; the wording the other tests pin stays in the file', function () {
  assert.ok(/The T line must stay last/.test(D.blocksShort.toolchange));
  assert.ok(/The slicer heats nothing before it/.test(D.blocksShort.start));
  var f = src('js/slicer-content.js');
  assert.ok(/does not have/.test(f) && !/—/.test(f));
  assert.ok(/Not yet tested on a printer/.test(D.untested));
});
test('slicer.js: the why of a row goes to the list button, the important row keeps its why', function () {
  var sl = src('js/slicer.js');
  assert.ok(/!it\.important && it\.why/.test(sl));
  assert.ok(/if \(it\.important\) li\.appendChild\(el\('span', 'hint slc-why'/.test(sl));
});

// ---- index.html and the wiring ----
var h = src('index.html');
test('the dialog: a heading it is named by, a body, a Close button, no describedby', function () {
  var m = /<dialog id="info-dlg"([^>]*)>([\s\S]*?)<\/dialog>/.exec(h);
  assert.ok(m, 'dialog');
  assert.ok(/aria-labelledby="info-title"/.test(m[1]) && !/aria-describedby/.test(m[1]));
  assert.ok(/<h2 id="info-title" tabindex="-1">/.test(m[2]));
  assert.ok(/id="info-body"/.test(m[2]) && /<button type="button" id="info-close"[^>]*>Close<\/button>/.test(m[2]));
});
test('the scripts: moreinfo.js after app.js and scanner.js, before every view', function () {
  var a = h.indexOf('<script src="js/app.js">'), mi = h.indexOf('<script src="js/moreinfo.js">');
  assert.ok(a > 0 && mi > a);
  ['js/settings.js', 'js/slicer.js', 'js/use.js', 'js/toolmgr.js', 'js/printstart.js', 'js/extras.js'].forEach(function (f) { assert.ok(h.indexOf('<script src="' + f + '">') > mi, f); });
});
test('every static button: type button, haspopup dialog, a name with the subject, a unique id, its text or template there', function () {
  var re = /<button type="button" class="more-btn"([^>]*)>More information<\/button>/g, m, n = 0, ids = {};
  while ((m = re.exec(h))) {
    n++;
    var a = m[1];
    var id = /data-more-id="([^"]+)"/.exec(a);
    assert.ok(id && !ids[id[1]], 'unique data-more-id ' + (id && id[1]));
    ids[id[1]] = 1;
    assert.ok(/aria-haspopup="dialog"/.test(a), id[1]);
    assert.ok(/aria-label="More information about [^"]+"/.test(a), id[1]);
    assert.strictEqual(/aria-label="([^"]+)"/.exec(a)[1], MI.label(/data-more-title="([^"]+)"/.exec(a)[1]), id[1] + ' name follows the title');
    assert.ok(/data-more-title="[^"]+"/.test(a), id[1]);
    var tpl = /data-more="([^"]+)"/.exec(a);
    if (tpl) assert.ok(h.indexOf('<template id="' + tpl[1] + '">') > 0, 'template ' + tpl[1]);
    else assert.ok(/data-more-text="/.test(a), id[1]);
  }
  assert.ok(n >= 20, 'static buttons: ' + n);
});
test('every static short text is cut from the text behind its button, and says less', function () {
  var re = /<p(?: [^>]*)?>([^<]*?) ?<button type="button" class="more-btn"[^>]*data-more-text="([^"]*)"[^>]*>More information<\/button><\/p>/g, m, n = 0;
  while ((m = re.exec(h))) {
    var full = m[2].replace(/&#10;/g, '\n').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
    if (!full) continue;   // the Print tab list buttons get their text from script
    n++;
    assert.ok(MI.inOrder(m[1], full), 'short not cut from full: ' + m[1].slice(0, 60));
    assert.ok(MI.isLonger(full, m[1]), 'nothing behind it: ' + m[1].slice(0, 60));
  }
  assert.ok(n >= 18, 'paragraphs checked: ' + n);
});
test('KEEP texts of the interface are still there and visible, not behind a button', function () {
  // a warning, what a button moves, a state, a limit: unchanged in the markup
  ['Pick what you see. Each one walks you through it.', 'Changes wait for Save.', 'Needs 3 or more empty tools. Asks before it applies anything.',
    'Race mode is on: tool changes run without the seat check', 'Load and Unload ask first and say what will move.',
    'Up to 300 characters, for example what went wrong', 'Builds the firmware for the INDX toolboard', 'Basic: what you change in everyday use.'].forEach(function (t) {
    // ('Off unless you turn it on.' went with the Share the log setting [EL-CLOG-029])
    var i = h.indexOf(t);
    assert.ok(i > 0, t);
    var before = h.lastIndexOf('<p', i), tagEnd = h.indexOf('</p>', i);
    assert.ok(before >= 0 && !/data-more-text="[^"]*$/.test(h.slice(before, i)), 'inside an attribute: ' + t);
    assert.ok(!/<button type="button" class="more-btn"/.test(h.slice(before, tagEnd)) || /Settings, Machine/.test(t), 'a button in the paragraph of ' + t);
  });
  assert.ok(/Each routine asks before it moves/.test(h.slice(h.indexOf('id="more-setup-steps"') - 300, h.indexOf('id="more-setup-steps"'))), 'Setup keeps the asks-before-it-moves sentence visible');
  assert.ok(/Each setting says when a change takes effect\./.test(h.slice(h.indexOf('id="more-set-machine"') - 200, h.indexOf('id="more-set-machine"'))));
});
test('the dialog and Help steps are untouched: no button inside help steps, the camera details or the credits', function () {
  var hj = src('js/help.js');
  assert.ok(!/more-btn|moreHint|moreButton/.test(hj), 'help.js');
  var c0 = h.indexOf('id="sg-credits"'), cr = h.slice(c0, h.indexOf('</footer>', c0) > 0 ? h.indexOf('<footer', c0) : c0 + 5000);
  assert.ok(c0 > 0 && cr.length > 500 && !/more-btn/.test(cr), 'credits');
  var cam = h.slice(h.indexOf('id="panel-camera"'), h.indexOf('id="panel-console"'));
  assert.ok(cam.length > 500 && !/more-btn/.test(cam), 'camera tab');
});
test('app.js: the full install note puts its sentence behind a button only when asked', function () {
  var a = src('js/app.js');
  assert.ok(/function fullNote\(el, what, more\)/.test(a) && /fullNote: function \(el, what, more\)/.test(a));
  var ex = src('js/extras.js');
  assert.ok(/'Phone notifications'\)/.test(ex) && /'Toolhead firmware'\)/.test(ex) && /'INDX updates'\)/.test(ex) && /'Print Preflight with the Full Install'\)/.test(ex));
});

// ---- the stylesheet ----
var css = src('css/indx.css');
test('css: the dialog scrolls inside its height (dvh), the page behind is locked, reduced motion is honoured, only theme colours', function () {
  var a = css.indexOf('(js/moreinfo.js)'), b = css.indexOf('/* About: help and community */');
  var blk = css.slice(a, b);
  assert.ok(a > 0 && b > a);
  assert.ok(/100dvh/.test(blk) && /html\.more-open \{ overflow: hidden; \}/.test(blk));
  assert.ok(/prefers-reduced-motion: reduce/.test(blk));
  assert.ok(/\.info-dlg\[open\] \{ display: flex/.test(blk), 'display only when open');
  assert.ok(!/#[0-9a-fA-F]{3,6}\b/.test(blk), 'no hex colour');
  assert.ok(css.indexOf('(js/moreinfo.js)') < css.indexOf('[EL-UI-019] Head: by hand'), 'above the block the head-by-hand test reads');
  assert.ok(/\.more-btn \{[^}]*min-height: 2\.75rem/.test(blk), 'touch size');
});
test('no em dash and no hotend in the short texts', function () {
  var all = JSON.stringify([SET, D.blocksShort, D.slicers.prusa.noteShort, D.slicers.orca.noteShort]);
  assert.ok(!/—|hotend/i.test(all));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
