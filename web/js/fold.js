/* INDX Suite interface: every card folds to its headline. The headline becomes a button
 * (aria-expanded), the rest of the card its body. Which cards are folded is
 * remembered in this browser only (a per-viewer convenience).
 */
(function () {
  'use strict';
  var KEY = 'indx.folded';
  var folded = {};
  try { folded = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { folded = {}; }
  function store() { try { localStorage.setItem(KEY, JSON.stringify(folded)); } catch (e) { /* private window */ } }

  var n = 0, setters = [];
  document.querySelectorAll('.card').forEach(function (card) {
    var h = card.querySelector(':scope > h2');
    if (!h) return;
    var name = (h.id || h.textContent.trim()).replace(/\s+/g, ' ');
    var body = document.createElement('div');
    body.className = 'card-body';
    body.id = 'fold-body-' + (++n);
    while (h.nextSibling) body.appendChild(h.nextSibling);
    card.appendChild(body);
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'fold';
    b.setAttribute('aria-controls', body.id);
    while (h.firstChild) b.appendChild(h.firstChild);
    var mark = document.createElement('span');
    mark.className = 'fold-mark';
    mark.setAttribute('aria-hidden', 'true');
    b.appendChild(mark);
    h.appendChild(b);
    function set(closed) {
      body.hidden = closed;
      card.classList.toggle('folded', closed);
      b.setAttribute('aria-expanded', closed ? 'false' : 'true');
    }
    set(!!folded[name]);
    setters.push(set);
    b.addEventListener('click', function () {
      var closed = !body.hidden;
      set(closed);
      if (closed) folded[name] = 1; else delete folded[name];
      store();
    });
  });
  window.INDXFold = { unfoldAll: function () { folded = {}; store(); setters.forEach(function (s) { s(false); }); } };
  var fr = document.getElementById('fold-reset');
  if (fr) fr.addEventListener('click', function () { window.INDXFold.unfoldAll(); });
})();
