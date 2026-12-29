import { EndpointError, kv } from 'sdk';
import { requireOwner } from '../lib/guard.js';
import { allChats, setChat } from '../lib/store.js';
import { wake } from '../lib/wake.js';

// {} ro'yxat; { set: id, on } yoqish yoki o'chirish. Shaxsiy chatlar Telegram sozlamalarida tanlanadi.
export default async function (input, ctx) {
  requireOwner(ctx);
  if (input.set) {
    if (!await setChat(String(input.set), Boolean(input.on))) throw new EndpointError("Bu chat endi yo'q.", { code: 'GONE' });
    await wake();
  }
  const rows = await allChats();
  const view = ({ id, title, enabled }) => ({ id, title, on: enabled });
  return {
    groups: rows.filter((row) => row.kind === 'group').map((group) => ({ ...view(group), topics: rows.filter((row) => row.parent === group.id).map(view) })),
    people: rows.filter((row) => row.via === 'secretary' && row.enabled).map(view),
    agentAt: await kv.get('agent:seen'),
  };
}
