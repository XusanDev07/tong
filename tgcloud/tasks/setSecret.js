import { kv } from 'sdk';

const NAMES = ['mcp_token'];

export default async function ({ name, value }) {
  if (!NAMES.includes(name)) throw new Error(`Nomi noto'g'ri. Mumkin: ${NAMES.join(', ')}`);
  if (typeof value !== 'string' || !value) throw new Error("Qiymat bo'sh");
  await kv.set(`secret:${name}`, value);
  return { saved: name };
}
