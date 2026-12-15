import random
from card import Card

CARD_COUNTS = {
    "Guard": 5,
    "Priest": 2,
    "Baron": 2,
    "Handmaid": 2,
    "Prince": 2,
    "King": 1,
    "Countess": 1,
    "Princess": 1,
}


class CardPile:
    cardList: list[Card]

    def __init__(self):
        self.cardList = []
        for name, count in CARD_COUNTS.items():
            self.cardList.extend(Card(name) for _ in range(count))
        random.shuffle(self.cardList)

    def draw(self):
        return self.cardList.pop()

    def printAll(self):
        if len(self.cardList) > 0:
            print([card.name for card in self.cardList])
        else:
            print("Card pile is empty.")
