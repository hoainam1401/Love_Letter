"""Love Letter round rules for the offline extended deck."""

import random

from card import Card
from card_pile import CardPile
from player import Player

TARGET_CARD_NAMES = frozenset(
    {
        "Jester",
        "Priest",
        "Baron",
        "Sycophant",
        "Prince",
        "King",
        "Queen",
    }
)
TWO_TARGET_CARD_NAMES = frozenset({"Cardinal", "Baroness"})
GUESS_CARD_NAMES = frozenset({"Guard", "Bishop"})
SELF_TARGET_CARD_NAMES = frozenset({"Cardinal", "Baroness", "Sycophant", "Prince"})


class GameInstance:
    playerList: list[Player]
    cardPile: CardPile
    currPlayer: Player
    currPlayerIndex: int
    playerCount: int
    alivePlayerCount: int
    gameState: str
    selectedCardIndex: int
    selectedTargetIndex: int
    selectedTarget2Index: int
    selectedGuess: int
    valid: int
    winners: list[str]
    winnerIndexes: list[int]
    sycophantForced: Player
    jesterPair: list[Player]

    def __init__(self, nameList: list[str]):
        print("----------------------------------------")
        print("---------WELCOME TO LOVE LETTER---------")
        print("----------------------------------------")
        if len(nameList) < 2:
            raise ValueError("Game requires at least 2 players")
        if len(nameList) > 4:
            raise ValueError("Game supports maximum 4 players")

        self.playerList = [Player(name) for name in nameList]
        self.printPlayers()
        self.resetTable()

    def resetTable(self):
        """Reset all players and cards for a new round."""
        previousWinnerIndexes = getattr(self, "winnerIndexes", [])
        self.playerCount = len(self.playerList)
        self.alivePlayerCount = len(self.playerList)
        for player in self.playerList:
            player.resetPlayer()
        self.cardPile = CardPile()
        self.reservedCard = self.cardPile.draw()
        self.removedCards = []
        if self.playerCount == 2:
            self.removedCards = [self.cardPile.draw() for _ in range(3)]
        self.currPlayerIndex = (
            random.choice(previousWinnerIndexes)
            if previousWinnerIndexes
            else random.choice(range(self.playerCount))
        )
        self.currPlayer = self.playerList[self.currPlayerIndex]
        self.deal()
        self.gameState = "WAITING_FOR_CARD"
        self._clearSelection()
        self.lastForcedDiscard = None
        self.winners = []
        self.winnerIndexes = []
        self.roundResolved = False

    def _clearSelection(self):
        self.selectedCardIndex = -1
        self.selectedTargetIndex = -1
        self.selectedTarget2Index = -1
        self.selectedGuess = -1
        self.valid = 0

    # ---------------- GAME ROUND LOGIC ----------------

    def cardNeedsTarget(self, card: Card) -> bool:
        """Return whether the card requires choosing one target player."""
        return card.name in TARGET_CARD_NAMES

    def cardNeedsTwoTargets(self, card: Card) -> bool:
        """Return whether the card requires choosing two different players."""
        return card.name in TWO_TARGET_CARD_NAMES

    def cardNeedsGuess(self, card: Card) -> bool:
        """Return whether the card requires guessing a card value."""
        return card.name in GUESS_CARD_NAMES

    def cardSelfAllowed(self) -> bool:
        """Return whether the selected card may target its own player."""
        selectedCard = self.currPlayer.hand[self.selectedCardIndex]
        return selectedCard.name in SELF_TARGET_CARD_NAMES

    def isValidTarget(self, playerIndex: int) -> bool:
        """Check whether ``playerIndex`` is a legal target for the selection."""
        if playerIndex < 0 or playerIndex >= self.playerCount:
            return False
        target = self.playerList[playerIndex]
        if target.isProtected or target.isKO:
            return False
        if (
            self.selectedCardIndex >= 0
            and self.cardNeedsTwoTargets(self.currPlayer.hand[self.selectedCardIndex])
            and self.selectedTargetIndex == playerIndex
        ):
            return False
        if target == self.currPlayer:
            return self.cardSelfAllowed()
        return True

    # ---------------- DURING PLAYER TURN ----------------

    def selectCard(self, cardIndex: int):
        """Handle a player choosing a card from their hand."""
        if self.gameState != "WAITING_FOR_CARD":
            print("Not waiting for card selection!")
            return
        if (
            cardIndex < 0
            or cardIndex >= len(self.currPlayer.hand)
            or (
                self.currPlayer.hasCountess > 0
                and (self.currPlayer.hasPrince > 0 or self.currPlayer.hasKing > 0)
                and self.currPlayer.hand[cardIndex].name != "Countess"
            )
        ):
            print("Invalid card index!")
            return

        self.selectedCardIndex = cardIndex
        card = self.currPlayer.hand[cardIndex]
        self.valid = sum(
            1 for index in range(len(self.playerList)) if self.isValidTarget(index)
        )
        needsTwoTargets = self.cardNeedsTwoTargets(card)
        needsInfo = (
            self.cardNeedsGuess(card) or self.cardNeedsTarget(card) or needsTwoTargets
        )
        requiredTargets = 2 if needsTwoTargets else 1
        if not needsInfo or self.valid < requiredTargets:
            # Nothing to choose or no legal target: resolve immediately.
            self.executeCardPlay()
        else:
            self.gameState = "WAITING_FOR_TARGET"
            print(f"Card {card.name} needs a target. Select a player.")

    def selectTarget(self, playerIndex: int):
        """Handle a player choosing a target player."""
        if self.gameState != "WAITING_FOR_TARGET":
            print("Not waiting for target selection!")
            return
        if not self.isValidTarget(playerIndex):
            print("Invalid target!")
            return

        card = self.currPlayer.hand[self.selectedCardIndex]
        if self.cardNeedsTwoTargets(card) and self.selectedTargetIndex < 0:
            self.selectedTargetIndex = playerIndex
            print(f"First target selected for {card.name}. Select another player.")
            return

        if self.cardNeedsTwoTargets(card):
            self.selectedTarget2Index = playerIndex
        else:
            self.selectedTargetIndex = playerIndex

        if self.cardNeedsGuess(card):
            self.gameState = "WAITING_FOR_GUESS"
            print("Now guess a number (2-8)")
        else:
            self.executeCardPlay()

    def selectGuess(self, guessNum: int):
        """Handle a player choosing a card value to guess."""
        if self.gameState != "WAITING_FOR_GUESS":
            print("Not waiting for guess!")
            return
        if guessNum < 2 or guessNum > 8:
            print("Invalid guess! Must be 2-8")
            return

        self.selectedGuess = guessNum
        self.executeCardPlay()

    def cancelPlay(self) -> bool:
        """Cancel a pending target/guess selection before the card executes."""
        if self.gameState not in ("WAITING_FOR_TARGET", "WAITING_FOR_GUESS"):
            return False
        self._clearSelection()
        self.gameState = "WAITING_FOR_CARD"
        return True

    def executeCardPlay(self):
        """Resolve the current selection and advance to the next player."""
        card = self.currPlayer.hand[self.selectedCardIndex]
        needsTarget = (
            self.cardNeedsTarget(card)
            or self.cardNeedsTwoTargets(card)
            or self.cardNeedsGuess(card)
        )
        hasRequiredTargets = not needsTarget or self.selectedTargetIndex >= 0
        if self.cardNeedsTwoTargets(card):
            hasRequiredTargets = self.selectedTarget2Index >= 0
        if hasRequiredTargets:
            self.play(
                self.selectedCardIndex,
                self.selectedTargetIndex,
                self.selectedGuess,
                self.selectedTarget2Index,
            )
        else:
            self.currPlayer.discard(self.currPlayer.hand[self.selectedCardIndex])
            print("Card canceled due to no valid target!")

        self._clearSelection()

        if not self.isEndGame():
            self.nextPlayer()
        else:
            print(f"winning players are: {self.winners}")
            self.gameState = "GAME_ENDED"

    def isEndGame(self) -> bool:
        """Resolve the round winner once and return whether the round ended."""
        if self.roundResolved:
            return True

        self.winners = []
        self.winnerIndexes = []
        game_over = self.alivePlayerCount == 1 or self.remainingCount() == 0
        if not game_over:
            return False

        if self.alivePlayerCount == 1:
            # Sole survivor wins the round.
            for index, player in enumerate(self.playerList):
                if not player.isKO:
                    self.winnerIndexes = [index]
                    break
        else:
            # Deck ran out: highest surviving hand value wins (ties share).
            max_val = max(
                (
                    player.hand[0].val
                    for player in self.playerList
                    if not player.isKO and player.hand
                ),
                default=0,
            )
            for index, player in enumerate(self.playerList):
                if not player.isKO and player.hand and player.hand[0].val == max_val:
                    self.winnerIndexes.append(index)

        self.winners = [self.playerList[index].name for index in self.winnerIndexes]
        for index in self.winnerIndexes:
            self.playerList[index].winningTokenCount += 1
        self.roundResolved = True
        return True

    def play(
        self,
        playedCardPosition: int,
        chosenPlayer1Position: int,
        guessedNum: int,
        chosenPlayer2Position: int = -1,
    ):
        """Execute a card with its collected target and guess parameters."""
        self.lastForcedDiscard = None
        playedCard: Card = self.currPlayer.hand[playedCardPosition]
        self.currPlayer.discard(playedCard)
        chosenPlayer1 = (
            self.playerList[chosenPlayer1Position]
            if chosenPlayer1Position >= 0
            else None
        )
        chosenPlayer2 = (
            self.playerList[chosenPlayer2Position]
            if chosenPlayer2Position >= 0
            else None
        )

        if chosenPlayer1 is None:
            print(f"Player {self.currPlayer.name} has played {playedCard.name}")
        elif playedCard.name == "Guard":
            print(
                f"Player {self.currPlayer.name} has played {playedCard.name} "
                f"towards {chosenPlayer1.name} and guessed {guessedNum}"
            )
        else:
            print(
                f"Player {self.currPlayer.name} has played {playedCard.name} "
                f"towards {chosenPlayer1.name}"
            )

        if playedCard.name == "Guard":
            self.eliminate(self.currPlayer, chosenPlayer1, guessedNum)
        elif playedCard.name == "Priest":
            self.peekHand(chosenPlayer1, None)
        elif playedCard.name == "Baron":
            self.compare(self.currPlayer, chosenPlayer1)
        elif playedCard.name == "Handmaid":
            self.protect(self.currPlayer)
        elif playedCard.name == "Prince":
            self.discard(chosenPlayer1)
        elif playedCard.name == "King":
            self.swap(self.currPlayer, chosenPlayer1)
        elif playedCard.name == "Princess":
            self.KO(self.currPlayer)
        elif playedCard.name == "Jester":
            self.bet(self.currPlayer, chosenPlayer1)
        elif playedCard.name == "Cardinal":
            self.swap(chosenPlayer1, chosenPlayer2)
        elif playedCard.name == "Baroness":
            self.peekHand(chosenPlayer1, chosenPlayer2)
        elif playedCard.name == "Sycophant":
            self.force(chosenPlayer1)
        elif playedCard.name == "Count":
            self.bonus(self.currPlayer)
        elif playedCard.name == "Constable":
            self.insure(self.currPlayer)
        elif playedCard.name == "Queen":
            self.compare_rev(self.currPlayer, chosenPlayer1)
        elif playedCard.name == "Bishop":
            self.guess(self.currPlayer, chosenPlayer1, guessedNum)

    def draw(self, player: Player):
        if self.cardPile.cardList:
            drawnCard = self.cardPile.draw()
        elif self.reservedCard is not None:
            drawnCard = self.reservedCard
            self.reservedCard = None
        else:
            return
        player.hand.append(drawnCard)
        player.syncHandFlags()

    def deal(self):
        """Deal one card to each player, then a second card to the starter."""
        for player in self.playerList:
            self.draw(player)
        self.draw(self.currPlayer)

    def nextPlayer(self):
        self.currPlayerIndex = (self.currPlayerIndex + 1) % self.playerCount
        self.currPlayer = self.playerList[self.currPlayerIndex]
        while self.currPlayer.isKO:
            self.currPlayerIndex = (self.currPlayerIndex + 1) % self.playerCount
            self.currPlayer = self.playerList[self.currPlayerIndex]
        self.currPlayer.isProtected = False
        self.draw(self.currPlayer)
        self.gameState = "WAITING_FOR_CARD"

    def award(self, player: Player):
        player.winningTokenCount += 1

    def printPlayers(self):
        print("\nPlayers in this game are:")
        print(", ".join(player.name for player in self.playerList))

    def remainingCount(self) -> int:
        return len(self.cardPile.cardList)

    # ---------------- CARD EFFECTS ----------------

    def eliminate(self, currPlayer: Player, chosenPlayer: Player, guessedNum: int):
        """Guard: knock out the target on a correct guess; Assassin ambushes."""
        if chosenPlayer.hand[0].name == "Assassin":
            self.KO(currPlayer)
        elif guessedNum == chosenPlayer.hand[0].val:
            self.KO(chosenPlayer)
        else:
            print("Guess not correct!")

    def peekHand(self, chosenPlayer1: Player, chosenPlayer2: Player):
        """Priest reveals one hand; Baroness reveals two hands."""
        if chosenPlayer2 is None:
            return chosenPlayer1.hand[0]
        return [chosenPlayer1.hand, chosenPlayer2.hand]

    def compare(self, currPlayer: Player, chosenPlayer: Player):
        """Baron: the player holding the lower card is knocked out."""
        if currPlayer.hand[0].val > chosenPlayer.hand[0].val:
            self.KO(chosenPlayer)
        elif currPlayer.hand[0].val < chosenPlayer.hand[0].val:
            self.KO(currPlayer)

    def protect(self, currPlayer: Player):
        """Handmaid: the player cannot be targeted until their next turn."""
        currPlayer.isProtected = True

    def discard(self, chosenPlayer: Player):
        """Prince: force a discard and redraw unless the Princess was discarded."""
        discardedCard = chosenPlayer.hand[0]
        self.lastForcedDiscard = discardedCard.name
        chosenPlayer.discard(discardedCard)
        if discardedCard.name == "Princess":
            self.KO(chosenPlayer)
        else:
            self.draw(chosenPlayer)

    def swap(self, chosenPlayer1: Player, chosenPlayer2: Player):
        """Cardinal and King: swap two players' hands."""
        temp = chosenPlayer1.hand.copy()
        chosenPlayer1.hand = chosenPlayer2.hand.copy()
        chosenPlayer2.hand = temp
        chosenPlayer1.syncHandFlags()
        chosenPlayer2.syncHandFlags()

    def KO(self, chosenPlayer: Player):
        """Knock a player out of the round and move their hand to discards."""
        if chosenPlayer.isKO:
            return
        chosenPlayer.isKO = True
        for card in chosenPlayer.hand.copy():
            chosenPlayer.discard(card)
        print(f"Player {chosenPlayer.name} is out of the round!")
        self.alivePlayerCount -= 1

    def bet(self, currPlayer: Player, chosenPlayer: Player):
        """Jester: bet on a player to win the round."""
        self.jesterPair = [currPlayer, chosenPlayer]

    def force(self, chosenPlayer: Player):
        """Sycophant: mark the player that must be targeted next turn."""
        self.sycophantForced = chosenPlayer

    def bonus(self, currPlayer: Player):
        """Count: add one point to the final hand value."""
        currPlayer.hasCount += 1

    def insure(self, currPlayer: Player):
        """Constable: mark the player as insured against knockout."""
        currPlayer.hasConstable = True

    def compare_rev(self, currPlayer: Player, chosenPlayer: Player):
        """Queen: the player holding the higher card is knocked out."""
        if currPlayer.hand[0].val > chosenPlayer.hand[0].val:
            self.KO(currPlayer)
        elif currPlayer.hand[0].val < chosenPlayer.hand[0].val:
            self.KO(chosenPlayer)

    def guess(self, currPlayer: Player, chosenPlayer: Player, guessedNum: int):
        """Bishop: award a token when the target's card value is guessed."""
        if guessedNum == chosenPlayer.hand[0].val:
            currPlayer.winningTokenCount += 1
        else:
            print("Guess not correct!")


if __name__ == "__main__":
    GameInstance(["A", "B", "C"])
