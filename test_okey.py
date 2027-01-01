"""Tests. Run in the project folder: python -m unittest

Most rule examples use indicator b7, which makes b8 the okey (the wild tile).
"""

from __future__ import annotations

import json
import os
import random
import socket
import subprocess
import sys
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import game
import okey
import reactions
import rules
import server
import solver

HERE = Path(__file__).parent
OKEY = "b8"
SEATS = ["Sam", "Ada", "Bo", "Cy"]  # partners sit opposite: Sam-Bo, Ada-Cy
OPENING = ["r10 r11 r12 r13", "y12 b12 k12"]  # 46 + 36


def tiles(text: str) -> list[str]:
    return text.split()


def group(text: str, owner: str = "Sam") -> dict:
    return {**rules.read_series(tiles(text), OKEY), "owner": owner}


def setup(hands: dict, *, turn: str = "Ada", stage: str = "play", table: tuple = (), opened: dict | None = None,
          penalties: dict | None = None, pile: str | None = None) -> dict:
    state = game.new_game(random.Random(1), SEATS)
    return {
        **state, "seats": SEATS, "turn": SEATS.index(turn), "starter": 0, "stage": stage, "indicator": "b7",
        "hands": {seat: tiles(hands.get(seat, "r1 y3 b5 k7")) for seat in SEATS},
        "table": [group(text) for text in table], "opened": {**dict.fromkeys(SEATS), **(opened or {})},
        "penalties": {**dict.fromkeys(SEATS, 0), **(penalties or {})}, "totals": dict.fromkeys(SEATS, 0),
        "discards": {seat: [] for seat in SEATS}, "pile": state["pile"] if pile is None else tiles(pile),
    }


def opening(last: str) -> tuple[dict, list[list[str]]]:
    groups = [*OPENING, last]
    return setup({"Ada": f"{' '.join(groups)} k3 k9"}), [tiles(text) for text in groups]


class Rules(unittest.TestCase):
    def test_the_deck_and_the_okey(self) -> None:
        counts = Counter(rules.deck())
        self.assertEqual((sum(counts.values()), len(counts), set(counts.values())), (106, 53, {2}))
        self.assertEqual([rules.okey_of(t) for t in ("b7", "r13")], ["b8", "r1"])

    def test_one_does_not_follow_thirteen(self) -> None:
        self.assertIsNone(rules.read_series(tiles("r12 r13 r1"), OKEY))

    def test_a_set_cannot_hold_a_colour_twice(self) -> None:
        self.assertIsNone(rules.read_series(tiles("r7 y7 y7"), OKEY))

    def test_the_okey_counts_as_the_tile_it_replaces(self) -> None:
        self.assertEqual(rules.value_of(rules.read_series(tiles("b8 r10 r11"), OKEY)), 30)
        self.assertEqual(rules.value_of(rules.read_series(tiles("r12 r13 b8"), OKEY)), 36)
        self.assertEqual(rules.read_series(tiles("r12 r13 b8"), OKEY)["tiles"], tiles("b8 r12 r13"))

    def test_nothing_goes_after_thirteen(self) -> None:
        self.assertIsNone(rules.extend(group("y11 y12 y13"), "y1", OKEY))
        self.assertEqual(rules.extend(group("y11 y12 y13"), "y10", OKEY)["tiles"], tiles("y10 y11 y12 y13"))

    def test_a_set_takes_only_a_missing_colour_and_pairs_take_nothing(self) -> None:
        trio = group("r7 y7 b8")
        self.assertIsNotNone(rules.extend(trio, "k7", OKEY))
        self.assertIsNone(rules.extend(trio, "r7", OKEY))
        self.assertIsNone(rules.extend(rules.read_pair(tiles("r7 r7"), OKEY), "r7", OKEY))


class Arranging(unittest.TestCase):
    def check(self, hand: str, result: dict) -> None:
        used = Counter(tile for found in result["groups"] for tile in found)
        self.assertFalse(used - Counter(tiles(hand)), "a tile not in the hand, or used twice")
        for found in result["groups"]:
            self.assertIsNotNone(rules.read_series(found, OKEY), found)

    def test_the_best_series_arrangement_and_its_total(self) -> None:
        hand = "r10 r11 r12 r13 y12 b12 k12 b6 b7 b8 k1 k3 r2"
        result = solver.best_series(tiles(hand), OKEY)
        self.check(hand, result)
        self.assertEqual(result["total"], 103)

    def test_a_tile_serves_the_group_that_is_worth_more(self) -> None:
        hand = "r11 r12 r13 y13 b13 k13 b8 k2"
        result = solver.best_series(tiles(hand), OKEY)
        self.check(hand, result)
        self.assertEqual(result["total"], 52 + 36)  # four 13s + r11 r12 with the okey as 13

    def test_pairs_use_the_okey_and_the_false_joker_is_a_plain_tile(self) -> None:
        pairs = solver.best_pairs(tiles("r1 r1 y3 y3 b5 b5 k7 k7 r9 b8 k3"), OKEY)
        self.assertEqual(len(pairs), 5)
        self.assertEqual(solver.best_pairs(tiles("fj fj r2"), OKEY), [["fj", "fj"]])

    def test_a_taken_okey_does_not_break_a_pair(self) -> None:
        for hand, count in (("r1 r1 y3 y3 b5 b5 k7 k7 k13 b8", 5), ("r1 r1 y3 y3 b8", 2)):
            pairs = solver.best_pairs(tiles(hand), OKEY, must="b8")
            self.assertEqual(len(pairs), count, pairs)
            self.assertIn("b8", [tile for pair in pairs for tile in pair])


