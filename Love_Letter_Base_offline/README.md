# Love Letter Offline

A local Pygame version of Love Letter for one human player and one to three AI opponents. It does not require a network connection or a game server. The offline table features a Balatro-inspired UI with chunky framed cards, animated card effects, hover card tips, and a full card compendium for the extended 17-card-type deck.

## Gameplay Preview

![Offline gameplay](../Screenshots/offline-gameplay.png)

[Watch the short gameplay clip (MP4)](../Screenshots/offline-gameplay.mp4) · [Animated preview (GIF)](../Screenshots/offline-gameplay.gif)

| Login | Guess a card value | Round complete |
| --- | --- | --- |
| ![Offline login](../Screenshots/offline-login.png) | ![Guess value](../Screenshots/offline-guess.png) | ![Round complete](../Screenshots/offline-round-end.png) |

## Requirements

- Python 3.12 or another version supported by Pygame 2.6.1
- A desktop environment capable of opening a Pygame window

## Run From Source

Run all commands from this directory:

```bash
cd Love_Letter_Base_offline
python -m pip install -r requirements.txt
python main.py
```

On systems where Python is named `python3`, use `python3` instead of `python`.

## Start A Game

1. Enter a player name and a room code. The room code is only a local game label in offline mode.
2. Select a total of two, three, or four players.
3. Click **START GAME**. One seat is controlled by you and every other seat is controlled by AI.
4. On your turn, click a card and then select a target or number when the card requires one.

Hover a card to read its effect in the **CARD INFO** panel. Click **RULES** or press `H` to open the full card compendium, and right-click (or click **CANCEL**) to cancel a target or guess selection before the card executes. Use the on-screen controls to pause the AI or change its speed. Press `Esc` during a game to return to table selection.

## Tests

Run the maintained game-rule and AI test suite (14 tests) from this directory:

```bash
python -m unittest test_game.py
```

Run one test with its fully qualified name, for example:

```bash
python -m unittest test_game.GameRulesTest.testTwoPlayerSetupRemovesReserveAndThreeFaceUpCards
```

## Build Packages

Detailed packaging instructions are in [PACKAGING.md](PACKAGING.md).

### Windows

Build with Python 3.12 and PyInstaller:

```powershell
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean LoveLetterOffline.spec
```

The executable is created at `dist/LoveLetterOffline.exe`.

## Main Files

| File | Purpose |
| --- | --- |
| `main.py` | Offline game entry point and UI flow |
| `game.py` | Love Letter game rules and turn state |
| `ai.py` | AI player decisions |
| `gui.py` | Shared screens, controls, visual effects, and Balatro-style styling (also loaded by the online Pygame client) |
| `card.py` | Card definitions and effects |
| `card_pile.py` | Deck creation and card drawing |
| `player.py` | Player state and hand management |
| `test_game.py` | Game-rule and AI test suite |
| `images/` | Card and UI images |

`client.py` and `server.py` are legacy network scripts unused by `main.py` and excluded from the offline EXE.

`build/` and `dist/` are generated output directories. Make changes in the Python source or packaging configuration instead of editing generated files.
