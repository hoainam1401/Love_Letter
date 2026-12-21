"""Authoritative TCP game server and room manager for online play."""

import json
import math
import queue
import random
import secrets
import socket
import threading
import time
from threading import Lock, RLock, Thread, Timer

from card import Card
from game import GameInstance

MAX_PLAYERS = 4
MAX_MESSAGE_BYTES = 4096
HANDSHAKE_TIMEOUT = 10.0
DEFAULT_TURN_TIMEOUT = 90.0
DEFAULT_DISCONNECT_GRACE = 30.0
PUBLIC_ROOM_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class ClientSession:
    """Owns a socket and drains outbound messages on a dedicated thread."""

    def __init__(self, sock):
        self.sock = sock
        self.outbound = queue.Queue(maxsize=128)
        self.closed = False
        self.closeLock = Lock()
        self.room = None
        self.seatIndex = None
        self.nickname = ""
        self.sender = Thread(target=self._sender_loop, daemon=True)
        self.sender.start()

    def send(self, payload):
        if self.closed:
            return False
        try:
            self.outbound.put_nowait((json.dumps(payload) + "\n").encode("utf-8"))
        except queue.Full:
            self.close()
            return False
        return True

    def close_after_flush(self):
        with self.closeLock:
            if self.closed:
                return
            self.closed = True
        try:
            self.outbound.put_nowait(None)
        except queue.Full:
            self._shutdown_socket()

    def close(self):
        with self.closeLock:
            if self.closed:
                return
            self.closed = True
        try:
            self.outbound.put_nowait(None)
        except queue.Full:
            pass
        self._shutdown_socket()

    def _sender_loop(self):
        while True:
            data = self.outbound.get()
            if data is None:
                break
            try:
                self.sock.sendall(data)
            except OSError:
                break
        self._shutdown_socket()

    def _shutdown_socket(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class Seat:
    def __init__(self, nickname, token, session=None):
        self.nickname = nickname
        self.token = token
        self.session = session
        self.disconnectTimer = None
        self.disconnectGeneration = 0

    @property
    def connected(self):
        return self.session is not None


class Room:
    """Lobby/game state for one room, protected by the server lock."""

    def __init__(self, code, isPublic=False):
        self.code = code
        self.isPublic = isPublic
        self.seats = []
        self.game = None
        self.actionSeq = 0
        self.roundNumber = 0
        self.lastAction = None
        self.message = ""
        self.rematchVotes = set()
        self.turnGeneration = 0
        self.turnTimer = None
        self.turnDeadline = None

    def cancelTurnTimer(self):
        self.turnGeneration += 1
        if self.turnTimer is not None:
            self.turnTimer.cancel()
            self.turnTimer = None
        self.turnDeadline = None


class Server:
    """Accept TCP clients, manage rooms, and broadcast game snapshots."""

    def __init__(
        self,
        host="",
        port=21011,
        readyEvent=None,
        start=True,
        turnTimeout=DEFAULT_TURN_TIMEOUT,
        disconnectGrace=DEFAULT_DISCONNECT_GRACE,
    ):
        self.rooms = {}
        self.lock = RLock()
        self.running = True
        self.stopEvent = threading.Event()
        self.turnTimeout = turnTimeout
        self.disconnectGrace = disconnectGrace
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((host, port))
        self.host, self.port = self.server.getsockname()
        self.server.listen(128)
        self.server.settimeout(0.5)
        print(f"Server is listening on {host or '0.0.0.0'}:{self.port}...")
        if readyEvent is not None:
            readyEvent.set()
        if start:
            self.serve_forever()

    def stop(self):
        self.running = False
        self.stopEvent.set()
        try:
            self.server.close()
        except OSError:
            pass
        with self.lock:
            for room in list(self.rooms.values()):
                room.cancelTurnTimer()
                for seat in room.seats:
                    if seat.disconnectTimer is not None:
                        seat.disconnectTimer.cancel()
                        seat.disconnectTimer = None
                    if seat.session is not None:
                        seat.session.close()
            self.rooms.clear()

    # ---------------- socket/session lifecycle ----------------

    def _readHandshakeLine(self, sock):
        data = bytearray()
        while len(data) < MAX_MESSAGE_BYTES:
            chunk = sock.recv(1)
            if not chunk:
                raise OSError("Connection closed before join")
            if chunk == b"\n":
                return data.decode("utf-8")
            data.extend(chunk)
        raise ValueError("Join request is too large")

    def serve_forever(self):
        while not self.stopEvent.is_set():
            try:
                client, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                if self.stopEvent.is_set():
                    break
                continue
            Thread(
                target=self._handleConnection,
                args=(client,),
                daemon=True,
            ).start()

    def _handleConnection(self, sock):
        """Read the join handshake, then dispatch messages until disconnect."""
        session = ClientSession(sock)
        try:
            sock.settimeout(HANDSHAKE_TIMEOUT)
            line = self._readHandshakeLine(sock)
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("Invalid join request")

            if request.get("type") == "list_rooms":
                sock.settimeout(None)
                with self.lock:
                    rooms = self._publicRooms()
                session.send({"type": "rooms", "rooms": rooms})
                session.close_after_flush()
                return

            sock.settimeout(None)
            with self.lock:
                error = self._join(session, request)
            if error:
                session.send({"type": "error", "message": error})
                session.close_after_flush()
                return
        except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
            try:
                session.send({"type": "error", "message": str(error)})
                session.close_after_flush()
            except Exception:
                session.close()
            return

        room = session.room
        reader = sock.makefile("rb")
        try:
            while not self.stopEvent.is_set() and session.room is not None:
                try:
                    line = reader.readline(MAX_MESSAGE_BYTES + 1)
                except OSError:
                    break
                if not line:
                    break
                if len(line) > MAX_MESSAGE_BYTES:
                    session.send({"type": "error", "message": "Message is too large"})
                    break
                try:
                    payload = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    session.send({"type": "error", "message": "Invalid message"})
                    break
                if not isinstance(payload, dict):
                    continue
                try:
                    with self.lock:
                        self._dispatch(session, payload)
                except (ValueError, TypeError, KeyError, IndexError):
                    session.send({"type": "action_error", "message": "Invalid request"})
        finally:
            try:
                reader.close()
            except OSError:
                pass
            with self.lock:
                self._disconnect(session)

    def _seatIndexFor(self, room, session):
        for index, seat in enumerate(room.seats):
            if seat.session is session:
                return index
        return None

    def _join(self, session, request):
        nickname = str(request.get("nickname", "")).strip()[:20]
        roomCode = str(request.get("roomCode", "")).strip().upper()[:12]
        mode = request.get("mode")
        token = str(request.get("sessionToken") or "").strip()[:80]
        if not token:
            token = secrets.token_urlsafe(24)

        if not nickname:
            return "Enter a player name"
        if any(ord(char) < 32 for char in nickname):
            return "Player names cannot contain control characters"
        if mode in ("create", "join"):
            if not roomCode or not roomCode.isalnum():
                return "Room codes must use letters and numbers only"

        if mode == "quick":
            room = self._findQuickRoom()
            if room is None:
                roomCode = self._newPublicRoomCode()
                room = Room(roomCode, isPublic=True)
                self.rooms[roomCode] = room
            else:
                roomCode = room.code
        elif mode == "create":
            if roomCode in self.rooms:
                return "That room already exists"
            room = Room(roomCode, isPublic=bool(request.get("public", False)))
            self.rooms[roomCode] = room
        elif mode == "join":
            room = self.rooms.get(roomCode)
            if room is None:
                return "Room not found"
        else:
            return "Choose Create Room, Join Room, or Quick Match"

        # A matching session token resumes the same seat (refresh/reconnect).
        for index, seat in enumerate(room.seats):
            if seat.token == token:
                return self._resumeSeat(room, index, session, nickname)

        if room.game is not None:
            return "That game has already started"
        if len(room.seats) >= MAX_PLAYERS:
            return "That room is full"
        if any(seat.nickname.lower() == nickname.lower() for seat in room.seats):
            return "That player name is already in this room"

        seat = Seat(nickname, token, session)
        room.seats.append(seat)
        room.message = ""
        session.room = room
        session.seatIndex = len(room.seats) - 1
        session.nickname = nickname
        print(f"{nickname} joined room {roomCode}")
        self._broadcast(room)
        return None

    def _findQuickRoom(self):
        candidates = [
            room
            for room in self.rooms.values()
            if room.isPublic and room.game is None and len(room.seats) < MAX_PLAYERS
        ]
        return random.choice(candidates) if candidates else None

    def _newPublicRoomCode(self):
        while True:
            code = "".join(secrets.choice(PUBLIC_ROOM_ALPHABET) for _ in range(4))
            if code not in self.rooms:
                return code

    def _resumeSeat(self, room, index, session, nickname):
        seat = room.seats[index]
        oldSession = seat.session
        if oldSession is not None and oldSession is not session:
            oldSession.room = None
            oldSession.seatIndex = None
            oldSession.close()
        if seat.disconnectTimer is not None:
            seat.disconnectTimer.cancel()
            seat.disconnectTimer = None
        seat.disconnectGeneration += 1
        seat.session = session
        session.room = room
        session.seatIndex = index
        session.nickname = seat.nickname
        room.message = ""
        print(f"{seat.nickname} reconnected to room {room.code}")
        self._broadcast(room)
        return None

    def _disconnect(self, session):
        room = session.room
        if room is None:
            return
        index = self._seatIndexFor(room, session)
        session.room = None
        session.seatIndex = None
        if self.rooms.get(room.code) is not room:
            return
        if index is None or not 0 <= index < len(room.seats):
            return
        seat = room.seats[index]
        if seat.session is not session:
            return
        seat.session = None
        seat.disconnectGeneration += 1
        generation = seat.disconnectGeneration
        if self.disconnectGrace <= 0:
            self._removeSeat(room, index)
            return
        room.message = f"{seat.nickname} disconnected. Waiting for reconnect..."
        self._broadcast(room)
        timer = Timer(
            self.disconnectGrace,
            self._onDisconnectTimeout,
            args=(room, index, seat.token, generation),
        )
        timer.daemon = True
        seat.disconnectTimer = timer
        timer.start()

    def _onDisconnectTimeout(self, room, index, token, generation):
        with self.lock:
            if self.rooms.get(room.code) is not room:
                return
            if not 0 <= index < len(room.seats):
                return
            seat = room.seats[index]
            if (
                seat.session is not None
                or seat.token != token
                or seat.disconnectGeneration != generation
            ):
                return
            self._removeSeat(room, index)

    def _removeSeat(self, room, index):
        if not 0 <= index < len(room.seats):
            return
        seat = room.seats[index]
        if seat.disconnectTimer is not None:
            seat.disconnectTimer.cancel()
            seat.disconnectTimer = None
        name = seat.nickname
        room.seats.pop(index)
        for newIndex, remainingSeat in enumerate(room.seats):
            if remainingSeat.session is not None:
                remainingSeat.session.seatIndex = newIndex
        room.rematchVotes = {
            vote - 1 if vote > index else vote for vote in room.rematchVotes
        }
        if room.game is not None:
            self._resetToLobby(room)
            room.message = f"{name} left. The table returned to the lobby."
        else:
            room.message = f"{name} left."
        if not room.seats:
            room.cancelTurnTimer()
            self.rooms.pop(room.code, None)
            return
        if index == 0:
            room.message += f" {room.seats[0].nickname} is the new host."
        self._broadcast(room)

    def _resetToLobby(self, room):
        room.game = None
        room.lastAction = None
        room.rematchVotes.clear()
        room.cancelTurnTimer()

    # ---------------- message dispatch ----------------

    def _dispatch(self, session, payload):
        room = session.room
        if room is None or self.rooms.get(room.code) is not room:
            return
        seatIndex = self._seatIndexFor(room, session)
        if seatIndex is None:
            return
        messageType = payload.get("type")

        if messageType == "leave":
            session.room = None
            session.seatIndex = None
            self._removeSeat(room, seatIndex)
            session.close_after_flush()
            return

        if messageType == "start":
            if seatIndex != 0:
                self._sendError(session, "Only the host can start the game")
                return
            if room.game is not None:
                self._sendError(session, "The game has already started")
                return
            if len(room.seats) < 2:
                self._sendError(session, "At least two players are required")
                return
            if any(not seat.connected for seat in room.seats):
                self._sendError(session, "All players must be connected to start")
                return
            room.game = GameInstance([seat.nickname for seat in room.seats])
            room.lastAction = None
            room.message = ""
            room.rematchVotes.clear()
            room.roundNumber += 1
            self._scheduleTurnTimer(room)
            self._broadcast(room)
            return

        if messageType == "action":
            if room.game is None or room.game.gameState == "GAME_ENDED":
                self._sendError(session, "The game is not accepting actions")
                return
            error = self._play(room, seatIndex, payload)
            if error:
                self._sendError(session, error)
                return
            self._scheduleTurnTimer(room)
            self._broadcast(room)
            return

        if messageType == "rematch":
            if room.game is None or room.game.gameState != "GAME_ENDED":
                self._sendError(session, "The round has not ended yet")
                return
            connected = [
                index for index, seat in enumerate(room.seats) if seat.connected
            ]
            room.rematchVotes.add(seatIndex)
            if len(connected) >= 2 and all(
                index in room.rematchVotes for index in connected
            ):
                room.game.resetTable()
                room.lastAction = None
                room.message = ""
                room.rematchVotes.clear()
                room.roundNumber += 1
                self._scheduleTurnTimer(room)
            self._broadcast(room)
            return

        self._sendError(session, "Unknown message type")

    def _sendError(self, session, message):
        session.send({"type": "action_error", "message": message})

    # ---------------- turn timeout ----------------

    def _scheduleTurnTimer(self, room):
        room.cancelTurnTimer()
        if (
            self.turnTimeout is None
            or self.turnTimeout <= 0
            or room.game is None
            or room.game.gameState == "GAME_ENDED"
        ):
            return
        generation = room.turnGeneration
        room.turnDeadline = time.monotonic() + self.turnTimeout
        timer = Timer(
            self.turnTimeout,
            self._onTurnTimeout,
            args=(room, generation),
        )
        timer.daemon = True
        room.turnTimer = timer
        timer.start()

    def _onTurnTimeout(self, room, generation):
        with self.lock:
            if self.rooms.get(room.code) is not room:
                return
            if room.turnGeneration != generation:
                return
            game = room.game
            if game is None or game.gameState == "GAME_ENDED":
                return
            self._autoPlay(room)
            self._scheduleTurnTimer(room)
            self._broadcast(room)

    def _autoPlay(self, room):
        game = room.game
        actorIndex = game.currPlayerIndex
        hand = game.currPlayer.hand
        if not hand:
            return
        cardIndex = 0
        if game.currPlayer.hasCountess and (
            game.currPlayer.hasPrince or game.currPlayer.hasKing
        ):
            for index, card in enumerate(hand):
                if card.name == "Countess":
                    cardIndex = index
                    break
        else:
            nonPrincess = [
                index for index, card in enumerate(hand) if card.name != "Princess"
            ]
            if nonPrincess:
                cardIndex = nonPrincess[0]
        card = hand[cardIndex]
        validTargets = [
            index for index in range(game.playerCount) if game.isValidTarget(index)
        ]
        needsTarget = game.cardNeedsTarget(card) or game.cardNeedsGuess(card)
        targetIndex = (
            random.choice(validTargets) if needsTarget and validTargets else -1
        )
        guess = (
            random.randint(2, 8) if game.cardNeedsGuess(card) and validTargets else -1
        )
        error = self._play(
            room,
            actorIndex,
            {
                "cardIndex": cardIndex,
                "targetIndex": targetIndex,
                "guess": guess,
            },
        )
        if error is None and room.lastAction is not None:
            room.lastAction["message"] += " (turn timed out)"
            room.lastAction["timedOut"] = True

    # ---------------- game actions and snapshots ----------------

    def _status(self, player):
        if player.isKO:
            return "KO"
        if player.isProtected:
            return "Protected"
        return "No Protection"

    def _privateAction(self, room, recipient):
        """Return the last action with private card details hidden per recipient."""
        if room.lastAction is None:
            return None
        event = dict(room.lastAction)
        actor = event["actorIndex"]
        target = event.get("targetIndex")
        cardName = event["cardName"]
        if cardName == "Priest" and recipient != actor:
            event["revealCard"] = None
        if cardName == "Prince" and recipient != target:
            event["drawnCard"] = None
        # Only the actors in a Baron comparison or King swap may see both faces.
        comparisonVisible = cardName in ("Baron", "King") and recipient in (
            actor,
            target,
        )
        if not comparisonVisible:
            event.update(
                heldCard=None,
                targetCard=None,
                actorValue=None,
                targetValue=None,
                showComparison=False,
                showSwapFaces=False,
            )
        return event

    def _commonSnapshot(self, room, recipient):
        seat = room.seats[recipient]
        connected = [other.connected for other in room.seats]
        return connected, {
            "type": "snapshot",
            "roomCode": room.code,
            "posInList": recipient,
            "nameList": [other.nickname for other in room.seats],
            "connected": connected,
            "sessionToken": seat.token,
            "isPublic": room.isPublic,
            "roundNumber": room.roundNumber,
            "rematchVotes": sorted(room.rematchVotes),
            "rematchReady": recipient in room.rematchVotes,
            "message": room.message,
        }

    def _lobbySnapshot(self, room, recipient, common, connected):
        return {
            **common,
            "phase": "LOBBY",
            "canStart": (recipient == 0 and len(room.seats) >= 2 and all(connected)),
            "actionSeq": room.actionSeq,
        }

    def _playingSnapshot(self, room, recipient, common):
        game = room.game
        ended = game.gameState == "GAME_ENDED"
        if ended:
            state = "GAME_ENDED"
        elif game.currPlayerIndex == recipient:
            state = "WAITING_FOR_CARD"
        else:
            state = "WAITING_FOR_TURN"
        return {
            **common,
            "phase": "GAME_ENDED" if ended else "PLAYING",
            "currIndex": game.currPlayerIndex,
            "playerStatus": [self._status(player) for player in game.playerList],
            "remainingCount": game.remainingCount(),
            "gameState": state,
            "handName": (
                [card.name for card in game.playerList[recipient].hand]
                if recipient < len(game.playerList)
                else []
            ),
            "winningTokenCountList": [
                player.winningTokenCount for player in game.playerList
            ],
            "discardPiles": [
                [[card.name, card.val] for card in player.discardPile]
                for player in game.playerList
            ],
            "winners": list(game.winners),
            "finalHands": (
                [[card.name for card in player.hand] for player in game.playerList]
                if ended
                else [[] for _ in game.playerList]
            ),
            "actionSeq": room.actionSeq,
            "lastAction": self._privateAction(room, recipient),
            "turnSecondsLeft": (
                max(0, math.ceil(room.turnDeadline - time.monotonic()))
                if room.turnDeadline is not None and not ended
                else None
            ),
        }

    def _snapshot(self, room, recipient):
        connected, common = self._commonSnapshot(room, recipient)
        if room.game is None:
            return self._lobbySnapshot(room, recipient, common, connected)
        return self._playingSnapshot(room, recipient, common)

    def _broadcast(self, room):
        for index, seat in enumerate(list(room.seats)):
            if seat.session is not None:
                seat.session.send(self._snapshot(room, index))

    def _actionMessage(self, cardName, actorName, targetName, guess, knockedOut):
        if cardName == "Guard":
            result = (
                " and knocked them out" if knockedOut else " but guessed incorrectly"
            )
            return f"{actorName} played Guard on {targetName}, guessed {guess}{result}."
        if cardName == "Handmaid":
            return (
                f"{actorName} played Handmaid and is protected until their next turn."
            )
        if cardName == "Countess":
            return f"{actorName} discarded the Countess."
        if cardName == "Princess":
            return f"{actorName} discarded the Princess and is out of the round."
        if cardName == "Priest" and targetName:
            return f"{actorName} looked at {targetName}'s card."
        if cardName == "Baron" and targetName:
            suffix = (
                " A player was knocked out." if knockedOut else " The hands were tied."
            )
            return f"{actorName} compared hands with {targetName}.{suffix}"
        if cardName == "Prince" and targetName:
            suffix = " They were knocked out." if knockedOut else ""
            return f"{actorName} made {targetName} discard their hand.{suffix}"
        if cardName == "King" and targetName:
            return f"{actorName} swapped hands with {targetName}."
        if targetName:
            return f"{actorName} played {cardName} on {targetName}."
        return f"{actorName} played {cardName}."

    @staticmethod
    def _isInt(value):
        """Reject booleans even though bool subclasses int in Python."""
        return isinstance(value, int) and not isinstance(value, bool)

    def _play(self, room, actorIndex, payload):
        game = room.game
        if game is None or game.gameState == "GAME_ENDED":
            return "The game is not accepting actions"
        if actorIndex != game.currPlayerIndex:
            return "It is not your turn"
        if not 0 <= actorIndex < len(room.seats):
            return "Player is not at this table"
        cardIndex = payload.get("cardIndex", -1)
        if not self._isInt(cardIndex) or not 0 <= cardIndex < len(game.currPlayer.hand):
            return "Invalid card selection"

        card = game.currPlayer.hand[cardIndex]
        if (
            game.currPlayer.hasCountess
            and (game.currPlayer.hasPrince or game.currPlayer.hasKing)
            and card.name != "Countess"
        ):
            return "You must play the Countess while holding a King or Prince"
        validTargets = [
            index for index in range(game.playerCount) if game.isValidTarget(index)
        ]
        needsTarget = game.cardNeedsTarget(card) or game.cardNeedsGuess(card)
        targetIndex = payload.get("targetIndex", -1)
        if not self._isInt(targetIndex):
            targetIndex = -1
        if needsTarget and validTargets and targetIndex not in validTargets:
            return "Invalid target"
        guess = payload.get("guess", -1)
        if not self._isInt(guess):
            guess = -1
        if game.cardNeedsGuess(card) and validTargets and guess not in range(2, 9):
            return "Guard guesses must be between 2 and 8"

        actor = game.currPlayer
        heldCard = actor.hand[1 - cardIndex].name if len(actor.hand) == 2 else None
        target = (
            game.playerList[targetIndex]
            if targetIndex in range(game.playerCount)
            else None
        )
        targetCard = target.hand[0].name if target is not None and target.hand else None
        beforeKo = [player.isKO for player in game.playerList]
        beforeDiscards = [len(player.discardPile) for player in game.playerList]

        game.selectedCardIndex = cardIndex
        game.selectedTargetIndex = targetIndex
        game.selectedGuess = guess
        game.valid = len(validTargets) if needsTarget else 1
        game.executeCardPlay()

        knockedOutIndexes = [
            index
            for index, player in enumerate(game.playerList)
            if player.isKO and not beforeKo[index]
        ]
        discardedCard = None
        drawnCard = None
        if card.name == "Prince" and target is not None:
            if len(target.discardPile) > beforeDiscards[targetIndex]:
                discardedCard = target.discardPile[-1].name
            if not target.isKO and target.hand:
                drawnCard = target.hand[0].name
        targetName = target.name if target is not None else None
        room.actionSeq += 1
        room.lastAction = {
            "cardName": card.name,
            "actorIndex": actorIndex,
            "targetIndex": targetIndex if target is not None else None,
            "impactIndex": (
                knockedOutIndexes[0]
                if knockedOutIndexes
                else (targetIndex if target is not None else actorIndex)
            ),
            "knockedOut": bool(knockedOutIndexes),
            "knockedOutIndexes": knockedOutIndexes,
            "guess": guess if guess in range(2, 9) else None,
            "revealCard": targetCard if card.name == "Priest" else None,
            "discardedCard": discardedCard,
            "drawnCard": drawnCard,
            "heldCard": heldCard,
            "targetCard": targetCard,
            "showSwapFaces": card.name == "King",
            "showComparison": card.name == "Baron",
            "actorValue": Card(heldCard).val if heldCard else None,
            "targetValue": Card(targetCard).val if targetCard else None,
            "message": self._actionMessage(
                card.name, actor.name, targetName, guess, bool(knockedOutIndexes)
            ),
        }
        return None

    def _publicRooms(self):
        return sorted(
            (
                {
                    "code": room.code,
                    "players": len(room.seats),
                    "maxPlayers": MAX_PLAYERS,
                    "host": room.seats[0].nickname if room.seats else "",
                    "full": len(room.seats) >= MAX_PLAYERS,
                }
                for room in self.rooms.values()
                if room.isPublic and room.game is None and room.seats
            ),
            key=lambda item: item["code"],
        )


if __name__ == "__main__":
    Server()
