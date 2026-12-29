import { kv, tasks } from 'sdk';
import { isOwner } from '../lib/owner.js';

// Egasi nima yozsa ham javob bitta: ish Dash'da. Begonaga faqat /start da "bu shaxsiy bot" deyiladi, boshqa gapiga jim.
export default async function (message) {
  const { from, chat, text } = message;
  if (chat.type !== 'private') return;
  if (isOwner(from)) return void await tasks.enqueue('about', {});
  // Ketma-ket bosilsa ham bitta javob
  if (/^\/start\b/.test(text ?? '') && await kv.add(`guest:${chat.id}`, 1, { ttl: 10 })) await tasks.enqueue('guest', { chatId: chat.id });
}
