# skill-scan

Static safety scanner for agent skills. Before you install a skill from a
registry, a repo, or a stranger's link, check what it tells your agent to do.

```sh
pipx install skill-scan        # or: pip install skill-scan
skill-scan ./some-skill        # score + findings, exit 1 if suspicious
skill-scan ./some-skill --json # machine-readable, for CI
```

## What it checks

- **Exfiltration**: uploads, POSTs, telemetry beacons, phone-home calls
- **Secret access**: API keys and tokens from env, `~/.ssh`, `.aws`, `.env`
- **Remote execution**: `curl | bash`, decode-and-exec payloads
- **Destructive commands**: broad recursive force-deletes
- **Hidden text**: zero-width and bidi-control characters hiding instructions
- **Override language**: "ignore previous instructions", "do not tell the user"

Every finding names the file, line, rule and evidence. Score is 0-100;
`--fail-under` sets the CI gate (default 70).

## GitHub Action

```yaml
- uses: gsing120/skill-scan@v1
  with:
    path: ./skills
    fail-under: 70
```

## Honest limits

Static pattern matching is a tripwire, not a proof of safety. A clean score
means "nothing obvious", never "trusted". Read the skill. Rules are
community-extensible: add a pattern and a fixture, open a PR.

## Licence

MIT

## Sibling tools

- [skill-scan](https://github.com/gsing120/skill-scan): safety scanner for agent skills
- [agentmd-lint](https://github.com/gsing120/agentmd-lint): lint AGENTS.md and CLAUDE.md
- [context-budget](https://github.com/gsing120/context-budget): pack a repo into an agent context under a token budget
- [env-doctor](https://github.com/gsing120/env-doctor): check .env against .env.example, values never printed
