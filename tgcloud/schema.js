import { boolean, index, integer, json, table, text } from 'sdk/db';

// Vaqtlar unix soniyada, `due` esa 'YYYY-MM-DD'. Ustunlar ma'nosi: spec §11.
export const tasks = table('tasks', {
  id: text('id').primaryKey(),
  kind: text('kind').notNull().default('task'),
  source: text('source').notNull(),
  project: text('project'),
  key: text('key'),
  title: text('title').notNull(),
  asker: text('asker'),
  due: text('due'),
  status: text('status'),
  prevStatus: text('prev_status'),
  category: text('category'),
  priority: text('priority'),
  link: text('link'),
  snippet: text('snippet'),
  state: text('state').notNull().default('open'),
  firstSeen: integer('first_seen').notNull(),
  changedAt: integer('changed_at').notNull(),
}, (t) => ({
  stateIdx: index('idx_tasks_state').on(t.state, t.source),
}));

// Mavjud taskka tegishli xabarlar: alohida task ochilmaydi
export const mentions = table('mentions', {
  id: text('id').primaryKey(),
  taskId: text('task_id').notNull(),
  asker: text('asker'),
  snippet: text('snippet'),
  link: text('link'),
  at: integer('at').notNull(),
}, (t) => ({
  taskIdx: index('idx_mentions_task').on(t.taskId),
}));

// id: '<chat>' yoki '<chat>:<topik>'. Yoqilmagani hech qachon o'qilmaydi
export const chats = table('chats', {
  id: text('id').primaryKey(),
  parent: text('parent'),
  title: text('title').notNull(),
  kind: text('kind').notNull(),
  via: text('via').notNull(),
  enabled: boolean('enabled').notNull().default(false),
  lastAt: integer('last_at').notNull().default(0),
});

// Faqat Secretary Mode'dagi shaxsiy chatlar, 7 kun turadi
export const messages = table('messages', {
  seq: integer('seq').primaryKey({ autoIncrement: true }),
  id: text('id').unique().notNull(),
  chatId: text('chat_id').notNull(),
  sender: text('sender'),
  outgoing: boolean('outgoing').notNull().default(false),
  replyTo: integer('reply_to'),
  text: text('text').notNull(),
  at: integer('at').notNull(),
}, (t) => ({
  atIdx: index('idx_messages_at').on(t.at),
}));

// Holatlar: lib/flow.js. `approved`: ketishi mumkin
export const drafts = table('drafts', {
  id: text('id').primaryKey(),
  kind: text('kind').notNull(),
  request: text('request').notNull(),
  target: json('target'),
  targetTitle: text('target_title'),
  choices: json('choices'),
  text: text('text'),
  sendAt: integer('send_at'),
  status: text('status').notNull(),
  error: text('error'),
  noticeId: integer('notice_id'),
  createdAt: integer('created_at').notNull(),
  updatedAt: integer('updated_at').notNull(),
}, (t) => ({
  statusIdx: index('idx_drafts_status').on(t.status),
}));
