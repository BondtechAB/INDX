// The words of the progress dialog that depend on how far a routine got:
// what its empty step list says, and the line above it after an error. A
// routine that sends no progress messages (G28, for one) ends with an
// empty list: that list then says so instead of still waiting for its
// first message under "Finished." [EL-UI-050]
//
// No DOM in this file: app.js asks it, the tests run it in Node
// (test/progtext.test.js).
(function (root) {
  'use strict';

  // state: the dialog's prog.state ('pending' | 'running' | 'ending' |
  // 'done' | 'error'); lost: the connection dropped while it ran
  function emptyLog(state, lost) {
    if (state === 'done') {
      return lost ? 'No progress messages came before the connection dropped.'
        : 'It sent no progress messages. The Console tab has its full output.';
    }
    if (state === 'error') return 'It stopped before it sent any progress message.';
    return 'Waiting for the first message…';
  }

  // the line under the title after an error: "listed below" only when
  // something is listed
  function errorNow(lines) {
    return lines ? 'It stopped with an error. What it did is listed below.' : 'It stopped with an error, shown below.';
  }

  var api = { emptyLog: emptyLog, errorNow: errorNow };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxProgText = api;
})(typeof self !== 'undefined' ? self : this);
