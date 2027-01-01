"""The best arrangement of a hand: the highest-scoring runs and sets, and the most pairs."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from itertools import combinations

from rules import COLORS, NUMBERS, face_of, read_pair, sort_key

Counts = tuple[int, ...]  # how many of each face (colour, number) are in the hand
Group = tuple  # face indices (colour * 13 + number - 1); None stands for the okey
Found = tuple[int, tuple[tuple[str, ...], ...]]  # (total, groups)
RUN_LENGTHS = (3, 4, 5)  # a longer run can always be split into these


class _Solver:
    """The memo table lives for one call only, to keep memory use small."""

    def __init__(self, by_count: bool) -> None:
        self.by_count = by_count  # True: most tiles; False: highest total
        self.memo: dict[tuple[Counts, int], tuple[int, int, tuple[Group, ...]]] = {}

    def gain(self, group: Group, value: int) -> tuple[int, int]:
        return (len(group), value) if self.by_count else (value, len(group))

    def best(self, counts: Counts, jokers: int) -> tuple[int, int, tuple[Group, ...]]:
        key = counts, jokers
        if key in self.memo:
            return self.memo[key]
        first = next((i for i, count in enumerate(counts) if count), None)
        if first is None:
            return 0, 0, ()
        best = self.best(_take(counts, first), jokers)  # the case where the first tile stays loose
        for rest, used, group, value in _groups(counts, first, jokers):
            main, tie, groups = self.best(rest, jokers - used)
            gain = self.gain(group, value)
            if (main + gain[0], tie + gain[1]) > best[:2]:
                best = main + gain[0], tie + gain[1], (group, *groups)
        self.memo[key] = best
        return best


def best_series(tiles: list[str], okey: str, must: str | None = None) -> dict:
    """{"total", "groups"}: the arrangement that lays the whole hand if there is one, else the highest total.

    One tile is always left out to discard. A `must` tile is in one of the groups; if it cannot be, the
    result is empty.
    """
    total, groups = _arrange(tuple(sorted(tiles)), okey, must)
    return {"total": total, "groups": [list(group) for group in groups]}


@lru_cache(maxsize=128)
def _arrange(tiles: tuple[str, ...], okey: str, must: str | None) -> Found:
    found = _search(tiles, okey, must)
    if _laid(found) < len(tiles):
        return found
    options = []  # every tile is in a group: try setting each one aside as the discard
    for spare in sorted(set(tiles)):
        rest = list(tiles)
        rest.remove(spare)
        if must is None or must in rest:
            options.append(_search(tuple(rest), okey, must))
    return max(options, key=lambda option: (_laid(option), option[0]), default=(0, ()))


def _laid(found: Found) -> int:
    return sum(map(len, found[1]))


def _search(tiles: tuple[str, ...], okey: str, must: str | None) -> Found:
    most = _solve(tiles, okey, must, by_count=True)
    return most if len(tiles) - _laid(most) <= 1 else _solve(tiles, okey, must, by_count=False)


def _solve(tiles: tuple[str, ...], okey: str, must: str | None, by_count: bool) -> Found:
    counts, jokers = _split(tiles, okey)
    solver = _Solver(by_count)
    face = face_of(must, okey) if must else None
    if face is None:
        main, tie, groups = solver.best(counts, jokers)
    else:  # try every group that `must` can be part of
        options = []
        for rest, used, group, value in _groups(counts, _index(face), jokers):
            main, tie, others = solver.best(rest, jokers - used)
            gain = solver.gain(group, value)
            options.append((main + gain[0], tie + gain[1], (group, *others)))
        main, tie, groups = max(options, key=lambda option: option[:2], default=(0, 0, ()))
    codes = _codes(groups, tiles, okey, must)
    if must and not any(must in group for group in codes):
        return 0, ()
    return (tie if by_count else main), codes


def best_pairs(tiles: list[str], okey: str, must: str | None = None) -> list[list[str]]:
    """The most pairs. Okeys go with the highest loose tiles. A `must` tile is inside one of the pairs."""
    if must and must != okey:
        rest = list(tiles)
        rest.remove(must)
        partners = [tile for tile in rest if read_pair([must, tile], okey)]
        if partners:
            partner = min(partners, key=lambda tile: tile == okey)  # the real twin first, else the okey
            rest.remove(partner)
            return sorted([[must, partner], *best_pairs(rest, okey)], key=lambda pair: sort_key(pair[0], okey))
    by_face: dict = {}
    jokers = [tile for tile in tiles if tile == okey]
    for tile in tiles:
        if tile != okey:
            by_face.setdefault(face_of(tile, okey), []).append(tile)
    pairs, singles = [], []
    for same in by_face.values():
        pairs += [same[i : i + 2] for i in range(0, len(same) - 1, 2)]
        singles += same[len(same) - len(same) % 2 :]
    singles.sort(key=lambda tile: face_of(tile, okey)[1], reverse=True)
    while jokers and singles:
        pairs.append([singles.pop(0), jokers.pop()])
    if len(jokers) == 2:
        pairs.append(jokers)
    if must == okey and pairs and not any(okey in pair for pair in pairs):
        pairs[0] = [okey, pairs[0][0]]  # only real pairs: the taken okey takes the place of one tile
    return sorted(pairs, key=lambda pair: sort_key(pair[0], okey))


def pairs_with(tiles: list[str], okey: str, tile: str) -> int:
    """The most pairs in an arrangement that uses `tile`; 0 if it has no partner."""
    rest = list(tiles)
    rest.remove(tile)
    counts = [0]
    for partner in {t for t in rest if read_pair([tile, t], okey)}:
        others = list(rest)
        others.remove(partner)
        counts.append(1 + len(best_pairs(others, okey)))
    return max(counts)


def _index(face: tuple[str, int]) -> int:
    return COLORS.index(face[0]) * NUMBERS + face[1] - 1


def _split(tiles: list[str] | tuple[str, ...], okey: str) -> tuple[Counts, int]:
    counts = [0] * (len(COLORS) * NUMBERS)
    jokers = 0
    for tile in tiles:
        face = face_of(tile, okey)
        if face is None:
            jokers += 1
        else:
            counts[_index(face)] += 1
    return tuple(counts), jokers


def _codes(groups: tuple[Group, ...], tiles: tuple[str, ...], okey: str, must: str | None) -> tuple:
    """Turns face indices back into the tiles held (maybe a false joker); the first group gets `must`."""
    pool: dict[int, list[str]] = {}
    for tile in sorted(tiles, key=lambda tile: tile == must):
        face = face_of(tile, okey)
        if face:
            pool.setdefault(_index(face), []).append(tile)
    return tuple(tuple(okey if i is None else pool[i].pop() for i in group) for group in groups)


def _take(counts: Counts, index: int) -> Counts:
    return counts[:index] + (counts[index] - 1,) + counts[index + 1 :]


def _groups(counts: Counts, pivot: int, jokers: int) -> Iterator[tuple[Counts, int, Group, int]]:
    """Every group containing the tile at `pivot`: (tiles left, okeys used, group, its total)."""
    color, place = divmod(pivot, NUMBERS)
    number = place + 1
    without = _take(counts, pivot)
    yield from _sets(without, color, number, jokers)
    for length in RUN_LENGTHS:
        for start in range(max(1, number - length + 1), min(number, NUMBERS - length + 1) + 1):
            places = [color * NUMBERS + n - 1 if n != number else -1 for n in range(start, start + length)]
            value = sum(range(start, start + length))
            for rest, used, filled in _fill(without, places, jokers):
                yield rest, used, tuple(pivot if i == -1 else i for i in filled), value


def _sets(counts: Counts, color: int, number: int, jokers: int) -> Iterator[tuple[Counts, int, Group, int]]:
    pivot = color * NUMBERS + number - 1
    others = [c * NUMBERS + number - 1 for c in range(len(COLORS)) if c != color and counts[c * NUMBERS + number - 1]]
    for size in range(len(others) + 1):
        for chosen in combinations(others, size):
            rest = counts
            for index in chosen:
                rest = _take(rest, index)
            for wild in range(jokers + 1):
                total = 1 + size + wild
                if 3 <= total <= 4:
                    yield rest, wild, (pivot, *chosen, *(None,) * wild), number * total


def _fill(counts: Counts, places: list[int], jokers: int, used: int = 0) -> Iterator[tuple[Counts, int, Group]]:
    """Every way to fill a run's places with a held tile or an okey; -1 is already held."""
    if not places:
        yield counts, used, ()
        return
    head, tail = places[0], places[1:]
    if head == -1:
        for rest, total, filled in _fill(counts, tail, jokers, used):
            yield rest, total, (-1, *filled)
        return
    if counts[head]:
        for rest, total, filled in _fill(_take(counts, head), tail, jokers, used):
            yield rest, total, (head, *filled)
    if used < jokers:
        for rest, total, filled in _fill(counts, tail, jokers, used + 1):
            yield rest, total, (None, *filled)
