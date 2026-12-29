// Botdagi xabarlar: tasdiq so'raydigan qoralama. `sdk` ishlatilmaydi.
import { clip, escapeHtml } from './html.js';
import { whenLabel } from './time.js';

const long = (text, max) => escapeHtml(String(text ?? '').slice(0, max)).replace(/\n/g, '<br>');
const button = (text, data, style) => ({ text, callback_data: data, ...(style && { style }) });

/** @returns {{ html: string, buttons: object[][] } | null} null: bu holatda xabar kerak emas */
export function draftNotice(row, now) {
  const title = row.kind === 'report' ? 'Daily report' : 'Xabar';
  const who = clip(row.targetTitle ?? '', 80);
  const body = row.text ? `<blockquote>${long(row.text, 3000)}</blockquote>` : '';
  const alarm = row.error ? `<p>${clip(row.error, 300)}</p>` : '';
  const cancel = button('Bekor', `d:cancel:${row.id}`);
  switch (row.status) {
    case 'ready': return {
      html: `<h4>${title}: ${who}</h4>${body}${alarm}<footer>Tasdiqlasangiz ${whenLabel(row.sendAt, now)} ketadi</footer>`,
      buttons: [[button('Yubor', `d:approve:${row.id}`, 'success'), cancel]],
    };
    case 'choose': return {
      html: `<h4>${title} kimga?</h4>${body}`,
      buttons: [...(row.choices ?? []).map((item, n) => [button(String(item.title).slice(0, 60), `d:pick:${row.id}:${n}`)]), [cancel]],
    };
    case 'approved': return { html: `<h4>${title}: ${who}</h4>${body}<footer>Yuborilyapti. Kompyuter yoqiq bo'lsa darhol, bo'lmasa yonganda yuboriladi</footer>`, buttons: [[cancel]] };
    case 'sent': return { html: `${row.kind === 'report' ? `<h4>${title}: ${who}</h4>` : ''}${body}<footer>${row.sendAt ? `Rejalandi, ${whenLabel(row.sendAt, now)} ketadi` : 'Yuborildi'}</footer>`, buttons: [] };
    case 'failed': return { html: `<h4>${title} ketmadi</h4>${alarm}${body}`, buttons: [[button('Qayta urin', `d:retry:${row.id}`), cancel]] };
    case 'cancelled': return { html: `<h4>${title} bekor qilindi</h4>`, buttons: [] };
    default: return null;
  }
}
