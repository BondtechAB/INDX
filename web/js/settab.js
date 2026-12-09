/* INDX Suite interface, Settings tab: its sections as sub-tabs (the WAI-ARIA tabs
 * pattern, like the main tabs) and the Basic / Expert level. Expert shows
 * what Basic shows plus every element marked .lvl-expert. Both choices are
 * per-viewer conveniences, kept in this browser only.
 * INDX.reveal(el) opens the section (and the level) an element is in, for
 * code that jumps to a Settings card.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  var panel = $('panel-settings');
  if (!panel) return;
  function load(k, d) { try { var v = localStorage.getItem('indx.' + k); return v == null ? d : v; } catch (e) { return d; } }
  function store(k, v) { try { localStorage.setItem('indx.' + k, v); } catch (e) { /* private window */ } }

  // ---- level ----
  var radios = Array.prototype.slice.call(panel.querySelectorAll('input[name="set-level"]'));
  function setLevel(l, save) {
    l = l === 'expert' ? 'expert' : 'basic';
    panel.setAttribute('data-level', l);
    radios.forEach(function (r) { r.checked = r.value === l; });
    if (save) store('setlevel', l);
  }
  radios.forEach(function (r) { r.addEventListener('change', function () { if (r.checked) setLevel(r.value, true); }); });
  setLevel(load('setlevel', 'basic'), false);

  // ---- sections ----
  // Extension tabs come and go with the printer's extensions (settings.js,
  // INDX.setTabsChanged), so the list is read when it is needed.
  function all() { return Array.prototype.slice.call(panel.querySelectorAll('.subtabs [role="tab"]')); }
  var wanted = load('settab', 'stab-printing'), chosen = false;
  function select(tab, focus, save) {
    all().forEach(function (t) {
      var on = t === tab;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !on;
    });
    if (focus) tab.focus();
    if (save !== false) { store('settab', tab.id); chosen = true; }
  }
  function wire(t) {
    if (t.dataset.wired) return;
    t.dataset.wired = '1';
    t.addEventListener('click', function () { select(t, false); });
    t.addEventListener('keydown', function (e) {
      var tabs = all(), i = tabs.indexOf(t), k = e.key, j = null;
      if (k === 'ArrowRight') j = (i + 1) % tabs.length;
      else if (k === 'ArrowLeft') j = (i - 1 + tabs.length) % tabs.length;
      else if (k === 'Home') j = 0;
      else if (k === 'End') j = tabs.length - 1;
      if (j != null) { e.preventDefault(); select(tabs[j], true); }
    });
  }
  all().forEach(wire);
  select($(wanted) || all()[0], false, false);
  // after settings.js added or removed an extension tab: wire the new ones,
  // open the one this browser had open (it comes after the interface loads), and
  // leave a tab that is gone
  INDX.setTabsChanged = function () {
    var tabs = all();
    tabs.forEach(wire);
    var cur = tabs.filter(function (t) { return t.getAttribute('aria-selected') === 'true'; })[0];
    if (!chosen && $(wanted) && cur !== $(wanted)) select($(wanted), false, false);
    else if (!cur) select(tabs[0], false, false);
    else select(cur, false, false);
  };

  INDX.reveal = function (el) {
    if (!el || !panel.contains(el)) return;
    var sec = el.closest('.set-section');
    var tab = sec && panel.querySelector('.subtabs [aria-controls="' + sec.id + '"]');
    if (tab && tab.getAttribute('aria-selected') !== 'true') select(tab, false);
    if (el.closest('.lvl-expert') && panel.getAttribute('data-level') !== 'expert') setLevel('expert', true);
    // a settings group that is folded opens (settings.js)
    if (INDX.openSetGroup) INDX.openSetGroup(el);
  };
})();
