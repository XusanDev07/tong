import { api, kv } from 'sdk';
import { MCP_NAME, OWNER_ID } from '../lib/config.js';
import { clip } from '../lib/html.js';
import { callTool } from '../lib/mcp.js';
import { sendRich } from '../lib/rich.js';

const PER_MESSAGE = 5;

const author = (item) => clip(typeof item.author === 'string' ? item.author : item.author?.name ?? item.author?.full_name ?? '', 60);
const title = (item) => `${clip(item.task, 20)} ${clip(item.task_title, 80)}`;
const rich = (item) => `<h4>${title(item)}</h4><blockquote>${clip(item.body, 1000)}${author(item) && `<cite>${author(item)}</cite>`}</blockquote>`;
const plain = (item) => `<b>${title(item)}</b>\n${author(item) && `${author(item)}: `}${clip(item.body, 600)}`;

// MCP qaytargan kommentlar o'qilgan bo'lib qoladi: shuning uchun faqat tugma bosilganda, va hammasi yuboriladi
export default async function () {
  const rows = [];
  try {
    for (let page = 0; page < 5; page++) {
      const data = await callTool('my_comments', {});
      rows.push(...(data.comments ?? []));
      if (!data.has_more || !data.comments?.length) break;
    }
  } catch (error) {
    if (!rows.length) {
      const text = error.kind === 'auth' ? `${MCP_NAME} tokeni eskirgan.` : `${MCP_NAME} javob bermadi. Birozdan keyin yana bosing.`;
      await api.sendMessage({ chat_id: OWNER_ID, text });
      return;
    }
  }
  const last = await kv.get('mcp:last');
  if (last) await kv.set('mcp:last', { ...last, unread: 0 });

  if (!rows.length) {
    await api.sendMessage({ chat_id: OWNER_ID, text: "O'qilmagan komment yo'q." });
    return;
  }
  for (let at = 0; at < rows.length; at += PER_MESSAGE) {
    const part = rows.slice(at, at + PER_MESSAGE);
    await sendRich({ chat_id: OWNER_ID, rich: part.map(rich).join(''), plain: part.map(plain).join('\n\n') });
  }
}
