"""The game table. The referee and all the tiles live in this process, in memory only.

It listens on 127.0.0.1 only.
"""

from __future__ import annotations

import json
import random
import secrets
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import game
import reactions
from rules import okey_of, read_pair, read_series, value_of

PAGE = Path(__file__).parent / "table.html"
DRAWINGS = Path(__file__).parent / "reactions.js"
PORT = 8101
SEAT_COUNT = 4
NAME_LENGTH = 16
MAX_BODY = 4000
BLANK_LETTERS = "\u115f\u1160\u3164\uffa0"  # letters that show as nothing, so one name could look like another


class Table:
    """Who sits at the table and the game they play. The host is the first player: the page's seat."""

    def __init__(self, host: str = "Host", rng: random.Random | None = None, hints: bool = True) -> None:
        _check_name(host)
        self.players = [host]
        self.state: dict | None = None
        self.rng = rng or secrets.SystemRandom()
        self.hints = hints
        self.lock = threading.Lock()
        self.reactions: list[dict] = []
        self.sent = 0  # reactions so far: gives each one its number
        self.reacted_at: dict[str, float] = {}

    def view(self, seat: str | None = None) -> dict:
        with self.lock:
            return self._view(self._seated(seat))

    def act(self, request: dict) -> dict:
        with self.lock:
            if request.get("move") == "join":
                return self._join(str(request.get("name") or ""))
            seat = self._seated(request.get("seat"))
            if request.get("move") == "react":
                self._react(seat, _drawn(request.get("emoji")))
                return self._view(seat)
            emoji = _drawn(request["react"]) if request.get("react") else None  # a bad one refuses the move too
            self.state = self._apply(seat, request)
            if emoji and not self._cooling(seat):
                self._post(seat, emoji)
            return self._view(seat)

    def _view(self, seat: str) -> dict:
        if self.state is None:
            view = {"lobby": self.players, "seat": seat}
        else:
            view = game.view(self.state, seat, self.hints)
        return {**view, "reactions": self.reactions} if self.reactions else view

    def _cooling(self, seat: str) -> bool:
        last = self.reacted_at.get(seat)
        return last is not None and time.monotonic() - last < reactions.COOLDOWN

    def _react(self, seat: str, emoji: str) -> None:
        if self._cooling(seat):
            raise game.GameError("Give it a moment before reacting again.")
        self._post(seat, emoji)

    def _post(self, seat: str, emoji: str) -> None:
        self.sent += 1
        self.reacted_at[seat] = time.monotonic()
        latest = {"id": self.sent, "seat": seat, "emoji": emoji}
        self.reactions = [*self.reactions, latest][-reactions.KEPT:]

    def _join(self, name: str) -> dict:
        _check_name(name)
        if any(player.casefold() == name.casefold() for player in self.players):
            raise game.GameError(f"{name} is already at the table; pick another name.")
        if len(self.players) >= SEAT_COUNT:
            raise game.GameError("The table is full.")
        self.players = [*self.players, name]
        return self._view(name)

    def _seated(self, seat: object) -> str:
        """The player's name as they wrote it when joining; no name means the host."""
        if not seat:
            return self.players[0]
        for player in self.players:
            if player.casefold() == str(seat).casefold():
                return player
        raise game.GameError(f"No player called {seat} at this table; join first.")

    def _deal(self, reset: bool) -> dict | None:
        if self.state and game.finished(self.state) and not reset:
            self.players = self.players[:1]  # the other players stopped at the end of the game
            self.reactions = []
            return None
        missing = SEAT_COUNT - len(self.players)
        if missing:
            raise game.GameError(f"Waiting for {missing} more player(s).")
        if self.state is None or reset:
            return game.new_game(self.rng, self.players)
        return game.next_hand(self.state, self.rng)

    def _apply(self, seat: str, request: dict) -> dict:
        move = request.get("move")
        if move == "deal":
            return self._deal(bool(request.get("reset")))
        if self.state is None:
            raise game.GameError("No tiles dealt yet.")
        if move == "draw":
            return game.draw(self.state, seat, str(request.get("from")))
        if move == "return":
            return game.take_back(self.state, seat)
        if move == "meld":
            return self._lay(self.state, seat, request)
        if move == "discard":
            return game.discard(self.state, seat, str(request.get("discard")), bool(request.get("force")))
        if move == "play":  # meld and discard: both or neither
            melding = any(map(request.get, ("melds", "add", "arrange")))
            laid = self._lay(self.state, seat, request) if melding else self.state
            return game.discard(laid, seat, str(request.get("discard")), bool(request.get("force")))
        if move == "stand_in":
            return self._stand_in(seat, request.get("whose"))
        raise game.GameError(f"Unknown move: {move}")

    def _stand_in(self, seat: str, whose: object) -> dict:
        if seat != self.players[0]:
            raise game.GameError("Only the host can play for someone else.")
        if game.current(self.state) == seat:
            raise game.GameError("It is your turn.")
        if whose != game.current(self.state):  # a double click must not play the next player too
            raise game.GameError("The turn has moved on; look again.")
        return game.stand_in(self.state, game.current(self.state))

    def _lay(self, state: dict, seat: str, request: dict) -> dict:
        groups = [str(text).split() for text in request.get("melds") or []]
        arrange = request.get("arrange")
        if arrange:
            if not self.hints:
                raise game.GameError("Hints are off at this table: list your groups yourself.")
            found = game.advice(state, seat)
            groups = (found["series"]["groups"] if arrange == "series" else found["pairs"]) + groups
        if request.get("loose"):  # from the page: every cluster on the rack is sent; non-groups are skipped
            groups = _valid_only(state, seat, groups)
        layoffs = [_layoff(text) for text in request.get("add") or []]
        if not groups and not layoffs:
            raise game.GameError("There is no valid group to meld.")
        return game.lay(state, seat, groups, layoffs)


