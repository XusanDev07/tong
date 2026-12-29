import { api } from 'sdk';

/**
 * Rich message (Bot API 10.1). `rich` variantlari tartib bilan sinaladi (rasmli, keyin rasmsiz), Telegram hammasini
 * rad etsa (400, 404) oddiy HTML ketadi: xabar yo'qolmaydi. Boshqa xatolar chaqiruvchiga qaytadi.
 */
export async function sendRich({ chat_id, rich, plain, ...rest }) {
  for (const html of [rich].flat()) {
    try {
      return await api.sendRichMessage({ chat_id, rich_message: { html, skip_entity_detection: true }, ...rest });
    } catch (error) {
      if (error.code !== 400 && error.code !== 404) throw error;
      console.error(`rich rad etildi: ${error.description ?? error.message}`);
    }
  }
  return api.sendMessage({ chat_id, text: plain, parse_mode: 'HTML', link_preview_options: { is_disabled: true }, ...rest });
}
