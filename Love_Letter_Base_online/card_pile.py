"""Shuffled draw pile for the online standard deck."""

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
        self.cardList = [
            Card(name) for name, count in CARD_COUNTS.items() for _ in range(count)
        ]
        random.shuffle(self.cardList)

    def draw(self) -> Card:
        return self.cardList.pop()

    def printAll(self):
        if self.cardList:
            print([card.name for card in self.cardList])
        else:
            print("Card pile is empty.")
