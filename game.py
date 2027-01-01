"""The state of a 101 Okey game and its moves. Every move returns a new state and leaves the old one alone."""

from __future__ import annotations

import copy
import random
from collections import Counter

import solver
from rules import (FALSE_OKEY, deck, extend, face_of, hand_value, okey_of, playable, read_pair, read_series,
                   sort_key, value_of)

HANDS = 3
OPEN_TOTAL = 101
OPEN_PAIRS = 5
PENALTY = 101
UNOPENED = 202
LOG_SHOWN = 8


class GameError(Exception):
    """A mistake the player can fix; the message is shown as it is."""


def new_game(rng: random.Random, players: list[str]) -> dict:
    """`players[0]` is the host and keeps the first seat; the others are shuffled, which draws the partners."""
    others = list(players[1:])
    rng.shuffle(others)  # partners are the players sitting opposite each other
    seats = [players[0], *others]
    return _deal(seats, dict.fromkeys(seats, 0), 1, rng.randrange(len(seats)), rng)


def next_hand(state: dict, rng: random.Random) -> dict:
    if state["stage"] != "over":
        raise GameError("This hand is not over yet.")
    if state["hand_no"] >= HANDS:
        return new_game(rng, state["seats"])
    step = 1 if state["result"]["winner"] else 0  # a hand nobody wins is restarted by the same player
    starter = (state["starter"] + step) % len(state["seats"])
    return _deal(state["seats"], dict(state["totals"]), state["hand_no"] + 1, starter, rng)


def _deal(seats: list[str], totals: dict, hand_no: int, starter: int, rng: random.Random) -> dict:
    tiles = deck()
    rng.shuffle(tiles)
    indicator = next(tile for tile in tiles if tile != FALSE_OKEY)
    tiles.remove(indicator)
    hands = {}
    for place, seat in enumerate(seats):
        size = 22 if place == starter else 21
        hands[seat], tiles = tiles[:size], tiles[size:]
    return {
        "seats": seats, "totals": totals, "hand_no": hand_no, "starter": starter, "turn": starter,
        "stage": "play", "indicator": indicator, "hands": hands, "pile": tiles,
        "discards": {seat: [] for seat in seats}, "table": [], "opened": dict.fromkeys(seats),
        "opened_now": False, "taken": None, "penalties": dict.fromkeys(seats, 0), "result": None,
        "log": [f"Hand {hand_no} dealt; {seats[starter]} starts."],
    }


def finished(state: dict) -> bool:
    """Whether the last hand of the game has been played."""
    return state["stage"] == "over" and state["hand_no"] >= HANDS


def current(state: dict) -> str:
    return state["seats"][state["turn"]]


def left_of(state: dict, seat: str) -> str:
    """The player whose discard you may take: the one who played before you."""
    return state["seats"][state["seats"].index(seat) - 1]


def partner_of(state: dict, seat: str) -> str:
    return state["seats"][(state["seats"].index(seat) + 2) % len(state["seats"])]


def draw(state: dict, seat: str, source: str) -> dict:
    new = _moving(state, seat, "draw")
    if source == "pile":
        if not new["pile"]:
            new["log"].append("The pile is empty; the hand is over.")
            return _end(new, None)
        new["hands"][seat].append(new["pile"].pop())
        new["log"].append(f"{seat} drew from the pile.")
    elif source == "left":
        thrown = new["discards"][left_of(new, seat)]
        if not thrown:
            raise GameError("There is no discard on your left.")
        if not usable(new, seat, thrown[-1]):
            raise GameError(f"You cannot meld {thrown[-1]} in this turn; draw from the pile.")
        new["taken"] = thrown.pop()
        new["hands"][seat].append(new["taken"])
        new["log"].append(f"{seat} took {new['taken']} from the left.")
    else:
        raise GameError("Draw from where: pile or left.")
    new["stage"] = "play"
    return new


