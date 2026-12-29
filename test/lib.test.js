import assert from 'node:assert/strict';
import { test } from 'node:test';
import { headlineOf, moodOf, sortTasks } from '../tgcloud/lib/day.js';
import { isOwner } from '../tgcloud/lib/owner.js';
import { OWNER_ID } from '../tgcloud/lib/config.js';
import { dueLabel, localDate, localTime } from '../tgcloud/lib/time.js';

const day = '2026-12-23';
const late = { due: '2026-12-21' }, today = { due: day }, later = { due: '2026-12-28' }, open = { due: null };

test('Toshkent vaqti', () => {
  assert.equal(localDate(1798081200), '2026-12-24');
  assert.equal(localDate(1798052400), '2026-12-24');
  assert.equal(localTime(1798052400), '00:00');
});
test('muddat', () => {
  const cases = [['2026-12-21', '2 kun kechikdi'], [day, 'bugun'], ['2026-12-24', 'ertaga'], ['2026-12-28', '5 kun qoldi'], [null, 'muddatsiz']];
  for (const [due, text] of cases) assert.equal(dueLabel(due, day), text);
});
test('egasi', () => {
  assert.equal(isOwner({ id: OWNER_ID }), true);
  for (const user of [undefined, null, {}, { id: 1 }, { id: String(OWNER_ID) }]) assert.equal(isOwner(user), false);
});
test('kun holati ustunligi', () => {
  assert.equal(moodOf([late, today], day), 'late');
  assert.equal(moodOf([today, open], day), 'calm');
});
test('sarlavha', () => {
  const say = (tasks) => headlineOf(tasks, day).join(' ');
  assert.equal(say([late, today, today, later]), 'Bugun 3 ta ish. Bittasi kechikdi.');
  assert.equal(say([late, late, today]), 'Bugun 3 ta ish. 2 tasi kechikdi.');
  assert.equal(say([late]), 'Bugun 1 ta ish. U kechikdi.');
  assert.equal(say([late, late]), 'Bugun 2 ta ish. Hammasi kechikdi.');
  assert.equal(say([today, today]), "Bugun 2 ta ish. Kechikkani yo'q.");
  assert.equal(say([later, open]), "Bugunga ish yo'q. Keyinga 2 ta bor.");
  assert.equal(say([]), "Ochiq ish yo'q. Kun sizniki.");
});
test('tartib', () => {
  const rows = [{ id: 1, ...open }, { id: 2, ...later }, { id: 3, due: day, priority: 'low' }, { id: 4, due: day, priority: 'urgent' }, { id: 5, ...late }];
  assert.deepEqual(sortTasks(rows, day).map((row) => row.id), [5, 4, 3, 2, 1]);
});
