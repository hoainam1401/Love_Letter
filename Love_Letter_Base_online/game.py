"""Love Letter round rules for the online standard deck."""

import random

from card import Card
from card_pile import CardPile
from player import Player

TARGET_CARD_NAMES = frozenset({"Priest", "Baron", "Prince", "King"})
GUESS_CARD_NAMES = frozenset({"Guard"})
SELF_TARGET_CARD_NAMES = frozenset({"Prince"})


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
    selectedGuess: int
    valid: int
    winners: list[str]
    winnerIndexes: list[int]
    reservedCard: Card
    removedCards: list[Card]
    roundResolved: bool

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
        previousWinnerIndexes = [
            index
            for index in getattr(self, "winnerIndexes", [])
            if 0 <= index < len(self.playerList)
        ]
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
        self.printPlayerHands()
        self.gameState = "WAITING_FOR_CARD"
        self._clearSelection()
        self.winners = []
        self.winnerIndexes = []
        self.roundResolved = False

    def _clearSelection(self):
        self.selectedCardIndex = -1
        self.selectedTargetIndex = -1
        self.selectedGuess = -1
        self.valid = 0

    # ---------------- GAME ROUND LOGIC ----------------

    def cardNeedsTarget(self, card: Card) -> bool:
        """Return whether the card requires choosing a target player."""
        return card.name in TARGET_CARD_NAMES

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
        if (
            not self.cardNeedsGuess(card) and not self.cardNeedsTarget(card)
        ) or self.valid == 0:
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

        self.selectedTargetIndex = playerIndex
        card = self.currPlayer.hand[self.selectedCardIndex]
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

    def executeCardPlay(self):
        """Resolve the current selection and advance to the next player."""
        card = self.currPlayer.hand[self.selectedCardIndex]
        needsInfo = self.cardNeedsTarget(card) or self.cardNeedsGuess(card)
        if self.valid > 0 or not needsInfo:
            self.play(
                self.selectedCardIndex, self.selectedTargetIndex, self.selectedGuess
            )
        else:
            self.currPlayer.discard(card)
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
        game_over = self.alivePlayerCount <= 1 or self.remainingCount() < 2
        if not game_over:
            return False

        if self.alivePlayerCount == 1:
            # Sole survivor wins the round.
            for index, player in enumerate(self.playerList):
                if not player.isKO:
                    self.winners = [player.name]
                    self.winnerIndexes = [index]
        else:
            # Deck exhausted: highest surviving hand value wins (ties share).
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
                    self.winners.append(player.name)
                    self.winnerIndexes.append(index)

        # Award tokens by index so duplicate display names cannot double-award.
        for index in self.winnerIndexes:
            self.playerList[index].winningTokenCount += 1
        self.roundResolved = True
        return True

    def play(self, playedCardPosition: int, chosenPlayerPosition: int, guessedNum: int):
        """Execute a card with its target and guess parameters."""
        playedCard: Card = self.currPlayer.hand[playedCardPosition]
        self.currPlayer.discard(playedCard)
        chosenPlayer = (
            self.playerList[chosenPlayerPosition] if chosenPlayerPosition >= 0 else None
        )

        if playedCard.name in ("Handmaid", "Countess", "Princess"):
            print(f"Player {self.currPlayer.name} has played {playedCard.name}")
        elif playedCard.name == "Guard":
            print(
                f"Player {self.currPlayer.name} has played {playedCard.name} "
                f"towards {chosenPlayer.name} and guessed {guessedNum}"
            )
        else:
            print(
                f"Player {self.currPlayer.name} has played {playedCard.name} "
                f"towards {chosenPlayer.name}"
            )

        if playedCard.name == "Guard":
            self.eliminate(chosenPlayer, guessedNum)
        elif playedCard.name == "Priest":
            self.peekHand(chosenPlayer)
        elif playedCard.name == "Baron":
            self.compare(self.currPlayer, chosenPlayer)
        elif playedCard.name == "Handmaid":
            self.protect(self.currPlayer)
        elif playedCard.name == "Prince":
            self.discard(chosenPlayer)
        elif playedCard.name == "King":
            self.swap(self.currPlayer, chosenPlayer)
        elif playedCard.name == "Princess":
            self.KO(self.currPlayer)

    def draw(self, player: Player):
        drawnCard = self.cardPile.draw()
        print(f"\nPlayer {player.name} has drawn {drawnCard.name}")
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
        self.printPlayerHands()
        self.gameState = "WAITING_FOR_CARD"

    def award(self, player: Player):
        player.winningTokenCount += 1

    def printPlayers(self):
        print("\nPlayers in this game are:")
        print(", ".join(player.name for player in self.playerList))

    def printPlayerHands(self):
        print("Player hands are:")
        for index, player in enumerate(self.playerList):
            protected = "(is protected)" if player.isProtected else ""
            ko = "(is KO)" if player.isKO else ""
            print(
                f"({index + 1}) {player.name} has {player.showCards()}{protected}{ko}"
            )

    def remainingCount(self) -> int:
        return len(self.cardPile.cardList)

    # ---------------- CARD EFFECTS ----------------

    def eliminate(self, chosenPlayer: Player, guessedNum: int):
        """Guard: knock out the target when the guessed value matches."""
        if guessedNum == chosenPlayer.hand[0].val:
            self.KO(chosenPlayer)
        else:
            print("Guess not correct!")

    def peekHand(self, chosenPlayer: Player):
        """Priest: reveal the target's hand."""
        print(f"{chosenPlayer.name} has the card {chosenPlayer.hand[0].name}")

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
        card = chosenPlayer.hand[0]
        chosenPlayer.discard(card)
        if card.name == "Princess":
            self.KO(chosenPlayer)
        else:
            self.draw(chosenPlayer)

    def swap(self, currPlayer: Player, chosenPlayer: Player):
        """King: swap the current player's hand with another player's hand."""
        temp = currPlayer.hand.copy()
        currPlayer.hand = chosenPlayer.hand.copy()
        chosenPlayer.hand = temp
        currPlayer.syncHandFlags()
        chosenPlayer.syncHandFlags()

    def KO(self, chosenPlayer: Player):
        """Knock a player out of the round."""
        if chosenPlayer.isKO:
            return
        chosenPlayer.isKO = True
        self.alivePlayerCount = max(0, self.alivePlayerCount - 1)
        print(f"Player {chosenPlayer.name} is out of the round!")


if __name__ == "__main__":
    GameInstance(["A", "B", "C"])
