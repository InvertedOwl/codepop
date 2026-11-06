// Money arrives from the API as strings like "3.50". Never do math on floats for totals
// that matter; the server's totals are always the ones shown at checkout.

export function money(value) {
  const n = Number(value);
  return Number.isFinite(n) ? `$${n.toFixed(2)}` : '';
}

export function sumMoney(items) {
  // Estimate only (cart preview). Works in cents to avoid float drift.
  const cents = items.reduce((total, { price, quantity }) => total + Math.round(Number(price) * 100) * quantity, 0);
  return (cents / 100).toFixed(2);
}

export function formatTime(iso, timeZone) {
  if (!iso) return '';
  const date = new Date(iso);
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
  }).format(date);
}

export const STATUS_LABELS = {
  scheduled: 'Scheduled',
  waiting_to_start: 'Waiting for you to start',
  in_progress: 'Being made',
  ready: 'Ready for pickup',
  picked_up: 'Picked up',
  thrown_out: 'Expired',
  canceled: 'Canceled',
};

export function titleCase(word) {
  return word ? word.charAt(0).toUpperCase() + word.slice(1).replace(/_/g, ' ') : '';
}
