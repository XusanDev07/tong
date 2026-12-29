import { countsOf } from './day.js';

// Xabar tepasidagi rasm: ilovadagi rangli maydon va kun gapi. Fayllar app/public/banner/ da, scripts/banners.py chizadi.
// Telegram rasmni manzili bo'yicha eslab qoladi: ko'rinish o'zgarsa VERSION oshiriladi.
export const VERSION = 1;
export const MOST = 9;

/** Shu kun uchun rasm nomi, chizilmagan son bo'lsa null (xabarda matnli sarlavha chiqadi). */
export function bannerOf(tasks, today) {
  const { late, now, later } = countsOf(tasks, today);
  if (now > MOST || (!now && later > MOST)) return null;
  if (now) return `ish-${now}-${late}`;
  return later ? `keyin-${later}` : 'bosh';
}

/**
 * `sendRich` uchun variantlar. Telegram yangi rasmni ilk marta 2-3 soniyada yuklaydi va ulgurmasa 400 beradi,
 * keyin eslab qoladi: shuning uchun uch marta uriniladi, oxirida rasmsiz sarlavha.
 */
export function withBanner(appUrl, name, title, body) {
  if (!name) return [title + body];
  const html = `<img src="${appUrl}banner/${name}.png?v=${VERSION}"/>${body}`;
  return [html, html, html, title + body];
}