class Opening(unittest.TestCase):
    def test_a_hundred_is_not_enough(self) -> None:
        state, groups = opening("b5 b6 b7")
        with self.assertRaisesRegex(game.GameError, "100"):
            game.lay(state, "Ada", groups)
        self.assertEqual(state["table"], [])

    def test_the_okey_or_the_false_joker_can_complete_103(self) -> None:
        for last in ("b6 b7 b8", "b6 b7 fj"):
            state, groups = opening(last)
            done = game.lay(state, "Ada", groups)
            self.assertEqual((done["opened"]["Ada"], len(done["table"]), done["hands"]["Ada"]),
                             ("series", 3, ["k3", "k9"]))
            self.assertEqual(len(state["hands"]["Ada"]), 12, "the old state must not change")

    def test_five_pairs_open_and_one_of_them_may_use_the_okey(self) -> None:
        pairs = ["r1 r1", "y3 y3", "b5 b5", "k7 k7", "r9 b8"]
        state = setup({"Ada": f"{' '.join(pairs)} k3 k9"})
        done = game.lay(state, "Ada", [tiles(p) for p in pairs])
        self.assertEqual(done["opened"]["Ada"], "pairs")
        with self.assertRaisesRegex(game.GameError, "5 pairs"):
            game.lay(state, "Ada", [tiles(p) for p in pairs[:4]])

    def test_only_an_opened_player_may_add_to_the_table(self) -> None:
        table = ("r6 r7 r8",)
        with self.assertRaisesRegex(game.GameError, "before you open"):
            game.lay(setup({"Ada": "r9 k3"}, table=table), "Ada", [], [("r9", None)])
        paired = setup({"Ada": "r9 k1 k2 k3"}, table=table, opened={"Ada": "pairs"})
        self.assertEqual(game.lay(paired, "Ada", [], [("r9", None)])["table"][0]["tiles"], tiles("r6 r7 r8 r9"))
        with self.assertRaisesRegex(game.GameError, "pair"):
            game.lay(paired, "Ada", [tiles("k1 k2 k3")])

    def test_laying_everything_counts_even_below_101(self) -> None:
        state = setup({"Ada": "r1 r2 r3 y1 y2 y3 k9"})
        done = game.discard(game.lay(state, "Ada", [tiles("r1 r2 r3"), tiles("y1 y2 y3")]), "Ada", "k9")
        self.assertEqual(done["result"]["points"], {"Sam": 404, "Ada": -202, "Bo": 404, "Cy": 0})

    def test_a_group_laid_after_opening_is_logged(self) -> None:
        state = setup({"Ada": "r1 r2 r3 k5 k9"}, opened={"Ada": "series"})
        done = game.lay(state, "Ada", [tiles("r1 r2 r3")])
        self.assertEqual(done["log"][-1], "Ada laid r1 r2 r3.")
        self.assertNotIn("Ada laid r1 r2 r3.", state["log"], "the old state is left as it was")


