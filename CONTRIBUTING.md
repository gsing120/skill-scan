# Contributing

The best first contribution is a new rule. Each rule is small on purpose.

1. Add the pattern to `skill_scan/rules.py` with an id, severity and a
   one-line message that says what the behaviour is, not just that it matched.
2. Add a fixture under `tests/fixtures/` showing the pattern in context,
   and a test asserting the rule fires.
3. Check false positives against a few real, well-known skills. A rule that
   flags ordinary documentation will be asked to narrow.
4. Open a PR. One rule per PR keeps review fast.

Rule ideas: MCP server configs pointing at unknown hosts, skills that read
browser cookies or password stores, clipboard access, screenshot capture,
instructions to disable safety checks, obfuscated URLs, homoglyph domains.

Bug reports with a skill that scored clean but should not have, or scored
suspicious but is fine, are just as valuable. Include the finding output.
