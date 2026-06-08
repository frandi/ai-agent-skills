# google-docs-reader

A Claude Code skill that lets your AI agent **read and find Google Docs** — paste
a `docs.google.com` link (or name a doc) and the agent fetches its contents as
clean markdown, plain text, or structured JSON.

Reading Google Docs requires Google credentials, so there's a one-time setup
(creating an OAuth client in a Google Cloud project) before the per-user sign-in.
If you're an individual, you do both. If you're rolling this out to a group, one
person can do the setup once and share the resulting client file with everyone
else — see [`references/setup.md`](references/setup.md) for the full walkthrough.

## Use it (per person, once per machine)

> Prerequisite: Python with venv/pip — `sudo apt install -y python3-venv python3-pip`

1. **Install the skills** in Claude Code:
   ```
   /plugin marketplace add frandi/ai-agent-skills
   /plugin install ai-agent-skills@ai-agent-skills
   ```
2. **Place the OAuth client file** (from the setup step below) into
   `~/.config/google-docs-reader/`. The filename doesn't matter — the raw
   `client_secret_….json` from Google works as-is (no rename needed).
3. **Log in once** — in your own terminal:
   ```bash
   python3 ~/.claude/plugins/marketplaces/ai-agent-skills/skills/google-docs-reader/scripts/gdocs.py login
   ```
   A browser opens — approve with your Google account. (That path is where
   Claude Code clones the marketplace. The `$CLAUDE_PLUGIN_ROOT` shortcut you'll
   see elsewhere only resolves *inside* Claude Code, not in a plain shell.)

Then just talk to your agent: *"Read this Google Doc and summarize the decisions:
https://docs.google.com/document/d/…"* — the skill triggers automatically.

The helper script self-installs its Python dependencies on first run, so there's
nothing else to set up.

## Set up the OAuth client (one time)

1. Cloud Console → enable **Google Docs API** + **Google Drive API**.
2. OAuth consent screen → choose the **User type**:
   - **Internal** if everyone is in the same Google Workspace organization — no
     app verification, no test-user limit, tokens don't expire weekly.
   - **External** otherwise (personal/mixed Gmail) — add each person as a test
     user; tokens expire after 7 days unless you publish the app.
3. Credentials → **OAuth client ID → Desktop app** → download the JSON.
4. Use that JSON yourself, or distribute it to whoever will use the skill. No
   rename needed — the script auto-detects Google's `client_secret*.json` name.

Full step-by-step plus a service-account alternative (for unattended/headless
use) are in [`references/setup.md`](references/setup.md).

## What it can do

| Command | Purpose |
| --- | --- |
| `login` | One-time OAuth sign-in |
| `read <url-or-id> [--format md\|text\|json] [--include-comments]` | Read a doc |
| `search "<name>"` | Find docs by title |
| `recent [--max N]` | List recently modified docs |
| `metadata <url-or-id>` | Owner, timestamps, link, etc. |

Read-only scopes only — the skill cannot modify or delete documents.

## Layout

This skill is one of several bundled in the `ai-agent-skills` plugin; it lives
under `skills/google-docs-reader/` in that repo.

```
skills/google-docs-reader/
├── README.md                # ← you are here (skill-specific docs)
├── SKILL.md                 # the skill (triggers + workflow)
├── references/
│   └── setup.md             # credential setup + troubleshooting
└── scripts/
    ├── gdocs.py             # helper: read/search/recent/metadata/login
    └── requirements.txt
```

The plugin manifest (`.claude-plugin/plugin.json`) and marketplace catalog live
at the repo root, shared across all skills.

## Updating

Push changes and bump `version` in the plugin manifest
([`../../.claude-plugin/plugin.json`](../../.claude-plugin/plugin.json)). Users
pick up the update with `/plugin marketplace update ai-agent-skills`.

## Security notes

- `credentials.json` and `token.json` are **never** committed — they live in
  `~/.config/google-docs-reader/`. A Desktop-app OAuth client secret is a public
  client value, so sharing one client file among a group is acceptable; each
  person still authenticates as themselves and only sees docs they can access.
- The script requests **read-only** Docs/Drive scopes.
