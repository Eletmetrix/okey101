"""Command line for 101 Okey. AI players use this; the host plays on the server's web page."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import quote

import reactions

PORT = 8101
POLL_SECONDS = 1.0
GONE_SECONDS = 10.0  # a wait ends when the server has not answered for this long
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # the server is on this computer
MODES = {None: "no", "series": "with series", "pairs": "with pairs"}


class Refused(Exception):
    """A request the server turned down; the message is shown as it is."""


class Unreachable(Refused):
    """No server to talk to."""


def port() -> int:
    return int(os.environ.get("OKEY_PORT") or PORT)


def call(path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{port()}{path}", data=data,
                                     headers={"Content-Type": "application/json"})
    try:
        with DIRECT.open(request, timeout=30) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        with error:
            reply = json.load(error)
        warning = reply.get("warning")
        raise Refused(f"{warning} Add --force to discard it anyway." if warning else reply.get("error")) from None
    except (OSError, http.client.HTTPException):  # not there, or it closed the line while shutting down
        raise Unreachable("The okey server is not running. Start it with: python okey.py serve") from None


def view_of(name: str) -> dict:
    return call(f"/state?seat={quote(name)}")


def wait(name: str, timeout: float | None = None) -> tuple[dict, bool]:
    """Waits for your turn or for the end of the running hand. Returns (last view, whether it is ready).

    Raises Refused when the server is gone: its games live in memory, so there is nothing left to wait for.
    """
    deadline = None if timeout is None else time.monotonic() + timeout
    live = gone_since = view = None
    while True:
        try:
            view, gone_since = view_of(name), None
        except Unreachable:
            gone_since = time.monotonic() if gone_since is None else gone_since
            late = deadline is not None and time.monotonic() >= deadline
            if late or time.monotonic() - gone_since >= GONE_SECONDS:
                raise Refused("The okey server is closed, and the game with it. Stop waiting and tell your user.")
        else:
            if "lobby" not in view:
                if view["stage"] != "over":
                    live = view["hand_no"]
                    if view["turn"] == view["seat"]:
                        return view, True
                elif live == view["hand_no"] or view["hand_no"] == view["hands_total"]:
                    return view, True
            if deadline is not None and time.monotonic() >= deadline:
                return view, False
        time.sleep(POLL_SECONDS)


def render_wait(view: dict, ready: bool) -> str:
    if ready:
        return render(view)
    if "lobby" in view:
        now = render(view)
    elif view["stage"] == "over":
        now = "The hand is over; waiting for the host to deal."
    else:
        now = f"It is {view['turn']}'s turn."
    return f"{now}\nNothing for you yet. Run the same wait command again."


def render(view: dict) -> str:
    if "lobby" in view:
        players = view["lobby"]
        table = f"At the table ({len(players)}/4): {', '.join(players)}. You are {view['seat']}."
        return "\n".join([table, *_reactions(view)])
    okey, seat = view["okey"], view["seat"]
    join = lambda tiles: " ".join(f"{tile}*" if tile == okey else tile for tile in tiles)
    ours = {seat, view["partner"]}
    mine = sum(v for s, v in view["totals"].items() if s in ours)
    theirs = sum(v for s, v in view["totals"].items() if s not in ours)
    stages = {"draw": "to draw", "play": "to play", "over": "hand over"}
    players = (f"{s} {view['sizes'][s]} tiles, opened {MODES[view['opened'][s]]}" for s in view["seats"])
    lines = [
        f"You are {seat}. Hand {view['hand_no']}/{view['hands_total']} · turn: {view['turn']} "
        f"({stages[view['stage']]}) · {view['pile']} tiles in the pile",
        f"Indicator {view['indicator']} → okey {okey} (* = wild; fj = plain {okey}) · "
        "r red, y yellow, b blue, k black",
        f"Partner: {view['partner']} · score (low is good): your team {mine}, other team {theirs}",
        "Players: " + " · ".join(players),
        *_reactions(view),
        *(f"  {i}) {join(g['tiles'])} ({g['owner']})" for i, g in enumerate(view["table"], 1)),
    ]
    rest = _result(view, join, mine, theirs) if view["stage"] == "over" else _live(view, join)
    return "\n".join(lines + rest)


def _reactions(view: dict) -> list[str]:
    latest = view.get("reactions", [])[-4:]
    return ["Reactions: " + " · ".join(f"{r['seat']} {r['emoji']}" for r in latest)] if latest else []


def _live(view: dict, join: Callable[[list], str]) -> list[str]:
    seat, advice = view["seat"], view["advice"]
    top = view["tops"][view["left"]]
    lines = [f"{view['left']} (on your left) discarded: {join([top]) if top else '-'}",
             f"Your hand ({len(view['hand'])}): {join(view['hand'])}"]
    if advice:
        lines += _hints(advice, join)
    lines += [f"  {line}" for line in view["log"][-5:]]
    if view["turn"] != seat:
        return lines
    if view["stage"] == "draw":
        usable = advice is None and top or advice and advice["can_take"]
        side = f" | draw {seat} left (takes {top}; you must meld it)" if usable else ""
        return [*lines, f"Command: draw {seat} pile{side}"]
    arrange = "[--arrange series|pairs] " if advice else ""
    return [*lines, f'Command: play {seat} {arrange}[--meld "r1 r2 r3"] [--add r9 b4:2] --discard TILE']


def _hints(advice: dict, join: Callable[[list], str]) -> list[str]:
    series = " ".join(f"[{join(group)}]" for group in advice["series"]["groups"])
    pairs = " ".join(f"[{join(pair)}]" for pair in advice["pairs"])
    lines = [f"Best series: {advice['series']['total']} points {series}",
             f"Best pairs: {len(advice['pairs'])} {pairs}"]
    if advice["adds"]:
        lines.append("Can be added (tile→group): " + " ".join(f"{join([t])}→{n}" for t, n in advice["adds"]))
    if advice["penalised"]:
        lines.append(f"101 penalty if discarded: {join(advice['penalised'])}")
    return lines


def _result(view: dict, join: Callable[[list], str], mine: int, theirs: int) -> list[str]:
    result = view["result"]
    winner = result["winner"] or "nobody (no tiles left to draw)"
    lines = [f"Went out: {winner} · x{result['multiplier']}"]
    for seat in view["seats"]:
        lines.append(f"{seat}: this hand {result['points'][seat]:+} · total {view['totals'][seat]} "
                     f"· holds {join(view['revealed'][seat]) or '-'}")
    if view["hand_no"] == view["hands_total"]:
        outcome = "your team won" if mine < theirs else "your team lost" if mine > theirs else "a tie"
        lines.append(f"GAME OVER: {outcome} ({mine} to {theirs}). Stop waiting.")
    return lines


def _move(args: argparse.Namespace) -> dict:
    body = {"move": args.command, "seat": args.name}
    if args.command == "draw":
        body["from"] = args.source
    if args.command == "play":
        body.update(arrange=args.arrange, melds=args.meld, add=args.add, discard=args.discard, force=args.force,
                    react=args.react)
    if args.command == "react":
        body["emoji"] = args.emoji
    return call("/move", body)


def _run(args: argparse.Namespace) -> None:
    if args.command == "serve":
        import server  # a playing client does not need to load the web server

        server.run(port(), args.name, hints=not args.no_hints, open_page=not args.no_page)
    elif args.command == "join":
        print(render(call("/move", {"move": "join", "name": args.name})))
    elif args.command == "deal":
        view = call("/move", {"move": "deal", "reset": args.reset})
        print(render(view) if "lobby" in view else "Tiles dealt.")
    elif args.command == "wait":
        print(render_wait(*wait(args.name, args.timeout)))
    elif args.command == "hand":
        print(render(view_of(args.name)))
    else:
        print(render(_move(args)))


def _arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="okey.py", description="Four-player partnership 101 Okey.")
    commands = parser.add_subparsers(dest="command", required=True)
    table = commands.add_parser("serve", help="open the table (the host's page)")
    table.add_argument("--name", default="Host", help="the host's name at the table")
    table.add_argument("--no-hints", action="store_true", help="the program suggests no arrangements")
    table.add_argument("--no-page", action="store_true", help="do not open a browser")
    for name, text in (("join", "take a free seat under your own name"), ("hand", "show your tiles and the table"),
                       ("wait", "wait for your turn"), ("draw", "draw a tile"),
                       ("return", "put back the tile you took"), ("play", "meld and discard"),
                       ("react", "throw an emoji on the table")):
        command = commands.add_parser(name, help=text)
        command.add_argument("name")
        _add_options(name, command)
    deal = commands.add_parser("deal", help="deal the next hand")
    deal.add_argument("--reset", action="store_true", help="start a new game")
    return parser


def _add_options(name: str, command: argparse.ArgumentParser) -> None:
    if name == "wait":
        command.add_argument("--timeout", type=float, metavar="SECONDS", help="give up after this long")
    if name == "react":
        command.add_argument("emoji", choices=reactions.NAMES)
    if name == "draw":
        command.add_argument("source", choices=("pile", "left"))
    if name == "play":
        command.add_argument("--arrange", choices=("series", "pairs"), help="meld the suggested arrangement")
        command.add_argument("--meld", action="append", default=[], metavar="GROUP", help='e.g. "r1 r2 r3"')
        command.add_argument("--add", action="extend", nargs="+", default=[], metavar="TILE", help="e.g. r9 or r9:2")
        command.add_argument("--discard", required=True, metavar="TILE")
        command.add_argument("--force", action="store_true", help="discard even if it costs a penalty")
        command.add_argument("--react", choices=reactions.NAMES, help="throw an emoji with your move")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        _run(_arguments().parse_args())
    except Refused as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
