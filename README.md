# claude-skills

A **Claude Code plugin marketplace** of reusable skills. Each skill lives in its
own self-contained directory and is installable as a plugin. Add the marketplace
once, then install whichever skills you need.

Anyone can use these skills — there's nothing organization-specific baked in.
Where a skill needs credentials (e.g. a Google Cloud project), you supply your
own; the skill's setup docs walk you through it.

## Install the marketplace

```
/plugin marketplace add frandi/ai-agent-skills
```

Then install any skill from the table below, e.g.:

```
/plugin install google-docs-reader@claude-skills
```

Pick up later updates with `/plugin marketplace update claude-skills`.

## Available skills

| Skill | What it does | Docs |
| --- | --- | --- |
| `google-docs-reader` | Read & find Google Docs (markdown / text / JSON) via the Docs/Drive API | [README](google-docs-reader/README.md) · [setup](google-docs-reader/references/setup.md) |

Each skill's own README covers its onboarding, setup, and any credentials it
needs.

## Repo layout

```
.
├── .claude-plugin/
│   └── marketplace.json     # catalog — lists every skill/plugin in this repo
├── google-docs-reader/      # one skill, fully self-contained
│   ├── .claude-plugin/plugin.json
│   ├── README.md            # skill-specific docs
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
└── README.md                # ← you are here (marketplace overview)
```

## Adding a new skill

1. Create a new top-level directory `<skill>/` with this shape:
   ```
   <skill>/
   ├── .claude-plugin/plugin.json   # { "name": "<skill>", "version": "0.1.0", ... }
   ├── README.md                    # skill-specific onboarding
   ├── SKILL.md                     # triggers + workflow
   └── scripts/                     # optional helper scripts
   ```
2. Add an entry to [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json):
   ```json
   { "name": "<skill>", "source": "./<skill>", "description": "…" }
   ```
3. Reference bundled scripts at runtime via `${CLAUDE_PLUGIN_ROOT}` — it resolves
   to that skill's own directory once installed.
4. Add a row to the **Available skills** table above.
