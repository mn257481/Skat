import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from game import Card, SkatHandEvaluator


class TestSkatHandEvaluator(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = TemporaryDirectory()
        self.json_path = str(Path(self.tmp_dir.name) / "test_rozdanie.json")
        self.game = SkatHandEvaluator(
            filename=self.json_path,
            players=["P1", "P2", "P3"],
        )

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_bidding_and_contract(self):
        res1 = self.game.handle_bid("P2", "bid", 18)
        self.assertTrue(res1["valid"])
        self.assertEqual(res1["highest_bid"], 18)

        res_bad = self.game.handle_bid("P3", "bid", 18)
        self.assertFalse(res_bad["valid"])

        self.game.handle_bid("P1", "pass")
        self.game.handle_bid("P3", "bid", 20)
        res_end = self.game.handle_bid("P2", "pass")

        self.assertTrue(res_end["bidding_finished"])
        self.assertEqual(res_end["highest_bidder"], "P3")

        contract = self.game.set_contract(declarer="P3", game_type="suit", trump_suit="H")
        self.assertTrue(contract["valid"])
        self.assertEqual(contract["trump_suit"], "H")

    def test_bidding_edge_cases(self):
        # Błędny typ oferty i nieznany gracz
        self.assertFalse(self.game.handle_bid("P4", "bid", 18)["valid"])
        self.assertFalse(self.game.handle_bid("P1", "bid", "20")["valid"])
        self.assertFalse(self.game.handle_bid("P1", "raise", 20)["valid"])

        # Gdy spasuje dwóch graczy bez wcześniejszej oferty, trzeci wygrywa z 18
        self.game.handle_bid("P1", "pass")
        res = self.game.handle_bid("P2", "pass")
        self.assertTrue(res["bidding_finished"])
        self.assertEqual(res["highest_bidder"], "P3")
        self.assertEqual(res["highest_bid"], 18)

        # Po zakończeniu licytacji dalsze zgłoszenia są odrzucane
        self.assertFalse(self.game.handle_bid("P3", "bid", 20)["valid"])

    def test_set_contract_validation(self):
        self.assertFalse(self.game.set_contract(declarer="P9", game_type="grand")["valid"])
        self.assertFalse(self.game.set_contract(declarer="P1", game_type="invalid")["valid"])
        self.assertFalse(self.game.set_contract(declarer="P1", game_type="suit")["valid"])

    def test_trick_points_and_winner(self):
        self.game.set_contract(declarer="P1", game_type="suit", trump_suit="H")

        r1 = self.game.play_card("P1", "A", "G")
        r2 = self.game.play_card("P2", "10", "G")
        r3 = self.game.play_card("P3", "7", "H")

        self.assertTrue(r1["valid"])
        self.assertTrue(r2["valid"])
        self.assertTrue(r3["valid"])

        self.assertEqual(r3["trick_winner"], "P3")
        self.assertEqual(r3["trick_points"], 21)

    def test_unter_beats_high_card_in_grand(self):
        self.game.set_contract(declarer="P1", game_type="grand")

        r1 = self.game.play_card("P1", "A", "E")
        r2 = self.game.play_card("P2", "10", "E")
        r3 = self.game.play_card("P3", "U", "S")

        self.assertTrue(r3["valid"])
        self.assertEqual(r3["trick_winner"], "P3")
        self.assertEqual(r3["trick_points"], 23)

    def test_unter_hierarchy(self):
        # Eichel > Grün > Herz > Schellen
        self.game.set_contract(declarer="P1", game_type="grand")
        self.game.play_card("P1", "U", "S")  # 2 pkt
        self.game.play_card("P2", "U", "E")  # 2 pkt (najsilniejszy Unter)
        r3 = self.game.play_card("P3", "U", "H")  # 2 pkt

        self.assertEqual(r3["trick_winner"], "P2")
        self.assertEqual(r3["trick_points"], 6)

    def test_turn_order_after_trick_win(self):
        self.game.set_contract(declarer="P1", game_type="grand")
        self.game.play_card("P1", "9", "E")
        self.game.play_card("P2", "A", "E")  # P2 bierze lewę
        self.game.play_card("P3", "7", "E")

        # Kolejną lewę musi zacząć P2 — ruch P1 lub P3 powinien być zablokowany
        bad_turn = self.game.play_card("P1", "8", "E")
        self.assertFalse(bad_turn["valid"])

        ok_turn = self.game.play_card("P2", "8", "E")
        self.assertTrue(ok_turn["valid"])

        # Następny w kolejce po P2 jest P3
        self.assertFalse(self.game.play_card("P1", "10", "E")["valid"])
        self.assertTrue(self.game.play_card("P3", "10", "E")["valid"])

    def test_follow_suit_and_trump_obligation_with_hands(self):
        hands = {
            "P1": [("A", "G"), ("7", "S")],
            "P2": [("U", "G"), ("9", "G"), ("K", "H")],
            "P3": [("10", "G"), ("U", "E"), ("8", "S")],
        }
        game = SkatHandEvaluator(
            filename=self.json_path,
            players=["P1", "P2", "P3"],
            player_hands=hands,
        )
        game.set_contract(declarer="P1", game_type="suit", trump_suit="H")

        # Próba zagrania karty, której P1 nie ma
        self.assertFalse(game.play_card("P1", "A", "E")["valid"])

        # P1 wychodzi w Grün (nie-atut)
        self.assertTrue(game.play_card("P1", "A", "G")["valid"])

        # P2 ma 9G oraz UG (który jest atutem, a nie Grün). Musi dołożyć 9G, nie może przebić atutem
        self.assertFalse(game.play_card("P2", "U", "G")["valid"])
        self.assertFalse(game.play_card("P2", "K", "H")["valid"])
        self.assertTrue(game.play_card("P2", "9", "G")["valid"])

        # P3 ma 10G — musi dołożyć do koloru wyjścia
        self.assertFalse(game.play_card("P3", "U", "E")["valid"])
        r3 = game.play_card("P3", "10", "G")
        self.assertTrue(r3["valid"])
        self.assertEqual(r3["trick_winner"], "P1")
        self.assertEqual(r3["trick_points"], 21)

    def test_duplicate_card_rejected(self):
        self.game.set_contract(declarer="P1", game_type="grand")
        self.assertTrue(self.game.play_card("P1", "A", "E")["valid"])
        # Ta sama karta AE nie może zostać zagrana ponownie przez P2
        self.assertFalse(self.game.play_card("P2", "A", "E")["valid"])

    def test_declarer_wins_at_61_points(self):
        self.game.set_contract(declarer="P1", game_type="grand")

        # Lewa 1: A + 10 + K = 25 pkt dla P1
        self.game.play_card("P1", "A", "E")
        self.game.play_card("P2", "10", "E")
        self.game.play_card("P3", "K", "E")

        # Lewa 2: A + 10 + K = 25 pkt dla P1 (suma: 50)
        self.game.play_card("P1", "A", "G")
        self.game.play_card("P2", "10", "G")
        self.game.play_card("P3", "K", "G")

        # Lewa 3: A + 7 + 8 = 11 pkt dla P1 (suma: 61)
        self.game.play_card("P1", "A", "H")
        self.game.play_card("P2", "7", "H")
        self.game.play_card("P3", "8", "H")

        final = self.game.get_final_result()
        self.assertTrue(final["declarer_won"])
        self.assertEqual(final["declarer_points"], 61)
        self.assertEqual(final["winner"], "P1")

    def test_final_result_and_json_saved(self):
        self.game.set_contract(declarer="P1", game_type="grand")
        self.game.play_card("P1", "A", "E")
        self.game.play_card("P2", "10", "E")
        self.game.play_card("P3", "K", "E")

        final = self.game.get_final_result()
        self.assertEqual(final["declarer_points"], 25)
        self.assertEqual(final["defenders_points"], 0)
        self.assertFalse(final["declarer_won"])
        self.assertEqual(final["winner"], "P2, P3")

        saved = json.loads(Path(self.json_path).read_text(encoding="utf-8"))
        self.assertEqual(saved["player_points"]["P1"], 25)
        self.assertEqual(saved["final_result"]["winner"], "P2, P3")
        self.assertEqual(len(saved["tricks"]), 1)

    def test_invalid_card_creation(self):
        with self.assertRaises(ValueError):
            Card("J", "E")
        with self.assertRaises(ValueError):
            Card("A", "X")


if __name__ == "__main__":
    unittest.main()