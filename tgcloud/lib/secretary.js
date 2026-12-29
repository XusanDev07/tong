// Telegram'ning "Chatbotlar" bo'limi: egasi o'zi tanlagan shaxsiy chatlar
import { api, kv } from 'sdk';
import { isOwner } from './owner.js';
import { connectPrivate, saveMessage } from './store.js';

const KEY = 'biz:connection';
const MEDIA = { voice: 'ovozli xabar', video_note: 'video xabar', photo: 'rasm', video: 'video', sticker: 'stiker', document: 'fayl' };

export const rememberConnection = (id) => kv.set(KEY, id);
export const forgetConnection = () => kv.delete(KEY);

/** Begona odam ham botni o'z akkauntiga ulashi mumkin: faqat egasining ulanishi qabul qilinadi */
export async function isOurs(id) {
  if (!id) return false;
  if (await kv.get(KEY) === id) return true;
  const connection = await api.getBusinessConnection({ business_connection_id: id }).catch(() => null);
  if (!connection?.is_enabled || !isOwner(connection.user)) return false;
  await rememberConnection(id);
  return true;
}

export function textOf(message) {
  const kind = Object.keys(MEDIA).find((name) => message[name]);
  return [kind && `[${MEDIA[kind]}]`, message.text ?? message.caption].filter(Boolean).join(' ').slice(0, 4000);
}

export async function saveSecretary(message) {
  const text = textOf(message);
  if (!text || message.sender_business_bot || message.chat.type !== 'private' || !await isOurs(message.business_connection_id)) return;
  const chatId = String(message.chat.id);
  const title = [message.chat.first_name, message.chat.last_name].filter(Boolean).join(' ') || message.chat.username || 'Shaxsiy chat';
  await connectPrivate(chatId, title.slice(0, 120), message.date);
  await saveMessage({
    id: `${chatId}:${message.message_id}`, chatId, sender: isOwner(message.from) ? null : title.slice(0, 80), outgoing: isOwner(message.from),
    replyTo: message.reply_to_message?.message_id ?? null, text, at: message.date,
  });
}
