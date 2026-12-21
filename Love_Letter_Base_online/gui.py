"""Online pygame login/lobby screens and shared GUI re-export.

The shared drawing widgets and game-screen renderer live in the sibling
offline GUI file, both in source checkouts and in the PyInstaller build
(where it is bundled as ``shared_gui/gui.py``).
"""

import importlib.util
from pathlib import Path
import sys

if getattr(sys, "frozen", False):
    _source = Path(sys._MEIPASS) / "shared_gui" / "gui.py"
else:
    _source = (
        Path(__file__).resolve().parent.parent / "Love_Letter_Base_offline" / "gui.py"
    )
_spec = importlib.util.spec_from_file_location("love_letter_offline_gui", _source)
_gui = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _gui
_spec.loader.exec_module(_gui)

# Re-export shared widgets, colors, fonts, and draw_game_screen.
for _name in dir(_gui):
    if not _name.startswith("__"):
        globals()[_name] = getattr(_gui, _name)

pygame.display.set_caption("Love Letter - Online")


class LoginScreen:
    """Online login form: server address, player name, and room mode."""

    def __init__(self, defaultServer="127.0.0.1:21011"):
        fieldWidth = 470
        fieldX = WIDTH // 2 - fieldWidth // 2
        self.serverAddress = TextInput(
            (fieldX, 336, fieldWidth, 58), "Server address", max_length=100
        )
        self.serverAddress.text = defaultServer
        self.username = TextInput(
            (fieldX, 434, fieldWidth, 58), "Username", max_length=20
        )
        self.roomCode = TextInput(
            (fieldX, 532, fieldWidth, 58),
            "Room code",
            max_length=12,
            uppercase=True,
        )
        self.createButton = Button(
            (fieldX, 622, 226, 56),
            "CREATE ROOM",
            color=ROSE,
            accent=GAME_YELLOW,
            font=SMALL_FONT,
        )
        self.joinButton = Button(
            (fieldX + 244, 622, 226, 56),
            "JOIN ROOM",
            color=GAME_PURPLE,
            accent=GAME_CYAN,
            font=SMALL_FONT,
        )
        self.quickButton = Button(
            (fieldX, 690, fieldWidth, 54),
            "QUICK MATCH",
            color=GAME_GREEN,
            accent=GAME_YELLOW,
            font=SMALL_FONT,
        )

    def handle_event(self, event):
        submit = self.serverAddress.handle_event(event)
        submit = self.username.handle_event(event) or submit
        submit = self.roomCode.handle_event(event) or submit
        if self.createButton.handle_event(event):
            return (
                "create",
                self.username.text.strip(),
                self.roomCode.text.strip().upper(),
                self.serverAddress.text.strip(),
            )
        if self.quickButton.handle_event(event):
            return (
                "quick",
                self.username.text.strip(),
                "",
                self.serverAddress.text.strip(),
            )
        if self.joinButton.handle_event(event) or submit:
            return (
                "join",
                self.username.text.strip(),
                self.roomCode.text.strip().upper(),
                self.serverAddress.text.strip(),
            )
        return None

    def draw(self, message=""):
        _draw_balatro_background()
        _blit_card(WIN, "Back", (74, 245), 1.12, 255, 13, shadow=True)
        _blit_card(WIN, "Princess", (926, 235), 1.1, 255, -12, shadow=True)
        _blit_card(WIN, "King", (80, 790), 1.08, 255, -11, shadow=True)
        _blit_card(WIN, "Guard", (924, 790), 1.1, 255, 12, shadow=True)

        panel = pygame.Rect(WIDTH // 2 - 330, 24, 660, 952)
        _draw_chunky_panel(
            panel, PANEL, GAME_YELLOW, radius=24, shadow=9, borderWidth=4
        )
        _center_text(
            "LOVE",
            TITLE_FONT,
            ROSE,
            (WIDTH // 2, 112),
            outline=SHADOW,
            outlineWidth=3,
        )
        _center_text(
            "LETTER",
            HEADING_FONT,
            GAME_YELLOW,
            (WIDTH // 2, 178),
            outline=SHADOW,
            outlineWidth=2,
        )
        chip = pygame.Rect(WIDTH // 2 - 135, 214, 270, 32)
        _draw_chunky_panel(
            chip,
            PANEL_DARK,
            GAME_PINK,
            radius=12,
            shadow=3,
            borderWidth=2,
            highlight=False,
        )
        _center_text("BALATRO ONLINE", BOLD_TINY_FONT, GAME_PINK, chip.center)
        _center_text(
            "Create a table, join by room code, or quick match",
            SMALL_FONT,
            MUTED,
            (WIDTH // 2, 272),
        )
        _center_text("SERVER ADDRESS", BOLD_TINY_FONT, GAME_YELLOW, (WIDTH // 2, 316))
        _center_text("PLAYER NAME", BOLD_TINY_FONT, GAME_YELLOW, (WIDTH // 2, 414))
        _center_text("ROOM CODE", BOLD_TINY_FONT, GAME_YELLOW, (WIDTH // 2, 512))
        self.serverAddress.draw()
        self.username.draw()
        self.roomCode.draw()
        self.createButton.draw()
        self.joinButton.draw()
        self.quickButton.draw()
        if message:
            _center_text(
                message,
                SMALL_FONT,
                GAME_RED,
                (WIDTH // 2, 786),
                outline=SHADOW,
                outlineWidth=1,
            )
        _center_text(
            "Quick match joins a public table automatically — no room code needed.",
            TINY_FONT,
            GAME_CYAN,
            (WIDTH // 2, 836),
        )
        _center_text(
            "TCP game server default: port 21011",
            MICRO_FONT,
            MUTED,
            (WIDTH // 2, 864),
        )
        pygame.display.update()


class LobbyScreen:
    """Lobby view listing the four seats and the host start button."""

    def __init__(self):
        self.startButton = Button(
            (WIDTH // 2 - 175, 744, 350, 64),
            "START GAME",
            color=GAME_GREEN,
            accent=GAME_YELLOW,
            font=BUTTON_FONT,
        )
        self.backButton = Button(
            (34, 28, 130, 48),
            "LEAVE",
            color=GAME_PURPLE,
            accent=GAME_CYAN,
            font=SMALL_FONT,
        )

    def handle_event(self, event, canStart):
        if self.backButton.handle_event(event):
            return "back"
        if canStart and self.startButton.handle_event(event):
            return "start"
        return None

    def draw(
        self,
        username,
        roomCode,
        names,
        canStart,
        message="",
        connected=None,
        isPublic=False,
        posInList=0,
    ):
        _draw_balatro_background()
        _blit_card(WIN, "Back", (72, 270), 1.06, 255, 12, shadow=True)
        _blit_card(WIN, "King", (926, 780), 1.05, 255, -11, shadow=True)
        self.backButton.draw()

        panel = pygame.Rect(WIDTH // 2 - 330, 82, 660, 846)
        _draw_chunky_panel(panel, PANEL, GAME_CYAN, radius=24, shadow=9, borderWidth=4)
        _center_text(
            "ONLINE TABLE",
            HEADING_FONT,
            GAME_YELLOW,
            (WIDTH // 2, 148),
            outline=SHADOW,
            outlineWidth=2,
        )
        roomSurface = BOLD_TINY_FONT.render(f"ROOM  {roomCode}", True, GAME_PINK)
        roomChip = pygame.Rect(0, 0, roomSurface.get_width() + 40, 34)
        roomChip.center = (WIDTH // 2, 210)
        _draw_chunky_panel(
            roomChip,
            PANEL_DARK,
            GAME_PINK,
            radius=12,
            shadow=3,
            borderWidth=2,
            highlight=False,
        )
        _center_text(f"ROOM  {roomCode}", BOLD_TINY_FONT, GAME_PINK, roomChip.center)
        kindLabel = "PUBLIC TABLE" if isPublic else "PRIVATE TABLE"
        _center_text(
            f"{kindLabel}  •  Signed in as {username}",
            SMALL_FONT,
            MUTED,
            (WIDTH // 2, 270),
        )

        connected = list(connected or [])
        if len(connected) < len(names):
            connected.extend([True] * (len(names) - len(connected)))
        slotWidth = 286
        slotHeight = 96
        gapX = 16
        gapY = 16
        gridWidth = slotWidth * 2 + gapX
        gridX = WIDTH // 2 - gridWidth // 2
        gridY = 322
        for index in range(4):
            column = index % 2
            row = index // 2
            slotRect = pygame.Rect(
                gridX + column * (slotWidth + gapX),
                gridY + row * (slotHeight + gapY),
                slotWidth,
                slotHeight,
            )
            if index >= len(names):
                _draw_chunky_panel(
                    slotRect,
                    (14, 21, 39),
                    _mix(GAME_PURPLE, PANEL, 0.55),
                    radius=13,
                    shadow=3,
                    borderWidth=2,
                    highlight=False,
                )
                _center_text(
                    "OPEN SEAT",
                    BOLD_TINY_FONT,
                    MUTED,
                    (slotRect.centerx, slotRect.y + 36),
                )
                _center_text(
                    "Waiting for a courtier...",
                    MICRO_FONT,
                    _darken(MUTED, 20),
                    (slotRect.centerx, slotRect.y + 62),
                )
                continue

            name = names[index]
            isConnected = connected[index] is not False
            isYou = index == posInList
            fill = (24, 44, 56) if isYou else PANEL
            border = GAME_GREEN if isYou else (GAME_PURPLE if isConnected else GAME_RED)
            _draw_chunky_panel(
                slotRect,
                fill,
                border,
                radius=13,
                shadow=4,
                borderWidth=2,
            )
            badgeCenter = (slotRect.x + 34, slotRect.centery)
            badgeColor = (
                GAME_GREEN if index == 0 else (GAME_CYAN if isYou else GAME_YELLOW)
            )
            pygame.draw.circle(
                WIN, SHADOW, (badgeCenter[0] + 2, badgeCenter[1] + 3), 20
            )
            pygame.draw.circle(WIN, badgeColor, badgeCenter, 20)
            pygame.draw.circle(WIN, SHADOW, badgeCenter, 20, 3)
            _center_text(str(index + 1), BOLD_TINY_FONT, PANEL_DARK, badgeCenter)
            _blit_text(
                WIN,
                name[:15],
                SMALL_FONT,
                GAME_TEXT if isConnected else MUTED,
                (slotRect.x + 64, slotRect.y + 30),
                anchor="midleft",
                outline=SHADOW,
                outlineWidth=1,
            )
            roleParts = []
            if index == 0:
                roleParts.append("HOST")
            if isYou:
                roleParts.append("YOU")
            roleParts.append("CONNECTED" if isConnected else "RECONNECTING")
            roleText = "  •  ".join(roleParts)
            roleColor = (
                GAME_GREEN
                if isConnected and index == 0
                else (
                    GAME_CYAN
                    if isConnected and isYou
                    else (GAME_ORANGE if not isConnected else MUTED)
                )
            )
            _blit_text(
                WIN,
                roleText,
                MICRO_FONT,
                roleColor,
                (slotRect.x + 64, slotRect.y + 62),
                anchor="midleft",
            )

        if message:
            _center_text(
                message,
                TINY_FONT,
                GAME_ORANGE,
                (WIDTH // 2, 618),
                outline=SHADOW,
                outlineWidth=1,
            )

        if canStart:
            self.startButton.draw()
        else:
            allConnected = all(connected[index] for index in range(len(names)))
            if len(names) < 2:
                waiting = "Waiting for at least one more player..."
                waitingColor = MUTED
            elif not allConnected:
                waiting = "Waiting for reconnecting players..."
                waitingColor = GAME_ORANGE
            elif posInList != 0:
                waiting = "Waiting for the host to start..."
                waitingColor = MUTED
            else:
                waiting = "Waiting for the table to be ready..."
                waitingColor = MUTED
            _center_text(
                waiting,
                SMALL_FONT,
                waitingColor,
                (WIDTH // 2, 756),
                outline=SHADOW,
                outlineWidth=1,
            )

        _center_text(
            "Share the room code with friends. The host starts once 2-4 players are connected.",
            MICRO_FONT,
            MUTED,
            (WIDTH // 2, 862),
        )
        pygame.display.update()


def draw_game_screen(*args, **kwargs):
    """Render the shared game screen in online mode (no local AI controls)."""
    kwargs["onlineMode"] = True
    return _gui.draw_game_screen(*args, **kwargs)
