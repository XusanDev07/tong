// Qoralama holatining o'tishlari. Kim nimani qila olishi shu yerda. `sdk` ishlatilmaydi.
// `approved` ni faqat egasi qo'yadi. Istisno: u Claude'da aytgan xabar aniq odamga tasdiqsiz ketadi (agentPush, newDraft).
export const AGENT = { requested: ['ready', 'choose', 'failed'], approved: ['sending', 'ready'], sending: ['sent', 'failed'] };
export const OWNER = {
  approve: ['ready'], pick: ['choose'], edit: ['ready', 'approved'], retry: ['failed'],
  cancel: ['requested', 'ready', 'choose', 'approved', 'failed', 'sent'],
};
export const agentMay = (from, to) => Boolean(AGENT[from]?.includes(to));
export const agentMaySend = (kind, row) => kind === 'message' && Boolean(row.target?.id && (row.text || row.target.files?.length));

const FIELDS = ['status', 'target', 'targetTitle', 'choices', 'text', 'sendAt', 'error'];
export const agentFields = (row) => Object.fromEntries(FIELDS.filter((name) => row[name] !== undefined).map((name) => [name, row[name]]));
