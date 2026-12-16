import json
from pathlib import Path


# Punkty za poszczególne rangi w skacie
PUNKTY_KART = {
    "A": 11,
    "10": 10,
    "O": 3,
    "K": 4,
    "U": 2,
    "9": 0,
    "8": 0,
    "7": 0,
}

# Kolejność siły zwykłych kart (od najsłabszej do najsilniejszej)
SILA_ZWYKLYCH_KART = ["7", "8", "9", "K", "10", "O", "A"]

# Siła Unterów: Schellen (1) < Herz (2) < Grün (3) < Eichel (4)
SILA_UNTEROW = {
    "S": 1,
    "H": 2,
    "G": 3,
    "E": 4,
}

# Wartości bazowe kolorów w talii niemieckiej
BAZOWE_WARTOSCI = {
    "S": 9,
    "H": 10,
    "G": 11,
    "E": 12,
    "GRAND": 24,
    "NULL": 23,
}

POPRAWNE_RANGI = {"7", "8", "9", "K", "10", "O", "A", "U"}
POPRAWNE_KOLORY = {"E", "G", "H", "S"}


class Card:
    """Prosta klasa reprezentująca kartę z talii niemieckiej."""

    def __init__(self, rank, suit):
        self.rank = rank.upper().strip()
        self.suit = suit.upper().strip()

        if self.rank not in POPRAWNE_RANGI:
            raise ValueError(f"Nieprawidłowa ranga: {self.rank}")
        if self.suit not in POPRAWNE_KOLORY:
            raise ValueError(f"Nieprawidłowy kolor: {self.suit}")

    def points(self):
        return PUNKTY_KART[self.rank]

    def is_unter(self):
        return self.rank == "U"

    def is_trump(self, game_type, trump_suit):
        if game_type == "grand":
            return self.is_unter()
        if game_type == "suit":
            return self.is_unter() or self.suit == trump_suit
        return False

    def effective_suit(self, game_type, trump_suit):
        if self.is_trump(game_type, trump_suit):
            return "TRUMP"
        return self.suit

    # Obliczanie siły karty w danej lewie
    def strength_in_trick(self, lead_suit, game_type, trump_suit):
        # Najmocniejsze są zawsze Untery (w grach atutowych)
        if game_type in ("suit", "grand") and self.is_unter():
            return 100 + SILA_UNTEROW[self.suit]

        # Potem zwykłe karty w kolorze atutowym
        if game_type == "suit" and self.suit == trump_suit:
            return 50 + SILA_ZWYKLYCH_KART.index(self.rank)

        # Potem karty w kolorze wyjścia
        if self.effective_suit(game_type, trump_suit) == lead_suit:
            return 10 + SILA_ZWYKLYCH_KART.index(self.rank)

        # Karta nie bije i nie pasuje do koloru wyjścia
        return -1

    def __str__(self):
        return f"{self.rank}{self.suit}"


