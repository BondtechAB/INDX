/* INDX Suite interface: a save bar that stays on screen while a card has unsaved
 * changes and its own Save button is out of view. Each card registers its
 * Save with INDX.unsaved.register(name, button, isDirty); the bar names the
 * card, Save presses that card's button, Show scrolls to it. Only cards on
 * the tab in view count.
 */
(function () {
  'use strict';
  var INDX = window.INDX;
  var cards = [];   // {name, btn, dirty}
  var bar = document.createElement('div');
  bar.className = 'save-float';
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', 'Unsaved changes');
  bar.hidden = true;
  var txt = document.createElement('span');
  txt.className = 'save-float-text';
  var show = document.createElement('button');
  show.type = 'button'; show.textContent = 'Show';
  var save = document.createElement('button');
  save.type = 'button'; save.className = 'primary'; save.textContent = 'Save';
  bar.append(txt, show, save);
  document.body.appendChild(bar);
  var current = null;

  function visible(el) {
    if (!el || !el.offsetParent) return false;
    var r = el.getBoundingClientRect();
    return r.bottom > 0 && r.top < window.innerHeight;
  }
  function inActiveTab(el) {
    // the main tab only: a card in a hidden Settings section still counts,
    // and Show opens its section (INDX.reveal)
    var panel = el.closest('main > [role="tabpanel"]');
    return !panel || !panel.hidden;
  }
  function check() {
    var open = cards.filter(function (c) {
      try { return c.btn && document.body.contains(c.btn) && inActiveTab(c.btn) && c.dirty(); } catch (e) { return false; }
    });
    // the bar is only needed while every unsaved card's own Save is out of view
    var need = open.length && !open.some(function (c) { return visible(c.btn); });
    current = need ? open[0] : null;
    bar.hidden = !need;
    document.body.classList.toggle('has-save-float', !!need);
    if (need) {
      var names = open.map(function (c) { return c.name; });
      txt.textContent = 'Unsaved changes: ' + names.join(', ');
      save.textContent = open.length > 1 ? 'Save ' + open[0].name : 'Save';
    }
  }
  save.addEventListener('click', function () { if (current && !current.btn.disabled) current.btn.click(); setTimeout(check, 300); });
  show.addEventListener('click', function () { if (current) { if (INDX.reveal) INDX.reveal(current.btn); if (current.reveal) { try { current.reveal(); } catch (e) { /* the bar still works */ } } current.btn.scrollIntoView({ block: 'center' }); current.btn.focus({ preventScroll: true }); } setTimeout(check, 300); });

  INDX.unsaved = {
    // reveal (optional): called by Show, to open what hides an unsaved edit
    register: function (name, btn, dirty, reveal) {
      cards = cards.filter(function (c) { return c.btn !== btn; });
      cards.push({ name: name, btn: btn, reveal: reveal || null, dirty: dirty || function () { return !btn.disabled; } });
      check();
    },
    check: check
  };
  window.addEventListener('scroll', check, { passive: true });
  window.addEventListener('resize', check);
  document.addEventListener('input', function () { setTimeout(check, 0); }, true);
  document.addEventListener('change', function () { setTimeout(check, 0); }, true);
  document.addEventListener('click', function () { setTimeout(check, 50); }, true);
  setInterval(check, 1000);
})();
