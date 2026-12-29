import { api } from 'sdk';
import { OWNER_ID } from '../lib/config.js';
import { draftNotice } from '../lib/notice.js';
import { draftOf, setNotice } from '../lib/store.js';

// { id }: xabar bor bo'lsa joyida yangilanadi, bo'lmasa yangisi yuboriladi
export default async function ({ id }) {
  const row = await draftOf(id);
  const notice = row && draftNotice(row, Math.floor(Date.now() / 1000));
  // Ketgan xabar haqida yangi yozuv kelmaydi, faqat tugmali eskisi yopiladi
  if (!notice || (row.status === 'sent' && !row.noticeId)) return;
  const message = { chat_id: OWNER_ID, rich_message: { html: notice.html, skip_entity_detection: true }, reply_markup: { inline_keyboard: notice.buttons } };
  if (row.noticeId) {
    try {
      await api.editMessageText({ ...message, message_id: row.noticeId });
      return;
    } catch (error) {
      // O'zgarmagan yoki egasi o'chirib tashlagan: tugma kerak bo'lsa yangisi yuboriladi
      if (/not modified/i.test(error.description ?? '') || !notice.buttons.length) return;
    }
  }
  const quiet = row.request && row.status !== 'failed';
  const sent = await api.sendRichMessage({ ...message, ...(quiet && { disable_notification: true }) });
  await setNotice(id, sent.message_id);
}
