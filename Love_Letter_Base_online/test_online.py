import json
import socket
import threading
import time
import unittest
from contextlib import redirect_stdout
from io import StringIO

from card import CARD_VALUES, Card
from card_pile import CARD_COUNTS
from game import GameInstance
from server import Server


class TestClient:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.sock.settimeout(3)
        self.reader = self.sock.makefile("r", encoding="utf-8")

    def send(self, payload):
        self.sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))

    def recv(self):
        line = self.reader.readline()
        if not line:
            raise ConnectionError("Server closed the connection")
        return json.loads(line)

    def wait_for(self, predicate, timeout=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            message = self.recv()
            if predicate(message):
                return message
        raise AssertionError("Timed out waiting for server message")

    def join(self, nickname, roomCode="", mode="create", token=None, public=False):
        payload = {
            "type": "join",
            "nickname": nickname,
            "roomCode": roomCode,
            "mode": mode,
            "public": public,
        }
        if token is not None:
            payload["sessionToken"] = token
        self.send(payload)
        return self.wait_for(
            lambda message: message.get("type") in ("snapshot", "error")
        )

    def close(self):
        try:
            self.reader.close()
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class GameRulesTest(unittest.TestCase):
    def makeGame(self, names=("Human", "AI")):
        with redirect_stdout(StringIO()):
            return GameInstance(list(names))

    def setTurn(self, game, playerIndex, hands):
        for player, cardNames in zip(game.playerList, hands):
            player.resetPlayer()
            player.hand = [Card(name) for name in cardNames]
            player.syncHandFlags()
        game.currPlayerIndex = playerIndex
        game.currPlayer = game.playerList[playerIndex]
        game.alivePlayerCount = len(game.playerList)
        game.gameState = "WAITING_FOR_CARD"
        game.roundResolved = False

    def testDeckHasStandardCardsAndSetupRemovesCards(self):
        self.assertEqual(set(CARD_COUNTS), set(CARD_VALUES))
        self.assertEqual(sum(CARD_COUNTS.values()), 16)

        twoPlayers = self.makeGame(["A", "B"])
        self.assertIsNotNone(twoPlayers.reservedCard)
        self.assertEqual(len(twoPlayers.removedCards), 3)
        self.assertEqual(twoPlayers.remainingCount(), 16 - 1 - 3 - 3)

        threePlayers = self.makeGame(["A", "B", "C"])
        self.assertEqual(len(threePlayers.removedCards), 0)
        self.assertEqual(threePlayers.remainingCount(), 16 - 1 - 4)

        fourPlayers = self.makeGame(["A", "B", "C", "D"])
        self.assertEqual(fourPlayers.remainingCount(), 16 - 1 - 5)

    def testPrincessEliminationUpdatesAliveCountAndAwardsOnce(self):
        game = self.makeGame(["Human", "AI"])
        self.setTurn(game, 0, (("Princess", "Guard"), ("Priest",)))
        game.playerList[1].isProtected = True

        with redirect_stdout(StringIO()):
            game.selectCard(0)

        self.assertTrue(game.playerList[0].isKO)
        self.assertEqual(game.alivePlayerCount, 1)
        self.assertEqual(game.gameState, "GAME_ENDED")
        self.assertEqual(game.winners, ["AI"])
        self.assertEqual(game.playerList[1].winningTokenCount, 1)
        self.assertTrue(game.isEndGame())
        self.assertEqual(game.playerList[1].winningTokenCount, 1)

    def testPrinceDiscardingPrincessKnocksOutTarget(self):
        game = self.makeGame(["Human", "AI"])
        self.setTurn(game, 0, (("Prince", "Guard"), ("Princess",)))

        with redirect_stdout(StringIO()):
            game.selectCard(0)
            game.selectTarget(1)

        self.assertTrue(game.playerList[1].isKO)
        self.assertEqual(game.alivePlayerCount, 1)
        self.assertEqual(game.winners, ["Human"])
        self.assertEqual(game.playerList[0].winningTokenCount, 1)
        self.assertEqual(game.playerList[1].winningTokenCount, 0)

    def testDuplicateNamesDoNotDoubleAwardTokens(self):
        game = self.makeGame(["Same", "Same"])
        game.KO(game.playerList[1])
        with redirect_stdout(StringIO()):
            game.isEndGame()
        self.assertEqual(game.playerList[0].winningTokenCount, 1)
        self.assertEqual(game.playerList[1].winningTokenCount, 0)

    def testDirectPlayWithExtendedCardNameIsRejected(self):
        with self.assertRaises(ValueError):
            Card("Assassin")


class ServerTestBase(unittest.TestCase):
    turnTimeout = 90.0
    disconnectGrace = 2.0

    def setUp(self):
        self.server = Server(
            host="127.0.0.1",
            port=0,
            start=False,
            turnTimeout=self.turnTimeout,
            disconnectGrace=self.disconnectGrace,
        )
        self.port = self.server.port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.server.stop()
        self.thread.join(timeout=2)

    def client(self):
        client = TestClient(self.port)
        self.clients.append(client)
        return client

    def join(self, nickname, roomCode="", mode="create", token=None, public=False):
        client = self.client()
        message = client.join(nickname, roomCode, mode, token, public)
        return client, message


class OnlineServerTest(ServerTestBase):
    def testIdleConnectionDoesNotBlockJoins(self):
        idle = socket.create_connection(("127.0.0.1", self.port), timeout=3)
        try:
            host, snapshot = self.join("Host", "ROOM")
            self.assertEqual(snapshot["type"], "snapshot")
            self.assertEqual(snapshot["phase"], "LOBBY")
        finally:
            idle.close()

    def testDuplicateNicknamesAreRejectedCaseInsensitively(self):
        host, snapshot = self.join("Alice", "ROOM")
        guest, error = self.join("alice", "ROOM", mode="join")
        self.assertEqual(error["type"], "error")
        self.assertIn("already in this room", error["message"])

        guest, snapshot = self.join("Bob", "ROOM", mode="join")
        self.assertEqual(snapshot["nameList"], ["Alice", "Bob"])

    def testQuickMatchAndPublicRoomList(self):
        query = self.client()
        query.send({"type": "list_rooms"})
        rooms = query.wait_for(lambda message: message.get("type") == "rooms")
        self.assertEqual(rooms["rooms"], [])
        query.close()

        first, snapshot1 = self.join("A", mode="quick")
        self.assertTrue(snapshot1["isPublic"])
        second, snapshot2 = self.join("B", mode="quick")
        self.assertEqual(snapshot1["roomCode"], snapshot2["roomCode"])
        self.assertEqual(snapshot2["nameList"], ["A", "B"])

        query = self.client()
        query.send({"type": "list_rooms"})
        rooms = query.wait_for(lambda message: message.get("type") == "rooms")
        self.assertEqual(len(rooms["rooms"]), 1)
        self.assertEqual(rooms["rooms"][0]["code"], snapshot1["roomCode"])
        self.assertEqual(rooms["rooms"][0]["players"], 2)

    def testReconnectWithTokenRestoresSeatDuringGame(self):
        host, _ = self.join("Host", "ROOM", token="host-token")
        guest, _ = self.join("Guest", "ROOM", mode="join", token="guest-token")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )

        host.send({"type": "start"})
        playing = host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        self.assertEqual(playing["nameList"], ["Host", "Guest"])
        guest_playing = guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        self.assertEqual(guest_playing["posInList"], 1)
        savedHand = guest_playing["handName"]

        guest.close()
        disconnected = host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("connected") == [True, False]
        )
        self.assertEqual(disconnected["phase"], "PLAYING")

        replacement = self.client()
        resumed = replacement.join("Guest", "ROOM", mode="join", token="guest-token")
        self.assertEqual(resumed["type"], "snapshot")
        self.assertEqual(resumed["phase"], "PLAYING")
        self.assertEqual(resumed["posInList"], 1)
        self.assertEqual(resumed["connected"], [True, True])
        self.assertEqual(resumed["handName"], savedHand)

    def testHostLeavingLobbyTransfersHost(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )

        host.send({"type": "leave"})
        host.close()
        transferred = guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("nameList") == ["Guest"]
        )
        self.assertEqual(transferred["posInList"], 0)
        self.assertIn("new host", transferred["message"])

        third, _ = self.join("Third", "ROOM", mode="join")
        lobby = guest.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Guest", "Third"]
        )
        self.assertTrue(lobby["canStart"])
        guest.send({"type": "start"})
        playing = third.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        self.assertEqual(playing["nameList"], ["Guest", "Third"])

    def testSeatIndicesUpdateWhenHostLeavesLobby(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )

        host.send({"type": "leave"})
        host.close()
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("nameList") == ["Guest"]
        )
        room = self.server.rooms["ROOM"]
        self.assertEqual(room.seats[0].session.seatIndex, 0)

        self.server.disconnectGrace = 0.0
        guest.close()
        deadline = time.monotonic() + 2
        while "ROOM" in self.server.rooms and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertNotIn("ROOM", self.server.rooms)

    def testPrinceActionReportsDiscardedPrincessAndKnockout(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )
        host.send({"type": "start"})
        host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )

        with self.server.lock:
            room = self.server.rooms["ROOM"]
            game = room.game
            for index, cardNames in enumerate([("Prince", "Guard"), ("Princess",)]):
                player = game.playerList[index]
                player.resetPlayer()
                player.hand = [Card(name) for name in cardNames]
                player.syncHandFlags()
            game.currPlayerIndex = 0
            game.currPlayer = game.playerList[0]
            game.alivePlayerCount = 2
            game.gameState = "WAITING_FOR_CARD"
            game.roundResolved = False
            room.cancelTurnTimer()
            self.server._broadcast(room)
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("gameState") == "WAITING_FOR_CARD"
        )

        host.send({"type": "action", "cardIndex": 0, "targetIndex": 1, "guess": -1})
        hostResult = host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("lastAction") is not None
        )
        guestResult = guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("lastAction") is not None
        )
        self.assertEqual(hostResult["lastAction"]["discardedCard"], "Princess")
        self.assertIsNone(hostResult["lastAction"]["drawnCard"])
        self.assertIsNone(guestResult["lastAction"]["drawnCard"])
        self.assertEqual(hostResult["playerStatus"], ["No Protection", "KO"])
        self.assertEqual(hostResult["winners"], ["Host"])

    def testRematchRequiresEveryConnectedPlayer(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )
        host.send({"type": "start"})
        host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )

        with self.server.lock:
            room = self.server.rooms["ROOM"]
            room.game.gameState = "GAME_ENDED"
            room.game.roundResolved = True
            room.game.winners = ["Host"]
            room.game.winnerIndexes = [0]
            room.game.playerList[0].winningTokenCount += 1
            room.cancelTurnTimer()
            self.server._broadcast(room)
        host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "GAME_ENDED"
        )
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "GAME_ENDED"
        )

        host.send({"type": "rematch"})
        voted = host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("phase") == "GAME_ENDED"
            and m.get("rematchVotes") == [0]
        )
        self.assertTrue(voted["rematchReady"])
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("rematchVotes") == [0]
        )

        guest.send({"type": "rematch"})
        nextRound = host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        self.assertEqual(nextRound["roundNumber"], 2)
        self.assertEqual(nextRound["rematchVotes"], [])
        self.assertEqual(nextRound["winningTokenCountList"], [1, 0])

    def testActionSnapshotsDoNotLeakPrivateCards(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )
        host.send({"type": "start"})
        host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )

        with self.server.lock:
            room = self.server.rooms["ROOM"]
            game = room.game
            for index, (cardNames, protected) in enumerate(
                [(("Guard", "Priest"), False), (("Baron",), False)]
            ):
                player = game.playerList[index]
                player.resetPlayer()
                player.hand = [Card(name) for name in cardNames]
                player.syncHandFlags()
                player.isProtected = protected
            game.currPlayerIndex = 0
            game.currPlayer = game.playerList[0]
            game.alivePlayerCount = 2
            game.gameState = "WAITING_FOR_CARD"
            game.roundResolved = False
            room.cancelTurnTimer()
            self.server._broadcast(room)
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("gameState") == "WAITING_FOR_CARD"
        )

        host.send({"type": "action", "cardIndex": 0, "targetIndex": 1, "guess": 2})
        host_action = host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("lastAction") is not None
        )
        guest_action = guest.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("lastAction") is not None
        )
        action = host_action["lastAction"]
        self.assertEqual(action["cardName"], "Guard")
        self.assertIsNone(action["targetCard"])
        self.assertIsNone(action["heldCard"])
        self.assertIsNone(action["actorValue"])
        self.assertIsNone(action["targetValue"])
        self.assertIsNone(guest_action["lastAction"]["targetCard"])

    def testInvalidActionReturnsActionError(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )
        host.send({"type": "start"})
        playing = host.wait_for(
            lambda m: m.get("type") == "snapshot" and m.get("phase") == "PLAYING"
        )
        outOfTurn = guest if playing["currIndex"] == 0 else host
        outOfTurn.send(
            {"type": "action", "cardIndex": 0, "targetIndex": -1, "guess": -1}
        )
        error = outOfTurn.wait_for(lambda m: m.get("type") == "action_error")
        self.assertIn("not your turn", error["message"])


class TurnTimeoutTest(ServerTestBase):
    turnTimeout = 0.2
    disconnectGrace = 0.5

    def testTurnTimeoutAutoPlays(self):
        host, _ = self.join("Host", "ROOM")
        guest, _ = self.join("Guest", "ROOM", mode="join")
        host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and m.get("nameList") == ["Host", "Guest"]
        )
        host.send({"type": "start"})
        timedOut = host.wait_for(
            lambda m: m.get("type") == "snapshot"
            and isinstance(m.get("lastAction"), dict)
            and m["lastAction"].get("timedOut"),
            timeout=3,
        )
        self.assertGreaterEqual(timedOut["actionSeq"], 1)


if __name__ == "__main__":
    unittest.main()
