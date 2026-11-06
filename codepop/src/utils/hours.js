// Store hours in the store's own time zone. Mirrors codepop_backend/orders/hours.py;
// the server re-checks everything, this only decides which choices to show.

const WEEKDAYS = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };

function localParts(date, timeZone) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone,
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date);
  const get = (type) => parts.find((p) => p.type === type)?.value;
  const hour = Number(get('hour')) % 24; // some engines print "24" at midnight
  return { weekday: WEEKDAYS[get('weekday')], minutes: hour * 60 + Number(get('minute')) };
}

function toMinutes(hhmmss) {
  const [h, m] = String(hhmmss).split(':').map(Number);
  return h * 60 + m;
}

export function isOpenAt(store, date) {
  if (!store?.hours) return false;
  const byDay = Object.fromEntries(store.hours.map((h) => [h.dayOfWeek, h]));
  const { weekday, minutes } = localParts(date, store.timeZone);
  const today = byDay[weekday];
  if (today) {
    const open = toMinutes(today.openTime);
    const close = toMinutes(today.closeTime);
    if (open < close ? minutes >= open && minutes < close : minutes >= open) return true;
  }
  const yesterday = byDay[(weekday + 6) % 7];
  if (yesterday) {
    const open = toMinutes(yesterday.openTime);
    const close = toMinutes(yesterday.closeTime);
    if (close < open && minutes < close) return true;
  }
  return false;
}

// Ready-time choices every 15 minutes for the next `hours` hours, only when the store is open
// for the preparation window before that time.
export function scheduleSlots(store, { from = new Date(), hours = 24, prepMinutes = 10 } = {}) {
  const slots = [];
  const start = new Date(from.getTime() + 30 * 60000);
  start.setMinutes(Math.ceil(start.getMinutes() / 15) * 15, 0, 0);
  for (let t = start.getTime(); t < from.getTime() + hours * 3600000; t += 15 * 60000) {
    const ready = new Date(t);
    if (isOpenAt(store, ready) && isOpenAt(store, new Date(t - prepMinutes * 60000))) slots.push(ready);
  }
  return slots;
}
