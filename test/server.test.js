import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { calls, replies, reset, store } from './sdk-mock.js';
import { OWNER_ID } from '../tgcloud/lib/config.js';
import { fetchAllTasks } from '../tgcloud/lib/mcp.js';

const load = async (path) => (await import(`../tgcloud/${path}.js`)).default;
const [today, act, message, collect] = await Promise.all([
  'endpoints/today', 'endpoints/act', 'handlers/message', 'tasks/collectMcp',
].map(load));
const me = { initData: { user: { id: OWNER_ID } } };
const mcp = (data) => [200, { result: { content: [{ text: JSON.stringify(data) }] } }];
const row = (key) => ({ key, title: `T ${key}`, due_date: '2026-12-21', status: 'In Review', priority: 'urgent' });
const names = () => calls.api.map(([name]) => name);
beforeEach(reset);

test('begona hech bir endpointdan o\'tmaydi', async () => {
  for (const endpoint of [today, act]) {
    for (const ctx of [{ initData: { user: { id: 1 } } }, { initData: {} }, {}]) await assert.rejects(() => endpoint({}, ctx), /Ruxsat/);
  }
  await message({ from: { id: 1 }, chat: { id: 1, type: 'private' }, voice: { file_id: 'X' } });
  await message({ from: { id: OWNER_ID }, chat: { id: -5, type: 'group' }, text: 'salom' });
  assert.deepEqual([calls.api.length, calls.tasks.length, store.size], [0, 0, 0]);
});

test('MCP sahifalari birlashadi, yarim xato butun xato', async () => {
  store.set('secret:mcp_token', 'T');
  replies.push(mcp({ tasks: [row('DD-1')], has_more: true }), mcp({ tasks: [row('DD-2')], has_more: false, unread_comments: 2 }));
  const all = await fetchAllTasks();
  assert.deepEqual([all.tasks.length, all.unread], [2, 2]);
  assert.equal(calls.fetch[0][1].headers.Authorization, 'Bearer T');
  assert.equal(JSON.parse(calls.fetch[1][1].body).params.arguments.offset, 1);
  for (const [reply, kind] of [[[401, 'x'], 'auth'], [[502, '<html>'], 'http'], [[200, '<html>'], 'http'], [[200, { result: { isError: true } }], 'tool']]) {
    replies.push(mcp({ tasks: [row('DD-1')], has_more: true }), reply);
    await assert.rejects(fetchAllTasks, { kind });
  }
});

test('MCP yiqilsa eski tasklar va vaqti joyida qoladi', async () => {
  store.set('secret:mcp_token', 'T');
  replies.push(mcp({ tasks: [{ ...row('DD-6'), due_date: null }], has_more: false, unread_comments: 3 }));
  await collect();
  const { okAt } = store.get('mcp:last');
  replies.push([401, '']);
  await collect();
  const seen = await today({}, me);
  assert.deepEqual([seen.tasks[0].id, seen.mcp, seen.unread], ['mcp:DD-6', { at: okAt, error: 'auth' }, 3]);
});

test('today MCP\'ni kutmaydi va yangilashni bir marta navbatga qo\'yadi', async () => {
  assert.equal((await today({}, me)).mcp.error, 'auth');
  assert.equal(calls.tasks.length, 0);
  store.set('secret:mcp_token', 'T');
  assert.equal((await today({}, me)).refreshing, true);
  assert.equal((await today({}, me)).refreshing, false);
  assert.equal(calls.tasks.length, 1);
  assert.equal(calls.fetch.length, 0);
  assert.ok(!JSON.stringify(await today({}, me)).includes('"T"'));
});

const next = () => calls.tasks.at(-1)[1];
