# utobo Email for Claude Code

A downloadable [Agent Skill](https://docs.claude.com/en/docs/claude-code/skills) +
[plugin](https://docs.claude.com/en/docs/claude-code/plugins) that teaches Claude Code
(and Claude Desktop) how to use the **utobo Email** public API — sending transactional
email, managing contacts and suppression, importing subscribers, enrolling sequences,
drafting/scheduling campaigns, Lead Finder, inbox, and webhooks. It also optionally wires
in the hosted **utobo Email MCP connector** (read campaigns + draft).

This one repo installs three ways.

## Install

**1 · As a plugin (recommended — also bundles the MCP connector)**
```
/plugin marketplace add myutobo/utobo-email-skill
/plugin install utobo-email@utobo
```

**2 · As a skill via the `skills` CLI**
```bash
npx skills add myutobo/utobo-email-skill
```

**3 · Manual** — clone and copy the skill folder into your skills dir:
```bash
git clone https://github.com/myutobo/utobo-email-skill.git
cp -R utobo-email-skill/skills/utobo-email ~/.claude/skills/utobo-email   # personal
# or: cp -R utobo-email-skill/skills/utobo-email .claude/skills/utobo-email  # this project
```

Restart Claude Code after installing; it loads the skill automatically when a task matches.

## Get an API key
1. Sign in to utobo Email and verify a **sending domain** (Settings → Domains).
2. Create an API key: Settings → **API keys**. Copy the `ut_live_...` value (shown once).
3. Export it before using the skill:
   ```bash
   export UTOBO_EMAIL_API_KEY=ut_live_your_key
   ```

## What's inside
```
.
├── .claude-plugin/
│   ├── plugin.json          # plugin manifest
│   └── marketplace.json     # makes this repo its own marketplace
├── .mcp.json                # optional bundled MCP connector (mcp.utobo.com)
├── skills/
│   └── utobo-email/
│       ├── SKILL.md         # entry point (auth, capability map, quick start)
│       ├── references/      # api.md · webhooks.md · recipes.md
│       └── scripts/         # verify_webhook.py · send_email.py (stdlib)
└── README.md
```

## Also available
- **Node SDK:** `npm install utobo-email`
- **MCP connector** (read campaigns + draft, no code): bundled by the plugin, or add
  `https://mcp.utobo.com/mcp` manually in Claude's connector settings (owner/admin, paying account).
- **Docs:** https://utobo.com/email/docs

## Security
Install only from the official **`myutobo`** org. Don't install utobo skills from forks or
third-party mirrors.

## License
MIT
