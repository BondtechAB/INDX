/* INDX Suite interface: a small Moonraker JSON-RPC client over the websocket.
 * Talks to Moonraker only. Base URL: empty = the interface's own origin (the
 * nginx that serves Mainsail or Fluidd proxies /websocket), or a URL such
 * as http://printer.local:7125.
 */
(function (root) {
  'use strict';

  function Moonraker(base) {
    this.base = (base || '').trim().replace(/\/+$/, '');
    this.ws = null;
    this.id = 1;
    this.pending = {};
    this.handlers = {};
    this.retry = 1000;
    this.closedByUser = false;
    this.connected = false;
  }

  Moonraker.prototype.httpBase = function () {
    if (!this.base) return root.location ? root.location.origin : '';
    return /^https?:\/\//.test(this.base) ? this.base : 'http://' + this.base;
  };

  Moonraker.prototype.wsUrl = function () {
    var http = this.httpBase();
    return http.replace(/^http/, 'ws') + '/websocket';
  };

  Moonraker.prototype.on = function (ev, fn) {
    (this.handlers[ev] = this.handlers[ev] || []).push(fn);
  };

  Moonraker.prototype.emit = function (ev, arg) {
    (this.handlers[ev] || []).forEach(function (fn) {
      try { fn(arg); } catch (e) { if (root.console) console.error(e); }
    });
  };

  Moonraker.prototype.connect = function () {
    var self = this;
    this.closedByUser = false;
    clearTimeout(this.timer);
    var ws;
    try { ws = new WebSocket(this.wsUrl()); }
    catch (e) { this.emit('error', 'Cannot open ' + this.wsUrl() + ': ' + e.message); this.later(); return; }
    this.ws = ws;
    this.emit('state', 'connecting');
    ws.onopen = function () {
      self.connected = true;
      self.retry = 1000;
      self.emit('state', 'open');
    };
    ws.onmessage = function (ev) {
      var msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }
      if (msg.id != null && self.pending[msg.id]) {
        var p = self.pending[msg.id];
        delete self.pending[msg.id];
        if (msg.error) p.reject(new Error(msg.error.message || String(msg.error.code)));
        else p.resolve(msg.result);
      } else if (msg.method) {
        self.emit(msg.method, msg.params || []);
      }
    };
    ws.onclose = function () { self.dropped(ws); };
    ws.onerror = function () { self.emit('error', 'Moonraker connection error at ' + self.wsUrl()); };
  };

  // The socket is gone (closed, or found dead by check()): fail what waits
  // for an answer (err.offline: the connection, not the printer) and retry
  Moonraker.prototype.dropped = function (ws) {
    if (ws !== this.ws) return;
    ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null;
    this.ws = null;
    this.connected = false;
    var pending = this.pending;
    this.pending = {};
    Object.keys(pending).forEach(function (k) {
      var e = new Error('Connection to Moonraker closed');
      e.offline = true;
      pending[k].reject(e);
    });
    this.emit('state', 'closed');
    if (!this.closedByUser) this.later();
  };

  Moonraker.prototype.later = function () {
    var self = this;
    var t = this.retry;
    this.retry = Math.min(this.retry * 2, 15000);
    clearTimeout(this.timer);
    this.timer = setTimeout(function () { if (!self.closedByUser) self.connect(); }, t);
  };

  // Try again now instead of at the next timer (the interface is visible again,
  // the network is back). Nothing when a socket is open or opening.
  Moonraker.prototype.reconnectNow = function () {
    if (this.closedByUser || (this.ws && this.ws.readyState <= 1)) return;
    this.retry = 1000;
    this.connect();
  };

  // A phone that wakes up can hold a socket that still reads open but is
  // dead: ask Moonraker something small and drop the socket when no answer
  // comes within ms
  Moonraker.prototype.check = function (ms) {
    var self = this, ws = this.ws;
    if (!ws || !this.connected) { this.reconnectNow(); return; }
    var t = setTimeout(function () {
      try { ws.close(); } catch (e) { /* already closing */ }
      self.dropped(ws);
    }, ms || 4000);
    this.call('server.info').then(function () { clearTimeout(t); }, function () { clearTimeout(t); });
  };

  Moonraker.prototype.close = function () {
    this.closedByUser = true;
    clearTimeout(this.timer);
    if (this.ws) { var ws = this.ws; ws.close(); this.dropped(ws); }
  };

  Moonraker.prototype.call = function (method, params) {
    var self = this;
    return new Promise(function (resolve, reject) {
      if (!self.ws || self.ws.readyState !== 1) {
        // never sent: offline and notSent, so callers can tell it apart
        // from a command the printer refused
        var e = new Error('Not connected to Moonraker');
        e.offline = e.notSent = true;
        reject(e);
        return;
      }
      var id = self.id++;
      self.pending[id] = { resolve: resolve, reject: reject };
      self.ws.send(JSON.stringify({ jsonrpc: '2.0', method: method, params: params || {}, id: id }));
    });
  };

  // Run gcode; resolves when Klipper has finished it (macros included).
  Moonraker.prototype.gcode = function (script) {
    return this.call('printer.gcode.script', { script: script });
  };

  Moonraker.prototype.subscribe = function (objects) {
    return this.call('printer.objects.subscribe', { objects: objects });
  };

  Moonraker.prototype.query = function (objects) {
    return this.call('printer.objects.query', { objects: objects });
  };

  // Moonraker database, namespace "indx". A missing key resolves to null.
  // Moonraker answers a get_item for a key (or a namespace) that does not
  // exist with an error and logs it, so the namespace is listed and read
  // whole instead: a clean install leaves no error in moonraker.log. Calls
  // made together (the interface connecting) share one read.
  Moonraker.prototype.dbAll = function () {
    var self = this;
    if (this.dbRead) return this.dbRead;
    var p = this.call('server.database.list').then(function (r) {
      if ((r.namespaces || []).indexOf('indx') < 0) return {};
      return self.call('server.database.get_item', { namespace: 'indx' }).then(function (g) { return g.value || {}; });
    });
    this.dbRead = p;
    var done = function () { if (self.dbRead === p) self.dbRead = null; };
    p.then(done, done);
    return p;
  };

  Moonraker.prototype.dbGet = function (key) {
    return this.dbAll().then(function (all) { return all[key] != null ? all[key] : null; }, function () { return null; });
  };

  Moonraker.prototype.dbSet = function (key, value) {
    return this.call('server.database.post_item', { namespace: 'indx', key: key, value: value });
  };

  Moonraker.prototype.webcams = function () {
    return this.call('server.webcams.list').then(function (r) { return r.webcams || []; });
  };

  // Absolute URL for a camera path that Moonraker reports relative to the
  // printer host (for example /webcam/?action=stream).
  Moonraker.prototype.absUrl = function (u) {
    if (!u) return '';
    if (/^https?:\/\//.test(u)) return u;
    var host = this.httpBase().replace(/:7125$/, '');
    return host + (u.charAt(0) === '/' ? '' : '/') + u;
  };

  root.Moonraker = Moonraker;
})(typeof self !== 'undefined' ? self : this);
