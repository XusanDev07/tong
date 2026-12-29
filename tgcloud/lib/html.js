export const escapeHtml = (text) => String(text ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Ketgan formatli xabar ro'yxatda tegsiz ko'rinadi */
export const plainHtml = (html) => html.replace(/<[^<>]*>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');

/** Avval qisqartiriladi, keyin qochiriladi: `&lt;` o'rtasidan kesilmasin */
export const clip = (text, max) => {
  const clean = String(text ?? '').replace(/\s+/g, ' ').trim();
  return escapeHtml(clean.length > max ? `${clean.slice(0, max - 1).trimEnd()}…` : clean);
};
