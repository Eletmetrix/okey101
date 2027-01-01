"""101 Okey tiles, groups and adding to groups. Holds no state.

A tile is a short code: colour letter + number ("r7", "k13"), or "fj" for a false joker.
"""

from __future__ import annotations

COLORS = "rybk"  # red, yellow, blue, black
NUMBERS = 13
FALSE_OKEY = "fj"  # the false joker: stands for the okey's printed value, is not wild
JOKER_IN_HAND = 101

Face = tuple[str, int]


def deck() -> list[str]:
    faces = [f"{color}{number}" for color in COLORS for number in range(1, NUMBERS + 1)]
    return faces * 2 + [FALSE_OKEY] * 2


def okey_of(indicator: str) -> str:
    return f"{indicator[0]}{int(indicator[1:]) % NUMBERS + 1}"


def face_of(tile: str, okey: str) -> Face | None:
    """What the tile counts as. The okey is wild: its value depends on where it is put (None)."""
    if tile == okey:
        return None
    written = okey if tile == FALSE_OKEY else tile
    return written[0], int(written[1:])


def sort_key(tile: str, okey: str) -> tuple[int, int, str]:
    written = okey if tile == FALSE_OKEY else tile
    return COLORS.index(written[0]), int(written[1:]), tile


def hand_value(tiles: list[str], okey: str) -> int:
    return sum(JOKER_IN_HAND if tile == okey else face_of(tile, okey)[1] for tile in tiles)


def read_pair(tiles: list[str], okey: str) -> dict | None:
    faces = {face for tile in tiles if (face := face_of(tile, okey))}
    if len(tiles) != 2 or len(faces) > 1:
        return None
    return {"kind": "pair", "tiles": list(tiles)}


def read_series(tiles: list[str], okey: str) -> dict | None:
    """A run or a set (same number). If the tiles make both, the one worth more."""
    found = [group for group in (_read_run(tiles, okey), _read_set(tiles, okey)) if group]
    return max(found, key=value_of, default=None)


def value_of(group: dict) -> int:
    if group["kind"] == "run":
        return sum(range(group["start"], group["start"] + len(group["tiles"])))
    return group["number"] * len(group["tiles"]) if group["kind"] == "set" else 0


def _read_set(tiles: list[str], okey: str) -> dict | None:
    naturals = [face for tile in tiles if (face := face_of(tile, okey))]
    numbers = {number for _, number in naturals}
    colors = {color for color, _ in naturals}
    if not 3 <= len(tiles) <= 4 or len(numbers) != 1 or len(colors) != len(naturals):
        return None
    return {"kind": "set", "number": numbers.pop(), "tiles": list(tiles)}


def _read_run(tiles: list[str], okey: str) -> dict | None:
    """The given order if it is valid; otherwise okeys fill the gaps and any spare ones go on top."""
    faces = [face_of(tile, okey) for tile in tiles]
    naturals = [face for face in faces if face]
    colors = {color for color, _ in naturals}
    if len(tiles) < 3 or len(colors) != 1:
        return None
    run = {"kind": "run", "color": colors.pop()}
    starts = {face[1] - place for place, face in enumerate(faces) if face}
    if len(starts) == 1:
        start = min(starts)
        if 1 <= start <= NUMBERS - len(tiles) + 1:
            return {**run, "start": start, "tiles": list(tiles)}
    numbers = sorted(number for _, number in naturals)
    start = min(numbers[0], NUMBERS - len(tiles) + 1)
    if len(set(numbers)) != len(numbers) or numbers[-1] - numbers[0] >= len(tiles) or start < 1:
        return None
    by_number = {face[1]: tile for tile, face in zip(tiles, faces) if face}
    jokers = [tile for tile, face in zip(tiles, faces) if not face]
    ordered = [by_number[n] if n in by_number else jokers.pop() for n in range(start, start + len(tiles))]
    return {**run, "start": start, "tiles": ordered}


def extend(group: dict, tile: str, okey: str) -> dict | None:
    """The bigger group if the tile can be added to this one, else None. Nothing is added to pairs."""
    face = face_of(tile, okey)
    tiles = group["tiles"]
    if group["kind"] == "set":
        present = {f[0] for t in tiles if (f := face_of(t, okey))}
        fits = len(tiles) < 4 and (face is None or (face[1] == group["number"] and face[0] not in present))
        return {**group, "tiles": [*tiles, tile]} if fits else None
    if group["kind"] != "run":
        return None
    above, below = group["start"] + len(tiles), group["start"] - 1
    if above <= NUMBERS and face in (None, (group["color"], above)):
        return {**group, "tiles": [*tiles, tile]}
    if below >= 1 and face in (None, (group["color"], below)):
        return {**group, "start": below, "tiles": [tile, *tiles]}
    return None


def playable(tile: str, table: list[dict], okey: str) -> bool:
    return any(extend(group, tile, okey) for group in table)
