# Codex entry point

Activation phrase, sent as an ordinary user message in this repository:

> Read companion/dogfood/adapters/codex.md and start a GAP Companion session.

Load `../driver.md` and the shared sources it names. Set the request producer to `codex`.
Use the same `python -m companion.dogfood` interface, selected absolute private root,
request schema, and skills as Claude Code. Read the current context instead of inventing
continuity from this conversation. Do not change algorithms or privacy rules in this adapter.

The user may append time/focus or an explicit private directory to the activation phrase.
Reuse them instead of asking again. Required capabilities are repo file access, private
file writes, and local command execution. A chat-only model without those tools cannot
provide this persistent alpha. Respect this host's permissions; do not weaken the sandbox
or move the man's state to another location to bypass an access failure.

This is explicit document activation. It is not an installed `$skill`, slash command,
automatic startup hook, or a new model/API integration. Root `AGENTS.md` remains its
existing pointer; ordinary coding work does not become a brother session. The manifest
fingerprints both adapters, but the behavioral source is the shared driver.

The root instruction convention was checked against [official OpenAI documentation](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
That documentation describes repository instructions, not a claim that this Markdown
filename auto-loads. Fresh-session behavior is verified using `../ACCEPTANCE.md`.
