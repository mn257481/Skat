import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class Card:
    """Reprezentuje kartę z talii niemieckiej w skacie: ranga i kolor."""

    rank: str  # "7", "8", "9", "K", "10", "O", "A", "U"
    suit: str  # "E" (Eichel), "G" (Grün), "H" (Herz), "S" (Schellen)

    VALID_RANKS = {"7", "8", "9", "K", "10", "O", "A", "U"}
    VALID_SUITS = {"E", "G", "H", "S"}

    CARD_POINTS: Dict[str, int] = field(
        default_factory=lambda: {
            "A": 11,
            "10": 10,
            "O": 3,
            "K": 4,
            "U": 2,
            "9": 0,
            "8": 0,
            "7": 0,
        },
        init=False,
        repr=False,
    )

    # Siła zwykłych kart (bez Unterów) w kolejności od najsłabszej do najsilniejszej:
    # 7 < 8 < 9 < K < 10 < O < A
    NON_UNTER_ORDER: List[str] = field(
        default_factory=lambda: ["7", "8", "9", "K", "10", "O", "A"],
        init=False,
        repr=False,
    )

    # Siła Unterów: Schellen < Herz < Grün < Eichel
    UNTER_ORDER: Dict[str, int] = field(
        default_factory=lambda: {"S": 1, "H": 2, "G": 3, "E": 4},
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        self.rank = self.rank.upper().strip()
        self.suit = self.suit.upper().strip()
        if self.rank not in self.VALID_RANKS:
            raise ValueError(f"Nieprawidłowa ranga karty dla talii niemieckiej: {self.rank}")
        if self.suit not in self.VALID_SUITS:
            raise ValueError(f"Nieprawidłowy kolor karty dla talii niemieckiej: {self.suit}")

    @property
    def points(self) -> int:
        return self.CARD_POINTS[self.rank]

    @property
    def is_unter(self) -> bool:
        return self.rank == "U"

    def is_trump(self, game_type: str, trump_suit: Optional[str]) -> bool:
        """W grach atutowych atutem są Untery oraz karty wybranego koloru atutowego."""
        if game_type == "grand":
            return self.is_unter
        if game_type == "suit":
            return self.is_unter or (self.suit == trump_suit)
        return False  # np. "null"

    def effective_suit(self, game_type: str, trump_suit: Optional[str]) -> str:
        """W grach atutowych Unter należy do osobnej grupy 'TRUMP'."""
        if self.is_trump(game_type, trump_suit):
            return "TRUMP"
        return self.suit

    def strength_in_trick(
        self,
        lead_suit: str,
        game_type: str,
        trump_suit: Optional[str],
    ) -> int:
        """Zwraca liczbową siłę karty w bieżącej lewie (wyższa = mocniejsza)."""
        if self.is_unter:
            return 100 + self.UNTER_ORDER[self.suit]

        if game_type == "suit" and self.suit == trump_suit:
            return 50 + self.NON_UNTER_ORDER.index(self.rank)

        if self.effective_suit(game_type, trump_suit) == lead_suit:
            return 10 + self.NON_UNTER_ORDER.index(self.rank)

        # Karta ani nie bije atutem, ani nie odpowiada do koloru wyjścia
        return -1

    def to_dict(self) -> Dict[str, str]:
        return {"rank": self.rank, "suit": self.suit}

    def __str__(self) -> str:
        return f"{self.rank}{self.suit}"


class SkatHandEvaluator:
    """Obsługuje licytację, ocenę ruchów w lewie, punkty oraz zapis rozdania do pliku."""

    # Standardowe wartości bazowe gier w skacie (talia niemiecka)
    BASE_GAME_VALUES: Dict[str, int] = {
        "S": 9,      # Schellen
        "H": 10,     # Herz
        "G": 11,     # Grün
        "E": 12,     # Eichel
        "GRAND": 24, # Grand
        "NULL": 23,  # Null (uproszczone)
    }

    def __init__(
        self,
        filename: str,
        players: Optional[List[str]] = None,
        player_hands: Optional[Dict[str, List[Tuple[str, str]]]] = None,
    ) -> None:
        self.filepath = Path(filename)
        self.players: List[str] = players if players else ["P1", "P2", "P3"]

        # Opcjonalne ręce graczy: {"P1": [("A", "E"), ("K", "H"), ...]}
        self.hands: Dict[str, List[Card]] = {}
        if player_hands:
            for player, cards in player_hands.items():
                self.hands[player] = [Card(rank=r, suit=s) for r, s in cards]

        self.next_player: Optional[str] = None

        # Stan licytacji
        self.bids_log: List[Dict[str, object]] = []
        self.highest_bid: int = 0
        self.highest_bidder: Optional[str] = None
        self.passed_players: set[str] = set()
        self.bidding_finished: bool = False

        # Parametry gry ustalone po licytacji
        self.declarer: Optional[str] = None
        self.game_type: str = "suit"  # "suit" | "grand" | "null"
        self.trump_suit: Optional[str] = None  # "E", "G", "H", "S" dla game_type="suit"
        self.contract_value: int = 0

        # Stan bieżącej lewy i całego rozdania
        self.current_trick: List[Tuple[str, Card]] = []
        self.played_cards: List[Card] = []
        self.tricks_history: List[Dict[str, object]] = []
        self.player_points: Dict[str, int] = {p: 0 for p in self.players}
        self.trick_number: int = 0

        self._save_state()

    def handle_bid(
        self,
        player: str,
        action: str,
        bid_value: Optional[int] = None,
    ) -> Dict[str, object]:
        """
        Obsługuje ruch w licytacji.
        action: "bid" (przebicie/deklaracja wartości) lub "pass" (pas).
        Zwraca słownik ze statusem ruchu i aktualnym stanem licytacji.
        """
        if player not in self.players:
            return {"valid": False, "reason": "Nieznany gracz"}

        if self.bidding_finished:
            return {"valid": False, "reason": "Licytacja została już zakończona"}

        action_clean = action.lower().strip()

        if action_clean == "pass":
            self.passed_players.add(player)
            entry = {"player": player, "action": "pass", "bid_value": None}
            self.bids_log.append(entry)

            active_players = [p for p in self.players if p not in self.passed_players]
            if len(active_players) <= 1:
                self.bidding_finished = True
                if len(active_players) == 1 and self.highest_bidder is None:
                    self.highest_bidder = active_players[0]
                    self.highest_bid = 18

            self._save_state()
            return {
                "valid": True,
                "bidding_finished": self.bidding_finished,
                "highest_bid": self.highest_bid,
                "highest_bidder": self.highest_bidder,
            }

        if action_clean == "bid":
            if bid_value is None or not isinstance(bid_value, int):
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
            self._save_state()

            return {
                "valid": True,
                "bidding_finished": False,
                "highest_bid": self.highest_bid,
                "highest_bidder": self.highest_bidder,
            }

        return {"valid": False, "reason": "Nieznana akcja licytacji (użyj 'bid' lub 'pass')"}

    def set_contract(
        self,
        declarer: str,
        game_type: str,
        trump_suit: Optional[str] = None,
    ) -> Dict[str, object]:
        """Ustawia rodzaj gry wybranej przez rozgrywającego po zakończeniu licytacji."""
        game_type_clean = game_type.lower().strip()
        if game_type_clean not in {"suit", "grand", "null"}:
            return {"valid": False, "reason": "Niepoprawny typ gry ('suit', 'grand', 'null')"}

        trump_clean = trump_suit.upper().strip() if trump_suit else None
        if game_type_clean == "suit" and trump_clean not in Card.VALID_SUITS:
            return {"valid": False, "reason": "Dla gry kolorowej podaj trump_suit ('E', 'G', 'H', 'S')"}

        self.declarer = declarer
        self.game_type = game_type_clean
        self.trump_suit = trump_clean if game_type_clean == "suit" else None
        self.contract_value = max(self.highest_bid, 18)
        self._save_state()

        return {
            "valid": True,
            "declarer": self.declarer,
            "game_type": self.game_type,
            "trump_suit": self.trump_suit,
            "contract_value": self.contract_value,
        }

    def _is_move_valid(self, player: str, card: Card) -> Tuple[bool, str]:
        """Sprawdza czy rzucona karta jest legalna w danym momencie."""
        if player not in self.players:
            return False, "Nieznany gracz"

        if self.next_player is not None and player != self.next_player:
            return False, f"Nieprawidłowa kolejność ruchu: teraz ruch ma {self.next_player}, a zagrał {player}"

        if len(self.current_trick) >= 3:
            return False, "Bieżąca lewa jest już pełna"

        if any(p == player for p, _ in self.current_trick):
            return False, "Gracz zagrał już w tej lewie"

        if any(str(c) == str(card) for c in self.played_cards):
            return False, f"Karta {card} została już użyta w tym rozdaniu"

        if player in self.hands:
            hand = self.hands[player]
            if not any(str(c) == str(card) for c in hand):
                return False, f"Gracz {player} nie ma karty {card} na ręce"

            if self.current_trick:
                lead_card = self.current_trick[0][1]
                lead_suit = lead_card.effective_suit(self.game_type, self.trump_suit)
                has_lead_suit = any(
                    c.effective_suit(self.game_type, self.trump_suit) == lead_suit
                    for c in hand
                )
                if has_lead_suit and card.effective_suit(self.game_type, self.trump_suit) != lead_suit:
                    return False, f"Obowiązek dołożenia do koloru wyjścia ({lead_suit})"

        return True, "OK"

    def play_card(self, player: str, rank: str, suit: str) -> Dict[str, object]:
        """
        Obsługuje ruch w grze normalnej dla podanego gracza i karty.
        Zwraca:
          - valid: czy ruch był poprawny
          - trick_points: punkty zdobyte w ukończonej lewie (lub 0, jeśli lewa trwa)
          - trick_winner: gracz, który wygrał lewę (lub None, jeśli lewa trwa)
        """
        try:
            card = Card(rank=rank, suit=suit)
        except ValueError as exc:
            return {
                "valid": False,
                "reason": str(exc),
                "trick_points": 0,
                "trick_winner": None,
            }

        valid, reason = self._is_move_valid(player, card)
        if not valid:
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
        trick_winner: Optional[str] = None

        if len(self.current_trick) == 3:
            self.trick_number += 1
            lead_suit = self.current_trick[0][1].effective_suit(self.game_type, self.trump_suit)

            best_player, _ = max(
                self.current_trick,
                key=lambda item: item[1].strength_in_trick(
                    lead_suit=lead_suit,
                    game_type=self.game_type,
                    trump_suit=self.trump_suit,
                ),
            )

            trick_winner = best_player
            trick_points = sum(c.points for _, c in self.current_trick)
            self.player_points[trick_winner] += trick_points

            self.tricks_history.append(
                {
                    "trick_number": self.trick_number,
                    "cards": [
                        {"player": p, "card": str(c), "points": c.points}
                        for p, c in self.current_trick
                    ],
                    "winner": trick_winner,
                    "points": trick_points,
                }
            )
            self.current_trick = []
            self.next_player = trick_winner
        else:
            self._advance_turn()

        self._save_state()

        return {
            "valid": True,
            "reason": "OK",
            "trick_points": trick_points,
            "trick_winner": trick_winner,
        }

    def get_final_result(self) -> Dict[str, object]:
        """
        Zwraca podsumowanie punktów wszystkich graczy oraz wskazuje zwycięzcę rozdania.
        W skacie rozgrywający potrzebuje co najmniej 61 ze 120 oczek, aby wygrać kontrakt.
        """
        defenders = [p for p in self.players if p != self.declarer]
        defenders_points = sum(self.player_points[p] for p in defenders)
        declarer_points = self.player_points[self.declarer] if self.declarer else 0

        if self.declarer:
            declarer_won = declarer_points >= 61
            round_winner = self.declarer if declarer_won else ", ".join(defenders)
        else:
            max_pts = max(self.player_points.values()) if self.player_points else 0
            top_players = [p for p, pts in self.player_points.items() if pts == max_pts]
            declarer_won = False
            round_winner = ", ".join(top_players)

        result = {
            "player_points": dict(self.player_points),
            "declarer": self.declarer,
            "declarer_points": declarer_points,
            "defenders_points": defenders_points,
            "declarer_won": declarer_won,
            "winner": round_winner,
            "tricks_played": len(self.tricks_history),
        }
        self._save_state(final_result=result)
        return result

    def _advance_turn(self) -> None:
        if self.next_player is None:
            return
        idx = self.players.index(self.next_player)
        self.next_player = self.players[(idx + 1) % len(self.players)]

    def _save_state(self, final_result: Optional[Dict[str, object]] = None) -> None:
        """Zapisuje aktualny stan rozdania do pliku JSON."""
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