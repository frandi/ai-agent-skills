# Google Docs API setup

Reading Google Docs needs Google credentials. There are two parts: a **one-time
OAuth client setup** in a Google Cloud project, and a **per-person sign-in**. If
you're an individual you do both yourself; if you're rolling this out to a group,
one person does the setup once and shares the client file with everyone else.

---

## Using the skill (per person, once per machine)

1. Make sure Python is available with venv/pip (one time, if prompted):
   ```bash
   sudo apt install -y python3-venv python3-pip
   ```
2. Get the OAuth client file (from the setup section below) and drop it into:
   ```
   ~/.config/google-docs-reader/
   ```
   The filename doesn't matter — the raw `client_secret_….json` Google produces
   works as-is, and so does `credentials.json` if it was renamed. (Advanced: you
   can instead point `GDOCS_OAUTH_CLIENT` at any path.)
3. Sign in — run this in your own terminal:
   ```bash
   python3 ~/.claude/plugins/marketplaces/ai-agent-skills/skills/google-docs-reader/scripts/gdocs.py login
   ```
   A browser opens — approve access with your Google account. Done.

After that, just ask your AI agent to read a Google Doc and it works.

> Why this path? Claude Code clones the marketplace to
> `~/.claude/plugins/marketplaces/<marketplace-name>/`, mirroring the repo. The
> `$CLAUDE_PLUGIN_ROOT` variable the skill uses internally is only set *inside*
> Claude Code's runtime, so it's empty in a normal shell — use the explicit path
> above when running `login` yourself.

> WSL note: the login uses a `localhost` callback, which Windows forwards to
> WSL automatically. If the browser doesn't open on its own, copy the printed
> URL into your Windows browser. The redirect completing at
> `http://localhost:PORT/...` is expected.

---

## Setting up the OAuth client (one time)

1. In the [Google Cloud Console](https://console.cloud.google.com/), pick or
   create a project.
2. **APIs & Services → Library**: enable **Google Docs API** and **Google Drive
   API**.
3. **APIs & Services → OAuth consent screen** → choose **User type**:
   - **Internal** — only available if the project belongs to a Google Workspace
     organization and everyone signing in is in that same org. Best experience:
     no app verification, no test-user limit, and tokens don't expire after 7
     days.
   - **External** — for personal Gmail or a mix of accounts. Works fine, but
     while the app is in "testing" you must add each user under **Test users**
     (up to 100), and refresh tokens expire every 7 days. Publishing the app
     removes those limits but, because Docs/Drive are sensitive scopes, may
     require Google's verification.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID →
   Application type: Desktop app**. Download the JSON.
5. Use that file yourself, or distribute it to whoever will use the skill
   (e.g. a shared drive or chat). Recipients can keep Google's original
   `client_secret_….json` filename — the script auto-detects it; no rename
   required. Desktop-app OAuth clients are **public clients**, so the "client
   secret" is not a true secret and sharing it among a known group is the
   standard, intended pattern. Each person still authenticates as themselves and
   only ever sees docs they personally have access to.

> Keep the client JSON out of the git repo. The plugin ships without it on
> purpose; it's distributed separately and stored in `~/.config/`.

---

## Alternative: service account (automation / no humans)

For unattended agents with no browser:

1. Enable the Docs + Drive APIs (as above).
2. **IAM & Admin → Service Accounts → Create service account**, create a **JSON
   key**, download it.
3. Point the script at it:
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
   ```
4. **Share each doc** (or a folder) with the service account's `client_email`
   from the key file — a service account only sees docs explicitly shared with
   it. (Within a Google Workspace organization you can instead configure
   domain-wide delegation.)

---

## Environment variables

| Variable | Purpose | Default |
| --- | --- | --- |
| `GDOCS_HOME` | Where creds/token/venv live | `~/.config/google-docs-reader` |
| `GDOCS_OAUTH_CLIENT` | OAuth client secrets path | auto-detected in `$GDOCS_HOME` (`credentials.json`, else `client_secret*.json`) |
| `GDOCS_OAUTH_TOKEN` | Cached OAuth token path | `$GDOCS_HOME/token.json` |
| `GOOGLE_APPLICATION_CREDENTIALS` | Service-account key path | — |

## Scopes (read-only — the skill cannot modify docs)

- `https://www.googleapis.com/auth/documents.readonly`
- `https://www.googleapis.com/auth/drive.readonly`

## Troubleshooting

- **`403: ... API has not been used in project`** — enable both Docs and Drive
  APIs, wait a minute, retry.
- **`404` on a doc you can open in the browser** — the authenticated account
  (or service account) isn't shared on that doc.
- **`access_denied` during consent (External app)** — add the Google account
  under **Test users** on the OAuth consent screen.
- **`invalid_grant` / expired token** — delete `~/.config/google-docs-reader/token.json`
  and run `login` again. (External "testing" apps expire tokens every 7 days.)
- **venv error on first run** — `sudo apt install -y python3-venv python3-pip`.