class Taking(unittest.TestCase):
    def test_the_left_tile_is_taken_only_if_it_can_be_laid_now(self) -> None:
        state = setup({"Ada": "r10 r11 r12 y13 b13 k13 y6 b6 k6 k1 k3"}, stage="draw")
        state["discards"]["Sam"] = ["k9"]
        with self.assertRaisesRegex(game.GameError, "cannot meld"):
            game.draw(state, "Ada", "left")
        state["discards"]["Sam"] = ["r13"]
        taken = game.draw(state, "Ada", "left")
        with self.assertRaisesRegex(game.GameError, "must go down"):
            game.discard(taken, "Ada", "k1")
        returned = game.take_back(taken, "Ada")
        self.assertEqual((returned["stage"], returned["discards"]["Sam"]), ("draw", ["r13"]))
        laid = game.lay(taken, "Ada", [tiles(g) for g in ("r10 r11 r12 r13", "y13 b13 k13", "y6 b6 k6")])
        self.assertIsNone(game.discard(laid, "Ada", "k1")["taken"])

    def test_an_opening_must_contain_the_taken_tile(self) -> None:
        state = setup({"Ada": "r10 r11 r12 r13 y13 b13 k13 y6 b6 k6 y1 y2 k1 k3"}, stage="draw")
        state["discards"]["Sam"] = ["y3"]
        taken = game.draw(state, "Ada", "left")
        with self.assertRaisesRegex(game.GameError, "y3"):
            game.lay(taken, "Ada", [tiles(g) for g in ("r10 r11 r12 r13", "y13 b13 k13", "y6 b6 k6")])

    def test_with_an_empty_pile_everyone_writes_what_is_left(self) -> None:
        state = setup({"Ada": "b8 k3", "Bo": "r5 r9", "Sam": "r1"}, stage="draw", pile="",
                      opened={"Ada": "series", "Bo": "pairs"}, penalties={"Sam": 101})
        over = game.draw(state, "Ada", "pile")
        self.assertEqual((over["stage"], over["result"]["winner"]), ("over", None))
        self.assertEqual(over["result"]["points"], {"Sam": 303, "Ada": 104, "Bo": 28, "Cy": 202})


class Discarding(unittest.TestCase):
    def test_a_playable_tile_or_the_okey_costs_101_at_once(self) -> None:
        done = game.discard(setup({"Ada": "r9 k3"}, table=("r6 r7 r8",)), "Ada", "r9")
        self.assertEqual((done["penalties"]["Ada"], done["turn"], done["stage"]), (101, 2, "draw"))
        self.assertIn("playable on the table: 101 penalty", done["log"][-1])
        self.assertEqual(game.discard(setup({"Ada": "b8 k3"}), "Ada", "b8")["penalties"]["Ada"], 101)

    def test_the_last_tile_is_never_penalised(self) -> None:
        state = setup({"Ada": "r9"}, table=("r6 r7 r8",), opened={"Ada": "series"})
        over = game.discard(state, "Ada", "r9")
        self.assertEqual((over["result"]["winner"], over["penalties"]["Ada"]), ("Ada", 0))

    def test_only_the_player_in_turn_moves_and_in_order(self) -> None:
        with self.assertRaisesRegex(game.GameError, "not your turn"):
            game.discard(setup({}), "Bo", "r1")
        with self.assertRaisesRegex(game.GameError, "already drew"):
            game.draw(setup({}), "Ada", "pile")
        with self.assertRaisesRegex(game.GameError, "Draw"):
            game.discard(setup({}, stage="draw"), "Ada", "r1")
        with self.assertRaisesRegex(game.GameError, "do not have"):
            game.discard(setup({}), "Ada", "k13")


class Scoring(unittest.TestCase):
    def finish(self, hands: dict, last: str = "k3", opened: dict | None = None, **extra: dict) -> dict:
        state = setup({**hands, "Ada": last}, opened={"Ada": "series", **(opened or {})}, **extra)
        return game.discard(state, "Ada", last)["result"]["points"]

    def test_left_over_tiles(self) -> None:
        self.assertEqual(self.finish({"Sam": "r5 r9"}, opened={"Sam": "series"})["Sam"], 14)
        self.assertEqual(self.finish({"Sam": "r10"}, opened={"Sam": "pairs"})["Sam"], 20)
        self.assertEqual(self.finish({"Sam": "r5 b8"}, opened={"Sam": "series"})["Sam"], 106)
        self.assertEqual(self.finish({"Sam": "fj"}, last="b8", opened={"Sam": "series"})["Sam"], 16)

    def test_the_winners_partner_pays_only_penalties(self) -> None:
        points = self.finish({}, penalties={"Cy": 101})
        self.assertEqual(points["Ada"] + points["Cy"], 0)

    def test_the_losing_team_adds_up(self) -> None:
        points = self.finish({"Bo": "r5 r9"}, opened={"Bo": "series"})
        self.assertEqual(points["Sam"] + points["Bo"], 216)

    def test_pairs_and_an_okey_finish_multiply(self) -> None:
        self.assertEqual(self.finish({}, opened={"Ada": "pairs"})["Ada"], -202)
        self.assertEqual(self.finish({}, last="b8", opened={"Ada": "pairs"})["Ada"], -404)


