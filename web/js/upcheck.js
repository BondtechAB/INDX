// The INDX Updates card's words for a check for updates (Settings, System).
// A check asks Moonraker's update manager to refresh (POST
// /machine/update/refresh?name=indx: a git fetch, which can take a minute on
// a slow network) and lasts until that refresh has really finished: its
// answer, Moonraker's notify_update_refreshed, or the status no longer busy.
// While it runs the card never says up to date; it ends with "up to date,
// checked just now", the updates waiting, or what went wrong.
//
// No DOM in this file: js/extras.js asks it, the tests run it in Node
// (test/upcheck.test.js).
(function (root) {
  'use strict';

  var TIMEOUT = 120;   // seconds a check may take before it counts as failed

  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  // how long ago a check finished, from milliseconds
  function ago(ms) {
    var s = Math.max(0, ms) / 1000;
    if (s < 60) return 'just now';
    if (s < 3600) return plural(Math.floor(s / 60), 'minute') + ' ago';
    if (s < 86400) return plural(Math.floor(s / 3600), 'hour') + ' ago';
    return plural(Math.floor(s / 86400), 'day') + ' ago';
  }

  // The line under the card's title. o: {version, remote, behind (count),
  // phase: 'idle' (read from Moonraker, not checked from this page) |
  // 'checking' | 'done' | 'failed', checkedAt and now (ms), error (text,
  // 'timeout' for a check that did not finish), printing}
  function stateText(o) {
    var v = o.version ? 'INDX Suite ' + o.version : 'INDX Suite';
    if (o.phase === 'checking') return v + ', checking for updates…';
    if (o.phase === 'failed') {
      var why = o.error === 'timeout' ? 'it did not finish within ' + TIMEOUT / 60 + ' minutes' : o.error ? 'Moonraker answered: ' + String(o.error).replace(/\.$/, '') : 'no answer from Moonraker';
      return v + '. The check for updates failed (' + why + '). Check your network and try again.';
    }
    var when = o.phase === 'done' && o.checkedAt != null ? 'checked ' + ago((o.now || 0) - o.checkedAt) : '';
    var wait = o.printing ? ' Updating waits until the print has finished.' : '';
    if (o.behind > 0) {
      return v + ': ' + plural(o.behind, 'update') + ' to ' + (o.remote || 'the latest') + (when ? ', ' + when : '') + '.' + wait;
    }
    return v + ', up to date' + (when ? ', ' + when : ' at the last check') + '.';
  }

  // A refresh that did not answer with the status: what to do next.
  // status: the HTTP status, message: Moonraker's error message.
  // 'old': a Moonraker without the refresh endpoint (ask the status with
  // refresh=true); 'busy': the update manager is busy (its own refresh or
  // an update): wait until it is not; 'fail': say so.
  function onError(status, message) {
    if (status === 404 || status === 405) return 'old';
    if (/busy|in progress/i.test(String(message || ''))) return 'busy';
    return 'fail';
  }

  var api = { stateText: stateText, ago: ago, onError: onError, TIMEOUT: TIMEOUT };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxUpCheck = api;
})(typeof self !== 'undefined' ? self : this);
