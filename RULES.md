# 101 Okey, as this table plays it

Four players in two teams. Partners sit opposite and are drawn by lot when a game starts. Based on
[pagat.com's 101 Okey](https://pagat.com/rummy/okey101.html); the differences are marked **(house rule)**.

## Tiles

- 106 tiles: red (`r`), yellow (`y`), blue (`b`), black (`k`), numbers 1-13, two of each, plus two false jokers (`fj`).
- One tile is turned up: the **indicator**. The **okey** is the next number of the same colour (after 13 comes 1).
  The okey tiles are wild.
- A **false joker** is not wild: it stands for the okey's printed value. With indicator `b7`, `fj` is a plain `b8`.

## Turn

Everyone gets 21 tiles and the starter 22; 20 stay in the pile. Turns pass to the right. A turn is: draw a tile
(from the pile, or the discard on your left), meld and add if you can, discard one tile. The starter does not draw
on the first turn.

## Groups

- **Set:** 3 or 4 tiles of the same number, all different colours.
- **Run:** 3 or more consecutive numbers of one colour. 1 is low only: 1-2-3 yes, 12-13-1 no.
- **Pair:** two identical tiles. The okey can stand for the missing tile in any group.

## Opening

- With **series**: groups worth at least **101** in one turn (the okey counts as the tile it replaces).
- With **pairs**: at least **5 pairs** in one turn.
- Laying your whole hand and discarding the last tile counts, even below 101.

| Who | New series | New pairs | Add to series on the table |
|---|---|---|---|
| Not opened | no | no | no |
| Opened with series | yes, any total | no | yes, anyone's |
| Opened with pairs | no | yes | yes, anyone's |

Nothing is added to pairs. An okey on the table stays where it is.

## Taking the left discard

Only if you meld it in the same turn; if you have not opened, it must be inside your opening groups. The program
refuses a take that cannot be used, without a penalty **(house rule)**.

## Penalties (101 each)

Discarding the okey, or discarding a tile that could be added to a group on the table. Neither applies to the tile
you go out with.

## End of a hand

The player who discards their last tile goes out. Tiles left in a hand count their numbers; an okey counts 101.
Lower totals are better.

| How it ended | Winner | Opened, series | Opened, pairs | Not opened |
|---|---|---|---|---|
| Plain | -101 | tiles | tiles x2 | 202 |
| Last tile okey **or** winner opened with pairs | -202 | tiles x2 | tiles x4 | 404 |
| Last tile okey **and** winner opened with pairs | -404 | tiles x4 | tiles x8 | 808 |

- Going out from a closed hand, before anyone else has opened, doubles the multiplier again.
- The winner's partner writes no tiles, only their penalties **(house rule)**.
- If the pile is empty and the player to move does not take the discard, or all four opened with pairs, nobody wins
  and everyone writes the "Plain" row: tiles, double for pairs, 202 if not opened **(house rule)**. The same player
  starts the next hand.
- A game is **3 hands** **(house rule)**. The team with the lower total wins.
