// Kalitni botning kv omboriga yozadi: node scripts/set-secret.mjs mcp_token
// CLI funksiyalari shu jarayon ichida chaqiriladi: qiymat argumentga ham, ekranga ham chiqmaydi.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { askPassword, closePrompts } from '../node_modules/@tgcloud/cli/src/utils/prompt.js';
import { resolveToken } from '../node_modules/@tgcloud/cli/src/core/credentials.js';
import { runFunction } from '../node_modules/@tgcloud/cli/src/api/endpoints.js';

process.chdir(fileURLToPath(new URL('..', import.meta.url)));
const name = process.argv[2];
if (name !== 'mcp_token' || process.argv.length > 3) {
  console.error('Ishlatish: node scripts/set-secret.mjs mcp_token');
  process.exit(1);
}
const token = await resolveToken();
const value = (await askPassword(`${name} (ko'rinmaydi): `))?.trim();
closePrompts();
if (!value) {
  console.error('Qiymat kiritilmadi.');
  process.exit(1);
}
const sources = { 'tasks/setSecret': await readFile('tgcloud/tasks/setSecret.js', 'utf8') };
try {
  await runFunction(token, 'tasks/setSecret', sources, { name, value }, {});
  console.log(`${name} saqlandi.`);
} catch (error) {
  console.error(`Saqlanmadi: ${error.status ?? ''} ${error.message}`.replaceAll(value, '***'));
  process.exit(1);
}
