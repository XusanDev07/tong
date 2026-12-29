import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { beforeEach, test } from 'node:test';
import { calls, failures, replies, reset, rows, store } from './sdk-mock.js';
import { bannerOf } from '../tgcloud/lib/banner.js';
import { OWNER_ID } from '../tgcloud/lib/config.js';
import { buildDigest } from '../tgcloud/lib/digest.js';
import { diffMcp, fromMcp } from '../tgcloud/lib/task-model.js';

const load = async (path) => (await import(`../tgcloud/${path}.js`)).default;
const [morning, comments, callback, message, about] = await Promise.all(['tasks/morningDigest', 'tasks/comments', 'handlers/callback_query', 'handlers/message', 'tasks/about'].map(load));
const NOW = 1798083000; // 2026-12-24 08:30 Toshkent
const OK = { ok: true, okAt: NOW };
const day = (shift) => new Date(Date.UTC(2026, 11, 24 + shift)).toISOString().slice(0, 10);
const task = (key, due, extra = {}) => ({ ...fromMcp({ key, title: `Ish ${key}`, status: 'In Review', due_date: due }, NOW - 90000), ...extra });
const mcp = (data) => [200, { result: { content: [{ text: JSON.stringify(data) }] } }];
const sent = () => calls.api.filter(([name]) => /^send(Rich)?Message$/.test(name))
  .map(([, params]) => ({ ...params, text: params.text ?? params.rich_message.html }));
beforeEach(() => { reset(); store.set('secret:mcp_token', 'T'); });

test('farq: yangi, o\'zgargan, o\'zgarmagan, yopilgan, qaytgan', () => {
  const old = [task('DD-1'), task('DD-2'), task('DD-3'), task('DD-4', null, { state: 'done' }), { ...task('x'), id: 'tg:1', source: 'tg' }];
  const fresh = (key, extra) => fromMcp({ key, title: `Ish ${key}`, status: 'In Review', ...extra }, NOW);
  const { upserts, closedIds } = diffMcp(old, [fresh('DD-1'), fresh('DD-2', { status: 'Done' }), fresh('DD-4'), fresh('DD-5'), fresh('DD-5')], NOW);
  assert.deepEqual(upserts.map((row) => [row.key, row.prevStatus, row.firstSeen === NOW, row.changedAt === NOW]),
    [['DD-2', 'In Review', false, true], ['DD-4', null, true, true], ['DD-5', null, true, true]]);
  assert.deepEqual(closedIds, ['mcp:DD-3']);
  const [renamed] = diffMcp(old, [fresh('DD-1', { title: 'Boshqa' })], NOW).upserts;
  assert.deepEqual([renamed.title, renamed.changedAt], ['Boshqa', NOW - 90000]);
});

test('hisobot namunadagidek', () => {
  const tasks = [
    task('DD-4', day(0)), task('DD-6', day(-2)), task('DD-9', null, { firstSeen: NOW - 100, changedAt: NOW - 100, status: null }),
    task('DD-5', day(0), { prevStatus: 'In Progress', changedAt: NOW - 100 }),
  ];
  assert.equal(buildDigest({ tasks, unread: 2, mcp: OK, since: NOW - 80000, now: NOW }).html, [
    '<b>Bugun 3 ta ish. Bittasi kechikdi.</b>',
    'DD-6 Ish DD-6\n2 kun kechikdi, In Review', 'DD-4 Ish DD-4\nbugun, In Review', 'DD-5 Ish DD-5\nbugun, In Review', 'DD-9 Ish DD-9\nmuddatsiz',
    "<b>Tunda o'zgardi</b>\nDD-5: In Progress edi, endi In Review\nYangi: DD-9 Ish DD-9", "2 ta o'qilmagan komment bor.",
  ].join('\n\n'));
});

test('bo\'sh kun, birinchi hisobot, ko\'p task', () => {
  assert.equal(buildDigest({ tasks: [], mcp: OK, now: NOW }).html, "<b>Ochiq ish yo'q. Kun sizniki.</b>");
  const many = Array.from({ length: 12 }, (_, i) => task(`DD-${i}`, day(1), { firstSeen: NOW, changedAt: NOW }));
  const { html } = buildDigest({ tasks: many, mcp: OK, since: null, now: NOW });
  assert.match(html, /va yana 2 ta$/);
  assert.ok(!html.includes('Yangi'));
});

test('begona matn HTML\'ni buzmaydi, uzunligi chegarada', () => {
  const evil = '<script>&"'.repeat(200);
  const tasks = Array.from({ length: 60 }, (_, i) => task(`DD-${i}`, day(-1), { title: evil, status: evil, prevStatus: evil, changedAt: NOW }));
  const { html } = buildDigest({ tasks, unread: 9, mcp: { ok: false, kind: 'auth', okAt: NOW - 90000 }, since: NOW - 1000, now: NOW });
  assert.ok(!html.includes('<script'));
  assert.ok(!/&(?!amp;|lt;|gt;)/.test(html));
  const visible = html.replace(/<\/?(b|code)>/g, '').replace(/&(amp|lt|gt);/g, '_');
  assert.ok(visible.length < 4096, String(visible.length));
});

