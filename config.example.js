// Botning shaxsiy sozlamasi. Nusxa: cp config.example.js tgcloud/lib/config.js
// Kalit va tokenlar bu yerga EMAS: node scripts/set-secret.mjs mcp_token

// Egasining Telegram ID'si. 0 bo'lsa bot hech kimga javob bermaydi.
export const OWNER_ID = 0;
// `npx tgcloud push` chiqargan Mini App manzili
export const APP_URL = 'https://app<app_id>.tgcloud.ai/';
// `my_tasks` va `my_comments` toollari bor MCP server, va uning ekranda ko'rinadigan nomi
export const MCP_URL = 'https://example.com/mcp/';
export const MCP_NAME = 'Tasklar';
// Botning username'i, @ belgisisiz
export const BOT = 'my_bot';
