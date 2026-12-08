"""Unit tests for game_engine.py."""

import random
import unittest

from game_engine import (
    BOARD_SIZE,
    DEFAULT_FLEET,
    BattleshipGame,
    RoomManager,
    choose_ai_move,
)


class TestBattleshipGame(unittest.TestCase):
    def test_fleet_placement_valid_and_non_overlapping(self):
        expected_total = sum(size for _, size in DEFAULT_FLEET)
        for seed in range(25):
            game = BattleshipGame(rng=random.Random(seed))
            self.assertEqual(len(game.ships), len(DEFAULT_FLEET))
            self.assertEqual(game.total_ship_cells, expected_total)
            for ship in game.ships:
                self.assertEqual(len(ship.cells), ship.size)
                for r, c in ship.cells:
                    self.assertTrue(0 <= r < BOARD_SIZE)
                    self.assertTrue(0 <= c < BOARD_SIZE)

    def test_hit_and_miss_markers_and_scoring(self):
        game = BattleshipGame(rng=random.Random(42))
        ship_cell = next(iter(game.ship_cells))
        water_cell = next(
            (r, c)
            for r in range(BOARD_SIZE)
            for c in range(BOARD_SIZE)
            if (r, c) not in game.ship_cells
        )

        # General hits
        ok, _ = game.make_move(*ship_cell, role="G")
        self.assertTrue(ok)
        self.assertEqual(game.get_cell_marker(*ship_cell), "G")
        self.assertEqual(game.scores["G"], 1)
        self.assertEqual(game.current_turn, "C")

        # Duplicate cell rejected
        ok_dup, _ = game.make_move(*ship_cell, role="C")
        self.assertFalse(ok_dup)
        self.assertEqual(game.current_turn, "C")

        # Wrong turn rejected
        ok_wrong, _ = game.make_move(*water_cell, role="G")
        self.assertFalse(ok_wrong)

        # Captain misses
        ok_miss, _ = game.make_move(*water_cell, role="C")
        self.assertTrue(ok_miss)
        self.assertEqual(game.get_cell_marker(*water_cell), "c")
        self.assertEqual(game.scores["C"], 0)
        self.assertEqual(game.current_turn, "G")

    def test_game_completes_with_winner_or_tie(self):
        game = BattleshipGame(rng=random.Random(7))
        ship_cells = sorted(game.ship_cells)
        for cell in ship_cells:
            ok, _ = game.make_move(*cell)
            self.assertTrue(ok)
        self.assertTrue(game.game_over)
        self.assertEqual(game.hits_remaining, 0)
        # 10 cells alternating starting with G => 5 hits each => TIE
        self.assertEqual(game.scores, {"G": 5, "C": 5})
        self.assertEqual(game.winner, "TIE")

    def test_ai_completes_full_game(self):
        game = BattleshipGame(rng=random.Random(99))
        rng = random.Random(123)
        while not game.game_over:
            move = choose_ai_move(game, difficulty="Admiral", rng=rng)
            self.assertIsNotNone(move)
            ok, _ = game.make_move(*move)
            self.assertTrue(ok)
        self.assertTrue(game.game_over)
        self.assertIn(game.winner, ("G", "C", "TIE"))


class TestRoomManager(unittest.TestCase):
    def test_create_join_play_rematch_leave(self):
        mgr = RoomManager()
        room = mgr.create_room("tok_g", "Alice")
        self.assertEqual(len(room.code), 4)
        self.assertEqual(room.role_for("tok_g"), "G")
        self.assertFalse(room.is_ready)

        # Cannot fire before second player joins
        ok_early, _ = mgr.make_move(room.code, "tok_g", 0, 0)
        self.assertFalse(ok_early)

        # Captain joins using lowercase code with whitespace
        joined_room, role_c, _ = mgr.join_room(f"  {room.code.lower()}  ", "tok_c", "Bob")
        self.assertIsNotNone(joined_room)
        self.assertEqual(role_c, "C")
        self.assertTrue(joined_room.is_ready)

        # Third user becomes spectator
        _, role_spec, _ = mgr.join_room(room.code, "tok_spec", "Carol")
        self.assertEqual(role_spec, "SPECTATOR")

        # Spectator cannot move
        ok_spec, _ = mgr.make_move(room.code, "tok_spec", 0, 0)
        self.assertFalse(ok_spec)

        # Captain cannot move on General's turn
        ok_c_early, _ = mgr.make_move(room.code, "tok_c", 0, 0)
        self.assertFalse(ok_c_early)

        # General moves, then Captain moves
        ok_g, _ = mgr.make_move(room.code, "tok_g", 0, 0)
        self.assertTrue(ok_g)
        ok_c, _ = mgr.make_move(room.code, "tok_c", 0, 1)
        self.assertTrue(ok_c)

        # Rematch resets board and swaps starting player
        ok_reset, _ = mgr.reset_game(room.code, "tok_c")
        self.assertTrue(ok_reset)
        self.assertEqual(room.round_number, 2)
        self.assertEqual(room.game.move_count, 0)
        self.assertEqual(room.game.current_turn, "C")

        # Leaving empties room once both leave
        mgr.leave_room(room.code, "tok_g")
        self.assertIsNotNone(mgr.get_room(room.code))
        mgr.leave_room(room.code, "tok_c")
        self.assertIsNone(mgr.get_room(room.code))


if __name__ == "__main__":
    unittest.main()
