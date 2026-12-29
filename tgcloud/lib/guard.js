import { EndpointError } from 'sdk';
import { isOwner } from './owner.js';

export function requireOwner(ctx) {
  if (!isOwner(ctx.initData?.user)) throw new EndpointError("Ruxsat yo'q", { code: 'NOT_OWNER' });
}
