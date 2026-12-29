import { bannerOf } from './banner.js';
import { MCP_NAME } from './config.js';
import { headlineOf, moodOf, sortTasks } from './day.js';
import { clip, escapeHtml } from './html.js';
import { dueLabel, localDate, localTime } from './time.js';

const SHOWN = 10;
const CHANGES = 8;
const TITLE = 110;
const STATUS = 40;
const AGENT_OFF = 1800;

const name = (task) => `${task.key ? `${clip(task.key, 20)} ` : ''}${clip(task.title, TITLE)}`;

function stamp(unix, today) {
  const day = localDate(unix);
  return day === today ? localTime(unix) : `${day.split('-').reverse().slice(0, 2).join('.')} ${localTime(unix)}`;
}

function warning(mcp, today) {
  if (mcp.ok) return null;
  const since = mcp.okAt ? ` Ro'yxat ${stamp(mcp.okAt, today)} holatiga.` : ' Tasklar hali biror marta olinmagan.';
  return mcp.kind === 'auth'
    ? `${MCP_NAME} tokeni eskirgan.${since} Konsolda yangi token oling va kompyuterda kiriting: <code>node scripts/set-secret.mjs mcp_token</code>`
    : `${MCP_NAME} javob bermadi.${since}`;
}

const linked = (text, link) => (/^https:\/\/t\.me\//.test(link ?? '') ? `<a href="${escapeHtml(link).replace(/"/g, '&quot;')}">${text}</a>` : text);

// Kechikkani belgilanadi: ilovadagi marjon belgining xabardagi ko'rinishi
function table(tasks, today) {
  const rows = tasks.map((task) => {
    const label = dueLabel(task.due, today);
    const due = task.due && task.due < today ? `<mark>${label}</mark>` : task.due === today ? `<b>${label}</b>` : label;
    const from = task.key ? clip(task.key, STATUS) : task.asker && linked(clip(task.asker, STATUS), task.link);
    const about = [from, task.status && clip(task.status, STATUS)].filter(Boolean).join(', ');
    return `<tr><td><b>${clip(task.title, TITLE)}</b>${about ? `<br>${about}` : ''}</td><td align="right" valign="top">${due}</td></tr>`;
  });
  return `<table compact>${rows.join('')}</table>`;
}

function richBody({ tasks, questions, changes, unread, alarm, mcp, telegram, today }) {
  const now = tasks.filter((task) => task.due && task.due <= today);
  const later = tasks.filter((task) => !now.includes(task));
  const parts = [];
  if (alarm) parts.push(`<blockquote>${alarm}</blockquote>`);
  if (now.length) parts.push(table(now.slice(0, SHOWN), today));
  if (now.length > SHOWN) parts.push(`<p>va yana ${now.length - SHOWN} ta</p>`);
  if (later.length) {
    const rest = later.length > SHOWN ? `<p>va yana ${later.length - SHOWN} ta</p>` : '';
    // Bugunga ish bo'lmasa, keyingilari ochiq turadi: xabar bo'sh ko'rinmasin
    parts.push(`<details${now.length ? '' : ' open'}><summary>Keyingi ${later.length} ta ish</summary>${table(later.slice(0, SHOWN), today)}${rest}</details>`);
  }
  if (questions.length) {
    const rows = questions.slice(0, CHANGES).map((item) => `<li>${clip(item.title, TITLE)}${item.asker ? `, ${linked(clip(item.asker, STATUS), item.link)}` : ''}</li>`);
    const rest = questions.length > CHANGES ? `<li>va yana ${questions.length - CHANGES} ta</li>` : '';
    parts.push(`<h4>Sizdan javob kutyapti</h4><ul>${rows.join('')}${rest}</ul>`);
  }
  if (changes.length) {
    const rest = changes.length > CHANGES ? `<li>va yana ${changes.length - CHANGES} ta</li>` : '';
    parts.push(`<h4>Tunda o'zgardi</h4><ul>${changes.slice(0, CHANGES).map((text) => `<li>${text}</li>`).join('')}${rest}</ul>`);
  }
  if (unread > 0) parts.push(`<p>${unread} ta o'qilmagan komment bor.</p>`);
  const seen = [mcp.ok && mcp.okAt && `${MCP_NAME}, ${stamp(mcp.okAt, today)} holatiga`, telegram].filter(Boolean);
  if (seen.length) parts.push(`<footer>${seen.join('. ')}</footer>`);
  return parts.join('');
}

/**
 * tasks: ochiq tasklar; questions: javob kutayotgan savollar; telegramAt: agent oxirgi ko'ringan vaqt (chat yoqilmagan bo'lsa null); mcp: oxirgi o'qish holati; since: oldingi hisobot vaqti (birinchisida null).
 * @returns {{ headline: string, title: string, body: string, banner: string | null, html: string, mood: string }}
 *   banner: tepadagi rasm nomi, title: rasm bo'lmasa sarlavha, body: qolgani; html: rich ochilmasa ketadigan zaxira
 */
export function buildDigest({ tasks, questions = [], telegramAt = null, unread = 0, mcp, since = null, now }) {
  const today = localDate(now);
  const lines = headlineOf(tasks, today);
  const headline = lines.join(' ');
  const parts = [`<b>${headline}</b>`];
  const alarm = warning(mcp, today);
  if (alarm) parts.push(alarm);

  for (const task of sortTasks(tasks, today).slice(0, SHOWN)) {
    const about = [dueLabel(task.due, today), task.status && clip(task.status, STATUS)].filter(Boolean).join(', ');
    parts.push(`${name(task)}\n${about}`);
  }
  if (tasks.length > SHOWN) parts.push(`va yana ${tasks.length - SHOWN} ta`);

  if (questions.length) {
    const rest = questions.length > CHANGES ? [`va yana ${questions.length - CHANGES} ta`] : [];
    parts.push(['<b>Sizdan javob kutyapti</b>', ...questions.slice(0, CHANGES).map((item) => `${clip(item.title, TITLE)}${item.asker ? `, ${clip(item.asker, STATUS)}` : ''}`), ...rest].join('\n'));
  }
  let changes = [];
  if (since) {
    const fresh = tasks.filter((task) => task.firstSeen > since).map((task) => `Yangi: ${name(task)}`);
    const moved = tasks.filter((task) => task.firstSeen <= since && task.changedAt > since && task.prevStatus)
      .map((task) => `${clip(task.key ?? task.title, 40)}: ${clip(task.prevStatus, STATUS)} edi, endi ${clip(task.status ?? 'holatsiz', STATUS)}`);
    changes = [...moved, ...fresh];
    if (changes.length) {
      const rest = changes.length > CHANGES ? [`va yana ${changes.length - CHANGES} ta`] : [];
      parts.push(['<b>Tunda o\'zgardi</b>', ...changes.slice(0, CHANGES), ...rest].join('\n'));
    }
  }
  if (unread > 0) parts.push(`${unread} ta o'qilmagan komment bor.`);
  const telegram = telegramAt && now - telegramAt > AGENT_OFF ? `Telegram ${stamp(telegramAt, today)} holatiga` : null;
  if (telegram) parts.push(telegram);
  const body = richBody({ tasks: sortTasks(tasks, today), questions, changes, unread, alarm, mcp, telegram, today });
  return { headline, title: `<h2>${lines.join('<br>')}</h2>`, body, banner: bannerOf(tasks, today), html: parts.join('\n\n'), mood: moodOf(tasks, today) };
}
