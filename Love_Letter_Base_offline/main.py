"""Pygame client for the offline Love Letter game against AI opponents."""

import asyncio

import pygame

from ai import AiController
from card import CARD_VALUES
from game import GameInstance
from gui import (
    FPS,
    GAME_LOG_RECT,
    GameEndScreen,
    GameEffects,
    GameLog,
    GameView,
    LoginScreen,
    PlayerSelectionScreen,
    draw_game_screen,
)

SCREEN_LOGIN = "LOGIN"
SCREEN_PLAYER_SELECT = "PLAYER_SELECT"
SCREEN_GAME = "GAME"
SCREEN_GAME_END = "GAME_END"
HUMAN_INDEX = 0
AI_SPEEDS = {"SLOW": 1400, "NORMAL": 700, "FAST": 250}


class LocalRoomGame:
    """Drives one offline table: human input, AI turns, and visual events."""

    def __init__(self, username, roomCode, playerCount):
        self.username = username
        self.roomCode = roomCode
        self.playerCount = playerCount
        names = [username] + [f"AI Player {index}" for index in range(1, playerCount)]
        self.game = GameInstance(names)
        self.aiSpeed = "NORMAL"
        self.aiPaused = False
        self.ai = AiController(playerCount)
        self.roundNumber = 1
        self.nextAiMoveAt = pygame.time.get_ticks() + AI_SPEEDS[self.aiSpeed]
        self.notifications = [f"Room {roomCode} created. Waiting for the first turn."]
        self.pendingAction = None
        self.visualEvents = []

    def reset(self):
        self.game.resetTable()
        self.roundNumber += 1
        self.aiPaused = False
        self.ai.reset(self.playerCount)
        self.nextAiMoveAt = pygame.time.get_ticks() + AI_SPEEDS[self.aiSpeed]
        self.notifications = ["A new round has started."]
        self.pendingAction = None
        self.visualEvents = []

    def view(self):
        statuses = []
        tokens = []
        for player in self.game.playerList:
            if player.isKO:
                statuses.append("KO")
            elif player.isProtected:
                statuses.append("Protected")
            else:
                statuses.append("No Protection")
            tokens.append(player.winningTokenCount)

        if self.game.gameState == "GAME_ENDED":
            state = "GAME_ENDED"
        elif self.game.currPlayerIndex != HUMAN_INDEX:
            state = "AI_TURN"
        else:
            state = self.game.gameState

        return GameView(
            roomCode=self.roomCode,
            names=[player.name for player in self.game.playerList],
            statuses=statuses,
            tokens=tokens,
            humanHand=[card.name for card in self.game.playerList[HUMAN_INDEX].hand],
            currentPlayer=self.game.currPlayerIndex,
            remainingCards=self.game.remainingCount(),
            gameState=state,
            selectedCardIndex=(
                self.game.selectedCardIndex
                if self.game.currPlayerIndex == HUMAN_INDEX
                else -1
            ),
            winners=list(self.game.winners),
            discardPiles=[
                [(card.name, card.val) for card in player.discardPile]
                for player in self.game.playerList
            ],
            finalHands=[
                [card.name for card in player.hand] for player in self.game.playerList
            ],
            notifications=list(self.notifications),
            roundNumber=self.roundNumber,
        )

    def toggleAiPaused(self):
        self.aiPaused = not self.aiPaused
        if not self.aiPaused:
            self._scheduleAi()

    def setAiSpeed(self, speed):
        if speed not in AI_SPEEDS:
            return
        self.aiSpeed = speed
        self._scheduleAi()

    def popVisualEvents(self):
        events = self.visualEvents
        self.visualEvents = []
        return events

    def validTargets(self):
        if (
            self.game.currPlayerIndex != HUMAN_INDEX
            or self.game.gameState != "WAITING_FOR_TARGET"
        ):
            return set()
        return {
            index
            for index in range(self.game.playerCount)
            if self.game.isValidTarget(index)
        }

    def selectCard(self, cardIndex):
        if self.game.currPlayerIndex != HUMAN_INDEX:
            return
        if self.game.gameState != "WAITING_FOR_CARD":
            return
        if cardIndex < 0 or cardIndex >= len(self.game.currPlayer.hand):
            return

        cardName = self.game.currPlayer.hand[cardIndex].name
        player = self.game.currPlayer
        if (
            player.hasCountess
            and (player.hasPrince or player.hasKing)
            and cardName != "Countess"
        ):
            self._notify("You must play the Countess while holding a Prince or King.")
            return
        beforeKo = [player.isKO for player in self.game.playerList]
        self.pendingAction = {
            "actor": HUMAN_INDEX,
            "card": cardName,
            "heldCard": player.hand[1 - cardIndex].name,
            "target": None,
            "targetCard": None,
            "target2": None,
            "target2Card": None,
            "guess": None,
            "beforeKo": beforeKo,
            "beforeTokens": [
                player.winningTokenCount for player in self.game.playerList
            ],
        }
        self.game.selectCard(cardIndex)
        if self.game.gameState == "WAITING_FOR_TARGET":
            self._notify(f"You chose {cardName}. Select a target player.")
        elif self.game.gameState == "WAITING_FOR_GUESS":
            self._notify(f"You chose {cardName}. Choose a guess from 2 to 8.")
        else:
            self._finishAction()
        self._scheduleAi()

    def selectTarget(self, playerIndex):
        if self.game.currPlayerIndex != HUMAN_INDEX or self.pendingAction is None:
            return
        if self.game.gameState != "WAITING_FOR_TARGET":
            return
        if not self.game.isValidTarget(playerIndex):
            self._notify("That player cannot be targeted.")
            return
        choosingSecondTarget = self.game.selectedTargetIndex >= 0
        targetCard = (
            self.pendingAction["heldCard"]
            if playerIndex == HUMAN_INDEX
            else self.game.playerList[playerIndex].hand[0].name
        )
        self.game.selectTarget(playerIndex)
        targetKey = "target2" if choosingSecondTarget else "target"
        targetCardKey = "target2Card" if choosingSecondTarget else "targetCard"
        self.pendingAction[targetKey] = playerIndex
        self.pendingAction[targetCardKey] = targetCard
        if self.game.gameState == "WAITING_FOR_GUESS":
            targetName = self.game.playerList[playerIndex].name
            self._notify(f"Target: {targetName}. Now choose a guess.")
        elif self.game.gameState == "WAITING_FOR_TARGET":
            self._notify("Select a second target player.")
        else:
            self._finishAction()
        self._scheduleAi()

    def selectGuess(self, guess):
        if self.game.currPlayerIndex != HUMAN_INDEX or self.pendingAction is None:
            return
        if self.game.gameState != "WAITING_FOR_GUESS":
            return
        if guess < 2 or guess > 8:
            self._notify("Choose a guess from 2 to 8.")
            return
        self.pendingAction["guess"] = guess
        self.game.selectGuess(guess)
        self._finishAction()
        self._scheduleAi()

    def cancelPendingAction(self):
        if self.game.currPlayerIndex != HUMAN_INDEX or self.pendingAction is None:
            return False
        if not self.game.cancelPlay():
            return False
        self.pendingAction = None
        self._notify("Selection cancelled. Choose a card.")
        return True

    def updateAi(self):
        if self.game.gameState == "GAME_ENDED":
            return
        if self.game.currPlayerIndex == HUMAN_INDEX:
            return
        if self.aiPaused:
            return
        if pygame.time.get_ticks() < self.nextAiMoveAt:
            return

        actorIndex = self.game.currPlayerIndex
        if self.game.gameState == "WAITING_FOR_CARD":
            cardIndex = self._chooseAiCard()
            self.pendingAction = {
                "actor": actorIndex,
                "card": self.game.currPlayer.hand[cardIndex].name,
                "heldCard": self.game.currPlayer.hand[1 - cardIndex].name,
                "target": None,
                "targetCard": None,
                "target2": None,
                "target2Card": None,
                "guess": None,
                "beforeKo": [player.isKO for player in self.game.playerList],
                "beforeTokens": [
                    player.winningTokenCount for player in self.game.playerList
                ],
            }
            self.game.selectCard(cardIndex)

        while self.game.gameState == "WAITING_FOR_TARGET":
            targets = [
                index
                for index in range(self.game.playerCount)
                if self.game.isValidTarget(index)
            ]
            if targets:
                targetIndex = self._chooseAiTarget(actorIndex, targets)
                targetKey = (
                    "target2" if self.game.selectedTargetIndex >= 0 else "target"
                )
                targetCardKey = (
                    "target2Card"
                    if self.game.selectedTargetIndex >= 0
                    else "targetCard"
                )
                targetCard = (
                    self.pendingAction["heldCard"]
                    if targetIndex == actorIndex
                    else self.game.playerList[targetIndex].hand[0].name
                )
                self.pendingAction[targetKey] = targetIndex
                self.pendingAction[targetCardKey] = targetCard
                self.game.selectTarget(targetIndex)
            else:
                break

        if self.game.gameState == "WAITING_FOR_GUESS":
            guess = self._chooseAiGuess(actorIndex, self.pendingAction["target"])
            self.pendingAction["guess"] = guess
            self.game.selectGuess(guess)

        self._finishAction()

        self._scheduleAi()

    def _chooseAiCard(self):
        return self.ai.chooseCard(self.game, self.game.currPlayerIndex)

    def _chooseAiTarget(self, actorIndex, targets):
        return self.ai.chooseTarget(
            self.game, actorIndex, self.pendingAction["card"], targets
        )

    def _chooseAiGuess(self, actorIndex, targetIndex):
        return self.ai.chooseGuess(self.game, actorIndex, targetIndex)

    def _scheduleAi(self):
        if (
            self.game.gameState != "GAME_ENDED"
            and self.game.currPlayerIndex != HUMAN_INDEX
        ):
            self.nextAiMoveAt = pygame.time.get_ticks() + AI_SPEEDS[self.aiSpeed]

    def _updateAiKnowledge(self, action):
        self.ai.observeResolvedAction(
            self.game, action["actor"], action["card"], action["target"]
        )

    def _finishAction(self):
        if self.pendingAction is None:
            return
        action = self.pendingAction
        actorIndex = action["actor"]
        cardName = action["card"]
        targetIndex = action["target"]
        target2Index = action["target2"]
        guess = action["guess"]
        actorName = (
            "You"
            if actorIndex == HUMAN_INDEX
            else self.game.playerList[actorIndex].name
        )
        target = self.game.playerList[targetIndex] if targetIndex is not None else None
        target2 = (
            self.game.playerList[target2Index] if target2Index is not None else None
        )
        self._updateAiKnowledge(action)
        newlyKnockedOutIndexes = [
            index
            for index, player in enumerate(self.game.playerList)
            if player.isKO and not action["beforeKo"][index]
        ]
        newlyKnockedOut = [
            self.game.playerList[index].name for index in newlyKnockedOutIndexes
        ]
        showSwapFaces = (
            cardName == "King"
            and targetIndex is not None
            and HUMAN_INDEX in (actorIndex, targetIndex)
        )
        showCardinalFaces = (
            cardName == "Cardinal"
            and targetIndex is not None
            and target2Index is not None
            and HUMAN_INDEX in (targetIndex, target2Index)
        )
        showComparison = (
            cardName in ("Baron", "Queen")
            and targetIndex is not None
            and HUMAN_INDEX in (actorIndex, targetIndex)
        )
        showPrivateCards = showSwapFaces or showComparison
        tokenAwarded = any(
            player.winningTokenCount > action["beforeTokens"][index]
            for index, player in enumerate(self.game.playerList)
        )
        self.visualEvents.append(
            {
                "cardName": cardName,
                "actorIndex": actorIndex,
                "targetIndex": targetIndex,
                "target2Index": target2Index,
                "impactIndex": (
                    newlyKnockedOutIndexes[0] if newlyKnockedOutIndexes else targetIndex
                ),
                "knockedOut": bool(newlyKnockedOut),
                "knockedOutIndexes": newlyKnockedOutIndexes,
                "guess": guess,
                "revealCard": (
                    action["targetCard"]
                    if cardName == "Priest" and actorIndex == HUMAN_INDEX
                    else None
                ),
                "revealCards": (
                    [action["targetCard"], action["target2Card"]]
                    if cardName == "Baroness" and actorIndex == HUMAN_INDEX
                    else []
                ),
                "discardedCard": (
                    self.game.lastForcedDiscard if cardName == "Prince" else None
                ),
                "drawnCard": (
                    target.hand[0].name
                    if cardName == "Prince" and target is not None and target.hand
                    else None
                ),
                "heldCard": (
                    action["heldCard"]
                    if cardName not in ("King", "Baron", "Queen") or showPrivateCards
                    else None
                ),
                "targetCard": (
                    action["targetCard"]
                    if cardName not in ("King", "Baron", "Queen") or showPrivateCards
                    else None
                ),
                "target2Card": (action["target2Card"] if showCardinalFaces else None),
                "showSwapFaces": showSwapFaces,
                "showCardinalFaces": showCardinalFaces,
                "showComparison": showComparison,
                "actorValue": (
                    CARD_VALUES[action["heldCard"]]
                    if showComparison and action["heldCard"] is not None
                    else None
                ),
                "targetValue": (
                    CARD_VALUES[action["targetCard"]]
                    if showComparison and action["targetCard"] is not None
                    else None
                ),
                "tokenAwarded": tokenAwarded,
            }
        )

        if cardName == "Guard" and target is not None:
            if target.name in newlyKnockedOut:
                text = f"{actorName} played Guard, guessed {guess}, and knocked out {target.name}!"
            else:
                text = f"{actorName} played Guard on {target.name} and guessed {guess}. Wrong guess."
        elif cardName == "Priest" and target is not None:
            text = f"{actorName} played Priest on {target.name}."
            if actorIndex == HUMAN_INDEX and target.hand:
                text += f" {target.name} holds {target.hand[0].name}."
        elif cardName == "Baron" and target is not None:
            text = f"{actorName} compared hands with {target.name}."
            if actorIndex == HUMAN_INDEX and action["targetCard"]:
                text += f" {target.name} holds {action['targetCard']}."
            if newlyKnockedOut:
                text += f" {', '.join(newlyKnockedOut)} was knocked out."
            else:
                text += " The cards were tied."
        elif cardName == "Jester" and target is not None:
            text = f"{actorName} bet on {target.name} winning the round."
        elif cardName == "Cardinal" and target is not None and target2 is not None:
            text = f"{actorName} swapped {target.name} and {target2.name}'s hands."
        elif cardName == "Baroness" and target is not None and target2 is not None:
            text = f"{actorName} looked at {target.name} and {target2.name}'s hands."
        elif cardName == "Handmaid":
            text = f"{actorName} played Handmaid and is protected until the next turn."
        elif cardName == "Sycophant" and target is not None:
            text = f"{actorName} made {target.name} the required next target."
        elif cardName == "Prince" and target is not None:
            discarded = self.game.lastForcedDiscard or "a card"
            text = f"{actorName} made {target.name} discard {discarded}."
            if target.name in newlyKnockedOut:
                text += f" {target.name} was knocked out."
        elif cardName == "Count":
            text = f"{actorName} played Count for +1 final hand value."
        elif cardName == "King" and target is not None:
            text = f"{actorName} played King and swapped hands with {target.name}."
        elif cardName == "Constable":
            text = f"{actorName} is insured if knocked out this round."
        elif cardName == "Countess":
            text = f"{actorName} discarded the Countess."
        elif cardName == "Queen" and target is not None:
            text = f"{actorName} compared hands with {target.name}; high card loses."
            if newlyKnockedOut:
                text += f" {', '.join(newlyKnockedOut)} was knocked out."
        elif cardName == "Princess":
            text = f"{actorName} discarded the Princess and was knocked out."
        elif cardName == "Bishop" and target is not None:
            result = "correct and gained a token" if tokenAwarded else "incorrect"
            text = f"{actorName} guessed {guess} for {target.name}: {result}."
        elif cardName == "Assassin":
            text = f"{actorName} discarded the Assassin."
        elif target is None:
            text = f"{actorName} played {cardName}; there was no valid target."
        else:
            text = f"{actorName} played {cardName} on {target.name}."

        self._notify(text)
        if self.game.gameState == "GAME_ENDED" and self.game.winners:
            self._notify(f"Round over. Winner: {', '.join(self.game.winners)}.")
        self.pendingAction = None

    def _notify(self, message):
        self.notifications.append(message)


