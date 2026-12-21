"""Heuristic AI for offline Love Letter rounds.

The controller keeps track of cards each AI seat has learned about through
Priest peeks and King swaps, then scores its hand, targets, and guesses.
"""

import random

from card import CARD_VALUES
from card_pile import CARD_COUNTS_EXT

TARGETABLE_GUARD_NAMES_EXCLUDED = ("Guard", "Assassin")


class AiController:
    def __init__(self, playerCount, rng=random):
        self.rng = rng
        self.reset(playerCount)

    def reset(self, playerCount):
        # Keys are AI seat indexes (human is seat 0); values map target seat
        # index -> known card name.
        self.knownCards = {index: {} for index in range(1, playerCount)}

    def chooseCard(self, game, actorIndex):
        player = game.currPlayer
        if player.hasCountess and (player.hasPrince or player.hasKing):
            for index, card in enumerate(player.hand):
                if card.name == "Countess":
                    return index

        knowledge = self.knownCards[actorIndex]
        scores = []
        for index, card in enumerate(player.hand):
            otherCard = player.hand[1 - index]
            score = self._scoreCard(game, card, otherCard, knowledge)
            scores.append(score)

        bestScore = max(scores)
        choices = [index for index, score in enumerate(scores) if score == bestScore]
        return self.rng.choice(choices)

    def _scoreCard(self, game, card, otherCard, knowledge):
        """Return a heuristic priority score for holding ``card``."""
        name = card.name
        if name == "Princess":
            return -100
        if name == "Handmaid":
            return 9
        if name == "Guard":
            knownTarget = any(
                knownName not in TARGETABLE_GUARD_NAMES_EXCLUDED
                and game.isValidTarget(targetIndex)
                for targetIndex, knownName in knowledge.items()
            )
            return 12 if knownTarget else 6
        if name == "Priest":
            return 7
        if name == "Baron":
            return 8 if otherCard.val >= 5 else 2
        if name == "Prince":
            knownPrincessTarget = any(
                knownName == "Princess" and game.isValidTarget(targetIndex)
                for targetIndex, knownName in knowledge.items()
            )
            return 11 if knownPrincessTarget else 7
        if name == "King":
            return 8 if otherCard.val <= 3 else 3
        if name == "Assassin":
            return 4 if otherCard.name == "Princess" else 2
        if name == "Jester":
            return 4
        if name == "Cardinal":
            return 5
        if name == "Baroness":
            return 5
        if name == "Sycophant":
            return 3
        if name == "Count":
            return 4
        if name == "Constable":
            return 5
        if name == "Queen":
            return 6 if otherCard.val <= 3 else 2
        if name == "Bishop":
            knownGuess = any(
                2 <= CARD_VALUES[knownName] <= 8 and game.isValidTarget(targetIndex)
                for targetIndex, knownName in knowledge.items()
            )
            return 5 if knownGuess else 3
        return 1

    def chooseTarget(self, game, actorIndex, cardName, targets):
        knowledge = self.knownCards[actorIndex]
        selectedCardIndex = game.selectedCardIndex
        remainingCard = game.currPlayer.hand[1 - selectedCardIndex]
        scores = {}
        for targetIndex in targets:
            knownCard = knowledge.get(targetIndex)
            score = self._scoreTarget(
                game, targetIndex, actorIndex, cardName, knownCard, remainingCard
            )
            scores[targetIndex] = score
        return max(scores, key=scores.get)

    def _scoreTarget(
        self, game, targetIndex, actorIndex, cardName, knownCard, remainingCard
    ):
        score = self.rng.random()
        if cardName == "Guard":
            if knownCard == "Assassin":
                score -= 100
            elif knownCard not in (None, "Guard"):
                score += 100
        elif cardName in ("Priest", "Baroness") and knownCard is None:
            score += 20
        elif cardName == "Baron" and knownCard is not None:
            difference = remainingCard.val - CARD_VALUES[knownCard]
            score += 30 if difference > 0 else -30 if difference < 0 else 0
        elif cardName == "Queen" and knownCard is not None:
            targetValue = CARD_VALUES[knownCard]
            if remainingCard.val < targetValue:
                score += 30
            elif remainingCard.val > targetValue:
                score -= 30
        elif cardName == "Prince":
            if targetIndex == actorIndex:
                score -= 25
                if remainingCard.name == "Princess":
                    score -= 100
            if knownCard == "Princess":
                score += 100
            elif knownCard is not None:
                score += CARD_VALUES[knownCard]
        elif cardName == "King" and knownCard is not None:
            score += (CARD_VALUES[knownCard] - remainingCard.val) * 5
        elif cardName == "Bishop" and knownCard is not None:
            if 2 <= CARD_VALUES[knownCard] <= 8:
                score += 80
        elif cardName in ("Jester", "Sycophant") and knownCard is not None:
            score += CARD_VALUES[knownCard] * 2
        elif cardName == "Cardinal":
            if knownCard is not None:
                score += CARD_VALUES[knownCard]
        return score

    def chooseGuess(self, game, actorIndex, targetIndex):
        knownCard = self.knownCards[actorIndex].get(targetIndex)
        if knownCard is not None and 2 <= CARD_VALUES[knownCard] <= 8:
            return CARD_VALUES[knownCard]

        # Prefer the most likely guessable value still unseen in the deck.
        remaining = dict(CARD_COUNTS_EXT)
        for card in game.removedCards:
            remaining[card.name] -= 1
        for player in game.playerList:
            for card in player.discardPile:
                remaining[card.name] -= 1
        for card in game.currPlayer.hand:
            remaining[card.name] -= 1

        guessable = {
            name: count
            for name, count in remaining.items()
            if count > 0 and 2 <= CARD_VALUES[name] <= 8
        }
        if not guessable:
            guesses = [value for value in CARD_VALUES.values() if 2 <= value <= 8]
        else:
            bestCount = max(guessable.values())
            guesses = [
                CARD_VALUES[name]
                for name, count in guessable.items()
                if count == bestCount
            ]
        return self.rng.choice(guesses)

    def observeResolvedAction(self, game, actorIndex, cardName, targetIndex):
        """Update known-card records after a card resolves."""
        for knowledge in self.knownCards.values():
            if cardName == "King":
                knowledge.pop(actorIndex, None)
                knowledge.pop(targetIndex, None)
            elif knowledge.get(actorIndex) == cardName:
                knowledge.pop(actorIndex, None)
            if cardName == "Prince":
                knowledge.pop(targetIndex, None)
            for playerIndex, player in enumerate(game.playerList):
                if player.isKO:
                    knowledge.pop(playerIndex, None)

        # Priest and King reveal a target's card to the actor.
        if actorIndex != 0 and targetIndex is not None:
            target = game.playerList[targetIndex]
            if cardName in ("Priest", "King") and target.hand:
                self.knownCards[actorIndex][targetIndex] = target.hand[0].name

        # In a King swap, the target also learns the actor's new card.
        if (
            cardName == "King"
            and targetIndex not in (None, 0)
            and game.playerList[actorIndex].hand
        ):
            self.knownCards[targetIndex][actorIndex] = (
                game.playerList[actorIndex].hand[0].name
            )
