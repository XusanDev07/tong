// Kun ahvoli: bot hisoboti ham, Mini App ham shu gapni aytadi. `sdk` ishlatilmaydi.
import { localDate } from './time.js';

const DAY = 86400;
const PRIORITY = { urgent: 0, high: 1, medium: 2, low: 3 };

const isLate = (task, today) => Boolean(task.due) && task.due < today;

/**
 * Bir kundan ko'p qimirlamay turgan ish ko'rsatilmaydi (bazada qoladi). Muddati bugun yoki keyin bo'lsa doim ko'rinadi.
 * `changedAt` guruhda yana eslatilsa yangilanadi: ish qaytib chiqadi. MCP'nikida muddatning o'zi hal qiladi.
 */
export function isStale({ due, source, changedAt }, now) {
  if (due && due >= localDate(now)) return false;
  const quiet = now - changedAt > DAY;
  return due ? due < localDate(now - DAY) && (source === 'mcp' || quiet) : quiet;
}

/** @returns {'late' | 'calm'} */
export function moodOf(tasks, today) {
  return tasks.some((task) => isLate(task, today)) ? 'late' : 'calm';
}

/** Kechikkan, bugungi, muddatli, muddatsiz; ichida muhimligi bo'yicha */
export function sortTasks(tasks, today) {
  const group = (task) => (!task.due ? 3 : task.due < today ? 0 : task.due === today ? 1 : 2);
  const rank = (task) => PRIORITY[task.priority] ?? 4;
  return [...tasks].sort((a, b) =>
    group(a) - group(b) || rank(a) - rank(b) || (a.due ?? '').localeCompare(b.due ?? ''));
}

/** late: kechikkan, now: bugun qilinadigan (kechikkani bilan), later: qolgani */
export function countsOf(tasks, today) {
  const late = tasks.filter((task) => isLate(task, today)).length;
  const now = late + tasks.filter((task) => task.due === today).length;
  return { late, now, later: tasks.length - now };
}

/** Ikki qisqa gap. @returns {[string, string]} */
export function headlineOf(tasks, today) {
  const { late, now, later } = countsOf(tasks, today);
  const day = now ? `Bugun ${now} ta ish.` : tasks.length ? "Bugunga ish yo'q." : "Ochiq ish yo'q.";
  if (late) return [day, now === 1 ? 'U kechikdi.' : late === now ? 'Hammasi kechikdi.' : late === 1 ? 'Bittasi kechikdi.' : `${late} tasi kechikdi.`];
  if (now) return [day, "Kechikkani yo'q."];
  return [day, later ? `Keyinga ${later} ta bor.` : 'Kun sizniki.'];
}