def _drawn(emoji: object) -> str:
    if emoji not in reactions.NAMES:
        raise game.GameError(f"No such reaction. Pick one of: {', '.join(reactions.NAMES)}.")
    return str(emoji)


def _check_name(name: str) -> None:
    # Names are shown in terminals and read by AI players, so they stay short and plain.
    plain = all((char.isalnum() or char in "-_") and char not in BLANK_LETTERS for char in name)
    if not (0 < len(name) <= NAME_LENGTH and plain and name[0].isalnum()):
        raise game.GameError(f"A name is 1-{NAME_LENGTH} letters, digits, - or _.")


def _valid_only(state: dict, seat: str, groups: list[list[str]]) -> list[list[str]]:
    okey = okey_of(state["indicator"])
    series = [group for group in groups if read_series(group, okey)]
    pairs = [group for group in groups if read_pair(group, okey)]
    opened = state["opened"][seat]
    if opened:
        return pairs if opened == "pairs" else series
    total = sum(value_of(read_series(group, okey)) for group in series)
    if len(pairs) >= game.OPEN_PAIRS and total < game.OPEN_TOTAL:
        return pairs
    return series or pairs


def _layoff(text: str) -> tuple[str, int | None]:
    """"r9", or "r9:2" to add to group number 2."""
    tile, _, number = str(text).partition(":")
    return tile, int(number) - 1 if number else None


class Handler(BaseHTTPRequestHandler):
    table: Table

    def do_GET(self) -> None:
        if not self._local():
            return
        url = urlsplit(self.path)
        if url.path == "/":
            self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/reactions.js":
            self._send(DRAWINGS.read_bytes(), "text/javascript; charset=utf-8")
        elif url.path == "/state":
            self._answer(lambda: self.table.view(parse_qs(url.query).get("seat", [None])[0]))
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        # Requiring JSON stops another website from silently making moves through the browser.
        if not self._local() or self.headers.get("Content-Type") != "application/json":
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.path != "/move":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._answer(lambda: self.table.act(self._request()))

    def _request(self) -> dict:
        length = max(0, min(int(self.headers.get("Content-Length") or 0), MAX_BODY))
        return json.loads(self.rfile.read(length))

    def _answer(self, make: Callable[[], dict]) -> None:
        try:
            body = make()
        except game.PenaltyWarning as warning:
            self._json({"warning": str(warning)}, HTTPStatus.CONFLICT)
        except game.GameError as error:
            self._json({"error": str(error)}, HTTPStatus.CONFLICT)
        except (ValueError, TypeError, AttributeError, IndexError, KeyError):
            self._json({"error": "Could not read the request."}, HTTPStatus.BAD_REQUEST)
        else:
            self._json(body)

    def _local(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host in ("127.0.0.1", "localhost"):
            return True
        self.send_error(HTTPStatus.FORBIDDEN)
        return False

    def _json(self, body: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def _send(self, body: bytes, kind: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")  # no other site may put the table in a frame
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass  # the page asks every second; requests are not logged


class Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR would let a second server take the same port without any error.
    allow_reuse_address = sys.platform != "win32"


def serve(table: Table, port: int = PORT) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"table": table})
    return Server(("127.0.0.1", port), handler)


def run(port: int, host: str, hints: bool, open_page: bool) -> None:
    try:
        table = Table(host, hints=hints)
        running = serve(table, port)
    except game.GameError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit(f"Port {port} is busy: a table may already be open. Close it, or set OKEY_PORT.")
    address = f"http://127.0.0.1:{running.server_port}"
    print(f"Okey table: {address}  (Ctrl+C closes it; the game is gone when it closes)", flush=True)
    if open_page:
        webbrowser.open(address)
    try:
        running.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        running.server_close()
