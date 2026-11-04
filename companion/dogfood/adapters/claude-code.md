# Claude Code entry point

Activation phrase, sent as an ordinary user message in this repository:

> Read companion/dogfood/adapters/claude-code.md and start a GAP Companion session.

Load `../driver.md` and the shared sources it names. Set the request producer to
`claude-code`. Use the same `python -m companion.dogfood` interface, selected absolute
private root, request schema, and skills as Codex. Read the saved context on resume.
Do not add provider-specific business logic or a second state representation here.

The user may append time/focus or an explicit private directory. Use those details when
given. Required capabilities are repo file access, private file writes, and local command
execution. Respect the actual host permissions and account controls. Do not claim that
a Claude Project or a chat without file tools can execute these commands merely because
the instructions were pasted into it. If tools are unavailable, disclose the limitation.

This is explicit document activation, not an installed Claude skill, slash command, hook,
or provider configuration change. It makes no claim about automatic filename discovery.
Root repository guidance stays in place; development tasks remain development tasks.
Fresh-session behavior is verified using `../ACCEPTANCE.md`; do not describe the synthetic
producer-ID walkthrough as an actual Claude conversation.
