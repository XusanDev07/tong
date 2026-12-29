import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { calls, reset, store, tableRows } from './sdk-mock.js';
import { OWNER_ID } from '../tgcloud/lib/config.js';
import { localDate } from '../tgcloud/lib/time.js';

const load = async (path) => (await import(`../tgcloud/${path}.js`)).default;
const [pull, push, act, business, connection] = await Promise.all([
  'endpoints/agentPull', 'endpoints/agentPush', 'endpoints/act', 'handlers/business_message', 'handlers/business_connection',
].map(load));
const me = { initData: { user: { id: OWNER_ID } } };
const NOW = Math.floor(Date.now() / 1000);
const found = (extra) => ({ kind: 'task', chatId: '-1', messageId: 5, title: 'T', asker: 'B', due: null, key: null, link: null, snippet: 's', at: NOW, ...extra });
const addDraft = (extra) => tableRows('drafts').set('d1', { id: 'd1', kind: 'message', request: '', target: { id: '7' }, text: 'salom', status: 'ready', createdAt: NOW, updatedAt: NOW, ...extra });
beforeEach(reset);

test('faqat savol topilsa kunlik xabar sarflanmaydi', async () => {
  store.set(`digest:${localDate(NOW)}`, { at: 1 });
  await push({ found: [found({ kind: 'question' })] }, me);
  assert.equal(calls.tasks.length, 0);
  await push({ found: [found({ messageId: 51 })] }, me);
  assert.equal(calls.tasks[0][0], 'lateTasks');
});

test('report topigi faqat tasdiqlangach eslab qolinadi, bekor qilinsa unutiladi', async () => {
  const report = { kind: 'report', status: 'choose', target: null, choices: [{ id: '-1', topic: 7, title: 'Report' }] };
  addDraft(report);
  await act({ draft: 'd1', do: 'pick', choice: 0 }, me);
  assert.equal(store.has('cfg:report_target'), false);
  await act({ draft: 'd1', do: 'approve' }, me);
  assert.equal(store.get('cfg:report_target').topic, 7);
  addDraft({ ...report, status: 'ready', target: { id: '-1' } });
  await act({ draft: 'd1', do: 'cancel' }, me);
  assert.equal(store.has('cfg:report_target'), false);
});

test("chatbot uzilsa saqlangan shaxsiy xabarlar o'chadi", async () => {
  await connection({ id: 'C', user: { id: OWNER_ID }, is_enabled: true });
  await business({ business_connection_id: 'C', message_id: 1, date: NOW, chat: { id: 7, type: 'private', first_name: 'B' }, from: { id: 7 }, text: 'x' });
  assert.equal(tableRows('messages').size, 1);
  await connection({ id: 'C', user: { id: OWNER_ID }, is_enabled: false });
  assert.equal(tableRows('messages').size, 0);
});

test("agent o'rtada qolganini ko'radi", async () => {
  addDraft({ status: 'sending' });
  const seen = await pull({}, me);
  assert.equal(seen.drafts[0].status, 'sending');
});
