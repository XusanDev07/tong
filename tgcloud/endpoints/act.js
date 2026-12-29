import { requireOwner } from '../lib/guard.js';
import { actDraft, askReport, readBoard } from '../lib/board.js';

const clean = (text) => String(text ?? '').trim().slice(0, 4000);

// Xabarlar sahifasidagi amallar. Doim yangi holatni qaytaradi.
// { report: muammolar } | { draft: id, do, text?, choice? }
export default async function (input, ctx) {
  requireOwner(ctx);
  const now = Math.floor(Date.now() / 1000);
  if (input.report !== undefined) await askReport(clean(input.report), now);
  else if (input.draft) await actDraft(input.draft, input.do, { text: clean(input.text), choice: input.choice }, now);
  return readBoard(now);
}
