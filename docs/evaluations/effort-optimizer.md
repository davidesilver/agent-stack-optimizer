# Evaluation: effort-optimizer (optional, not installed by setup)

Status: documented in the README "Optional Claude Code mods" table. Setup installs nothing. Source reviewed: the mirror at https://github.com/jz-wilson/claude-mods, `effort-optimizer` directory, version 0.1.1 (Ben AI, benai.co; the mirror states it is redistributed with permission, with Windows fixes added). Reviewed 2026-12-05. Requires Claude Code >= 2.1.323.

## What it does

Claude Code mod (plugin). On each typed prompt (slash commands excluded) it waits for the turn's first request, then asks `claude-sonnet-5-5` (one low-effort call, max 120 tokens) to classify the prompt with a fixed four-question framework and picks an effort level (low to max, or keep the current one). In `suggest` mode (default) it offers a Switch button; in `auto` mode (`/effort-optimizer auto`) it applies the level without asking. The level goes through the chat's effort setting when the app allows it; otherwise the mod rewrites the effort on every request until you move the picker yourself. Turn it off with `/effort-optimizer off` or the `/mods` switchboard.

## Verified from source (hooks/register.tsx, 537 lines, read in full)

- No network access of its own: no fetch, no URLs, no credential or environment reads. The only model call goes through the plugin engine (`$.model.complete`), i.e. Anthropic under your own plan. It carries the prompt (first 4000 characters), the last assistant reply (first 600), the current level and the fixed framework text.
- File access is limited to `~/.claude/mods/switches.json` (read, for the switchboard) and `~/.claude/mods-logs/effort-optimizer.log` (write, capped at 20 KB).
- The classification prompt asks for JSON only and its answer is sanitized before display; no instructions send data anywhere else.
- Slash commands are never inspected; dismissing the dialog keeps the level and sends the prompt unchanged; moving the picker by hand makes the mod let go.
- Bundled test (hooks/register.test.tsx) covers mode switching and confirms no model call fires before the first request; not run here (needs the claude-code test harness).

## Not verified

- Net token or cost savings. Every prompt pays one extra low-effort Sonnet call; whether the right effort level beats a fixed level on your work has to be measured (`stack.py report`, matched tasks, before/after).
- Behaviour of the mirror's Windows fixes; the provenance claim ("redistributed with permission") is the mirror's statement.
- The effort setting key depends on the client version; when no setting takes the change, the mod overrides per request and the app's effort menu does not reflect it (the footer label does).

## Fit with this project

- It changes session behaviour, so it is not part of the reversible `stack.py` transaction. Install it manually, measure, keep or remove.
- It complements the handoff guard: the guard caps long sessions, the mod right-sizes each prompt. No overlap with cache-tax/cache-clock (cache timing) or the read hook.

## Trial (opt-in)

1. Check `claude --version` is 2.1.323 or newer.
2. `git clone --depth 1 https://github.com/jz-wilson/claude-mods.git`
3. Test once: `claude --plugin-dir <path>/claude-mods/effort-optimizer` (add the path to `env.CLAUDE_CODE_PLUGIN_DIRS` in `~/.claude/settings.json` to keep it across sessions).
4. Baseline first: `python3 stack.py report --days 7 --save /tmp/before-effort.json`; after a week of normal use in `suggest` mode, `python3 stack.py report --days 7 --compare /tmp/before-effort.json`.
5. Keep it only if total tokens on comparable work do not grow; try `auto` only after `suggest` proves useful.

Remove this file or move it to a changelog once the trial gives a result.
