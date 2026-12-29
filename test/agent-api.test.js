import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { calls, reset, rows, store, tableRows } from './sdk-mock.js';
import { OWNER_ID } from '../tgcloud/lib/config.js';
import { AGENT, OWNER } from '../tgcloud/lib/flow.js';
import { draftNotice } from '../tgcloud/lib/notice.js';
import { applyFound } from '../tgcloud/lib/telegram-tasks.js';

const load = async (path) => (await import(`../tgcloud/${path}.js`)).default;
const [pull, push, chats, act, taskState, today, callback, message, business, connection, gone, notice] = await Promise.all([
  'endpoints/agentPull', 'endpoints/agentPush', 'endpoints/chats', 'endpoints/act', 'endpoints/taskState', 'endpoints/today',
  'handlers/callback_query', 'handlers/message', 'handlers/business_message', 'handlers/business_connection', 'handlers/deleted_business_messages',
  'tasks/notice',
].map(load));
const me = { initData: { user: { id: OWNER_ID } } };
const NOW = Math.floor(Date.now() / 1000);
const found = (extra) => ({ kind: 'task', chatId: '-100', messageId: 5, title: 'Narxni yangilash', asker: 'Bekzod', due: null, key: null, link: 'https://t.me/c/1/5', snippet: 'narx', at: NOW - 100, ...extra });
const group = (id, extra) => ({ id, parent: null, title: `G ${id}`, kind: 'group', lastAt: 5, ...extra });
const mcpTask = { id: 'mcp:DD-6', kind: 'task', source: 'mcp', key: 'DD-6', title: 'Subs', state: 'open', due: null, firstSeen: NOW - 50, changedAt: NOW - 50 };
const press = (data) => callback({ id: 'q', from: { id: OWNER_ID }, data, message: { chat: { id: OWNER_ID }, message_id: 9 } });
const toast = () => calls.api.filter(([name]) => name === 'answerCallbackQuery').at(-1)[1];
beforeEach(reset);

test('begona yangi endpointlardan o\'tmaydi', async () => {
  for (const endpoint of [pull, push, chats, act, taskState]) await assert.rejects(() => endpoint({ set: 'x', send: 'x' }, { initData: { user: { id: 1 } } }), /Ruxsat/);
  assert.equal(calls.api.length + calls.tasks.length + store.size, 0);
});

test('agent faqat yangi aytilgan xabarni tasdiqsiz yuboradi', async () => {
  assert.ok(!Object.values(AGENT).flat().includes('approved'));
  assert.deepEqual(OWNER.approve, ['ready']);
  tableRows('drafts').set('d1', { id: 'd1', status: 'ready', text: 'x' });
  for (const status of ['approved', 'sent', 'sending']) await assert.rejects(() => push({ drafts: [{ id: 'd1', from: 'ready', status }] }, me), /Mumkin emas/);
  const whole = { status: 'approved', text: 'x', target: { id: '7' } };
  for (const bad of [{ target: null }, { text: '' }, { kind: 'report' }, { status: 'sending' }, { status: 'ready' }]) {
    await assert.rejects(() => push({ newDraft: { id: 'd2', ...whole, ...bad } }, me), /Holat/);
  }
  tableRows('drafts').set('r1', { id: 'r1', kind: 'report', status: 'requested' });
  await assert.rejects(() => push({ drafts: [{ id: 'r1', from: 'requested', ...whole }] }, me), /Mumkin emas/);
  assert.deepEqual(['d1', 'r1'].map((id) => tableRows('drafts').get(id).status), ['ready', 'requested']);

  await push({ newDraft: { id: 'm1', ...whole } }, me);
  assert.deepEqual([(await pull({}, me)).drafts.find((row) => row.id === 'm1').status, calls.tasks.length], ['approved', 0]);
  await push({ drafts: [{ id: 'm1', from: 'approved', status: 'sending' }] }, me);
  await push({ drafts: [{ id: 'm1', from: 'sending', status: 'sent' }] }, me);
  assert.deepEqual(calls.tasks.map(([, args]) => args.id), ['m1']);
});

