# ai-agent-skills

A **Claude Code plugin** bundling a collection of reusable skills for AI agents.
Install it once and every skill in the collection becomes available, namespaced
as `ai-agent-skills:<skill>`.

Anyone can use these skills — there's nothing organization-specific baked in.
Where a skill needs credentials (e.g. a Google Cloud project), you supply your
own; the skill's setup docs walk you through it.

## Install

```
/plugin marketplace add frandi/ai-agent-skills
/plugin install ai-agent-skills@ai-agent-skills
```

Pick up later updates with `/plugin marketplace update ai-agent-skills`.

## Included skills

| Skill | Invoked as | What it does | Docs |
| --- | --- | --- | --- |
| google-docs-reader | `ai-agent-skills:google-docs-reader` | Read & find Google Docs (markdown / text / JSON) via the Docs/Drive API | [README](skills/google-docs-reader/README.md) · [setup](skills/google-docs-reader/references/setup.md) |

Each skill's own README covers its onboarding, setup, and any credentials it
needs.

## Repo layout

One plugin (the repo root), with each skill self-contained under `skills/`.

```
.
├── .claude-plugin/
│   ├── plugin.json          # the plugin manifest (name: ai-agent-skills)
│   └── marketplace.json     # marketplace catalog (one plugin, source "./")
├── skills/
│   └── google-docs-reader/  # one skill, self-contained
│       ├── README.md        # skill-specific docs
│       ├── SKILL.md         # triggers + workflow
│       ├── references/
│       └── scripts/
└── README.md                # ← you are here (collection overview)
```

## Adding a new skill

1. Create `skills/<skill>/` with at least a `SKILL.md` (plus optional
   `references/` and `scripts/`):
   ```
   skills/<skill>/
   ├── SKILL.md     # name + description frontmatter, triggers + workflow
   ├── README.md    # optional skill-specific docs
   └── scripts/     # optional helper scripts
   ```
   Claude Code auto-discovers anything under `skills/`. It will be invoked as
   `ai-agent-skills:<skill>`.
2. If the skill bundles scripts, reference them at runtime via
   `${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/…` — `${CLAUDE_PLUGIN_ROOT}`
   resolves to the repo root once installed.
3. Bump `version` in [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json)
   and add a row to the **Included skills** table above.
