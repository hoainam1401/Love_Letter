class Player:
    name: str
    hand: list
    discardPile: list
    isKO: bool
    isProtected: bool
    hasPrince: int
    hasKing: int
    hasCountess: int
    finalPoint: int
    winningTokenCount: int

    def resetPlayer(self):
        self.hand = []
        self.discardPile = []
        self.isKO = False
        self.isProtected = False
        self.hasPrince = 0
        self.hasKing = 0
        self.hasCountess = 0
        self.finalPoint = 0

    def __init__(self, name: str):
        self.name = name
        self.winningTokenCount = 0
        self.resetPlayer()

    def discard(self, card):
        self.discardPile.append(card)
        self.hand.remove(card)
        self.syncHandFlags()

    def syncHandFlags(self):
        self.hasPrince = sum(card.name == "Prince" for card in self.hand)
        self.hasKing = sum(card.name == "King" for card in self.hand)
        self.hasCountess = sum(card.name == "Countess" for card in self.hand)

    def showCards(self):
        return " ".join(card.name for card in self.hand)
