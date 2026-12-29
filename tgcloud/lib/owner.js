import { OWNER_ID } from './config.js';

export function isOwner(user) {
  return OWNER_ID !== 0 && user?.id === OWNER_ID;
}