class Hands(unittest.TestCase):
    def test_a_deal(self) -> None:
        state = game.new_game(random.Random(7), SEATS)
        first = state["seats"][state["turn"]]
        sizes = {seat: len(hand) for seat, hand in state["hands"].items()}
        self.assertEqual(sizes.pop(first), 22)
        self.assertEqual((set(sizes.values()), len(state["pile"]), state["stage"]), ({21}, 20, "play"))
        self.assertEqual((state["seats"][0], sorted(state["seats"])), ("Sam", sorted(SEATS)))
        self.assertNotEqual(state["indicator"], rules.FALSE_OKEY)

    def test_partners_are_drawn_by_lot_and_the_host_keeps_the_first_seat(self) -> None:
        partners = set()
        for seed in range(30):
            state = game.new_game(random.Random(seed), SEATS)
            self.assertEqual(state["seats"][0], "Sam")
            partners.add(game.partner_of(state, "Sam"))
        self.assertEqual(partners, {"Ada", "Bo", "Cy"})

    def test_three_hands_make_a_game(self) -> None:
        with self.assertRaisesRegex(game.GameError, "not over"):
            game.next_hand(setup({}), random.Random(2))
        over = {**setup({}), "stage": "over", "totals": dict.fromkeys(SEATS, 50), "result": {"winner": "Ada"}}
        second = game.next_hand(over, random.Random(2))
        self.assertEqual((second["hand_no"], second["starter"], second["totals"]["Ada"]), (2, 1, 50))
        drawn = game.next_hand({**over, "result": {"winner": None}}, random.Random(2))
        self.assertEqual(drawn["starter"], 0)
        again = game.next_hand({**over, "hand_no": 3}, random.Random(2))
        self.assertEqual((again["hand_no"], set(again["totals"].values())), (1, {0}))

    def test_a_view_shows_only_your_own_tiles(self) -> None:
        state = game.new_game(random.Random(7), SEATS)
        view = game.view(state, "Ada")
        self.assertEqual(Counter(view["hand"]), Counter(state["hands"]["Ada"]))
        self.assertNotIn("hands", view)
        self.assertEqual(view["pile"], 20, "only the number of tiles in the pile")
        self.assertIsNone(view["revealed"])
        self.assertEqual(view["sizes"]["Bo"], len(state["hands"]["Bo"]))

    def test_a_view_tells_everything_since_your_last_discard(self) -> None:
        moves = ["Bo added r1."] * game.LOG_SHOWN
        log = ["Hand 1 dealt; Ada starts.", "Ada discarded r1.", *moves, "Cy discarded k2."]
        state = {**setup({}), "log": log}
        self.assertEqual(game.view(state, "Ada")["log"], log[1:])
        self.assertEqual(game.view(state, "Cy")["log"], log[-game.LOG_SHOWN:], "never less than the latest lines")
        self.assertEqual(game.view(state, "Sam")["log"], log, "nothing thrown yet: the whole hand so far")

    def test_without_hints_a_view_carries_no_advice(self) -> None:
        state = game.new_game(random.Random(7), SEATS)
        self.assertIn("series", game.view(state, "Ada")["advice"])
        plain = game.view(state, "Ada", hints=False)
        self.assertEqual((plain["advice"], plain["hints"]), (None, False))

    def test_standing_in_draws_and_throws_without_a_penalty(self) -> None:
        state = setup({"Ada": "r9 k3"}, stage="draw", table=("r6 r7 r8",), pile="k1 k5")
        done = game.stand_in(state, "Ada")
        self.assertEqual((done["turn"], done["penalties"]["Ada"], done["discards"]["Ada"]), (2, 0, ["k5"]))
        risky = game.stand_in({**state, "pile": ["b8"]}, "Ada")
        self.assertEqual((risky["penalties"]["Ada"], risky["discards"]["Ada"]), (0, ["k3"]))


class Lobby(unittest.TestCase):
    def setUp(self) -> None:
        self.table = server.Table("Sam", random.Random(5))

    def join(self, name: str) -> dict:
        return self.table.act({"move": "join", "name": name})

    def test_players_name_themselves(self) -> None:
        self.assertEqual(self.join("Ada"), {"lobby": ["Sam", "Ada"], "seat": "Ada"})
        self.assertEqual(self.table.view("ada"), {"lobby": ["Sam", "Ada"], "seat": "Ada"})
        self.assertEqual(self.table.view()["seat"], "Sam", "no name means the host")

    def test_a_name_is_short_plain_and_unique(self) -> None:
        self.join("Ada")
        for name in ("", "a b", "-x", "x" * 17, "a\x1b[2J", "\u3164", "Sam\u3164"):
            with self.assertRaisesRegex(game.GameError, "letters"):
                self.join(name)
        for name in ("ada", "SAM"):
            with self.assertRaisesRegex(game.GameError, "already"):
                self.join(name)

    def test_four_seats_and_no_deal_before_they_are_full(self) -> None:
        self.join("Ada")
        with self.assertRaisesRegex(game.GameError, "2 more"):
            self.table.act({"move": "deal"})
        self.join("Bo")
        self.join("Cy")
        with self.assertRaisesRegex(game.GameError, "full"):
            self.join("Dee")
        view = self.table.act({"move": "deal"})
        self.assertEqual((view["seat"], sorted(view["seats"])), ("Sam", sorted(SEATS)))

    def test_a_new_game_after_the_last_hand_frees_the_other_seats(self) -> None:
        for name in SEATS[1:]:
            self.join(name)
        state = setup({"Ada": "k3"}, opened={"Ada": "series"})
        self.table.state = game.discard({**state, "hand_no": game.HANDS}, "Ada", "k3")
        self.assertEqual(self.table.act({"move": "deal"}), {"lobby": ["Sam"], "seat": "Sam"})
        self.assertEqual(self.join("Ada")["lobby"], ["Sam", "Ada"])

    def test_a_stranger_has_no_seat(self) -> None:
        with self.assertRaisesRegex(game.GameError, "join"):
            self.table.view("Nobody")

    def test_without_hints_the_program_arranges_nothing(self) -> None:
        table = server.Table("Sam", random.Random(5), hints=False)
        for name in SEATS[1:]:
            table.act({"move": "join", "name": name})
        table.state = setup({"Ada": "r1 r2 r3 k9"})
        with self.assertRaisesRegex(game.GameError, "Hints are off"):
            table.act({"move": "meld", "seat": "Ada", "arrange": "series"})
        self.assertIsNone(table.view("Ada")["advice"])
        self.assertIsNotNone(table.act({"move": "meld", "seat": "Ada", "melds": ["r1 r2 r3"]}))


