import { withBanner } from '../lib/banner.js';
import { APP_URL, OWNER_ID } from '../lib/config.js';
import { sendRich } from '../lib/rich.js';
import { dashButton } from '../lib/send-digest.js';

const ABOUT = "Hammasi Dash ichida. Xabar yuborishni kompyuterdagi Claude'ga aytasiz.";

// /start javobi. Handler'da emas: rasm ilk marta 3 soniyagacha yuklanadi, handler esa 3 soniyada to'xtatiladi
export default async function () {
  await sendRich({
    chat_id: OWNER_ID,
    rich: withBanner(APP_URL, 'start', '<h2>Ertalab 08:30 da<br>ishlaringiz tayyor.</h2>', `<p>${ABOUT}</p>`),
    plain: `<b>Ertalab 08:30 da ishlaringiz tayyor.</b>\n\n${ABOUT}`,
    reply_markup: { inline_keyboard: [[dashButton]] },
  });
}
