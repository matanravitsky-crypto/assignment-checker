// Is a system that does not answer still waited for, or is it "אין חיבור"? It is most likely on its way: it restarts by
// itself to take an update (seconds, dashboard/keeper.py), and it comes up with the computer.
export const WAIT_MS = 60000;

// status: of the failed call (0 = no answer; anything else is an answer, and is shown as it is). open: the page shows data
// already, and stays as it is meanwhile. known: this computer was connected before; one that never was needs the
// instructions, at once. since: when the wait began
export const stillWaiting = ({ status, open, known, since, now }) => status === 0 && !!(open || known) && now - since < WAIT_MS;