def usable(state: dict, seat: str, tile: str) -> bool:
    """Whether the discard on the left can be melded in this turn."""
    okey = okey_of(state["indicator"])
    hand = [*state["hands"][seat], tile]
    opened = state["opened"][seat]
    if opened and _reaches(hand, state["table"], tile, okey):
        return True
    pairs = solver.pairs_with(hand, okey, tile) if len(hand) > 2 else 0  # a tile must remain to discard
    if opened == "pairs":
        return pairs > 0
    found = solver.best_series(hand, okey, tile)
    laid = sum(map(len, found["groups"]))
    if opened == "series":
        return laid > 0
    return found["total"] >= OPEN_TOTAL or (laid > 0 and len(hand) - laid == 1) or pairs >= OPEN_PAIRS


def _reaches(hand: list[str], table: list[dict], tile: str, okey: str) -> bool:
    """Whether `tile` can be added to a group on the table, after other held tiles if that is needed.

    Only a run of its own colour can grow towards a tile, so the numbers in between are what is needed.
    """
    if playable(tile, table, okey):
        return len(hand) > 1
    face = face_of(tile, okey)
    if face is None:
        return False
    rest = list(hand)
    rest.remove(tile)
    held = {face_of(other, okey) for other in rest}
    wild = rest.count(okey)
    for group in table:
        if group["kind"] != "run" or group["color"] != face[0]:
            continue
        start, end = group["start"], group["start"] + len(group["tiles"]) - 1
        between = range(end + 1, face[1]) if face[1] > end else range(face[1] + 1, start)
        missing = sum((face[0], number) not in held for number in between)
        if between and missing <= wild and len(rest) > len(between):  # one tile stays to be discarded
            return True
    return False


def take_back(state: dict, seat: str) -> dict:
    new = _moving(state, seat, "play")
    tile = new["taken"]
    if tile is None:
        raise GameError("You have no taken tile to give back.")
    new["hands"][seat].remove(tile)
    new["discards"][left_of(new, seat)].append(tile)
    new["taken"], new["stage"] = None, "draw"
    new["log"].append(f"{seat} put {tile} back.")
    return new


def lay(state: dict, seat: str, groups: list[list[str]], layoffs: tuple | list = ()) -> dict:
    """Melds groups (opening if it is the first time) and/or adds tiles. `layoffs`: (tile, group index or None)."""
    new = _moving(state, seat, "play")
    was_open = new["opened"][seat]
    built = _lay_groups(new, seat, groups) if groups else []
    if was_open:  # an opening is logged with its total; later groups would otherwise go unmentioned
        new["log"] += [f"{seat} laid {' '.join(group['tiles'])}." for group in built]
    if layoffs:
        _lay_offs(new, seat, list(layoffs))
    taken = new["taken"]
    if taken:  # a taken tile goes down with the first meld; when opening, inside your own groups
        gone = Counter(new["hands"][seat])[taken] < Counter(state["hands"][seat])[taken]
        if built and not was_open:
            gone = any(taken in group["tiles"] for group in built)
        if not gone:
            raise GameError(f"{taken}, taken from the left, must be part of this meld (include its group).")
        new["taken"] = None
    if built and not was_open:
        _check_opening(new, seat, built)
    if not new["hands"][seat]:
        raise GameError("Keep one tile to discard.")
    return new


def _lay_groups(new: dict, seat: str, groups: list[list[str]]) -> list[dict]:
    okey = okey_of(new["indicator"])
    mode = new["opened"][seat] or ("pairs" if all(len(tiles) == 2 for tiles in groups) else "series")
    reader = read_pair if mode == "pairs" else read_series
    built = []
    for tiles in groups:
        for tile in tiles:
            _remove(new, seat, tile)
        group = reader(list(tiles), okey)
        if group is None:
            what = "pair" if mode == "pairs" else "group"
            raise GameError(f"Not a valid {what}: {' '.join(tiles)}")
        built.append({**group, "owner": seat})
    if new["opened"][seat] is None:
        new["opened"][seat], new["opened_now"] = mode, True
    new["table"].extend(built)
    return built


def _check_opening(new: dict, seat: str, built: list[dict]) -> None:
    if new["opened"][seat] == "pairs":
        if len(built) < OPEN_PAIRS:
            raise GameError(f"Opening with pairs needs at least 5 pairs (you gave {len(built)}).")
        note = f"{seat} opened with {len(built)} pairs."
    else:
        total = sum(value_of(group) for group in built)
        if total < OPEN_TOTAL and len(new["hands"][seat]) > 1:
            raise GameError(f"Your total is {total}: opening needs 101.")
        note = f"{seat} opened with {total}."
    new["log"].append(note)


