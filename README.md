# shingan-ui

Finds UI, UX and workflow gaps in a frontend app (web live; Android and iOS source analysis only) and writes one ranked report. Local and staging only. Internal use.

## Install

Claude Code (two separate prompts):

    /plugin marketplace add uk-krish/shingan-ui
    /plugin install shingan-ui@shingan-ui

Codex:

    codex plugin marketplace add uk-krish/shingan-ui
    codex plugin add shingan-ui@shingan-ui

The repo is private: the machine must be signed in to GitHub. Live capture needs Node 18+ and `pip install playwright && playwright install chromium`; without them the skill runs source-only.

Update: `/plugin marketplace update shingan-ui` (Claude Code).
