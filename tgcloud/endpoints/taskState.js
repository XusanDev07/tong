import { EndpointError } from 'sdk';
import { MCP_NAME } from '../lib/config.js';
import { requireOwner } from '../lib/guard.js';
import { setTaskState } from '../lib/store.js';

// { id, state }: faqat Telegram taski. `open` qaytarish uchun
export default async function (input, ctx) {
  requireOwner(ctx);
  if (!['done', 'dismissed', 'open'].includes(input.state)) throw new EndpointError("Holat noto'g'ri.", { code: 'BAD_STATE' });
  if (!await setTaskState(String(input.id), input.state, Math.floor(Date.now() / 1000))) {
    throw new EndpointError(`${MCP_NAME} taski bu yerda yopilmaydi.`, { code: 'NOT_TELEGRAM' });
  }
  return {};
}