test('MCP xatosi ochiq aytiladi', () => {
  const say = (mcp) => buildDigest({ tasks: [], mcp, now: NOW }).html;
  assert.match(say({ ok: false, kind: 'auth', okAt: NOW - 3600 }), /tokeni eskirgan\. Ro'yxat 07:30 holatiga/);
  assert.match(say({ ok: false, kind: 'http', okAt: NOW - 90000 }), /javob bermadi\. Ro'yxat 23\.12 07:30 holatiga/);
  assert.match(say({ ok: false, kind: 'http', okAt: null }), /hali biror marta/);
});

test('kuniga bitta xabar, MCP yiqilsa ham ketadi', async () => {
  replies.push(mcp({ tasks: [{ key: 'DD-1', title: 'Bir', status: 'To Do' }], has_more: false }));
  await morning({});
  await morning({});
  assert.equal(sent().length, 1);
  assert.equal(sent()[0].chat_id, OWNER_ID);
  assert.ok(store.get('digest:last') > 0);
  for (const key of [...store.keys()]) if (/^digest:\d/.test(key)) store.delete(key);
  replies.push([502, '']);
  await morning({});
  assert.match(sent()[1].text, /javob bermadi/);
  assert.match(sent()[1].text, /<b>Bir<\/b><br>DD-1, To Do/);
});

test('Telegram rad etsa qayta uriniladi, aloqa uzilsa yo\'q', async () => {
  replies.push(mcp({ tasks: [] }), mcp({ tasks: [] }));
  failures.sendRichMessage = [Object.assign(new Error('429'), { code: 429, parameters: { retry_after: 7 } })];
  await morning({});
  assert.deepEqual(calls.tasks.at(-1), ['morningDigest', { attempt: 2 }, { delay: 7 }]);
  assert.equal(store.get('digest:last'), undefined);
  calls.tasks.length = 0;
  failures.sendRichMessage = [new Error('uzildi')];
  await assert.rejects(() => morning({ attempt: 2 }));
  assert.equal(calls.tasks.length, 0);
  replies.push(mcp({ tasks: [] }));
  await morning({ attempt: 2 });
  assert.equal(sent().length, 2);
});

test('kommentlar: faqat egasi bosganda, ikki bosish bitta ish', async () => {
  await callback({ id: 'q', from: { id: 1 }, data: 'comments:new' });
  assert.deepEqual([calls.api.length, calls.tasks.length], [0, 0]);
  await callback({ id: 'q', from: { id: OWNER_ID }, data: 'comments:new' });
  await callback({ id: 'q', from: { id: OWNER_ID }, data: 'comments:new' });
  assert.deepEqual([calls.tasks.length, calls.api.filter(([name]) => name === 'answerCallbackQuery').length], [1, 2]);
});

test('kommentlar: hammasi yuboriladi, yarmida uzilsa olingani yo\'qolmaydi', async () => {
  store.set('mcp:last', { ok: true, unread: 40 });
  const page = (n) => Array.from({ length: 20 }, (_, i) => ({ task: `DD-${n}${i}`, task_title: '<T>', author: i % 2 ? 'Ali' : { name: 'Vali' }, body: 'a&b '.repeat(200) }));
  replies.push(mcp({ comments: page(1), has_more: true }), mcp({ comments: page(2), has_more: true }), [500, '']);
  await comments();
  const all = sent().map((one) => one.text).join('\n');
  assert.equal((all.match(/<h4>DD-/g) ?? []).length, 40);
  assert.ok(all.includes('<cite>Ali</cite>') && all.includes('<cite>Vali</cite>') && !all.includes('<T>'));
  assert.ok(sent().every((one) => one.text.length <= 32768));
  assert.equal(store.get('mcp:last').unread, 0);
  replies.push([401, '']);
  await comments();
  assert.match(sent().at(-1).text, /eskirgan/);
});

const ask = (text) => message({ from: { id: OWNER_ID }, chat: { id: OWNER_ID, type: 'private' }, text });
const balanced = (html) => {
  const stack = [];
  for (const [, close, name] of html.matchAll(/<(\/?)(\w+)[^>]*>/g)) {
    if (name === 'br' || name === 'img') continue;
    if (close) assert.equal(stack.pop(), name); else stack.push(name);
  }
  assert.deepEqual(stack, []);
};

test('rich: kechikkani belgilangan, keyingilari yig\'ilgan, teglar yopiq', () => {
  const tasks = [task('DD-1', day(-1)), task('DD-2', day(0)), task('DD-3', day(4), { title: '<b>&' }), task('DD-4', null, { status: null })];
  const { title, body, banner } = buildDigest({ tasks, unread: 1, mcp: OK, since: NOW - 1, now: NOW });
  assert.equal(title, '<h2>Bugun 2 ta ish.<br>Bittasi kechikdi.</h2>');
  assert.equal(banner, 'ish-2-1');
  assert.match(body, /<mark>1 kun kechikdi<\/mark>/);
  assert.match(body, /<details><summary>Keyingi 2 ta ish<\/summary>/);
  assert.ok(body.includes('&lt;b&gt;&amp;'));
  assert.match(body, /<footer>Acme, 08:30 holatiga<\/footer>$/);
  balanced(title + body);
  assert.match(buildDigest({ tasks: [task('DD-3', day(4))], mcp: OK, now: NOW }).body, /<details open>/);
});

test('har bir rasm nomi uchun fayl bor, chegaradan ko\'pida matnli sarlavha', () => {
  const make = (late, now, later) => [...Array(late).fill({ due: day(-1) }), ...Array(now).fill({ due: day(0) }), ...Array(later).fill({ due: null })];
  const today = day(0);
  for (let a = 0; a <= 12; a++) for (let b = 0; b <= 12; b++) for (const c of [0, 1, 9, 10]) {
    const name = bannerOf(make(a, b, c), today);
    if (name) assert.ok(existsSync(new URL(`../app/public/banner/${name}.png`, import.meta.url)), name);
    else assert.ok(a + b > 9 || c > 9);
  }
  for (const name of ['start', 'begona']) assert.ok(existsSync(new URL(`../app/public/banner/${name}.png`, import.meta.url)));
});

test('rasm uch marta uriniladi, keyin matnli rich, oxiri oddiy HTML', async () => {
  const refuse = (times) => Array.from({ length: times }, () => Object.assign(new Error('x'), { code: 400 }));
  failures.sendRichMessage = refuse(2);
  await about();
  assert.match(calls.api.at(-1)[1].rich_message.html, /^<img src="https:.*start\.png/);
  failures.sendRichMessage = refuse(3);
  await about();
  assert.match(calls.api.at(-1)[1].rich_message.html, /^<h2>/);
  failures.sendRichMessage = refuse(4);
  await about();
  const [name, params] = calls.api.at(-1);
  assert.deepEqual([name, params.parse_mode, params.reply_markup.inline_keyboard[0][0].text], ['sendMessage', 'HTML', 'Dash']);
});

test('/start: egasiga Dash, begonaga "shaxsiy bot"', async () => {
  const guest = (extra) => message({ from: { id: 1 }, chat: { id: 1, type: 'private' }, ...extra });
  await guest({ text: 'salom' });
  await guest({ photo: [] });
  await guest({ text: '/start', chat: { id: -5, type: 'group' } });
  assert.equal(calls.tasks.length + calls.api.length, 0);
  await guest({ text: '/start' });
  await guest({ text: '/start x' });
  assert.deepEqual(calls.tasks.map(([name, input]) => [name, input]), [['guest', { chatId: 1 }]]);
  await (await import('../tgcloud/tasks/guest.js')).default({ chatId: 1 });
  const [, sent] = calls.api.at(-1);
  assert.equal(sent.chat_id, 1);
  assert.match(sent.rich_message.html, /banner\/begona\.png.*faqat egasi/);
  assert.equal(sent.reply_markup, undefined);
  assert.ok(!JSON.stringify(sent).includes(String(OWNER_ID)));
  calls.tasks.length = 0;
  await ask('/start');
  assert.equal(calls.tasks[0][0], 'about');
});

test('hisobotda Telegram: kim aytgani, savollar, eskirgan vaqt', () => {
  const tg = { id: 'tg:-1:5', kind: 'task', source: 'tg', key: null, title: 'Narxni yangila', asker: 'Bekzod', link: 'https://t.me/c/1/5', due: day(0), firstSeen: NOW, changedAt: NOW };
  const ask = { ...tg, kind: 'question', title: 'Qachon <b>?', link: 'javascript:"x' };
  const result = buildDigest({ tasks: [tg], questions: [ask], telegramAt: NOW - 32000, mcp: OK, now: NOW });
  assert.match(result.body, /<a href="https:\/\/t\.me\/c\/1\/5">Bekzod<\/a>/);
  assert.match(result.body, /Sizdan javob kutyapti.*Qachon &lt;b&gt;\?, Bekzod/);
  assert.ok(!result.body.includes('javascript'));
  assert.match(result.body, /Telegram 23\.12 23:36 holatiga/);
  assert.match(result.html, /Sizdan javob kutyapti/);
  assert.ok(!buildDigest({ tasks: [tg], telegramAt: NOW - 60, mcp: OK, now: NOW }).body.includes('Telegram '));
});