def _lay_offs(new: dict, seat: str, pending: list) -> None:
    """Adds the tiles, retrying so that a tile which fits only after another one works in any order."""
    if new["opened"][seat] is None:
        raise GameError("You cannot add tiles before you open.")
    for tile, _ in pending:
        if tile not in new["hands"][seat]:
            raise GameError(f"You do not have {tile}.")
    while pending:
        waiting = [(tile, index) for tile, index in pending if not _lay_off(new, seat, tile, index)]
        if len(waiting) == len(pending):
            raise GameError(f"{waiting[0][0]} cannot be added there.")
        pending = waiting


def _lay_off(new: dict, seat: str, tile: str, index: int | None) -> bool:
    okey = okey_of(new["indicator"])
    table = new["table"]
    runs_first = sorted(range(len(table)), key=lambda place: table[place]["kind"] != "run")  # runs can chain on
    for place in runs_first if index is None else [index]:
        grown = extend(table[place], tile, okey) if 0 <= place < len(table) else None
        if grown:
            _remove(new, seat, tile)
            table[place] = grown
            new["log"].append(f"{seat} added {tile}.")
            return True
    return False


def penalty_reason(state: dict, tile: str) -> str | None:
    okey = okey_of(state["indicator"])
    if tile == okey:
        return "the okey"
    return "playable on the table" if playable(tile, state["table"], okey) else None


def discard(state: dict, seat: str, tile: str) -> dict:
    new = _moving(state, seat, "play")
    if new["taken"]:
        raise GameError(f"{new['taken']}, taken from the left, must go down in this turn (or put it back).")
    _remove(new, seat, tile)
    new["discards"][seat].append(tile)
    new["log"].append(f"{seat} discarded {tile}.")
    if not new["hands"][seat]:
        from_hand = new["opened_now"] and all(kind is None for name, kind in new["opened"].items() if name != seat)
        return _end(new, seat, last=tile, from_hand=from_hand)
    reason = penalty_reason(new, tile)
    if reason:
        new["penalties"][seat] += PENALTY
        new["log"].append(f"{seat} discarded a tile that was {reason}: 101 penalty.")
    if all(kind == "pairs" for kind in new["opened"].values()):
        new["log"].append("All four opened with pairs; the hand is over.")
        return _end(new, None)
    new["turn"] = (new["turn"] + 1) % len(new["seats"])
    new["stage"], new["opened_now"] = "draw", False
    return new


def stand_in(state: dict, seat: str) -> dict:
    """Plays for someone who cannot: draws from the pile and discards a tile that costs no penalty."""
    if state["stage"] != "over" and current(state) == seat and state["taken"]:
        state = take_back(state, seat)
    if state["stage"] == "draw":
        state = draw(state, seat, "pile")
        if state["stage"] == "over":
            return state
    hand = state["hands"][seat]
    tile = next((t for t in (hand[-1], *hand) if penalty_reason(state, t) is None), hand[-1])
    return discard(state, seat, tile)


def _end(new: dict, winner: str | None, last: str | None = None, from_hand: bool = False) -> dict:
    multiplier = 1
    if winner:
        paired = new["opened"][winner] == "pairs"
        okey_last = last == okey_of(new["indicator"])
        multiplier = (2 if okey_last else 1) * (2 if paired else 1) * (2 if from_hand else 1)
        new["log"].append(f"{winner} went out (x{multiplier}).")
    points = {seat: _left_points(new, seat, multiplier) for seat in new["seats"]}
    if winner:  # the winner scores minus, their partner nothing; with no winner everyone writes their tiles
        points[winner], points[partner_of(new, winner)] = -PENALTY * multiplier, 0
    points = {seat: value + new["penalties"][seat] for seat, value in points.items()}
    new["totals"] = {seat: new["totals"][seat] + points[seat] for seat in new["seats"]}
    new["result"] = {"winner": winner, "multiplier": multiplier, "points": points}
    new["stage"], new["taken"] = "over", None
    return new


