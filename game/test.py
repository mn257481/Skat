import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from game import SkatHandEvaluator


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
        # Poprawne przebicie
        res1 = self.game.handle_bid("P2", "bid", 18)
        self.assertTrue(res1["valid"])
        self.assertEqual(res1["highest_bid"], 18)

        # Zbyt niska oferta powinna zostać odrzucona
        res_bad = self.game.handle_bid("P3", "bid", 18)
        self.assertFalse(res_bad["valid"])

        # Pasowanie aż do końca licytacji
        self.game.handle_bid("P1", "pass")
        self.game.handle_bid("P3", "bid", 20)
        res_end = self.game.handle_bid("P2", "pass")

        self.assertTrue(res_end["bidding_finished"])
        self.assertEqual(res_end["highest_bidder"], "P3")

        contract = self.game.set_contract(declarer="P3", game_type="suit", trump_suit="H")
        self.assertTrue(contract["valid"])
        self.assertEqual(contract["trump_suit"], "H")

    def test_trick_points_and_winner(self):
        self.game.set_contract(declarer="P1", game_type="suit", trump_suit="H")

        # P1 wychodzi asem Grün (11 pkt), P2 daje 10 Grün (10 pkt), P3 przebija 7 Herz (0 pkt, ale atut)
        r1 = self.game.play_card("P1", "A", "G")
        r2 = self.game.play_card("P2", "10", "G")
        r3 = self.game.play_card("P3", "7", "H")

        self.assertTrue(r1["valid"])
        self.assertTrue(r2["valid"])
        self.assertTrue(r3["valid"])

        # Lewa kończy się po 3. karcie -> wygrywa P3 i zgarnia 21 pkt
        self.assertEqual(r3["trick_winner"], "P3")
        self.assertEqual(r3["trick_points"], 21)

    def test_unter_beats_high_card_in_grand(self):
        self.game.set_contract(declarer="P1", game_type="grand")

        # P1 daje asa Eichel (11 pkt), P2 daje 10 Eichel (10 pkt), P3 bije Unterem Schellen (2 pkt)
        r1 = self.game.play_card("P1", "A", "E")
        r2 = self.game.play_card("P2", "10", "E")
        r3 = self.game.play_card("P3", "U", "S")

        self.assertTrue(r3["valid"])
        self.assertEqual(r3["trick_winner"], "P3")
        self.assertEqual(r3["trick_points"], 23)

    def test_final_result_and_json_saved(self):
        self.game.set_contract(declarer="P1", game_type="grand")
        self.game.play_card("P1", "A", "E")   # 11 pkt
        self.game.play_card("P2", "10", "E")  # 10 pkt
        self.game.play_card("P3", "K", "E")   # 4 pkt -> P1 wygrywa lewę (25 pkt)

        final = self.game.get_final_result()
        self.assertEqual(final["declarer_points"], 25)
        self.assertEqual(final["defenders_points"], 0)
        self.assertFalse(final["declarer_won"])  # 25 < 61

        # Sprawdzenie czy plik JSON faktycznie powstał i ma poprawne dane
        saved = json.loads(Path(self.json_path).read_text(encoding="utf-8"))
        self.assertEqual(saved["player_points"]["P1"], 25)


if __name__ == "__main__":
    unittest.main()