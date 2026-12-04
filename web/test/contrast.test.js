// Checks the color tokens in web/css/indx.css against WCAG 2.2 AA.
// Run: node web/test/contrast.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var V = require('../js/vision.js');
var css = fs.readFileSync(path.join(__dirname, '../css/indx.css'), 'utf8');

function tokens(block) {
  var out = {};
  block.replace(/--([a-z-]+):\s*(#[0-9a-fA-F]{6})/g, function (m, k, v) { out[k] = v.toLowerCase(); });
  return out;
}
var light = tokens(css.slice(css.indexOf(':root {'), css.indexOf('}', css.indexOf(':root {'))));
var di = css.indexOf(':root[data-theme="dark"] {');
var dark = tokens(css.slice(di, css.indexOf('}', di)));
// the auto-dark block must match the forced dark block
var ai = css.indexOf(':root:not([data-theme="light"]) {');
var autoDark = tokens(css.slice(ai, css.indexOf('}', ai)));

var failed = 0;
function check(theme, t, fg, bg, min, what) {
  var r = V.contrast(t[fg], t[bg]);
  var ok = r >= min;
  if (!ok) failed++;
  console.log((ok ? 'ok   ' : 'FAIL ') + theme + ' ' + what + ': ' + fg + ' on ' + bg + ' ' + r.toFixed(2) + ':1 (needs ' + min + ')');
}

[['light', light], ['dark', dark]].forEach(function (p) {
  var n = p[0], t = p[1];
  ['bg', 'surface', 'dialog-bg', 'log-bg'].forEach(function (b) {
    check(n, t, 'text', b, 4.5, 'text');
    check(n, t, 'muted', b, 4.5, 'secondary text');
    ['ok', 'stop', 'todo', 'redo', 'info'].forEach(function (s) { check(n, t, s, b, 4.5, 'state text'); });
    check(n, t, 'border', b, 3, 'control border');
    check(n, t, 'focus', b, 3, 'focus outline');
  });
  check(n, t, 'primary-text', 'primary', 4.5, 'primary button text');
  check(n, t, 'primary', 'bg', 3, 'primary button edge');
  check(n, t, 'primary', 'surface', 3, 'primary button edge');
  // The outline sits 2 px off the control on a halo ring (box-shadow), so it
  // borders the halo and the page background, never the button fill.
  check(n, t, 'focus', 'focus-halo', 3, 'focus outline against its halo');
});

Object.keys(dark).forEach(function (k) {
  if (autoDark[k] !== dark[k]) { failed++; console.log('FAIL dark token ' + k + ' differs between the auto and forced dark blocks'); }
});

// Crosshair: white core with a black outline is at least 3:1 against any
// pixel, because one of the two always is.
var worst = 99;
for (var v = 0; v < 256; v += 1) {
  var hex = '#' + [v, v, v].map(function (c) { return ('0' + c.toString(16)).slice(-2); }).join('');
  worst = Math.min(worst, Math.max(V.contrast('#ffffff', hex), V.contrast('#000000', hex)));
}
console.log((worst >= 3 ? 'ok   ' : 'FAIL ') + 'two-tone crosshair, worst case against gray ' + worst.toFixed(2) + ':1');
if (worst < 3) failed++;

console.log(failed ? failed + ' failed' : 'all contrast checks pass');
process.exit(failed ? 1 : 0);
