// Xabarlar sahifasi: ketayotgan xabarlar va daily report
import { EndpointError, kv, tasks } from 'sdk';
import { OWNER } from './flow.js';
import { plainHtml } from './html.js';
import { addDraft, draftOf, draftsIn, moveDraft } from './store.js';
import { wake } from './wake.js';

const DAY = 86400;
const OPEN = ['requested', 'ready', 'choose', 'approved', 'sending', 'failed', 'sent'];

export async function readBoard(now) {
  const drafts = await draftsIn(OPEN);
  return {
    drafts: drafts.filter((row) => row.status !== 'sent' || now - row.updatedAt < DAY)
      .map(({ id, kind, request, target, targetTitle, choices, text, sendAt, status, error, createdAt }) => ({
        id, kind, targetTitle, choices: choices?.map((item) => item.title) ?? null, sendAt, status, error, at: createdAt,
        text: (status === 'sent' && target?.format ? plainHtml(text) : text) || null,
        request: request || (target?.files?.length ? `${target.files.length} ta ${/\.(pdf|zip|md)$/i.test(target.files[0]) ? 'fayl' : 'rasm'}` : ''),
      })),
  };
}

export const notify = (id) => tasks.enqueue('notice', { id });
const refuse = (text, code) => { throw new EndpointError(text, { code }); };
const newId = (letter) => `${letter}${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`;

export async function askReport(problems, now) {
  const busy = (await draftsIn(['requested'])).some((row) => row.kind === 'report');
  if (busy) refuse('Report allaqachon tayyorlanyapti.', 'BUSY');
  await addDraft({ id: newId('r'), kind: 'report', request: problems, status: 'requested', createdAt: now, updatedAt: now });
  await wake();
}

/** Egasining amali. Holat mos kelmasa (ikki marta bosildi, allaqachon ketdi) tushunarli xato. */
export async function actDraft(id, action, { text, choice }, now) {
  const from = OWNER[action];
  const row = from && await draftOf(id);
  if (!row) refuse("Bu xabar endi yo'q.", 'GONE');
  let set;
  let failure = null;
  if (action === 'approve') {
    const late = row.sendAt && row.sendAt < now;
    if (late) failure = "Aytilgan vaqt o'tib ketgan. Yana bossangiz, hozir ketadi.";
    set = late ? { status: 'ready', sendAt: null, error: null } : { status: 'approved', error: null };
  } else if (action === 'edit') {
    if (!text) refuse("Matn bo'sh.", 'EMPTY');
    set = { status: 'ready', text, error: null };
  } else if (action === 'pick') {
    const target = row.choices?.[choice];
    if (!target) refuse('Bunday tanlov yo\'q.', 'GONE');
    set = { status: 'ready', target, targetTitle: target.title, choices: null };
  } else if (action === 'retry') {
    const whole = row.target && (row.text || row.target.files?.length);
    // Matnini Claude'ga tuzdirish faqat report'da qolgan
    if (!whole && row.kind !== 'report') refuse("Bu xabarni endi Claude'da aytib yuboring.", 'GONE');
    set = { status: whole ? 'ready' : 'requested', error: null };
  } else set = { status: 'cancelled' };
  if (!await moveDraft(id, from, set, now)) refuse('Kech qoldi: bu xabarning holati o\'zgargan.', 'MOVED');
  // Report topigi tasdiqlangandagina eslab qolinadi; bekor qilinsa, keyingi safar yana so'raladi
  if (row.kind === 'report' && set.status === 'approved') await kv.set('cfg:report_target', row.target);
  if (row.kind === 'report' && set.status === 'cancelled' && row.status === 'ready') await kv.delete('cfg:report_target');
  if (row.noticeId) await notify(id);
  if (set.status === 'approved' || set.status === 'requested') await wake();
  if (failure) refuse(failure, 'LATE');
}