test('topilgan ish bir marta tushadi, mavjud taskka biriktiriladi, yopilgani qaytmaydi', async () => {
  rows.set('mcp:DD-6', { ...mcpTask });
  const batch = { found: [found(), found({ messageId: 6, key: 'DD-6' }), found({ messageId: 7, kind: 'question', title: 'Qachon?', snippet: 'x'.repeat(900) })] };
  assert.equal((await push(batch, me)).newTasks, 1);
  assert.equal((await push(batch, me)).newTasks, 0);
  const view = await today({}, me);
  assert.deepEqual(view.tasks.map((task) => [task.id, task.asker]), [['mcp:DD-6', 'Bekzod'], ['tg:-100:5', 'Bekzod']]);
  assert.deepEqual([view.questions.length, view.questions[0].snippet.length], [1, 200]);
  await taskState({ id: 'tg:-100:5', state: 'dismissed' }, me);
  await push(batch, me);
  assert.equal((await today({}, me)).tasks.length, 1);
  await assert.rejects(() => taskState({ id: 'mcp:DD-6', state: 'done' }, me), /yopilmaydi/);
  // Telegram taskining o'zi takror aytilsa ham yangisi ochilmaydi
  await taskState({ id: 'tg:-100:5', state: 'open' }, me);
  assert.equal((await push({ found: [found({ messageId: 8, key: 'tg:-100:5' })] }, me)).newTasks, 0);
});

test('javob yozilgan savol yopiladi, task ochiq qoladi', () => {
  const open = [{ id: 'tg:-1:5', kind: 'question' }, { id: 'tg:-1:6', kind: 'task' }, { id: 'tg:7:1', kind: 'question' }, { id: 'tg:8:1', kind: 'question' }];
  const answered = [{ chatId: '-1', messageId: 5 }, { chatId: '-1', messageId: 6 }, { chatId: '7', before: 50 }, { chatId: '-1', messageId: 9 }];
  const ask = (chatId, messageId, at) => found({ kind: 'question', chatId, messageId, at });
  const result = applyFound({ found: [ask('-1', 9, 1), ask('7', 2, 49), ask('7', 3, 51)], answered }, open, NOW);
  assert.deepEqual(result.closed, ['tg:-1:5', 'tg:7:1']);
  assert.deepEqual(result.tasks.map((task) => task.id), ['tg:7:3']);
});

