#!/usr/bin/env python3
"""Read and find Google Docs via the Google Docs/Drive API.

Subcommands:
  login                              one-time OAuth sign-in (caches token)
  read <id-or-url> [--format md|text|json] [--include-comments]
  search <query> [--max N]
  recent [--max N]
  metadata <id-or-url>

Design notes for whoever maintains this:
  * The script self-bootstraps its Python dependencies into a managed venv at
    ~/.config/google-docs-reader/.venv on first run, then re-execs itself with
    that interpreter. This means a user only needs system python + venv
    available; they never manually `pip install` anything.
  * Credentials and the cached token live in ~/.config/google-docs-reader/ —
    OUTSIDE the plugin directory — so they survive plugin updates and never
    end up in the plugin cache or git.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

# Read-only scopes: we only ever read, never modify.
SCOPES = [
    "https://www.googleapis.com/auth/documents.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

DOC_ID_RE = re.compile(r"/document/d/([a-zA-Z0-9_-]+)")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


# --------------------------------------------------------------------------- #
# Stable, update-proof locations for secrets + the managed venv
# --------------------------------------------------------------------------- #

def config_dir():
    base = os.environ.get("GDOCS_HOME") or os.path.join(
        os.path.expanduser("~"), ".config", "google-docs-reader"
    )
    os.makedirs(base, exist_ok=True)
    return base


def client_path():
    """Locate the OAuth client file.

    Resolution order, so users can just drop in whatever Google handed
    them without renaming:
      1. GDOCS_OAUTH_CLIENT — explicit override.
      2. ~/.config/google-docs-reader/credentials.json — the documented name.
      3. The first client_secret*.json in that dir (Google's raw download name).
      4. Any other *.json there that isn't the cached token (last resort).
    Returns the documented default path if nothing exists yet, so error
    messages point the user at the right place to put the file.
    """
    env = os.environ.get("GDOCS_OAUTH_CLIENT")
    if env:
        return env

    cfg = config_dir()
    default = os.path.join(cfg, "credentials.json")
    if os.path.exists(default):
        return default

    candidates = sorted(glob.glob(os.path.join(cfg, "client_secret*.json")))
    if candidates:
        return candidates[0]

    tname = os.path.basename(token_path())
    others = sorted(
        f for f in glob.glob(os.path.join(cfg, "*.json"))
        if os.path.basename(f) != tname
    )
    if others:
        return others[0]

    return default


def token_path():
    env = os.environ.get("GDOCS_OAUTH_TOKEN")
    if env:
        return env
    return os.path.join(config_dir(), "token.json")


# --------------------------------------------------------------------------- #
# Dependency bootstrap — make `python gdocs.py ...` "just work"
# --------------------------------------------------------------------------- #

REQUIREMENTS = [
    "google-api-python-client",
    "google-auth",
    "google-auth-oauthlib",
]


def _deps_present():
    try:
        import google.auth  # noqa: F401
        from googleapiclient.discovery import build  # noqa: F401
        import google_auth_oauthlib  # noqa: F401
        return True
    except ImportError:
        return False


def _venv_python(venv_dir):
    if os.name == "nt":
        return os.path.join(venv_dir, "Scripts", "python.exe")
    return os.path.join(venv_dir, "bin", "python")


def ensure_deps():
    """Guarantee the Google client libs are importable, bootstrapping if not.

    Flow: if deps are already importable, return. Otherwise re-exec inside a
    managed venv (creating + populating it the first time). A guard env var
    prevents an infinite re-exec loop.
    """
    if _deps_present():
        return
    if os.environ.get("GDOCS_BOOTSTRAPPED") == "1":
        # We already re-execed once and deps still missing — surface clearly.
        die(
            "Could not load the Google client libraries even after setup.\n"
            "Try installing manually:\n"
            f"  pip install {' '.join(REQUIREMENTS)}"
        )

    venv_dir = os.path.join(config_dir(), ".venv")
    vpy = _venv_python(venv_dir)

    if not os.path.exists(vpy):
        print("First-time setup: creating an isolated environment…",
              file=sys.stderr)
        rc = subprocess.run(
            [sys.executable, "-m", "venv", venv_dir]
        ).returncode
        if rc != 0 or not os.path.exists(vpy):
            die(
                "Python's venv module isn't available. Install it once:\n"
                "  sudo apt install -y python3-venv python3-pip\n"
                "(Debian/Ubuntu) then re-run this command."
            )
        print("Installing dependencies (one time)…", file=sys.stderr)
        rc = subprocess.run(
            [vpy, "-m", "pip", "install", "-q", "--upgrade", "pip"]
        ).returncode
        rc = subprocess.run(
            [vpy, "-m", "pip", "install", "-q", *REQUIREMENTS]
        ).returncode
        if rc != 0:
            die("Failed to install dependencies. See the pip output above.")

    # Re-exec this script with the venv's interpreter.
    env = dict(os.environ, GDOCS_BOOTSTRAPPED="1")
    os.execve(vpy, [vpy, os.path.abspath(__file__), *sys.argv[1:]], env)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def extract_doc_id(value):
    """Accept a raw doc ID or any Google Docs URL and return the ID."""
    m = DOC_ID_RE.search(value)
    if m:
        return m.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", value):
        return value
    die(f"Could not parse a Google Doc ID from: {value!r}")


def auth_help():
    return (
        "No Google credentials available.\n\n"
        "Drop an OAuth client file into this directory (any name works — "
        "`credentials.json` or Google's raw `client_secret*.json`):\n"
        f"  {config_dir()}\n"
        "then run:  gdocs.py login\n\n"
        "Admins / other setups: a service account works too —\n"
        "  export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json\n"
        "and share each doc with the service account's client_email.\n\n"
        "See references/setup.md for full instructions."
    )


def get_credentials():
    """Auto-detect credentials.

    Order: service account (GOOGLE_APPLICATION_CREDENTIALS) → OAuth user
    (client file + cached token) → Application Default Credentials.
    """
    sa_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if sa_path and os.path.exists(sa_path):
        from google.oauth2 import service_account

        return service_account.Credentials.from_service_account_file(
            sa_path, scopes=SCOPES
        )

    cpath = client_path()
    tpath = token_path()
    if os.path.exists(tpath) or os.path.exists(cpath):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        creds = None
        if os.path.exists(tpath):
            creds = Credentials.from_authorized_user_file(tpath, SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            elif os.path.exists(cpath):
                flow = InstalledAppFlow.from_client_secrets_file(cpath, SCOPES)
                creds = flow.run_local_server(port=0)
            else:
                die(auth_help())
            with open(tpath, "w") as f:
                f.write(creds.to_json())
        return creds

    try:
        import google.auth

        creds, _ = google.auth.default(scopes=SCOPES)
        return creds
    except Exception:
        die(auth_help())


def build_services(creds):
    from googleapiclient.discovery import build

    docs = build("docs", "v1", credentials=creds, cache_discovery=False)
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    return docs, drive


# --------------------------------------------------------------------------- #
# Docs JSON -> markdown / text conversion
# --------------------------------------------------------------------------- #

HEADING_PREFIX = {
    "TITLE": "# ",
    "SUBTITLE": "## ",
    "HEADING_1": "# ",
    "HEADING_2": "## ",
    "HEADING_3": "### ",
    "HEADING_4": "#### ",
    "HEADING_5": "##### ",
    "HEADING_6": "###### ",
}


def _run_text(element, fmt):
    tr = element.get("textRun")
    if not tr:
        if "inlineObjectElement" in element:
            return "[image]" if fmt == "md" else ""
        return ""
    text = tr.get("content", "")
    if fmt != "md":
        return text
    style = tr.get("textStyle", {})
    link = style.get("link", {}).get("url")
    stripped = text.rstrip("\n")
    trailing = text[len(stripped):]
    if not stripped:
        return text
    if style.get("bold"):
        stripped = f"**{stripped}**"
    if style.get("italic"):
        stripped = f"*{stripped}*"
    if link:
        stripped = f"[{stripped}]({link})"
    return stripped + trailing


def _paragraph(el, fmt, list_info):
    """Return (kind, text) where kind is 'list', 'heading', or 'para'."""
    para = el["paragraph"]
    parts = [_run_text(e, fmt) for e in para.get("elements", [])]
    text = "".join(parts)
    style = para.get("paragraphStyle", {})
    named = style.get("namedStyleType", "NORMAL_TEXT")

    if fmt == "text":
        return "para", text

    bullet = para.get("bullet")
    if bullet is not None:
        list_id = bullet.get("listId")
        nesting = bullet.get("nestingLevel", 0)
        indent = "  " * nesting
        glyph = list_info.get(list_id, {}).get(nesting, "-")
        return "list", f"{indent}{glyph} {text.strip()}"
    prefix = HEADING_PREFIX.get(named, "")
    if prefix and text.strip():
        return "heading", prefix + text.strip()
    return "para", text.strip()


def _ordered_lists(document):
    """Map listId -> {nestingLevel: glyph} so ordered lists render as '1.'."""
    info = {}
    for list_id, lst in document.get("lists", {}).items():
        levels = {}
        props = lst.get("listProperties", {}).get("nestingLevels", [])
        for i, lvl in enumerate(props):
            glyph_type = lvl.get("glyphType", "")
            if glyph_type and glyph_type != "GLYPH_TYPE_UNSPECIFIED":
                levels[i] = "1."
            else:
                levels[i] = "-"
        info[list_id] = levels
    return info


def _table(el, fmt):
    rows_out = []
    table = el["table"]
    for r, row in enumerate(table.get("tableRows", [])):
        cells = []
        for cell in row.get("tableCells", []):
            cell_text = []
            for content in cell.get("content", []):
                if "paragraph" in content:
                    cell_text.append(
                        "".join(
                            _run_text(e, "text")
                            for e in content["paragraph"].get("elements", [])
                        ).strip()
                    )
            cells.append(" ".join(t for t in cell_text if t))
        if fmt == "md":
            rows_out.append("| " + " | ".join(cells) + " |")
            if r == 0:
                rows_out.append("| " + " | ".join("---" for _ in cells) + " |")
        else:
            rows_out.append("\t".join(cells))
    return "\n".join(rows_out) + "\n"


def document_to_text(document, fmt):
    list_info = _ordered_lists(document) if fmt == "md" else {}

    if fmt == "text":
        out = []
        for el in document.get("body", {}).get("content", []):
            if "paragraph" in el:
                out.append(_paragraph(el, fmt, list_info)[1])
            elif "table" in el:
                out.append(_table(el, fmt))
        text = "".join(out)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip() + "\n"

    blocks = []  # (kind, text)
    for el in document.get("body", {}).get("content", []):
        if "paragraph" in el:
            kind, txt = _paragraph(el, fmt, list_info)
            if txt.strip() == "" and kind == "para":
                continue
            blocks.append((kind, txt))
        elif "table" in el:
            blocks.append(("table", _table(el, fmt).rstrip("\n")))

    lines = []
    for i, (kind, txt) in enumerate(blocks):
        if i > 0 and not (kind == "list" and blocks[i - 1][0] == "list"):
            lines.append("")
        lines.append(txt)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def fetch_comments(drive, doc_id):
    comments = []
    try:
        resp = (
            drive.comments()
            .list(
                fileId=doc_id,
                fields="comments(content,author,resolved,replies)",
                pageSize=100,
            )
            .execute()
        )
        for c in resp.get("comments", []):
            comments.append(
                {
                    "author": c.get("author", {}).get("displayName"),
                    "content": c.get("content"),
                    "resolved": c.get("resolved", False),
                    "replies": [r.get("content") for r in c.get("replies", [])],
                }
            )
    except Exception as e:
        comments = [{"error": f"Could not fetch comments: {e}"}]
    return comments


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #

def cmd_login(args):
    creds = get_credentials()
    _, drive = build_services(creds)
    try:
        about = drive.about().get(fields="user").execute()
        user = about.get("user", {})
        who = user.get("emailAddress") or user.get("displayName") or "your account"
        print(f"Logged in as {who}. Credentials cached; you're ready to read docs.")
    except Exception:
        print("Logged in. Credentials cached; you're ready to read docs.")


def cmd_read(args):
    doc_id = extract_doc_id(args.target)
    creds = get_credentials()
    docs, drive = build_services(creds)
    from googleapiclient.errors import HttpError

    try:
        document = docs.documents().get(documentId=doc_id).execute()
    except HttpError as e:
        status = getattr(e, "status_code", None) or e.resp.status
        if status == 404:
            die(
                f"Doc {doc_id} not found or not shared with your account.\n"
                "Open the doc in your browser to confirm you can access it, "
                "or ask the owner to share it with you."
            )
        if status == 403:
            die(
                f"Access denied to doc {doc_id}. The Docs/Drive APIs may not be "
                "enabled, or your account lacks access. See references/setup.md."
            )
        die(f"Google API error: {e}")

    comments = fetch_comments(drive, doc_id) if args.include_comments else None

    if args.format == "json":
        payload = {
            "documentId": doc_id,
            "title": document.get("title"),
            "raw": document,
        }
        if comments is not None:
            payload["comments"] = comments
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    title = document.get("title", "")
    body = document_to_text(document, args.format)
    if args.format == "md" and title:
        print(f"# {title}\n")
    elif title:
        print(title + "\n")
    print(body, end="")
    if comments:
        print("\n\n---\nComments:")
        for c in comments:
            if "error" in c:
                print(c["error"])
                continue
            tag = " (resolved)" if c.get("resolved") else ""
            print(f"- {c.get('author')}{tag}: {c.get('content')}")
            for rep in c.get("replies", []):
                print(f"    reply: {rep}")


def cmd_search(args):
    creds = get_credentials()
    _, drive = build_services(creds)
    safe = args.query.replace("'", "\\'")
    q = (
        f"mimeType='application/vnd.google-apps.document' and "
        f"name contains '{safe}' and trashed=false"
    )
    resp = (
        drive.files()
        .list(
            q=q,
            pageSize=args.max,
            fields="files(id,name,modifiedTime,owners(displayName),webViewLink)",
            orderBy="modifiedTime desc",
        )
        .execute()
    )
    files = resp.get("files", [])
    if not files:
        print(f"No Google Docs found matching {args.query!r}.")
        return
    print(json.dumps(files, indent=2, ensure_ascii=False))


def cmd_recent(args):
    creds = get_credentials()
    _, drive = build_services(creds)
    resp = (
        drive.files()
        .list(
            q="mimeType='application/vnd.google-apps.document' and trashed=false",
            pageSize=args.max,
            fields="files(id,name,modifiedTime,webViewLink)",
            orderBy="modifiedTime desc",
        )
        .execute()
    )
    print(json.dumps(resp.get("files", []), indent=2, ensure_ascii=False))


def cmd_metadata(args):
    doc_id = extract_doc_id(args.target)
    creds = get_credentials()
    _, drive = build_services(creds)
    meta = (
        drive.files()
        .get(
            fileId=doc_id,
            fields="id,name,mimeType,modifiedTime,createdTime,owners,"
            "lastModifyingUser,webViewLink,size",
        )
        .execute()
    )
    print(json.dumps(meta, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description="Read and find Google Docs.")
    sub = p.add_subparsers(dest="command", required=True)

    lg = sub.add_parser("login", help="One-time OAuth sign-in")
    lg.set_defaults(func=cmd_login)

    r = sub.add_parser("read", help="Read a doc's contents")
    r.add_argument("target", help="Doc ID or full Google Docs URL")
    r.add_argument("--format", choices=["md", "text", "json"], default="md",
                   help="Output format (default: md)")
    r.add_argument("--include-comments", action="store_true",
                   help="Also fetch document comments")
    r.set_defaults(func=cmd_read)

    s = sub.add_parser("search", help="Find docs by name")
    s.add_argument("query", help="Text to match in the document name")
    s.add_argument("--max", type=int, default=10)
    s.set_defaults(func=cmd_search)

    rc = sub.add_parser("recent", help="List recently modified docs")
    rc.add_argument("--max", type=int, default=10)
    rc.set_defaults(func=cmd_recent)

    m = sub.add_parser("metadata", help="Get a doc's metadata")
    m.add_argument("target", help="Doc ID or full Google Docs URL")
    m.set_defaults(func=cmd_metadata)

    args = p.parse_args()
    ensure_deps()  # bootstrap before any command touches Google libs
    args.func(args)


if __name__ == "__main__":
    main()
