"""Per-player round state and hand helpers for the offline game."""

from card import Card


class Player:
    name: str
    hand: list[Card]
    discardPile: list[Card]
    isKO: bool
    isProtected: bool
    hasPrince: int
    hasKing: int
    hasCountess: int
    hasAssassin: bool
    hasCount: int
    hasConstable: bool
    finalPoint: int
    winningTokenCount: int

    def __init__(self, name: str):
        self.name = name
        self.winningTokenCount = 0
        self.resetPlayer()

    def resetPlayer(self):
        self.hand = []
        self.discardPile = []
        self.isKO = False
        self.isProtected = False
        self.hasPrince = 0
        self.hasKing = 0
        self.hasCountess = 0
        self.hasAssassin = False
        self.hasCount = 0
        self.hasConstable = False
        self.finalPoint = 0

    def discard(self, card: Card):
        self.discardPile.append(card)
        self.hand.remove(card)
        self.syncHandFlags()

    def syncHandFlags(self):
        self.hasPrince = sum(card.name == "Prince" for card in self.hand)
        self.hasKing = sum(card.name == "King" for card in self.hand)
        self.hasCountess = sum(card.name == "Countess" for card in self.hand)

    def showCards(self) -> str:
        return " ".join(card.name for card in self.hand)
