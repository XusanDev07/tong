import { isOwner } from '../lib/owner.js';
import { forgetConnection, rememberConnection } from '../lib/secretary.js';
import { disconnectPrivate } from '../lib/store.js';

export default async function (connection) {
  if (!isOwner(connection.user)) return;
  if (connection.is_enabled) {
    await rememberConnection(connection.id);
  } else {
    await forgetConnection();
    await disconnectPrivate();
  }
}
