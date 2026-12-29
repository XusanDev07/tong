import { withBanner } from '../lib/banner.js';
import { APP_URL } from '../lib/config.js';
import { sendRich } from '../lib/rich.js';

const NOTE = 'Undan faqat egasi foydalana oladi.';
const ENGLISH = 'This is a private bot. Only its owner can use it.';

// Begona odam /start bosdi. Tugma va egasi haqida ma'lumot yo'q.
export default async function ({ chatId }) {
  try {
    await sendRich({
      chat_id: chatId,
      rich: withBanner(APP_URL, 'begona', '<h2>Bu shaxsiy bot.</h2>', `<p>${NOTE}</p><footer>${ENGLISH}</footer>`),
      plain: `<b>Bu shaxsiy bot.</b>\n${NOTE}\n\n${ENGLISH}`,
    });
  } catch (error) {
    if (error.code !== 403) throw error; // botni to'sib qo'ygan
  }
}
