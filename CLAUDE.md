# 101 Okey

Partnership 101 Okey for one person and three AI players. Python standard library only.

- To play a seat: `/join-table`, or read `PLAYER.md`. To seat three subagents: `/fill-table`.
- Files: `rules.py` (tiles and groups), `solver.py` (arrangements), `game.py` (state and moves), `server.py`,
  `table.html` (the page), `okey.py` (command line).
- Tests: `python -m unittest`. Every change in behaviour needs a test.
- While you are playing a seat, never look at another player's tiles.