class SkatHandEvaluator:
    """evaluator rozdania w skacie z zapisem stanu do JSON."""

    def __init__(self, filename, players=None, player_hands=None):
        self.filepath = Path(filename)

        if players:
            self.players = list(players)
        else:
            self.players = ["P1", "P2", "P3"]

        self.hands = {}
        if player_hands:
            for player, cards in player_hands.items():
                self.hands[player] = [Card(r, s) for r, s in cards]

        self.next_player = None

        # Licytacja
        self.bids_log = []
        self.highest_bid = 0
        self.highest_bidder = None
        self.passed_players = set()
        self.bidding_finished = False

        # Kontrakt
        self.declarer = None
        self.game_type = "suit"
        self.trump_suit = None
        self.contract_value = 0

        # Lewy i punkty
        self.current_trick = []
        self.played_cards = []
        self.tricks_history = []
        self.player_points = {}
        for player in self.players:
            self.player_points[player] = 0
        self.trick_number = 0

        self.save_state()

    # Obsługa licytacji
    def handle_bid(self, player, action, bid_value=None):
        if player not in self.players:
            return {"valid": False, "reason": "Nieznany gracz"}

        if self.bidding_finished:
            return {"valid": False, "reason": "Licytacja została już zakończona"}

        action = action.lower().strip()

        if action == "pass":
            self.passed_players.add(player)
            self.bids_log.append({"player": player, "action": "pass", "bid_value": None})

            active_players = [p for p in self.players if p not in self.passed_players]
            if len(active_players) <= 1:
                self.bidding_finished = True
                if len(active_players) == 1 and self.highest_bidder is None:
                    self.highest_bidder = active_players[0]
                    self.highest_bid = 18

            self.save_state()
            return {
                "valid": True,
                "bidding_finished": self.bidding_finished,
                "highest_bid": self.highest_bid,
                "highest_bidder": self.highest_bidder,
            }

        if action == "bid":
            if not isinstance(bid_value, int):
                return {"valid": False, "reason": "Podaj poprawną wartość licytacji (int)"}

            if player in self.passed_players:
                return {"valid": False, "reason": "Gracz już spasował w tej licytacji"}

            if bid_value <= self.highest_bid:
                return {
                    "valid": False,
                    "reason": f"Oferta {bid_value} musi być wyższa niż aktualna ({self.highest_bid})",
                }

            self.highest_bid = bid_value
            self.highest_bidder = player
            self.bids_log.append({"player": player, "action": "bid", "bid_value": bid_value})
            self.save_state()

            return {
                "valid": True,
                "bidding_finished": False,
                "highest_bid": self.highest_bid,
                "highest_bidder": self.highest_bidder,
            }

        return {"valid": False, "reason": "Nieznana akcja licytacji (użyj 'bid' lub 'pass')"}

    # Ustalenie kontraktu (wyniki licytacji)
    def set_contract(self, declarer, game_type, trump_suit=None):
        if declarer not in self.players:
            return {"valid": False, "reason": "Nieznany gracz jako rozgrywający"}

        game_type = game_type.lower().strip()
        if game_type not in {"suit", "grand", "null"}:
            return {"valid": False, "reason": "Niepoprawny typ gry ('suit', 'grand', 'null')"}

        clean_trump = trump_suit.upper().strip() if trump_suit else None
        if game_type == "suit" and clean_trump not in POPRAWNE_KOLORY:
            return {"valid": False, "reason": "Dla gry kolorowej podaj trump_suit ('E', 'G', 'H', 'S')"}

        self.declarer = declarer
        self.game_type = game_type
        if game_type == "suit":
            self.trump_suit = clean_trump
        else:
            self.trump_suit = None

        self.contract_value = max(self.highest_bid, 18)
        self.save_state()

        return {
            "valid": True,
            "declarer": self.declarer,
            "game_type": self.game_type,
            "trump_suit": self.trump_suit,
            "contract_value": self.contract_value,
        }


    def check_move(self, player, card):
        if player not in self.players:
            return False, "Nieznany gracz"

        if self.next_player is not None and player != self.next_player:
            return False, f"Teraz ruch ma {self.next_player}, a zagrał {player}"

        if len(self.current_trick) >= 3:
            return False, "Bieżąca lewa jest już pełna"

        for p, _ in self.current_trick:
            if p == player:
                return False, "Gracz zagrał już w tej lewie"

        for played in self.played_cards:
            if str(played) == str(card):
                return False, f"Karta {card} została już użyta"

        if player in self.hands:
            hand = self.hands[player]
            has_card = any(str(c) == str(card) for c in hand)
            if not has_card:
                return False, f"Gracz {player} nie ma karty {card} na ręce"

            if len(self.current_trick) > 0:
                lead_card = self.current_trick[0][1]
                lead_suit = lead_card.effective_suit(self.game_type, self.trump_suit)
                has_lead_suit = any(
                    c.effective_suit(self.game_type, self.trump_suit) == lead_suit
                    for c in hand
                )
                card_suit = card.effective_suit(self.game_type, self.trump_suit)
                if has_lead_suit and card_suit != lead_suit:
                    return False, f"Obowiązek dołożenia do koloru wyjścia ({lead_suit})"

        return True, "OK"

    # Zagranie karty przez gracza
    def play_card(self, player, rank, suit):
        try:
            card = Card(rank, suit)
        except ValueError as err:
            return {
                "valid": False,
                "reason": str(err),
                "trick_points": 0,
                "trick_winner": None,
            }

        ok, reason = self.check_move(player, card)
        if not ok:
            return {
                "valid": False,
                "reason": reason,
                "trick_points": 0,
                "trick_winner": None,
            }

        if player in self.hands:
            self.hands[player] = [c for c in self.hands[player] if str(c) != str(card)]

        self.current_trick.append((player, card))
        self.played_cards.append(card)

        trick_points = 0
        trick_winner = None

        # Wszyscy gracze wyłożyli karty na lewę
        if len(self.current_trick) == 3:
            self.trick_number += 1
            lead_suit = self.current_trick[0][1].effective_suit(self.game_type, self.trump_suit)

            # Szukanie najmocniejszej karty w lewie
            best_player = self.current_trick[0][0]
            best_strength = self.current_trick[0][1].strength_in_trick(
                lead_suit, self.game_type, self.trump_suit
            )

            for p, c in self.current_trick[1:]:
                strength = c.strength_in_trick(lead_suit, self.game_type, self.trump_suit)
                if strength > best_strength:
                    best_strength = strength
                    best_player = p

            trick_winner = best_player
            for _, c in self.current_trick:
                trick_points += c.points()

            # Dodanie punktów dla gracza
            self.player_points[trick_winner] += trick_points

            cards_summary = []
            for p, c in self.current_trick:
                cards_summary.append({"player": p, "card": str(c), "points": c.points()})

            self.tricks_history.append({
                "trick_number": self.trick_number,
                "cards": cards_summary,
                "winner": trick_winner,
                "points": trick_points,
            })

            self.current_trick = []
            self.next_player = trick_winner
        else:
            self.advance_turn()

        self.save_state()

        return {
            "valid": True,
            "reason": "OK",
            "trick_points": trick_points,
            "trick_winner": trick_winner,
        }

    # Ustalanie który gracz następny ma wyłożyć kartę
    def advance_turn(self):
        if self.next_player is None:
            return
        idx = self.players.index(self.next_player)
        self.next_player = self.players[(idx + 1) % len(self.players)]

    def get_final_result(self):
        defenders = [p for p in self.players if p != self.declarer]
        defenders_points = 0
        for p in defenders:
            defenders_points += self.player_points[p]

        if self.declarer:
            declarer_points = self.player_points[self.declarer]
            declarer_won = declarer_points >= 61
            if declarer_won:
                round_winner = self.declarer
            else:
                round_winner = ", ".join(defenders)
        else:
            declarer_points = 0
            declarer_won = False
            max_pts = max(self.player_points.values()) if self.player_points else 0
            top_players = [p for p, pts in self.player_points.items() if pts == max_pts]
            round_winner = "Brak rozgrywającego"
            
        result = {
            "player_points": dict(self.player_points),
            "declarer": self.declarer,
            "declarer_points": declarer_points,
            "defenders_points": defenders_points,
            "declarer_won": declarer_won,
            "winner": round_winner,
            "tricks_played": len(self.tricks_history),
        }
        self.save_state(final_result=result)
        return result

    def save_state(self, final_result=None):
        data = {
            "players": self.players,
            "bidding": {
                "finished": self.bidding_finished,
                "highest_bid": self.highest_bid,
                "highest_bidder": self.highest_bidder,
                "passed_players": sorted(self.passed_players),
                "log": self.bids_log,
            },
            "contract": {
                "declarer": self.declarer,
                "game_type": self.game_type,
                "trump_suit": self.trump_suit,
                "contract_value": self.contract_value,
            },
            "current_trick": [{"player": p, "card": str(c)} for p, c in self.current_trick],
            "player_points": self.player_points,
            "tricks": self.tricks_history,
            "final_result": final_result,
        }
        self.filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")