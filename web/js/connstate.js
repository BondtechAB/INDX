// The connection label in the top bar: its words and its dot's colour, set
// together from one answer so they never disagree. Green only while
// Moonraker is connected and Klipper reports ready; orange while Moonraker
// is connected and Klipper is stopped, disconnected or starting; red when
// Klipper shut down or failed to start, or there is no connection to
// Moonraker. The words always say the state: the colour is never the only
// sign (docs/accessibility.md).
//
// No DOM in this file: app.js asks it, the tests run it in Node
// (test/connstate.test.js).
(function (root) {
  'use strict';

  // ws: the websocket to Moonraker, 'open' | 'connecting' | 'closed';
  // klippy: webhooks.state as Klipper last reported it ('ready',
  // 'startup', 'shutdown', 'error', 'disconnected'), or empty when not known;
  // everOpen: this interface was connected before (Reconnecting, Connection
  // lost). Returns {level: 'ok' | 'warn' | 'stop', text}.
  function of(ws, klippy, everOpen) {
    if (ws !== 'open') {
      if (ws === 'connecting') return { level: 'stop', text: everOpen ? 'Reconnecting…' : 'Connecting…' };
      return { level: 'stop', text: everOpen ? 'Connection lost' : 'Not connected' };
    }
    switch (klippy) {
      case 'ready': return { level: 'ok', text: 'Connected' };
      case 'shutdown': return { level: 'stop', text: 'Klipper shut down' };
      case 'error': return { level: 'stop', text: 'Klipper error' };
      case 'startup': return { level: 'warn', text: 'Klipper starting' };
      case 'disconnected': return { level: 'warn', text: 'Klipper stopped' };
      default: return { level: 'warn', text: 'Waiting for Klipper' };
    }
  }

  var api = { of: of };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxConnState = api;
})(typeof self !== 'undefined' ? self : this);
