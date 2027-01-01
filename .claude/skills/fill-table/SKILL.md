---
name: fill-table
description: Seat three AI players (subagents) at the open 101 Okey table
disable-model-invocation: true
---

The user has a table open with `python okey.py serve` and wants three AI players.

Start three `okey-player` subagents in one message, in parallel and in the background. Give each only this:
"Join the table and play until GAME OVER." Do not pick names for them.

Then tell the user to press **Deal** on the page once it shows four names, and to approve the command
`python okey.py ...` if asked.

You are not a player. Do not run `okey.py` yourself and do not look at any hand. If a player agent stops before
`GAME OVER`, start a replacement with: "Take over the seat <name>; do not join. Play until GAME OVER." The name is
at the top of the agent's report; if it is not, ask the user, who sees the names on the page.