class Reacting(unittest.TestCase):
    def setUp(self) -> None:
        self.table = server.Table("Sam", random.Random(5))
        for name in SEATS[1:]:
            self.table.act({"move": "join", "name": name})

    def react(self, seat: str, emoji: str) -> dict:
        return self.table.act({"move": "react", "seat": seat, "emoji": emoji})

    def test_everyone_sees_a_reaction_before_and_during_the_game(self) -> None:
        self.react("ada", "laugh")
        self.assertEqual(self.table.view("Bo")["reactions"], [{"id": 1, "seat": "Ada", "emoji": "laugh"}])
        self.table.act({"move": "deal"})
        self.react("Bo", "tea")
        self.assertEqual([r["emoji"] for r in self.table.view("Cy")["reactions"]], ["laugh", "tea"])

    def test_only_the_drawn_reactions_and_not_in_a_burst(self) -> None:
        with self.assertRaisesRegex(game.GameError, "laugh"):
            self.react("Ada", "<script>")
        self.react("Ada", "wow")
        with self.assertRaisesRegex(game.GameError, "moment"):
            self.react("Ada", "cry")
        self.react("Bo", "cry")

    def test_only_the_latest_reactions_are_kept(self) -> None:
        with unittest.mock.patch.object(reactions, "COOLDOWN", 0):
            for _ in range(reactions.KEPT + 3):
                self.react("Ada", "heart")
        kept = self.table.view()["reactions"]
        self.assertEqual((len(kept), kept[-1]["id"]), (reactions.KEPT, reactions.KEPT + 3))

    def test_a_reaction_can_come_with_a_move(self) -> None:
        self.table.state = setup({"Ada": "r1 k3"})
        with self.assertRaisesRegex(game.GameError, "do not have"):
            self.table.act({"move": "play", "seat": "Ada", "discard": "k9", "react": "cool"})
        self.assertNotIn("reactions", self.table.view(), "a refused move brings no reaction")
        with self.assertRaisesRegex(game.GameError, "laugh"):
            self.table.act({"move": "play", "seat": "Ada", "discard": "k3", "react": "nope"})
        self.assertEqual(self.table.state["hands"]["Ada"], ["r1", "k3"], "a bad reaction refuses the command")
        view = self.table.act({"move": "play", "seat": "Ada", "discard": "k3", "react": "cool"})
        self.assertEqual((view["reactions"][-1]["emoji"], view["hand"]), ("cool", ["r1"]))

    def test_every_reaction_has_a_drawing(self) -> None:
        drawings = (HERE / "reactions.js").read_text(encoding="utf-8")
        for name in reactions.NAMES:
            self.assertIn(f"\n  {name}: ", drawings)


