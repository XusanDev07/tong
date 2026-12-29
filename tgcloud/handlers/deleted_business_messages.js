import { isOurs } from '../lib/secretary.js';
import { dropMessages } from '../lib/store.js';

export default async function (update) {
  if (!await isOurs(update.business_connection_id)) return;
  await dropMessages(update.message_ids.map((id) => `${update.chat.id}:${id}`));
}
