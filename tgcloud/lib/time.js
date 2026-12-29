// Vaqt: bazada unix soniya, ko'rsatish Toshkent vaqtida (UTC+5, yozgi vaqt yo'q)
export const TZ_OFFSET = 18000;

export const localDate = (unix) => new Date((unix + TZ_OFFSET) * 1000).toISOString().slice(0, 10);
export const localTime = (unix) => new Date((unix + TZ_OFFSET) * 1000).toISOString().slice(11, 16);
export const daysBetween = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);

export function dueLabel(due, today) {
  if (!due) return 'muddatsiz';
  const days = daysBetween(today, due);
  if (days < 0) return `${-days} kun kechikdi`;
  if (days === 0) return 'bugun';
  if (days === 1) return 'ertaga';
  return `${days} kun qoldi`;
}

/** Yuborish vaqti: 'hozir', 'ertaga 10:00 da' */
export function whenLabel(unix, now) {
  if (!unix) return 'hozir';
  const day = localDate(unix);
  const name = day === localDate(now) ? 'bugun' : day === localDate(now + 86400) ? 'ertaga' : day.split('-').reverse().slice(0, 2).join('.');
  return `${name} ${localTime(unix)} da`;
}
