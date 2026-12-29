import { api } from 'sdk';
import { APP_URL, OWNER_ID } from '../lib/config.js';

const COMMANDS = [{ command: 'start', description: 'Tong haqida' }];

// Botning buyruqlari va pastki tugmasi. { look: true } faqat hozirgisini ko'rsatadi
export default async function (input) {
  const scope = { type: 'chat', chat_id: OWNER_ID };
  if (input.look) {
    return {
      hammaga: await api.getMyCommands(), egasiga: await api.getMyCommands({ scope }),
      tugma: await api.getChatMenuButton({ chat_id: OWNER_ID }),
    };
  }
  // Begonada buyruq ham, ilova tugmasi ham yo'q
  await api.deleteMyCommands();
  await api.setChatMenuButton({ menu_button: { type: 'commands' } });
  await api.setMyCommands({ commands: COMMANDS, scope });
  await api.setChatMenuButton({ chat_id: OWNER_ID, menu_button: { type: 'web_app', text: 'Dash', web_app: { url: APP_URL } } });
  return { ready: true };
}
