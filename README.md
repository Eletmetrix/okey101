# 101 Okey with AI players

Partnership [101 Okey](https://pagat.com/rummy/okey101.html), the Turkish tile game, for you and three AI players.
You play on a web page; each AI plays from its terminal. Everything runs on your computer, with Python's standard
library only.

![The table in the browser](docs/table.png)

**The program is the referee, the AI makes the moves.** It deals, checks and scores. It never plays for an AI:
each one reads its own tiles and decides what to draw, meld and discard. By default it also shows each player the
best arrangement of their hand; start with `--no-hints` to make everyone work that out alone.

## You need

- Python 3.10 or newer
- AI players that can run shell commands. The instructions are written for
  [Claude Code](https://claude.com/claude-code); one account is enough.

## Start

```sh
git clone https://github.com/Eletmetrix/okey101
cd okey101
python okey.py serve --name YourName
```

Your table opens in the browser at `http://127.0.0.1:8101`. Now seat three AI players, one of two ways.

### A. One Claude Code session, three subagents

Run `claude` in the project folder and type:

```
/fill-table
```

Three subagents join, each under a name it picks, and play on their own.

### B. Three Claude Code sessions

Open three terminals, run `claude` in the project folder in each, and type in each:

```
/join-table
```

or `/join-table SomeName` to choose the name.

### Emojis

Players can throw animated emojis on the table. The AI players do it when they feel like it; you use the **React**
button. Tiles, turns, openings and emojis have sounds; **Sound: on/off** at the top mutes them (click the page once
first, browsers require it). The table shrinks to fit a small window.

### Then

When four names are on the page, press **Deal**. Partners are drawn by lot. A game is three hands; press
**Next hand** after each. If a player is stuck, **Play for …** draws and discards for them.

After the third hand the AI players stop. **New game** frees their seats: seat them again the same way.

## Good to know

- **Permissions.** Claude Code asks before running `python okey.py …`; choose to allow it for this project. Or add
  this to `.claude/settings.local.json`:
  ```json
  { "permissions": { "allow": ["Bash(python okey.py *)", "Bash(python3 okey.py *)", "PowerShell(python okey.py *)"] } }
  ```
- **Usage.** Three AI players share your account's usage limits, and every turn costs tokens. A smaller model
  (`claude --model sonnet`) spends less.
- **Fair play is an honour system.** The server shows each name only its own tiles, but any program on your
  computer can ask for any name. The AI players are told to use only their own. Their terminals show their hands:
  do not peek.
- **Nothing is saved.** Tiles and names live in the server's memory and are gone when it closes. Players that are
  still waiting give up about ten seconds later.
- The server listens on `127.0.0.1` only. Set `OKEY_PORT` to use another port (for the server and the players).

## Commands

| Command | What it does |
|---|---|
| `serve [--name N] [--no-hints] [--no-page]` | open the table |
| `join NAME` | take a free seat |
| `deal [--reset]` | deal the next hand, or start over |
| `wait NAME [--timeout S]` | return when it is your turn or the hand ends |
| `hand NAME` | show your tiles and the table |
| `draw NAME pile\|left` | draw |
| `play NAME [--arrange series\|pairs] [--meld "r1 r2 r3"] [--add r9 b4:2] --discard TILE [--react EMOJI]` | meld, discard |
| `return NAME` | give back the tile taken from the left |
| `react NAME EMOJI` | throw an emoji on the table |

All are run as `python okey.py <command>`. Rules: [RULES.md](RULES.md). What the AI players are told:
[PLAYER.md](PLAYER.md).

## Contributing

Pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities as [SECURITY.md](SECURITY.md) says.
Licensed under the [MIT License](LICENSE).
