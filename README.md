# Spendly — Claude subagents converted to Codex

Based on the four source files in https://github.com/campusx-official/spendly/tree/main/.claude/agents . This is an adapted Codex-native conversion, not a byte-for-byte copy.

Copy `.codex/` into your project root. Merge AGENTS.md instructions with any existing AGENTS.md; do not overwrite existing project rules without reviewing them. Merge `[agents]` from `.codex/config.toml` with any existing config.

In PowerShell, within the project root: `codex --version` then `codex`.
Prompt example:
`Use spendly-quality-reviewer and spendly-security-reviewer in parallel to review my latest changes. Then use spendly-test-writer to create feature tests from the spec; after it finishes, use spendly-test-runner to execute the targeted tests. Wait for all results.`

Source files:
- spendly-quality-reviewer.md
- spendly-security-reviewer.md
- spendly-test-runner.md
- spendly-test-writer.md

Differences from Claude Code:
- Claude YAML frontmatter/model: sonnet/color/tool allowlists were not copied as Codex fields.
- `model` omitted so agents inherit your available Codex model. Reasoning effort specified.
- Agent's "update memory" request converted into optional explicit documentation notes because no guaranteed per-agent persistent memory mechanism is assumed.
- Windows-compatible pytest invocation and safer DB fixture isolation.
- CLI version differences may affect availability; confirm your installation supports custom agents.

Documentation: https://developers.openai.com/codex/subagents
