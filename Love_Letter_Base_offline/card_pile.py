"""Shuffled draw pile for the offline extended deck."""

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

CARD_COUNTS_EXT = {
    "Assassin": 1,
    "Jester": 1,
    "Guard": 5,
    "Priest": 2,
    "Cardinal": 2,
    "Baron": 2,
    "Baroness": 2,
    "Handmaid": 2,
    "Sycophant": 2,
    "Prince": 1,
    "Count": 1,
    "King": 1,
    "Constable": 1,
    "Countess": 1,
    "Queen": 1,
    "Princess": 1,
    "Bishop": 1,
}


class CardPile:
    cardList: list[Card]

    def __init__(self):
        self.cardList = [
            Card(name) for name, count in CARD_COUNTS_EXT.items() for _ in range(count)
        ]
        random.shuffle(self.cardList)

    def draw(self) -> Card:
        return self.cardList.pop()

    def printAll(self):
        if self.cardList:
            print([card.name for card in self.cardList])
        else:
            print("Card pile is empty.")
