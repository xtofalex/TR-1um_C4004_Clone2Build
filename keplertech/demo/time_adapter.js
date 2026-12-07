// A time-selection contract with no DOM, transport, or waveform-viewer dependency.
// A live host may subscribe and call its session.set_time(sampleTime). This
// portable demo subscribes with snapshots already rendered by SignalTrace.
function createTimeAdapter(sampleTimes) {
  const times = Object.freeze([...sampleTimes]);
  if (!times.length || times.some((time, i) => !Number.isSafeInteger(time) || time < 0 || (i && time <= times[i - 1]))) {
    throw new RangeError('Sample times must be increasing nonnegative safe integers');
  }
  const listeners = new Set();
  let current = null;
  function select(index, requestedTime, origin) {
    if (current?.cycle === index && current.requestedTime === requestedTime) return current;
    current = Object.freeze({cycle: index, requestedTime, sampleTime: times[index],
      exact: requestedTime === times[index], origin});
    for (const listener of listeners) listener(current);
    return current;
  }
  return Object.freeze({
    get selection() { return current; },
    subscribe(listener) {
      if (typeof listener !== 'function') throw new TypeError('A time listener must be a function');
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    set_time(timestamp, {origin = 'external'} = {}) {
      if (!Number.isSafeInteger(timestamp) || timestamp < 0) throw new RangeError('Time must be a nonnegative safe integer');
      let low = 0, high = times.length;
      while (low < high) {
        const mid = Math.floor((low + high) / 2);
        if (times[mid] < timestamp) low = mid + 1; else high = mid;
      }
      let index = Math.min(low, times.length - 1);
      // Ties select the earlier sample; no interpolation or simulation occurs.
      if (index && timestamp - times[index - 1] <= Math.abs(times[index] - timestamp)) index--;
      return select(index, timestamp, origin);
    },
    selectCycle(index, {origin = 'controls'} = {}) {
      if (!Number.isInteger(index) || index < 0 || index >= times.length) throw new RangeError('Cycle is outside the capture');
      return select(index, times[index], origin);
    },
  });
}