class Served(unittest.TestCase):
    def setUp(self) -> None:
        self.table = server.Table("Sam", random.Random(5))
        for name in SEATS[1:]:
            self.table.act({"move": "join", "name": name})
        running = server.serve(self.table, port=0)
        threading.Thread(target=running.serve_forever, daemon=True).start()
        self.addCleanup(running.server_close)
        self.addCleanup(running.shutdown)
        self.port = running.server_port
        self.base = f"http://127.0.0.1:{self.port}"

    def post(self, path: str, body: dict, kind: str = "application/json") -> tuple[int, dict]:
        request = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                         headers={"Content-Type": kind})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, json.load(answer)
        except urllib.error.HTTPError as error:
            with error:
                text = error.read()
            return error.code, json.loads(text) if text.startswith(b"{") else {}

    def run_okey(self, *args: str, port: int | None = None) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "OKEY_PORT": str(port or self.port), "PYTHONUTF8": "1"}
        command = [sys.executable, str(HERE / "okey.py"), *args]
        return subprocess.run(command, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_a_second_server_cannot_share_the_port(self) -> None:
        with self.assertRaises(OSError):
            server.serve(server.Table(), port=self.port).server_close()

    def test_a_server_that_drops_the_line_counts_as_closed(self) -> None:
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        threading.Thread(target=lambda: listener.accept()[0].close(), daemon=True).start()
        with unittest.mock.patch.dict(os.environ, {"OKEY_PORT": str(listener.getsockname()[1])}):
            with self.assertRaisesRegex(okey.Unreachable, "not running"):
                okey.call("/state?seat=Ada")

    def test_the_page_is_served_and_foreign_hosts_are_not(self) -> None:
        with urllib.request.urlopen(self.base + "/", timeout=10) as answer:
            self.assertIn(b"<title>101 Okey</title>", answer.read())
            self.assertEqual(answer.headers["X-Frame-Options"], "DENY", "no other site may frame the page")
            self.assertIn("frame-ancestors 'none'", answer.headers["Content-Security-Policy"])
        request = urllib.request.Request(self.base + "/state", headers={"Host": "example.com"})
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(request, timeout=10)
        self.assertEqual(refused.exception.code, 403)
        refused.exception.close()

    def test_the_page_address_refuses_other_paths_and_foreign_posts(self) -> None:
        self.assertEqual(self.post("/move", {"move": "deal"}, "text/plain")[0], 403)
        self.assertEqual(self.post("/other", {"move": "deal"})[0], 404)
        self.assertIsNone(self.table.state)
        status, view = self.post("/move", {"move": "deal"})
        self.assertEqual((status, view["seat"]), (200, "Sam"))
        self.assertEqual(self.post("/move", {"move": "draw", "seat": "Nobody"})[0], 409)

    def test_a_penalty_is_charged_without_asking(self) -> None:
        self.table.state = setup({"Sam": "r9 k3"}, turn="Sam", table=("r6 r7 r8",))
        status, view = self.post("/move", {"move": "discard", "discard": "r9"})
        self.assertEqual((status, view["penalties"]["Sam"]), (200, 101))

    def test_a_whole_move_is_all_or_nothing(self) -> None:
        state, _ = opening("b6 b7 b8")
        self.table.state = state
        body = {"move": "play", "seat": "Ada", "melds": [*OPENING, "b6 b7 b8"], "discard": "k13"}
        self.assertEqual(self.post("/move", body)[0], 409)
        self.assertEqual(self.table.state["table"], [])
        status, view = self.post("/move", {**body, "discard": "k3", "melds": [], "arrange": "series"})
        self.assertEqual((status, view["opened"]["Ada"], view["hand"]), (200, "series", ["k9"]))

    def test_standing_in_names_whose_turn_it_is(self) -> None:
        self.table.state = setup({}, stage="draw")
        body = {"move": "stand_in", "whose": "Ada"}
        self.assertEqual(self.post("/move", body)[0], 200)
        self.assertEqual(self.post("/move", body)[0], 409)
        self.assertEqual(game.current(self.table.state), "Bo")

    def test_only_the_host_stands_in(self) -> None:
        self.table.state = setup({}, stage="draw")
        status, answer = self.post("/move", {"move": "stand_in", "whose": "Ada", "seat": "Bo"})
        self.assertEqual(status, 409, answer)

    def test_five_pairs_are_laid_even_beside_a_small_series(self) -> None:
        pairs = ["r1 r1", "y3 y3", "b5 b5", "k7 k7", "r9 r9"]
        self.table.state = setup({"Ada": f"{' '.join(pairs)} y10 y11 y12 k3"})
        body = {"move": "meld", "seat": "Ada", "melds": [*pairs, "y10 y11 y12"], "loose": True}
        status, view = self.post("/move", body)
        self.assertEqual((status, view["opened"]["Ada"]), (200, "pairs"))

    def test_junk_tiles_are_refused_not_crashed_on(self) -> None:
        self.table.state = setup({"Ada": "k1 k3"}, table=("r6 r7 r8",), opened={"Ada": "series"})
        for body in ({"add": [""]}, {"melds": ["zz zz zz"]}):
            status, answer = self.post("/move", {"move": "meld", "seat": "Ada", **body})
            self.assertEqual(status, 409, answer)

    def test_a_turn_can_be_played_from_the_terminal(self) -> None:
        self.assertEqual(self.run_okey("deal").returncode, 0)
        state = self.table.state
        seat = state["seats"][state["turn"]]
        shown = self.run_okey("hand", seat)
        self.assertIn("Your hand (22)", shown.stdout, shown.stderr)
        self.assertIn("Best series", shown.stdout)
        thrown = self.run_okey("play", seat, "--discard", state["hands"][seat][0])
        self.assertEqual(thrown.returncode, 0, thrown.stderr)
        again = self.run_okey("play", seat, "--discard", state["hands"][seat][1])
        self.assertEqual(again.returncode, 1)
        self.assertIn("not your turn", again.stderr)

    def test_reacting_from_the_terminal(self) -> None:
        self.table.state = setup({}, stage="draw")
        sent = self.run_okey("react", "Ada", "tea")
        self.assertEqual(sent.returncode, 0, sent.stderr)
        self.assertIn("Reactions: Ada tea", self.run_okey("hand", "Bo").stdout)

    def test_the_terminal_lists_every_move_since_your_turn(self) -> None:
        moves = [f"Cy added y{n}." for n in range(1, 11)]
        self.table.state = {**setup({}, stage="draw"), "log": ["Bo discarded r1.", *moves]}
        shown = self.run_okey("hand", "Bo").stdout
        self.assertIn("Since your last turn:", shown)
        for line in moves:
            self.assertIn(line, shown)

    def test_one_tile_left_is_singular(self) -> None:
        self.table.state = setup({}, stage="draw", pile="k1")
        self.assertIn("1 tile in the pile", self.run_okey("hand", "Bo").stdout)

    def test_the_drawings_are_served(self) -> None:
        with urllib.request.urlopen(self.base + "/reactions.js", timeout=10) as answer:
            self.assertIn("javascript", answer.headers["Content-Type"])
            self.assertIn(b"REACTIONS", answer.read())

    def test_joining_from_the_terminal(self) -> None:
        full = self.run_okey("join", "Dee")
        self.assertEqual(full.returncode, 1)
        self.assertIn("full", full.stderr)
        self.table.players = ["Sam"]
        joined = self.run_okey("join", "Dee")
        self.assertIn("2/4", joined.stdout, joined.stderr)

    def test_waiting_ends_when_it_is_your_turn(self) -> None:
        self.table.state = setup({}, stage="draw")
        ready = self.run_okey("wait", "Ada", "--timeout", "5")
        self.assertIn("Command: draw Ada pile", ready.stdout, ready.stderr)

    def test_waiting_gives_up_after_its_timeout(self) -> None:
        self.table.state = setup({}, stage="draw")
        early = self.run_okey("wait", "Bo", "--timeout", "0")
        self.assertEqual(early.returncode, 0, early.stderr)
        self.assertIn("Ada's turn", early.stdout)
        self.assertIn("again", early.stdout)
        self.table.state = None
        self.assertIn("4/4", self.run_okey("wait", "Bo", "--timeout", "0").stdout)

    def test_waiting_ends_at_once_when_the_game_is_over(self) -> None:
        state = setup({"Ada": "k3"}, opened={"Ada": "series"})
        self.table.state = game.discard({**state, "hand_no": game.HANDS}, "Ada", "k3")
        done = self.run_okey("wait", "Bo", "--timeout", "0")
        self.assertIn("GAME OVER", done.stdout, done.stderr)

    def test_waiting_for_a_seat_you_do_not_have_fails_loudly(self) -> None:
        lost = self.run_okey("wait", "Nobody", "--timeout", "0")
        self.assertEqual(lost.returncode, 1)
        self.assertIn("join", lost.stderr)

    def free_port(self) -> int:
        with socket.create_server(("127.0.0.1", 0)) as free:
            return free.getsockname()[1]

    def test_waiting_with_no_server_gives_up(self) -> None:
        quiet = self.run_okey("wait", "Ada", "--timeout", "0", port=self.free_port())
        self.assertEqual(quiet.returncode, 1, quiet.stdout)
        self.assertIn("closed", quiet.stderr)

    def test_a_wait_without_a_timeout_ends_when_the_server_stays_gone(self) -> None:
        with unittest.mock.patch.dict(os.environ, {"OKEY_PORT": str(self.free_port())}), \
                unittest.mock.patch.object(okey, "GONE_SECONDS", 0.2), \
                unittest.mock.patch.object(okey, "POLL_SECONDS", 0.05):
            with self.assertRaisesRegex(okey.Refused, "closed"):
                okey.wait("Ada")

    def test_adding_twice_keeps_both_tiles(self) -> None:
        self.table.state = setup({"Ada": "r9 r10 k3 k5"}, table=("r6 r7 r8",), opened={"Ada": "series"})
        done = self.run_okey("play", "Ada", "--add", "r9", "--add", "r10", "--discard", "k3")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.table.state["hands"]["Ada"], ["k5"])

    def test_a_proxy_setting_does_not_cut_players_off(self) -> None:
        self.table.state = setup({})
        dead = f"http://127.0.0.1:{self.free_port()}"
        with unittest.mock.patch.dict(os.environ, {"HTTP_PROXY": dead, "NO_PROXY": ""}):
            shown = self.run_okey("hand", "Ada")
        self.assertEqual(shown.returncode, 0, shown.stderr)