def _left_points(state: dict, seat: str, multiplier: int) -> int:
    """What a player left holding tiles scores: 202 if unopened, double if opened with pairs."""
    kind = state["opened"][seat]
    if kind is None:
        return UNOPENED * multiplier
    left = hand_value(state["hands"][seat], okey_of(state["indicator"]))
    return left * multiplier * (2 if kind == "pairs" else 1)


def advice(state: dict, seat: str) -> dict:
    """The program's hints: best arrangements, tiles that can be added and tiles that would cost a penalty."""
    okey = okey_of(state["indicator"])
    hand = sorted(state["hands"][seat], key=lambda tile: sort_key(tile, okey))
    layoffs = []
    for tile in dict.fromkeys(hand):
        place = next((i for i, group in enumerate(state["table"]) if extend(group, tile, okey)), None)
        if place is not None:
            layoffs.append([tile, place + 1])
    thrown = state["discards"][left_of(state, seat)]
    waiting = state["stage"] == "draw" and current(state) == seat
    taken = state["taken"] if current(state) == seat else None
    pairs = solver.best_pairs(hand, okey, taken)
    if pairs and 2 * len(pairs) == len(hand):  # the whole hand: keep one pair back so a tile can be discarded
        pairs.remove(next(pair for pair in pairs if taken not in pair or len(pairs) == 1))
    series = solver.best_series(hand, okey, taken)
    if not series["groups"]:
        series = solver.best_series(hand, okey)
    return {
        "series": series, "pairs": pairs, "adds": layoffs,
        "penalised": [tile for tile in dict.fromkeys(hand) if penalty_reason(state, tile)],
        "can_take": usable(state, seat, thrown[-1]) if waiting and thrown else False,
    }


def _since_own_turn(log: list[str], seat: str) -> list[str]:
    """Everything since `seat` last discarded, so nothing thrown or laid goes unseen; never less than LOG_SHOWN."""
    own = (i for i in range(len(log) - 1, -1, -1) if log[i].startswith(f"{seat} discarded "))
    return log[min(next(own, 0), max(len(log) - LOG_SHOWN, 0)):]


def view(state: dict, seat: str, hints: bool = True) -> dict:
    """Everything one player may see. Other hands are shown only when the hand is over."""
    okey = okey_of(state["indicator"])
    ordered = lambda hand: sorted(hand, key=lambda tile: sort_key(tile, okey))
    over = state["stage"] == "over"
    return {
        "seat": seat, "seats": state["seats"], "partner": partner_of(state, seat), "hand_no": state["hand_no"],
        "hands_total": HANDS, "turn": current(state), "stage": state["stage"], "indicator": state["indicator"],
        "okey": okey, "pile": len(state["pile"]), "hand": ordered(state["hands"][seat]),
        "left": left_of(state, seat), "tops": {s: (d[-1] if d else None) for s, d in state["discards"].items()},
        "sizes": {s: len(h) for s, h in state["hands"].items()}, "opened": state["opened"],
        "table": state["table"], "totals": state["totals"], "penalties": state["penalties"],
        "taken": state["taken"] if current(state) == seat else None, "log": _since_own_turn(state["log"], seat),
        "result": state["result"], "hints": hints,
        "advice": advice(state, seat) if hints and not over else None,
        "revealed": {s: ordered(h) for s, h in state["hands"].items()} if over else None,
    }


def _moving(state: dict, seat: str, stage: str) -> dict:
    if state["stage"] == "over":
        raise GameError("This hand is over. A new one has to be dealt.")
    if seat != current(state):
        raise GameError(f"It is not your turn: {current(state)} is playing.")
    if state["stage"] != stage:
        raise GameError("Draw a tile first." if state["stage"] == "draw" else
                        "You already drew; now meld if you like and discard.")
    return copy.deepcopy(state)


def _remove(state: dict, seat: str, tile: str) -> None:
    if tile not in state["hands"][seat]:
        raise GameError(f"You do not have {tile}.")
    state["hands"][seat].remove(tile)