async def main():
    """Run the pygame event/render loop across login, table, and round screens."""
    clock = pygame.time.Clock()
    loginScreen = LoginScreen()
    playerSelectionScreen = PlayerSelectionScreen()
    gameEndScreen = GameEndScreen()
    gameEffects = GameEffects()
    gameLog = GameLog(GAME_LOG_RECT)
    screen = SCREEN_LOGIN
    roomGame = None
    username = ""
    roomCode = ""
    message = ""
    mousePos = (0, 0)
    cardRects = []
    playerRects = []
    numberButtons = []
    discardButtons = []
    aiControlButtons = []
    viewingDiscardIndex = None
    showHelp = False
    running = True

    while running:
        clock.tick(FPS)

        # Route input to the active screen.
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue
            if event.type == pygame.MOUSEMOTION:
                mousePos = event.pos

            if screen == SCREEN_LOGIN:
                credentials = loginScreen.handle_event(event)
                if credentials is not None:
                    username, roomCode = credentials
                    if not username or not roomCode:
                        message = "Enter both a player name and room code"
                    else:
                        screen = SCREEN_PLAYER_SELECT
                        message = ""
                        pygame.key.stop_text_input()
            elif screen == SCREEN_PLAYER_SELECT:
                selection = playerSelectionScreen.handle_event(event)
                if selection == "back" or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                ):
                    screen = SCREEN_LOGIN
                elif isinstance(selection, int):
                    roomGame = LocalRoomGame(username, roomCode, selection)
                    gameLog.reset()
                    gameEndScreen.reset()
                    gameEffects.reset()
                    viewingDiscardIndex = None
                    showHelp = False
                    screen = SCREEN_GAME
            elif screen == SCREEN_GAME and roomGame is not None:
                gameLog.handle_event(event, roomGame.notifications, mousePos)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if showHelp:
                        showHelp = False
                        continue
                    roomGame = None
                    screen = SCREEN_PLAYER_SELECT
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_h:
                    showHelp = not showHelp
                    continue
                if (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 3
                    and not showHelp
                ):
                    roomGame.cancelPendingAction()
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for action, value, rect in aiControlButtons:
                        if rect.collidepoint(event.pos):
                            if action == "pause":
                                roomGame.toggleAiPaused()
                            elif action == "speed":
                                roomGame.setAiSpeed(value)
                            elif action == "help":
                                showHelp = not showHelp
                            elif action == "cancel":
                                roomGame.cancelPendingAction()
                            break
                    if not showHelp:
                        if not gameEffects.isBusy():
                            for index, rect in enumerate(cardRects):
                                if rect.collidepoint(event.pos):
                                    roomGame.selectCard(index)
                                    break
                            for playerIndex, rect in playerRects:
                                if rect.collidepoint(event.pos):
                                    roomGame.selectTarget(playerIndex)
                                    break
                            for number, rect in numberButtons:
                                if rect.collidepoint(event.pos):
                                    roomGame.selectGuess(number)
                                    break
                        for playerIndex, rect in discardButtons:
                            if rect.collidepoint(event.pos):
                                viewingDiscardIndex = (
                                    None
                                    if viewingDiscardIndex == playerIndex
                                    else playerIndex
                                )
                                break
            elif screen == SCREEN_GAME_END and roomGame is not None:
                action = gameEndScreen.handle_event(event, roomGame.view(), mousePos)
                if action == "play_again":
                    roomGame.reset()
                    gameLog.reset()
                    gameEndScreen.reset()
                    gameEffects.reset()
                    viewingDiscardIndex = None
                    showHelp = False
                    screen = SCREEN_GAME
                elif action == "menu" or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                ):
                    roomGame = None
                    showHelp = False
                    screen = SCREEN_PLAYER_SELECT

        # Draw the active screen and collect clickable regions for the next frame.
        if screen == SCREEN_LOGIN:
            loginScreen.draw(message)
        elif screen == SCREEN_PLAYER_SELECT:
            playerSelectionScreen.draw(username, roomCode)
        elif screen == SCREEN_GAME and roomGame is not None:
            for visualEvent in roomGame.popVisualEvents():
                gameEffects.trigger(visualEvent, roomGame.aiSpeed)
            if not showHelp and not gameEffects.isBusy():
                roomGame.updateAi()
            for visualEvent in roomGame.popVisualEvents():
                gameEffects.trigger(visualEvent, roomGame.aiSpeed)

            if roomGame.game.gameState == "GAME_ENDED" and not gameEffects.isBusy():
                showHelp = False
                screen = SCREEN_GAME_END
                gameEndScreen.start(roomGame.view())
                gameEndScreen.draw(roomGame.view())
            else:
                (
                    cardRects,
                    playerRects,
                    numberButtons,
                    discardButtons,
                    aiControlButtons,
                ) = draw_game_screen(
                    roomGame.view(),
                    mousePos,
                    roomGame.validTargets(),
                    gameLog,
                    roomGame.aiPaused,
                    roomGame.aiSpeed,
                    gameEffects,
                    viewingDiscardIndex,
                    showHelp=showHelp,
                )
        elif screen == SCREEN_GAME_END and roomGame is not None:
            gameEndScreen.draw(roomGame.view())

        await asyncio.sleep(0)

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