class AfterReview(unittest.TestCase):
    def take(self, hand: str, thrown: str, **extra: dict) -> dict:
        state = setup({"Ada": hand}, stage="draw", **extra)
        state["discards"]["Sam"] = [thrown]
        return game.draw(state, "Ada", "left")

    def test_the_taken_tile_must_be_in_your_own_opening_groups(self) -> None:
        taken = self.take("r10 r11 r12 y11 y12 y13 b11 b12 b13 k1 k3", "r13", table=("y13 b13 k13",))
        groups = [tiles(g) for g in ("r10 r11 r12", "y11 y12 y13", "b11 b12 b13")]
        with self.assertRaisesRegex(game.GameError, "r13"):
            game.lay(taken, "Ada", groups, [("r13", 1)])

    def test_the_arrangement_keeps_the_taken_tile(self) -> None:
        taken = self.take("y11 y12 y13 b11 b12 b13 k11 k12 k13 r2 r3 y3 b3 k1 k7", "r1")
        groups = game.advice(taken, "Ada")["series"]["groups"]
        self.assertIn("r1", [tile for found in groups for tile in found])
        self.assertEqual(game.lay(taken, "Ada", groups)["opened"]["Ada"], "series")
        paired = self.take("r1 r1 y3 y3 b5 b5 k7 k7 b8 k13 y1", "r2")
        pairs = game.advice(paired, "Ada")["pairs"]
        self.assertIn("r2", [tile for pair in pairs for tile in pair])
        self.assertEqual(game.lay(paired, "Ada", pairs)["opened"]["Ada"], "pairs")

    def test_the_arrangement_leaves_a_tile_to_throw(self) -> None:
        state = setup({"Ada": "r1 r2 r3 r4"}, opened={"Ada": "series"})
        groups = game.advice(state, "Ada")["series"]["groups"]
        self.assertEqual(sum(map(len, groups)), 3)
        laid = game.lay(state, "Ada", groups)
        self.assertEqual(game.discard(laid, "Ada", laid["hands"]["Ada"][0])["result"]["winner"], "Ada")

    def test_the_taken_tile_goes_down_first_so_it_cannot_be_kept_for_free(self) -> None:
        taken = self.take("b8 k1", "r9", table=("r6 r7 r8",), opened={"Ada": "series"}, pile="")
        with self.assertRaisesRegex(game.GameError, "r9"):
            game.lay(taken, "Ada", [], [("b8", None)])
        self.assertIsNone(game.lay(taken, "Ada", [], [("r9", None)])["taken"])

    def test_tiles_that_chain_onto_a_group_work_in_any_order(self) -> None:
        taken = self.take("r9 k1", "r10", table=("r6 r7 r8",), opened={"Ada": "series"})
        done = game.lay(taken, "Ada", [], [("r10", None), ("r9", None)])
        self.assertEqual(done["table"][0]["tiles"], tiles("r6 r7 r8 r9 r10"))

    def test_a_tile_that_fits_a_set_and_a_run_goes_where_the_take_needs_it(self) -> None:
        table = ("y7 k7 b7", "r4 r5 r6")
        taken = self.take("r7 k1", "r8", table=table, opened={"Ada": "series"})
        done = game.lay(taken, "Ada", [], [("r8", None), ("r7", None)])
        self.assertEqual(done["table"][1]["tiles"], tiles("r4 r5 r6 r7 r8"))

    def test_the_okey_can_bridge_to_a_taken_tile(self) -> None:
        taken = self.take("b8 k1", "r8", table=("r4 r5 r6",), opened={"Ada": "series"})
        done = game.lay(taken, "Ada", [], [("r8", None), ("b8", None)])
        self.assertEqual(done["table"][0]["tiles"], tiles("r4 r5 r6 b8 r8"))

    def test_arranged_pairs_leave_a_tile_to_throw(self) -> None:
        state = setup({"Ada": "r1 r1 y3 y3 b5 b5"}, opened={"Ada": "pairs"})
        pairs = game.advice(state, "Ada")["pairs"]
        self.assertEqual(len(pairs), 2)
        self.assertEqual(len(game.lay(state, "Ada", pairs)["hands"]["Ada"]), 2)

    def test_a_take_that_would_leave_nothing_to_throw_is_refused(self) -> None:
        for hand, thrown, mode in (("r1 r2", "r3", "series"), ("r5", "r5", "pairs")):
            with self.assertRaisesRegex(game.GameError, "cannot meld"):
                self.take(hand, thrown, opened={"Ada": mode})


if __name__ == "__main__":
    unittest.main()
