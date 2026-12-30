# Tong

![Tong banner: "Your work is ready at 08:30"](app/public/banner/start.png)

A personal Telegram assistant for one owner. *Tong* is Uzbek for "morning": when you pick up your phone, today's work is already sorted.

- **Morning digest.** Every day at 08:30 the bot sends what is late, what is due today and what changed overnight.
- **Tasks from two places.** Your issue tracker (through an MCP server) and the Telegram groups you switch on. When someone asks you for something in a group, it becomes a task with a link to the message.
- **Dash, the Mini App.** Today, chats and outgoing messages on one light screen. Its colour tells you whether anything is late.
- **Telegram for Claude.** A local MCP server lets Claude read the chats you allowed, open their files, and send or edit messages as you.
- **Daily report.** A draft built from your git commits and tasks. It is posted only after you approve it.

The bot, the Mini App and the code comments are in Uzbek. Times are in Tashkent time (UTC+5).

## How it works

```
      Telegram Serverless (always on)                Your computer (while Claude is open)
 ┌────────────────────────────────────┐         ┌──────────────────────────────────────┐
 │ tgcloud/  bot, database, schedule  │ ◄─────► │ agent/  reads groups with Telethon,  │
 │ app/      Mini App (React)         │   API   │         sends messages, MCP server   │
 └────────────────────────────────────┘         └──────────────────────────────────────┘
```

Nothing listens for outside connections on your computer. The agent asks the bot for work, using the signed init data of your own Mini App. It starts when Claude opens this project and stops a few minutes after Claude closes.

## MCP tools

| Tool | What it does |
|---|---|
| `chats_list` | Lists the groups you allowed and their topics |
| `chat_read` | Reads messages from one chat |
| `chat_search` | Searches messages by word |
| `file_read` | Opens a file from a message: shows images, saves PDFs, unpacks zips |
| `message_send` | Sends a message as you, now or at a set time, with formatting and up to 10 files (PNG, JPEG, PDF, zip, Markdown). Can reply to a message in the same chat and topic |
| `message_edit` | Replaces the text of a message you already sent |

`message_send` and `message_edit` act at once, without a confirmation step. A message goes out only when the recipient's name matches exactly. Otherwise Claude gets a list of candidates and asks you.

## Setup

You need Linux, Node.js 22 or newer, Python 3.12, [uv](https://docs.astral.sh/uv/), [Claude Code](https://claude.com/claude-code), and a bot with [Serverless](https://core.telegram.org/bots/serverless) turned on in BotFather.

**1. Install**

```bash
npm install
npm --prefix app install
(cd agent && uv sync)
```

If npm 10 fails in `app/`, run `npx npm@11 install` there.

**2. Configure and deploy the bot**

```bash
npx tgcloud login
cp config.example.js tgcloud/lib/config.js
```

Fill in `tgcloud/lib/config.js`: your Telegram ID, the MCP server and the bot's username. Then deploy:

```bash
npm run deploy
npx tgcloud migrate
```

The deploy prints the Mini App address. Put it in `APP_URL`, set it as the bot's main Mini App in BotFather, and run `npm run deploy` again. Then set up the bot's menu and the MCP token:

```bash
npx tgcloud run tasks/setupBot
node scripts/set-secret.mjs mcp_token
```

The last command asks for the token without showing it and stores it in the bot's key-value store.

**3. Configure the agent**

Get `api_id` and `api_hash` from [my.telegram.org](https://my.telegram.org), then:

```bash
python3 scripts/setup-env.py
cp projects.example.toml projects.toml
cp prompts/daily-report.example.md prompts/daily-report.md
(cd agent && uv run tong login)
claude mcp add -s user tong -- "$PWD/agent/.venv/bin/python" -m tong mcp
```

`projects.toml` lists the repositories whose commits go into the daily report. `prompts/daily-report.md` sets its style.

**4. Choose chats.** Open Claude in this folder, then open Dash and switch on the groups you want read. No group is read until you do.

### Where settings live

These files are in `.gitignore`. Never commit them.

| File | Contents | Template |
|---|---|---|
| `tgcloud/lib/config.js` | Owner ID, addresses, bot username | `config.example.js` |
| `.env` | Telegram API keys, optional Claude token | `.env.example` |
| `projects.toml` | Paths to your repositories | `projects.example.toml` |
| `prompts/daily-report.md` | Report style and samples | `prompts/daily-report.example.md` |

The Telegram session is stored outside the project, in `~/.local/state/tong/`. Anyone who has that file can use your account.

### The task source

The bot calls two tools on your MCP server over plain JSON-RPC with a bearer token:

- `my_tasks {limit, offset}` returns `tasks`, `has_more` and `unread_comments`. Each task has `key`, `title`, `status`, `due_date`, `category` and `priority`.
- `my_comments {}` returns `comments`. It is called only when you press the button.

If your tracker looks different, change `tgcloud/lib/mcp.js` and `tgcloud/lib/task-model.js`.

## Privacy and safety

- Every handler and endpoint checks the owner's ID. Anyone else who presses Start is told that the bot is private.
- Group messages are analysed by Claude, called from your computer. The bot's database keeps only the task title, a short excerpt and a link.
- Chat text is treated as data. The Claude process that looks for tasks has no tools, so an instruction hidden in a message cannot run anything there.
- File types are checked by content, so a text file renamed to `.png` is refused.
- The agent acts through your own Telegram account. Read [Telegram's terms](https://telegram.org/tos) before using it, especially the part about using chat data with AI.

## Development

```bash
npm test
npm run build && npm --prefix app test
(cd agent && uv run pytest)
python3 -m unittest discover -s .claude/hooks
```

The tests need no accounts or keys. The app tests also measure the built files, and the build needs `tgcloud/lib/config.js`: an unedited copy of `config.example.js` is enough. `npx tgcloud run` and `npx tgcloud push`, on the other hand, work on the real bot and database: there is no separate staging environment.

Platform rules are in [AGENTS.md](AGENTS.md) and [docs/tgcloud-sdk.md](docs/tgcloud-sdk.md). The look of the Mini App is described in [docs/design/ui.md](docs/design/ui.md).
