import { db } from 'sdk';
import { and, desc, eq, gt, inArray, lt, notInArray, sql } from 'sdk/db';
import { chats, drafts, mentions, messages, tasks } from '../schema.js';

export const openTasks = () => db.select().from(tasks).where(eq(tasks.state, 'open')).all();
export const mcpTasks = () => db.select().from(tasks).where(eq(tasks.source, 'mcp')).all();

export async function applyMcp({ upserts, closedIds }, now) {
  for (const task of upserts) {
    const { id, ...rest } = task;
    await db.insert(tasks).values(task).onConflictDoUpdate({ target: tasks.id, set: rest }).run();
  }
  if (closedIds.length) {
    await db.update(tasks).set({ state: 'done', changedAt: now }).where(inArray(tasks.id, closedIds)).run();
  }
}

/** Avval ko'rilgan xabar qayta kelsa hech narsa o'zgarmaydi: yopilgan task qayta ochilmaydi. @returns yangi tasklar soni, savollarsiz */
export async function saveFound({ tasks: rows, mentions: notes, closed }, now) {
  if (notes.length) {
    const fresh = await db.insert(mentions).values(notes).onConflictDoNothing({ target: mentions.id }).returning();
    const again = fresh.map((note) => note.taskId);
    if (again.length) await db.update(tasks).set({ changedAt: now }).where(and(inArray(tasks.id, again), eq(tasks.source, 'tg'))).run();
  }
  if (closed.length) {
    await db.update(tasks).set({ state: 'done', changedAt: now }).where(and(inArray(tasks.id, closed), eq(tasks.state, 'open'))).run();
  }
  if (!rows.length) return 0;
  return (await db.insert(tasks).values(rows).onConflictDoNothing({ target: tasks.id }).returning()).filter((task) => task.kind === 'task').length;
}

/** Faqat Telegram taski: MCP'nikini bot o'zgartirmaydi */
export async function setTaskState(id, state, now) {
  const done = await db.update(tasks).set({ state, changedAt: now }).where(and(eq(tasks.id, id), eq(tasks.source, 'tg'))).returning();
  return done.length > 0;
}

export const mentionsOf = (ids) => (ids.length ? db.select().from(mentions).where(inArray(mentions.taskId, ids)).orderBy(desc(mentions.at)).limit(100).all() : []);

// Chatlar

export const allChats = () => db.select().from(chats).orderBy(desc(chats.lastAt)).all();
export const enabledChats = () => db.select().from(chats).where(eq(chats.enabled, true)).all();
export const setChat = async (id, enabled) =>
  (await db.update(chats).set({ enabled }).where(and(eq(chats.id, id), eq(chats.via, 'account'))).returning()).length > 0;

/** Nomi va vaqti yangilanadi, egasi tanlagani (`enabled`) o'zgarmaydi */
export async function saveChats(rows) {
  if (!rows.length) return;
  await db.insert(chats).values(rows)
    .onConflictDoUpdate({ target: chats.id, set: { title: sql`excluded.title`, lastAt: sql`excluded.last_at` } }).run();
}
export const connectPrivate = (id, title, at) => db.insert(chats)
  .values({ id, title, kind: 'private', via: 'secretary', enabled: true, lastAt: at })
  .onConflictDoUpdate({ target: chats.id, set: { title, enabled: true, lastAt: at } }).run();
/** Uzilgach saqlangan shaxsiy xabarlar ham tahlilga bormaydi */
export async function disconnectPrivate() {
  await db.update(chats).set({ enabled: false }).where(eq(chats.via, 'secretary')).run();
  await db.delete(messages).where(gt(messages.seq, 0)).run();
}

// Secretary Mode xabarlari

export const messagesAfter = (seq) => db.select().from(messages).where(gt(messages.seq, seq)).orderBy(messages.seq).limit(100).all();
export const saveMessage = (row) => db.insert(messages).values(row).onConflictDoUpdate({ target: messages.id, set: { text: row.text } }).run();
export const dropMessages = (ids) => db.delete(messages).where(inArray(messages.id, ids)).run();

// Qoralamalar

export const draftOf = (id) => db.select().from(drafts).where(eq(drafts.id, id)).get();
export const addDraft = (row) => db.insert(drafts).values(row).run();
export const draftsIn = (statuses) => db.select().from(drafts).where(inArray(drafts.status, statuses)).orderBy(desc(drafts.createdAt)).all();
export const setNotice = (id, noticeId) => db.update(drafts).set({ noticeId }).where(eq(drafts.id, id)).run();

/** Holat faqat kutilganidan o'tadi: ikki marta bosilgan tugma ikkinchi marta ishlamaydi. @returns o'tgan qator yoki null */
export async function moveDraft(id, from, set, now) {
  const done = await db.update(drafts).set({ ...set, updatedAt: now }).where(and(eq(drafts.id, id), inArray(drafts.status, from))).returning();
  return done[0] ?? null;
}

export async function cleanup(now) {
  const old = now - 7 * 86400;
  await db.delete(messages).where(lt(messages.at, old)).run();
  await db.delete(drafts).where(and(inArray(drafts.status, ['sent', 'cancelled']), lt(drafts.updatedAt, old))).run();
}

/** Egasi chiqib ketgan guruhlar ro'yxatdan tushadi */
export const dropChatsExcept = (ids) => db.delete(chats).where(and(eq(chats.via, 'account'), notInArray(chats.id, ids))).run();
