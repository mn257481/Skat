from dataclasses import dataclass


CARD_POINTS: dict[str, int] = {
    "As": 11,
    "10": 10,
    "Król": 4,
    "Wyżnik": 3,
    "Niżnik": 2,
    "9": 0,
    "8": 0,
    "7": 0,
}

TRUMP_SUIT = "Dzwonek"
PLAYERS: tuple[str, ...] = ("Gracz 1", "Gracz 2", "Gracz 3")


@dataclass(frozen=True)
class PlayedCard:
    rank: str
    suit: str
    player: str
    trick_number: int
    points: int
    note: str = ""

    @property
    def name(self) -> str:
        return f"{self.rank} {self.suit}"


@dataclass(frozen=True)
class Trick:
    number: int
    lead_player: str
    cards: tuple[PlayedCard, ...]
    winner: str
    points: int
    note: str = ""


def _card(trick_number: int, player: str, rank: str, suit: str, note: str = "") -> PlayedCard:
    return PlayedCard(
        rank=rank,
        suit=suit,
        player=player,
        trick_number=trick_number,
        points=CARD_POINTS[rank],
        note=note,
    )


TRICKS: tuple[Trick, ...] = (
    Trick(
        number=1,
        lead_player="Gracz 1",
        cards=(
            _card(1, "Gracz 1", "Niżnik", "Żołądź", "najwyższy atut"),
            _card(1, "Gracz 2", "8", "Dzwonek", "dokłada do atutu"),
            _card(1, "Gracz 3", "7", "Dzwonek", "dokłada do atutu"),
        ),
        winner="Gracz 1",
        points=2,
    ),
    Trick(
        number=2,
        lead_player="Gracz 1",
        cards=(
            _card(2, "Gracz 1", "Niżnik", "Wino"),
            _card(2, "Gracz 2", "9", "Dzwonek"),
            _card(2, "Gracz 3", "7", "Wino", "brak atutów — zrzutka"),
        ),
        winner="Gracz 1",
        points=2,
    ),
    Trick(
        number=3,
        lead_player="Gracz 1",
        cards=(
            _card(3, "Gracz 1", "As", "Dzwonek"),
            _card(3, "Gracz 2", "10", "Dzwonek"),
            _card(3, "Gracz 3", "8", "Wino", "zrzutka"),
        ),
        winner="Gracz 1",
        points=21,
    ),
    Trick(
        number=4,
        lead_player="Gracz 1",
        cards=(
            _card(4, "Gracz 1", "As", "Żołądź"),
            _card(4, "Gracz 2", "7", "Żołądź", "dokłada do Żołądź"),
            _card(4, "Gracz 3", "10", "Wino", "brak Żołądź — zrzutka"),
        ),
        winner="Gracz 1",
        points=21,
    ),
    Trick(
        number=5,
        lead_player="Gracz 1",
        cards=(
            _card(5, "Gracz 1", "10", "Żołądź"),
            _card(5, "Gracz 2", "8", "Żołądź", "dokłada do Żołądź"),
            _card(5, "Gracz 3", "Wyżnik", "Wino", "brak Żołądź — zrzutka"),
        ),
        winner="Gracz 1",
        points=10,
    ),
    Trick(
        number=6,
        lead_player="Gracz 1",
        cards=(
            _card(6, "Gracz 1", "Król", "Dzwonek"),
            _card(6, "Gracz 2", "Niżnik", "Serce", "ostatni atut — dokłada do atutu"),
            _card(6, "Gracz 3", "8", "Serce", "zrzutka"),
        ),
        winner="Gracz 1",
        points=6,
    ),
    Trick(
        number=7,
        lead_player="Gracz 1",
        cards=(
            _card(7, "Gracz 1", "Wyżnik", "Dzwonek", "ostatni atut"),
            _card(7, "Gracz 2", "9", "Żołądź", "brak atutów — zrzutka"),
            _card(7, "Gracz 3", "10", "Serce", "brak atutów — zrzutka"),
        ),
        winner="Gracz 1",
        points=13,
    ),
    Trick(
        number=8,
        lead_player="Gracz 1",
        cards=(
            _card(8, "Gracz 1", "Król", "Serce"),
            _card(8, "Gracz 2", "Wyżnik", "Żołądź", "brak Serce — zrzutka"),
            _card(8, "Gracz 3", "Wyżnik", "Serce", "dokłada do Serce"),
        ),
        winner="Gracz 1",
        points=7,
    ),
    Trick(
        number=9,
        lead_player="Gracz 1",
        cards=(
            _card(9, "Gracz 1", "7", "Serce"),
            _card(9, "Gracz 2", "Król", "Wino", "brak Serce — zrzutka"),
            _card(9, "Gracz 3", "As", "Serce", "dokłada do Serce"),
        ),
        winner="Gracz 3",
        points=15,
        note="w kolorze wyjścia Serce As Serce bije 7 Serce",
    ),
    Trick(
        number=10,
        lead_player="Gracz 3",
        cards=(
            _card(10, "Gracz 3", "Niżnik", "Dzwonek", "ostatnia karta — atut"),
            _card(10, "Gracz 1", "9", "Wino", "zrzutka"),
            _card(10, "Gracz 2", "As", "Wino", "zrzutka"),
        ),
        winner="Gracz 3",
        points=13,
        note="atut Niżnik Dzwonek bije karty nieatutowe",
    ),
)

ALL_PLAYED_CARDS: tuple[PlayedCard, ...] = tuple(
    card for trick in TRICKS for card in trick.cards
)


def _format_points(points: int) -> str:
    if points == 1:
        return "1 oczko"
    if 2 <= points % 10 <= 4 and not (12 <= points % 100 <= 14):
        return f"{points} oczka"
    return f"{points} oczek"


def format_card_log(card: PlayedCard) -> str:
    return f"       {card.player.lower()}: {card.name}"


def format_trick_log(trick: Trick) -> list[str]:
    lines = [f"=== lewa: {trick.number} (wychodzi {trick.lead_player.lower()}) ==="]
    for card in trick.cards:
        lines.append(format_card_log(card))
    lines.append(f"       wygrywa {trick.winner.lower()}")
    return lines


def get_player_scores(tricks: tuple[Trick, ...] = TRICKS) -> dict[str, int]:
    scores = {player: 0 for player in PLAYERS}
    for trick in tricks:
        scores[trick.winner] = scores.get(trick.winner, 0) + trick.points
    return scores


def format_summary_log(tricks: tuple[Trick, ...] = TRICKS) -> list[str]:
    scores = get_player_scores(tricks)
    total = sum(scores.values())
    lines = ["=== Podsumowanie gry ==="]
    for player, pts in scores.items():
        won = sum(1 for trick in tricks if trick.winner == player)
        lines.append(f"  {player}: {_format_points(pts)} (lew: {won})")
    lines.append(f"  Razem w lewach: {_format_points(total)}")
    return lines


def format_full_game_log(tricks: tuple[Trick, ...] = TRICKS) -> list[str]:
    lines: list[str] = [f"Rozpoczęto śledzenie gry (atut: {TRUMP_SUIT})"]
    for trick in tricks:
        lines.append("")
        lines.extend(format_trick_log(trick))
    lines.append("")
    lines.extend(format_summary_log(tricks))
    return lines
