/* INDX Suite interface: the pure parts of the Machine Settings overview [EL-UI-036]: which
 * rows a filter shows, the counts of changed and unsaved rows, the status
 * line, what a dependency says, and which groups start open. No DOM here:
 * settings.js draws and calls these, the tests run them in Node
 * (test/setlogic.test.js).
 */
(function (root) {
  'use strict';

  function slug(name) { return String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''); }

  // the words of a query: lower case, split on white space
  function tokens(q) { return String(q || '').toLowerCase().split(/\s+/).filter(Boolean); }
  // every word has to be in the text (label, help text and key of a row)
  function matches(text, toks) {
    text = String(text || '').toLowerCase();
    for (var i = 0; i < toks.length; i++) if (text.indexOf(toks[i]) < 0) return false;
    return true;
  }
  // what a row is searched on
  function haystack(it) { return [it.label, it.help, it.short, it.m + '.' + it.v, it.v].join(' ').toLowerCase(); }

  // changed and unsaved counts of a list of { ov, dirty }: ov = saved over
  // indx.cfg, dirty = edited here and not saved
  function counts(list) {
    var c = { changed: 0, unsaved: 0 };
    list.forEach(function (r) { if (r.ov) c.changed++; if (r.dirty) c.unsaved++; });
    return c;
  }

  // The rows to show. rows: [{ gi, x, text, ov, dirty, wh }] (gi = the group,
  // x = Expert only, text = the haystack, wh = hidden by its own `when`).
  // f: { q, changed }. level: 'basic' | 'expert'. A row with an unsaved edit
  // is always shown. Returns { show: [bool], groupShown: { gi: bool },
  // total, shown, moreExpert, whenHidden, active }.
  function evaluate(rows, f, level) {
    var toks = tokens(f && f.q), onlyChanged = !!(f && f.changed), active = toks.length > 0 || onlyChanged;
    var expert = level === 'expert';
    var out = { show: [], groupShown: {}, total: 0, shown: 0, kept: 0, moreExpert: 0, whenHidden: 0, active: active };
    rows.forEach(function (r) {
      var inLevel = expert || !r.x;
      var match = matches(r.text, toks) && (!onlyChanged || !!(r.ov || r.dirty));
      var show = inLevel && (!active || match || !!r.dirty);
      out.show.push(show);
      if (inLevel) out.total++;
      if (show) {
        out.shown++;
        if (active && !match) out.kept++;   // shown only because it has an unsaved edit
        if (active && r.wh && !r.dirty) out.whenHidden++;
      }
      if (!expert && r.x && active && match) out.moreExpert++;
      // a group with only rows the interface keeps out of sight has nothing to show
      if (show && (!r.wh || r.dirty || !active)) out.groupShown[r.gi] = true;
    });
    return out;
  }

  // the status line under the filter: empty while nothing filters
  function statusText(res, f, level) {
    if (!res.active) return '';
    var hit = res.shown - res.kept;
    var t = hit + ' of ' + res.total + ' settings';
    if (f && f.changed && !String(f.q || '').trim()) t += ' changed';
    else if (f && f.changed) t += ' (changed only)';
    if (hit === 0) t = 'No settings match';
    if (res.kept) t += ', ' + res.kept + ' not saved shown anyway';
    if (res.whenHidden) t += ', ' + res.whenHidden + ' of them out of sight until another setting is set';
    if (level !== 'expert' && res.moreExpert) t += ', ' + res.moreExpert + ' more in Expert';
    return t + '.';
  }

  // ---- dependencies: a row that matters only while another row is on ----
  function isOn(v) { return v === true || v === 1 || v === '1' || v === 'True' || v === 'true'; }
  // dep: { m, v } (the row is on), { m, v, is } (it is that value) or
  // { m, v, not } (it is not). val: the value of the controlling row.
  function depMet(dep, val) {
    if (dep.is != null) return String(val) === String(dep.is);
    if (dep.not != null) return String(val) !== String(dep.not);
    return isOn(val);
  }
  // the reason shown on a dimmed row. ctl: the controlling item (its label
  // and the names of its options)
  function optName(ctl, v) {
    v = String(v);
    return (ctl && ctl.names && ctl.names[v]) || v.replace(/_/g, ' ');
  }
  function depReason(dep, ctl) {
    var label = (ctl && ctl.label) || dep.v;
    if (dep.is != null) return 'Used when ' + label + ' is ' + optName(ctl, dep.is) + '.';
    if (dep.not != null) return 'Not used when ' + label + ' is ' + optName(ctl, dep.not) + '.';
    return 'Used when ' + label + ' is on.';
  }

  // ---- groups ----
  // a group is offered at the Basic level when one of its rows is
  function hasBasic(g) { return g.items.some(function (it) { return !it.x; }); }
  // Open by default on a wide screen; on a narrow one only the first.
  // saved: the remembered { slug: 0 | 1 } of this browser.
  function startOpen(i, name, saved, narrow) {
    var k = slug(name);
    if (saved && (saved[k] === 0 || saved[k] === 1)) return saved[k] === 1;
    return narrow ? i === 0 : true;
  }
  function parseSaved(json) {
    try { var o = JSON.parse(json || '{}'); return o && typeof o === 'object' && !Array.isArray(o) ? o : {}; } catch (e) { return {}; }
  }
  // the words of a group's counts: "2 changed", "1 not saved"
  function countWords(c) {
    var out = [];
    if (c.changed) out.push(c.changed + ' changed');
    if (c.unsaved) out.push(c.unsaved + ' not saved');
    return out;
  }

  // The line next to "Reset to the default presets" when the reset fails:
  // the error of the command (Moonraker's answer), else the printer's last
  // error line if it came after the press (sinceMs), else a plain line.
  function presetResetFail(e, lastError, sinceMs) {
    var why = e && e.message ? String(e.message) : '';
    if (!why && lastError && lastError.text && (!sinceMs || lastError.at >= sinceMs)) why = String(lastError.text);
    why = why.replace(/^(!!|echo:|\/\/)\s*/, '').trim();
    return 'Not reset, the presets are as they were' + (why ? ': ' + why : '.');
  }

  var api = { slug: slug, tokens: tokens, matches: matches, haystack: haystack, counts: counts, evaluate: evaluate, statusText: statusText,
    depMet: depMet, depReason: depReason, hasBasic: hasBasic, startOpen: startOpen, parseSaved: parseSaved, countWords: countWords,
    presetResetFail: presetResetFail };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.INDXSetLogic = api;
})(typeof self !== 'undefined' ? self : this);