test('chatlar: tanlov saqlanadi, yangisi o\'chiq tushadi, chiqib ketilgani yo\'qoladi', async () => {
  await push({ chats: [group('-1'), group('-2'), group('-1:7', { kind: 'topic', parent: '-1' }), group('9', { kind: 'private' })] }, me);
  await chats({ set: '-1:7', on: true }, me);
  assert.equal(calls.api.at(-1)[0], 'sendChatAction');
  await push({ chats: [group('-1:7', { kind: 'topic', parent: '-1', title: 'Yangi nom' }), group('-3')] , allChats: ['-1', '-1:7', '-3'] }, me);
  const { groups } = await chats({}, me);
  assert.deepEqual(groups.map((row) => [row.id, row.on, row.topics.map((topic) => [topic.title, topic.on])]), [['-1', false, [['Yangi nom', true]]], ['-3', false, []]]);
  assert.deepEqual((await pull({}, me)).chats, [{ id: '-1:7', title: 'Yangi nom', via: 'account' }]);
  await assert.rejects(() => chats({ set: '-99', on: true }, me), /endi yo'q/);
});

const addDraft = (extra) => tableRows('drafts').set('d1', { id: 'd1', kind: 'message', request: '', target: { id: '7', title: 'Bekzod' }, targetTitle: 'Bekzod', text: 'salom', sendAt: null, status: 'ready', noticeId: 9, createdAt: NOW, updatedAt: NOW, ...extra });
const status = () => tableRows('drafts').get('d1').status;

test('report: tayyor bo\'lgach faqat egasi yuboradi, ikki marta bosish bitta xabar', async () => {
  const board = await act({ report: 'internet uzildi' }, me);
  const [{ id, status: first, request }] = board.drafts;
  assert.deepEqual([first, request], ['requested', 'internet uzildi']);
  await assert.rejects(() => act({ report: '' }, me), /allaqachon/);
  await push({ drafts: [{ id, from: 'requested', status: 'ready', text: 'Kecha', target: { id: '7' }, targetTitle: 'Report', createdAt: 1 }] }, me);
  assert.deepEqual(calls.tasks.at(-1).slice(0, 2), ['notice', { id }]);
  await act({ draft: id, do: 'approve' }, me);
  await assert.rejects(() => act({ draft: id, do: 'approve' }, me), /Kech qoldi/);
  const claim = { drafts: [{ id, from: 'approved', status: 'sending' }] };
  assert.equal((await push(claim, me)).moved[id], true);
  assert.equal((await push(claim, me)).moved[id], false);
});

test('tahrir tasdiqni bekor qiladi, o\'tgan vaqt jim yuborilmaydi', async () => {
  addDraft({ status: 'approved' });
  await act({ draft: 'd1', do: 'edit', text: 'yangi' }, me);
  assert.deepEqual([status(), tableRows('drafts').get('d1').text], ['ready', 'yangi']);
  addDraft({ sendAt: NOW - 50 });
  await press('d:approve:d1');
  assert.deepEqual([status(), toast().show_alert, tableRows('drafts').get('d1').sendAt], ['ready', true, null]);
  await press('d:approve:d1');
  assert.equal(status(), 'approved');
});

test('bir nechta odam: tanlash', async () => {
  addDraft({ status: 'choose', target: null, choices: [{ id: '7', title: 'A' }, { id: '8', title: 'B' }] });
  await press('d:pick:d1:5');
  assert.equal(status(), 'choose');
  await press('d:pick:d1:1');
  assert.deepEqual([status(), tableRows('drafts').get('d1').target.id], ['ready', '8']);
});

test('manzilsiz eski xabar qayta tuzilmaydi, report esa tuziladi', async () => {
  addDraft({ status: 'failed', target: null, text: null, request: 'Bekzodga yoz' });
  await press('d:retry:d1');
  assert.deepEqual([status(), toast().show_alert], ['failed', true]);
  addDraft({ status: 'failed', kind: 'report', target: null, text: null });
  await press('d:retry:d1');
  assert.equal(status(), 'requested');
});

test('agent qayta yonsa o\'rtada qolgani takrorlanmaydi', async () => {
  addDraft({ status: 'sending' });
  await push({ started: true }, me);
  assert.equal(status(), 'failed');
  assert.match(tableRows('drafts').get('d1').error, /tekshiring/);
});

test('begona tugma bosa olmaydi', async () => {
  addDraft();
  await callback({ id: 'q', from: { id: 1 }, data: 'd:approve:d1', message: { chat: { id: 1 }, message_id: 1 } });
  assert.deepEqual([status(), calls.api.length], ['ready', 0]);
});

test('botga yozilgan yoki aytilgan gap saqlanmaydi, eski tugmalar jim', async () => {
  const say = (extra) => message({ from: { id: OWNER_ID }, chat: { id: OWNER_ID, type: 'private' }, message_id: 3, date: NOW, ...extra });
  for (const extra of [{ text: 'Bekzodga yoz' }, { voice: { file_id: 'V' } }, { text: '/start' }]) await say(extra);
  assert.deepEqual(calls.tasks.map(([name]) => name), ['about', 'about', 'about']);
  for (const old of ['w:send:b3', 'w:drop:b3', 'j:push:j1']) {
    await press(old);
    assert.match(toast().text, /endi ishlamaydi/);
  }
  assert.equal(tableRows('drafts').size + store.size, 0);
});

test('Secretary: faqat egasining ulanishi, javob va o\'chirish', async () => {
  const letter = (extra) => ({ business_connection_id: 'C', message_id: 1, date: NOW, chat: { id: 7, type: 'private', first_name: 'Bekzod' }, from: { id: 7 }, text: 'qachon?', ...extra });
  await business(letter());
  assert.equal(tableRows('messages').size, 0);
  await connection({ id: 'X', user: { id: 99 }, is_enabled: true });
  assert.equal(store.has('biz:connection'), false);
  await connection({ id: 'C', user: { id: OWNER_ID }, is_enabled: true });
  await business(letter());
  await business(letter({ text: 'qachon tayyor?' }));
  await business(letter({ message_id: 2, from: { id: OWNER_ID }, text: 'ertaga', reply_to_message: { message_id: 1 } }));
  const { messages, chats: on } = await pull({ afterSeq: 0 }, me);
  assert.deepEqual(messages.map((row) => [row.id, row.outgoing, row.text, row.replyTo]), [['7:1', false, 'qachon tayyor?', null], ['7:2', true, 'ertaga', 1]]);
  assert.deepEqual(on, [{ id: '7', title: 'Bekzod', via: 'secretary' }]);
  assert.equal((await pull({ afterSeq: messages[0].seq }, me)).messages.length, 1);
  await gone({ business_connection_id: 'C', chat: { id: 7 }, message_ids: [1] });
  assert.equal(tableRows('messages').size, 1);
  await connection({ id: 'C', user: { id: OWNER_ID }, is_enabled: false });
  assert.deepEqual((await pull({}, me)).chats, []);
});

test('xabar ko\'rinishi: begona matn buzmaydi, holatga mos tugma', () => {
  const row = { id: 'd1', kind: 'message', targetTitle: '<i>', text: '<b>a</b>\nb', sendAt: null, status: 'ready' };
  assert.match(draftNotice(row, NOW).html, /&lt;b&gt;a&lt;\/b&gt;<br>b/);
  assert.equal(draftNotice(row, NOW).buttons[0][0].callback_data, 'd:approve:d1');
  assert.deepEqual(['sending', 'requested'].map((state) => draftNotice({ ...row, status: state }, NOW)), [null, null]);
});

test('bot xabari joyida yangilanadi', async () => {
  addDraft({ noticeId: null });
  await notice({ id: 'd1' });
  assert.equal(calls.api.at(-1)[0], 'sendRichMessage');
  addDraft({ status: 'approved' });
  await notice({ id: 'd1' });
  assert.deepEqual([calls.api.at(-1)[0], calls.api.at(-1)[1].message_id], ['editMessageText', 9]);
});

test('formatli xabar: belgisi agentga qaytadi, ketgach ro\'yxatda tegsiz', async () => {
  const text = '<a href="https://x.uz/?a=1&b=2">MR &lt;205&gt;</a>';
  await push({ newDraft: { id: 'm1', status: 'approved', text, target: { id: '7', topic: null, title: 'Bekzod', format: 'html' }, targetTitle: 'Bekzod' } }, me);
  const [row] = (await pull({}, me)).drafts;
  assert.deepEqual([row.target.format, row.text], ['html', text]);
  const { readBoard } = await import('../tgcloud/lib/board.js');
  const shown = async () => (await readBoard(NOW)).drafts[0].text;
  assert.equal(await shown(), text);
  await push({ drafts: [{ id: 'm1', from: 'approved', status: 'sending' }] }, me);
  await push({ drafts: [{ id: 'm1', from: 'sending', status: 'sent' }] }, me);
  assert.equal(await shown(), 'MR <205>');
});

test('izohsiz rasm: ketadi, ro\'yxatda soni ko\'rinadi, qayta urinsa bo\'ladi', async () => {
  const { readBoard } = await import('../tgcloud/lib/board.js');
  const files = ['/a.png', '/b.png'];
  await push({ newDraft: { id: 'd1', status: 'approved', text: '', target: { id: '7', topic: null, title: 'Bekzod', files }, targetTitle: 'Bekzod' } }, me);
  const [shown] = (await readBoard(NOW)).drafts;
  assert.deepEqual([shown.text, shown.request], [null, '2 ta rasm']);
  await push({ newDraft: { id: 'd3', status: 'approved', text: '', target: { id: '7', topic: null, title: 'Bekzod', files: ['/kod.ZIP'] }, targetTitle: 'Bekzod' } }, me);
  assert.equal((await readBoard(NOW)).drafts.find((row) => row.id === 'd3').request, '1 ta fayl');
  await push({ newDraft: { id: 'd4', status: 'approved', text: '', target: { id: '7', topic: null, title: 'Bekzod', files: ['/a.md'] }, targetTitle: 'Bekzod' } }, me);
  assert.equal((await readBoard(NOW)).drafts.find((row) => row.id === 'd4').request, '1 ta fayl');
  await push({ drafts: [{ id: 'd1', from: 'approved', status: 'sending' }] }, me);
  await push({ drafts: [{ id: 'd1', from: 'sending', status: 'failed', error: 'x' }] }, me);
  await press('d:retry:d1');
  assert.equal(status(), 'ready');
  await assert.rejects(() => push({ newDraft: { id: 'd2', status: 'approved', text: '', target: { id: '7', files: [] } } }, me), /Holat/);
});

test('ketgan xabar haqida yozuv kelmaydi, ketmagani aytiladi', async () => {
  addDraft({ status: 'sent', noticeId: null });
  await notice({ id: 'd1' });
  assert.equal(calls.api.length, 0);
  addDraft({ status: 'sent' });
  await notice({ id: 'd1' });
  const [name, edited] = calls.api.at(-1);
  assert.deepEqual([name, edited.reply_markup.inline_keyboard], ['editMessageText', []]);
  assert.doesNotMatch(edited.rich_message.html, /Bekzod/);
  addDraft({ status: 'failed', noticeId: null, error: 'x' });
  await notice({ id: 'd1' });
  assert.equal(calls.api.at(-1)[0], 'sendRichMessage');
});

test('bir kundan ko\'p turgan ish chiqmaydi, eslatilsa qaytadi', async () => {
  const { isStale } = await import('../tgcloud/lib/day.js');
  const { localDate } = await import('../tgcloud/lib/time.js');
  const DAY = 86400;
  const due = (days) => localDate(NOW + days * DAY);
  const stale = (source, date, age) => isStale({ source, due: date, changedAt: NOW - age }, NOW);
  // muddatli: bugun, keyin va kecha ko'rinadi, undan eskisi yo'q
  assert.deepEqual([0, 5, -1, -2].map((days) => stale('mcp', due(days), 9 * DAY)), [false, false, false, true]);
  assert.deepEqual([stale('mcp', due(-3), 10), stale('tg', due(-3), 10), stale('tg', due(-3), 2 * DAY)], [true, false, true]);
  // muddatsiz: 24 soat
  assert.deepEqual([stale('tg', null, DAY - 10), stale('tg', null, DAY + 10), stale('mcp', null, DAY + 10)], [false, true, true]);

  await push({ found: [found()] }, me);
  const [id] = [...rows.keys()];
  const seen = async () => (await today({}, me)).tasks.length;
  assert.equal(await seen(), 1);
  rows.get(id).changedAt = NOW - 2 * DAY;
  assert.deepEqual([await seen(), rows.get(id).state], [0, 'open']);
  await push({ found: [found({ messageId: 77, key: id })] }, me);
  assert.deepEqual([await seen(), rows.size], [1, 1]);
});

test('hisobotdan keyin topilgan ish haqida kuniga bitta xabar', async () => {
  const { localDate } = await import('../tgcloud/lib/time.js');
  await push({ found: [found()] }, me);
  assert.equal(calls.tasks.length, 0);
  store.set(`digest:${localDate(NOW)}`, { at: 1 });
  await push({ found: [found({ messageId: 50 })] }, me);
  await push({ found: [found({ messageId: 51 })] }, me);
  assert.deepEqual(calls.tasks.map(([name]) => name), ['lateTasks']);
  await (await load('tasks/lateTasks'))();
  assert.match(calls.api.at(-1)[1].rich_message.html, /yana 3 ta ish/);
});
