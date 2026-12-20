import math
import os
from dataclasses import dataclass

import pygame

WIDTH = 1000
HEIGHT = 1000
FPS = 60
EFFECT_TIME_SCALE = 1.75

INK = (255, 244, 214)
BACKGROUND = (9, 14, 28)
PANEL = (20, 29, 52)
PANEL_DARK = (12, 18, 35)
MUTED = (146, 160, 196)
ROSE = (255, 92, 124)
ROSE_DARK = (255, 78, 108)
ROSE_LIGHT = (255, 156, 180)
GOLD = (255, 199, 92)
GREEN = (95, 224, 166)
RED = (255, 84, 104)
WHITE = (255, 255, 255)
SHADOW = (3, 5, 12)

GAME_BACKGROUND = BACKGROUND
GAME_PANEL = PANEL
GAME_TEXT = INK
GAME_MUTED = MUTED
GAME_CYAN = (86, 214, 255)
GAME_GREEN = GREEN
GAME_ORANGE = (255, 162, 74)
GAME_PINK = ROSE
GAME_PURPLE = (176, 140, 255)
GAME_RED = RED
GAME_YELLOW = (255, 222, 108)
GAME_SHADOW = SHADOW

CARD_WIDTH = 126
CARD_HEIGHT = 190
CARD_FRAME_PAD = 6
FRAMED_CARD_WIDTH = CARD_WIDTH + CARD_FRAME_PAD * 2
FRAMED_CARD_HEIGHT = CARD_HEIGHT + CARD_FRAME_PAD * 2
PLAYER_PANEL_SIZE = (230, 150)
GAME_LOG_RECT = pygame.Rect(22, 475, 230, 450)
END_GAME_LOG_RECT = pygame.Rect(510, 390, 430, 320)
PLAYER_POSITIONS = [
    (WIDTH // 2 - PLAYER_PANEL_SIZE[0] // 2, 515),
    (WIDTH - 22 - PLAYER_PANEL_SIZE[0], 300),
    (WIDTH // 2 - PLAYER_PANEL_SIZE[0] // 2, 108),
    (22, 300),
]

CARD_INFO = {
    "Assassin": (
        0,
        "Ambush: if a Guard targets you, the Guard player is knocked out. "
        "Playing Assassin has no effect.",
    ),
    "Jester": (
        0,
        "Bet: choose another player. If they win the round, your bet pays off.",
    ),
    "Guard": (
        1,
        "Choose another player and name a card value from 2 to 8. "
        "If they hold it, they are knocked out.",
    ),
    "Priest": (
        2,
        "Secretly look at another player's hand.",
    ),
    "Cardinal": (
        2,
        "Swap the hands of two different players.",
    ),
    "Baron": (
        3,
        "Compare hands with a target. Whoever has the lower value is knocked out.",
    ),
    "Baroness": (
        3,
        "Look at the hands of two different players.",
    ),
    "Handmaid": (
        4,
        "You cannot be targeted until the start of your next turn.",
    ),
    "Sycophant": (
        4,
        "Choose a player; they become the required target on the next turn.",
    ),
    "Prince": (
        5,
        "Choose any player, including yourself. They discard their hand and draw "
        "a new card. Discarding the Princess knocks them out.",
    ),
    "Count": (
        5,
        "Played for +1 final hand value.",
    ),
    "King": (
        6,
        "Trade hands with another player.",
    ),
    "Constable": (
        6,
        "If you are knocked out this round, you gain an insurance token.",
    ),
    "Countess": (
        7,
        "No effect. If you hold Countess with King or Prince, you must play the Countess.",
    ),
    "Queen": (
        7,
        "Compare hands with a target. The higher card is knocked out.",
    ),
    "Princess": (
        8,
        "If you play or discard the Princess, you are immediately knocked out.",
    ),
    "Bishop": (
        9,
        "Guess a target's card value from 2 to 8. If correct, you gain a token.",
    ),
}

_CARD_ACCENTS = {
    0: (255, 99, 132),
    1: (86, 160, 255),
    2: (86, 214, 255),
    3: (255, 162, 74),
    4: (95, 224, 166),
    5: (255, 222, 108),
    6: (176, 140, 255),
    7: (255, 120, 196),
    8: (255, 107, 107),
    9: (255, 199, 92),
}

pygame.init()
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Love Letter - Offline")


def _load_font(names, size):
    for name in names:
        path = pygame.font.match_font(name)
        if path:
            try:
                return pygame.font.Font(path, size)
            except OSError:
                pass
    return pygame.font.Font(None, size)


TITLE_FONT = _load_font(("arialblack", "impact", "futura"), 98)
HEADING_FONT = _load_font(("arialblack", "impact", "futura"), 52)
TOP_TITLE_FONT = _load_font(("arialblack", "impact", "futura"), 42)
BUTTON_FONT = _load_font(("arialblack", "impact", "arial"), 32)
TEXT_FONT = _load_font(("trebuchetms", "arial", "helveticaneue"), 29)
SMALL_FONT = _load_font(("trebuchetms", "arial", "helveticaneue"), 22)
TINY_FONT = _load_font(("trebuchetms", "arial", "helveticaneue"), 18)
BOLD_TINY_FONT = _load_font(("arialblack", "trebuchetms", "arial"), 17)
MICRO_FONT = _load_font(("trebuchetms", "arial", "helveticaneue"), 15)


def _lighten(color, amount):
    return tuple(min(255, channel + amount) for channel in color[:3])


def _darken(color, amount):
    return tuple(max(0, channel - amount) for channel in color[:3])


def _mix(colorA, colorB, amount):
    return tuple(
        int(colorA[index] + (colorB[index] - colorA[index]) * amount)
        for index in range(3)
    )


def _card_accent(cardName):
    value, _ = CARD_INFO.get(cardName, (0, ""))
    return _CARD_ACCENTS.get(value, GOLD)


def _load_card_images():
    images = {}
    image_dir = os.path.join(os.path.dirname(__file__), "images")
    names = [
        "Assassin",
        "Jester",
        "Guard",
        "Priest",
        "Cardinal",
        "Baron",
        "Baroness",
        "Handmaid",
        "Sycophant",
        "Prince",
        "Count",
        "King",
        "Constable",
        "Countess",
        "Queen",
        "Princess",
        "Bishop",
        "Back",
    ]
    for name in names:
        path = os.path.join(image_dir, f"{name}.png")
        if os.path.exists(path):
            image = pygame.image.load(path).convert_alpha()
            images[name] = pygame.transform.smoothscale(
                image, (CARD_WIDTH, CARD_HEIGHT)
            )
        else:
            surface = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
            surface.fill(PANEL_DARK if name == "Back" else INK)
            pygame.draw.rect(surface, ROSE, surface.get_rect(), 3, 10)
            label = SMALL_FONT.render(name, True, INK if name == "Back" else PANEL_DARK)
            surface.blit(label, label.get_rect(center=surface.get_rect().center))
            images[name] = surface
    return images


CARD_IMAGES = _load_card_images()


def _build_framed_card(name, image):
    surface = pygame.Surface((FRAMED_CARD_WIDTH, FRAMED_CARD_HEIGHT), pygame.SRCALPHA)
    rect = surface.get_rect()
    accent = GAME_PURPLE if name == "Back" else _card_accent(name)
    pygame.draw.rect(surface, (5, 7, 14), rect, border_radius=15)
    pygame.draw.rect(surface, _darken(accent, 55), rect.inflate(-2, -2), border_radius=14)
    surface.blit(image, (CARD_FRAME_PAD, CARD_FRAME_PAD))
    pygame.draw.rect(surface, accent, rect, 4, border_radius=14)
    gloss = pygame.Surface((CARD_WIDTH - 10, 16), pygame.SRCALPHA)
    gloss.fill((255, 255, 255, 26))
    surface.blit(gloss, (CARD_FRAME_PAD + 5, CARD_FRAME_PAD + 2))
    return surface


FRAMED_CARDS = {
    name: _build_framed_card(name, image) for name, image in CARD_IMAGES.items()
}
SMALL_CARD_BACK = pygame.transform.smoothscale(FRAMED_CARDS["Back"], (52, 76))

_crownPath = os.path.join(os.path.dirname(__file__), "images", "crown.png")
CROWN_IMAGE = (
    pygame.transform.smoothscale(pygame.image.load(_crownPath).convert_alpha(), (60, 42))
    if os.path.exists(_crownPath)
    else None
)


def _build_background_surface():
    surface = pygame.Surface((WIDTH, HEIGHT))
    top = (15, 22, 46)
    bottom = (6, 9, 20)
    for y in range(HEIGHT):
        ratio = y / (HEIGHT - 1)
        color = tuple(
            int(top[index] + (bottom[index] - top[index]) * ratio)
            for index in range(3)
        )
        pygame.draw.line(surface, color, (0, y), (WIDTH, y))
    pattern = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for offset in range(-HEIGHT, WIDTH + HEIGHT, 110):
        pygame.draw.line(pattern, (255, 255, 255, 7), (offset, 0), (offset + HEIGHT, HEIGHT), 2)
        pygame.draw.line(pattern, (255, 255, 255, 7), (offset, HEIGHT), (offset + HEIGHT, 0), 2)
    surface.blit(pattern, (0, 0))
    return surface


def _build_glow_sprite(color, size=720):
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    steps = 26
    for step in range(steps, 0, -1):
        radius = int((size // 2) * step / steps)
        alpha = int(2 + 22 * (1 - step / steps))
        pygame.draw.circle(surface, (*color, alpha), (center, center), radius)
    return surface


_BG_SURFACE = _build_background_surface()
_GLOW_SPRITES = {
    "purple": _build_glow_sprite((118, 88, 255)),
    "cyan": _build_glow_sprite((42, 142, 224)),
    "red": _build_glow_sprite((205, 55, 106)),
}
_DIM_SURFACE = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
_DIM_SURFACE.fill((2, 4, 10, 125))


def _draw_balatro_background():
    WIN.blit(_BG_SURFACE, (0, 0))
    t = pygame.time.get_ticks() / 1000.0
    drifts = (
        ("purple", (WIDTH * 0.18 + math.sin(t * 0.27) * 70, 190 + math.cos(t * 0.22) * 55)),
        ("cyan", (WIDTH * 0.82 + math.cos(t * 0.24) * 65, 760 + math.sin(t * 0.2) * 60)),
        ("red", (WIDTH * 0.5 + math.sin(t * 0.18) * 120, HEIGHT * 0.52 + math.cos(t * 0.26) * 90)),
    )
    for key, center in drifts:
        sprite = _GLOW_SPRITES[key]
        WIN.blit(sprite, sprite.get_rect(center=(int(center[0]), int(center[1]))))

    for index in range(10):
        x = (index * 137 + int(t * (12 + index * 2))) % (WIDTH + 80) - 40
        y = (index * 211 + int(t * (8 + index))) % (HEIGHT + 80) - 40
        color = (24, 36, 68) if index % 2 else (34, 26, 62)
        size = 10 + (index % 4) * 4
        pygame.draw.polygon(
            WIN,
            color,
            [(x, y - size), (x + size, y), (x, y + size), (x - size, y)],
        )


def _blit_text(
    surface,
    text,
    font,
    color,
    pos,
    anchor="topleft",
    outline=None,
    outlineWidth=2,
    shadow=None,
):
    base = font.render(text, True, color)
    rect = base.get_rect()
    setattr(rect, anchor, pos)
    if shadow is not None:
        shadowSurface = font.render(text, True, shadow)
        surface.blit(shadowSurface, rect.move(3, 4))
    if outline is not None:
        outlineSurface = font.render(text, True, outline)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            surface.blit(
                outlineSurface,
                rect.move(dx * outlineWidth, dy * outlineWidth),
            )
    surface.blit(base, rect)
    return rect


def _center_text(text, font, color, center, outline=None, shadow=None, outlineWidth=2):
    return _blit_text(
        WIN,
        text,
        font,
        color,
        center,
        anchor="center",
        outline=outline,
        outlineWidth=outlineWidth,
        shadow=shadow,
    )


def _draw_chunky_panel(
    rect,
    fill=PANEL,
    border=GAME_PURPLE,
    radius=16,
    shadow=6,
    borderWidth=3,
    highlight=True,
):
    pygame.draw.rect(WIN, SHADOW, rect.move(shadow // 2, shadow), border_radius=radius)
    pygame.draw.rect(
        WIN,
        (4, 6, 13),
        rect.inflate(4, 4),
        border_radius=radius + 2,
    )
    pygame.draw.rect(WIN, fill, rect, border_radius=radius)
    if highlight:
        highlightColor = _lighten(fill, 34)
        pygame.draw.line(
            WIN,
            highlightColor,
            (rect.x + radius, rect.y + 4),
            (rect.right - radius, rect.y + 4),
            2,
        )
        pygame.draw.line(
            WIN,
            _darken(fill, 10),
            (rect.x + radius, rect.bottom - 4),
            (rect.right - radius, rect.bottom - 4),
            2,
        )
    pygame.draw.rect(WIN, border, rect, borderWidth, border_radius=radius)


def _draw_panel(rect, radius=18):
    _draw_chunky_panel(rect, PANEL, GAME_PURPLE, radius=radius, shadow=7, borderWidth=3)


def _blit_card(surface, cardName, center, scale=1.0, alpha=255, angle=0, shadow=True):
    image = FRAMED_CARDS.get(cardName, FRAMED_CARDS["Back"])
    transformed = pygame.transform.rotozoom(image, angle, scale)
    rect = transformed.get_rect(center=(int(center[0]), int(center[1])))
    if shadow and alpha >= 120:
        pygame.draw.rect(surface, GAME_SHADOW, rect.move(5, 7), border_radius=15)
    transformed.set_alpha(max(0, min(255, int(alpha))))
    surface.blit(transformed, rect)
    return rect


def _wrap_text(text, font, maxWidth):
    lines = []
    currentLine = ""
    for word in text.split():
        candidate = f"{currentLine} {word}".strip()
        if currentLine and font.size(candidate)[0] > maxWidth:
            lines.append(currentLine)
            currentLine = word
        else:
            currentLine = candidate
    lines.append(currentLine or " ")
    return lines


def _player_panel_rect(index, offset=(0, 0)):
    x, y = PLAYER_POSITIONS[index]
    return pygame.Rect(
        x + offset[0],
        y + offset[1],
        PLAYER_PANEL_SIZE[0],
        PLAYER_PANEL_SIZE[1],
    )


def _player_center(index):
    return _player_panel_rect(index).center


def _draw_chunky_button(
    rect,
    text,
    hovered=False,
    baseColor=ROSE,
    accent=GAME_YELLOW,
    font=BUTTON_FONT,
    disabled=False,
):
    drawRect = rect.move(0, -2 if hovered and not disabled else 0)
    pygame.draw.rect(WIN, SHADOW, rect.move(0, 6), border_radius=14)
    pygame.draw.rect(WIN, (4, 6, 13), drawRect.inflate(4, 4), border_radius=16)
    base = (54, 62, 86) if disabled else (_lighten(baseColor, 26) if hovered else baseColor)
    pygame.draw.rect(WIN, base, drawRect, border_radius=13)
    pygame.draw.line(
        WIN,
        _lighten(base, 48) if not disabled else base,
        (drawRect.x + 12, drawRect.y + 4),
        (drawRect.right - 12, drawRect.y + 4),
        2,
    )
    pygame.draw.line(
        WIN,
        _darken(base, 38),
        (drawRect.x + 12, drawRect.bottom - 5),
        (drawRect.right - 12, drawRect.bottom - 5),
        3,
    )
    pygame.draw.rect(WIN, accent if not disabled else (88, 96, 122), drawRect, 2, border_radius=13)
    _center_text(
        text,
        font,
        WHITE if not disabled else MUTED,
        drawRect.center,
        outline=SHADOW,
        outlineWidth=1,
    )


class GameLog:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.scrollOffset = 0
        self.lineCount = 0

    def reset(self):
        self.scrollOffset = 0
        self.lineCount = 0

    def _lines(self, notifications):
        maxWidth = self.rect.width - 34
        lines = []
        for notification in notifications:
            lines.extend(_wrap_text(notification, TINY_FONT, maxWidth))
        return lines

    def handle_event(self, event, notifications, mousePos):
        if event.type != pygame.MOUSEWHEEL or not self.rect.collidepoint(mousePos):
            return
        lines = self._lines(notifications)
        visibleLines = max(1, (self.rect.height - 40) // 21)
        maxOffset = max(0, len(lines) - visibleLines)
        self.scrollOffset = max(0, min(maxOffset, self.scrollOffset + event.y * 3))

    def draw(self, notifications):
        _draw_chunky_panel(self.rect, PANEL, GAME_PURPLE, radius=14, shadow=5)
        title = BOLD_TINY_FONT.render("GAME LOG", True, GAME_CYAN)
        WIN.blit(title, (self.rect.x + 14, self.rect.y + 10))
        pygame.draw.line(
            WIN,
            _mix(GAME_PURPLE, PANEL, 0.45),
            (self.rect.x + 12, self.rect.y + 31),
            (self.rect.right - 12, self.rect.y + 31),
            1,
        )

        lines = self._lines(notifications)
        if self.scrollOffset and len(lines) > self.lineCount:
            self.scrollOffset += len(lines) - self.lineCount
        self.lineCount = len(lines)

        visibleLines = max(1, (self.rect.height - 40) // 21)
        maxOffset = max(0, len(lines) - visibleLines)
        self.scrollOffset = max(0, min(maxOffset, self.scrollOffset))
        endIndex = len(lines) - self.scrollOffset
        startIndex = max(0, endIndex - visibleLines)
        for lineIndex, text in enumerate(lines[startIndex:endIndex]):
            rendered = TINY_FONT.render(text, True, GAME_TEXT)
            WIN.blit(
                rendered,
                (self.rect.x + 14, self.rect.y + 38 + lineIndex * 21),
            )

        if maxOffset:
            track = pygame.Rect(
                self.rect.right - 12, self.rect.y + 38, 5, self.rect.height - 50
            )
            pygame.draw.rect(WIN, _darken(PANEL, 10), track, border_radius=3)
            thumbHeight = max(12, track.height * visibleLines // len(lines))
            thumbTravel = track.height - thumbHeight
            thumbY = (
                track.y + thumbTravel * (maxOffset - self.scrollOffset) // maxOffset
            )
            pygame.draw.rect(
                WIN,
                GAME_CYAN,
                (track.x, thumbY, track.width, thumbHeight),
                border_radius=3,
            )


class GameEffects:
    DURATIONS = {"SLOW": 1050, "NORMAL": 760, "FAST": 380}
    DURATION_MULTIPLIERS = {
        "Assassin": 1.35,
        "Jester": 1.5,
        "Guard": 1.25,
        "Priest": 1.8,
        "Cardinal": 1.8,
        "Baron": 1.8,
        "Baroness": 1.8,
        "Handmaid": 1.35,
        "Sycophant": 1.5,
        "Prince": 1.85,
        "Count": 1.35,
        "King": 1.8,
        "Constable": 1.35,
        "Countess": 1.25,
        "Queen": 1.8,
        "Princess": 1.4,
        "Bishop": 1.5,
    }

    def __init__(self):
        self.active = None
        self.startedAt = 0
        self.durationMs = int(self.DURATIONS["NORMAL"] * EFFECT_TIME_SCALE)
        self.queue = []

    def reset(self):
        self.active = None
        self.startedAt = 0
        self.durationMs = int(self.DURATIONS["NORMAL"] * EFFECT_TIME_SCALE)
        self.queue = []

    def trigger(self, event, speed="NORMAL"):
        baseDuration = self.DURATIONS.get(speed, self.DURATIONS["NORMAL"])
        multiplier = self.DURATION_MULTIPLIERS.get(event["cardName"], 1.0)
        queuedEvent = (event, int(baseDuration * multiplier * EFFECT_TIME_SCALE))
        if self.active is None:
            self.active, self.durationMs = queuedEvent
            self.startedAt = pygame.time.get_ticks()
        else:
            self.queue.append(queuedEvent)

    def _advance(self):
        if self.active is None:
            return
        if pygame.time.get_ticks() - self.startedAt < self.durationMs:
            return
        if self.queue:
            self.active, self.durationMs = self.queue.pop(0)
            self.startedAt = pygame.time.get_ticks()
        else:
            self.active = None

    def isBusy(self):
        self._advance()
        return self.active is not None

    def currentCardName(self):
        self._advance()
        return self.active["cardName"] if self.active is not None else None

    def _progress(self):
        if self.active is None:
            return 1.0
        return min(
            1.0,
            (pygame.time.get_ticks() - self.startedAt) / self.durationMs,
        )

    def playerOffset(self, playerIndex):
        self._advance()
        if self.active is None or self.active.get("impactIndex") != playerIndex:
            return 0, 0
        progress = self._progress()
        if progress < 0.38 or progress > 0.92:
            return 0, 0
        strength = 1.0 - abs(progress - 0.65) / 0.27
        offset = int(math.sin(progress * 85) * 10 * strength)
        return offset, 0

    def targetFlash(self, playerIndex):
        self._advance()
        if self.active is None or self.active.get("impactIndex") != playerIndex:
            return None
        progress = self._progress()
        if not 0.32 <= progress <= 0.9:
            return None
        pulse = int(100 + 155 * abs(math.sin(progress * 28)))
        if self.active.get("knockedOut"):
            return (*GAME_RED, pulse)
        return (*GAME_YELLOW, pulse)

    def _playerCenter(self, playerIndex):
        return _player_center(playerIndex)

    def _lerp(self, start, end, progress):
        eased = 1 - (1 - max(0.0, min(1.0, progress))) ** 3
        return (
            start[0] + (end[0] - start[0]) * eased,
            start[1] + (end[1] - start[1]) * eased,
        )

    def _drawCard(self, cardName, center, scale=1.0, alpha=255, angle=0):
        return _blit_card(WIN, cardName, center, scale, alpha, angle, shadow=True)

    def _drawKnockout(self, progress):
        if not self.active.get("knockedOut") or progress < 0.5:
            return
        fadeIn = min(1.0, (progress - 0.5) / 0.16)
        for playerIndex in self.active.get("knockedOutIndexes", []):
            center = self._playerCenter(playerIndex)
            radius = int(48 + 20 * fadeIn)
            overlay = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(
                overlay,
                (*GAME_RED, int(185 * fadeIn)),
                (radius, radius),
                radius,
            )
            lineWidth = max(3, int(8 * fadeIn))
            pygame.draw.line(
                overlay,
                (*GAME_TEXT, int(255 * fadeIn)),
                (radius - 25, radius - 25),
                (radius + 25, radius + 25),
                lineWidth,
            )
            pygame.draw.line(
                overlay,
                (*GAME_TEXT, int(255 * fadeIn)),
                (radius + 25, radius - 25),
                (radius - 25, radius + 25),
                lineWidth,
            )
            WIN.blit(overlay, overlay.get_rect(center=center))
            label = BOLD_TINY_FONT.render("KNOCKED OUT", True, GAME_YELLOW)
            label.set_alpha(int(255 * fadeIn))
            WIN.blit(label, label.get_rect(center=(center[0], center[1] + 48)))

    def _drawGuard(self, progress, destination):
        guess = self.active.get("guess")
        if guess is None or progress < 0.36:
            return
        reveal = min(1.0, (progress - 0.36) / 0.16)
        radius = int(30 + 16 * reveal)
        badge = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(badge, (*GAME_YELLOW, 245), (radius, radius), radius)
        pygame.draw.circle(badge, SHADOW, (radius, radius), radius, 5)
        pygame.draw.circle(badge, GAME_PINK, (radius, radius), radius - 5, 3)
        number = HEADING_FONT.render(str(guess), True, PANEL_DARK)
        badge.blit(number, number.get_rect(center=(radius, radius)))
        badgeCenter = (
            destination[0],
            max(320, min(660, destination[1] - 110)),
        )
        WIN.blit(badge, badge.get_rect(center=badgeCenter))
        _center_text(
            f"GUESS: {guess}",
            BOLD_TINY_FONT,
            GAME_YELLOW,
            (badgeCenter[0], badgeCenter[1] - 44),
            outline=SHADOW,
            outlineWidth=1,
        )

    def _drawHandReveal(self, progress, destination):
        revealCard = self.active.get("revealCard")
        if revealCard is None or progress < 0.38:
            return
        flip = min(1.0, (progress - 0.38) / 0.48)
        imageName = "Back" if flip < 0.5 else revealCard
        widthScale = max(0.04, abs(1 - flip * 2))
        image = pygame.transform.smoothscale(
            FRAMED_CARDS[imageName],
            (max(2, int(FRAMED_CARD_WIDTH * 0.8 * widthScale)), int(FRAMED_CARD_HEIGHT * 0.8)),
        )
        rect = image.get_rect(center=destination)
        WIN.blit(image, rect)
        if flip >= 0.5:
            _center_text(
                f"REVEALED: {revealCard.upper()}",
                BOLD_TINY_FONT,
                GAME_CYAN,
                (destination[0], destination[1] - 108),
                outline=SHADOW,
                outlineWidth=1,
            )

    def _drawOverlayPanel(self, rect, borderColor):
        _draw_chunky_panel(rect, PANEL, borderColor, radius=18, shadow=7, borderWidth=4)

    def _drawBaron(self, progress, reverse=False):
        if not self.active.get("showComparison") or progress < 0.32:
            return
        actorValue = self.active.get("actorValue")
        targetValue = self.active.get("targetValue")
        if actorValue is None or targetValue is None:
            return

        reveal = min(1.0, (progress - 0.32) / 0.22)
        alpha = int(255 * reveal)
        panelRect = pygame.Rect(WIDTH // 2 - 270, HEIGHT // 2 - 150, 540, 300)
        self._drawOverlayPanel(panelRect, GAME_CYAN)

        cardScale = 0.55 + 0.15 * reveal
        self._drawCard(
            self.active.get("heldCard") or "Back",
            (WIDTH // 2 - 150, HEIGHT // 2),
            cardScale,
            alpha,
            -5 * (1 - reveal),
        )
        self._drawCard(
            self.active.get("targetCard") or "Back",
            (WIDTH // 2 + 150, HEIGHT // 2),
            cardScale,
            alpha,
            5 * (1 - reveal),
        )
        _center_text(
            "HIGH CARD LOSES" if reverse else "HAND COMPARISON",
            BOLD_TINY_FONT,
            GAME_CYAN,
            (WIDTH // 2, HEIGHT // 2 - 122),
            outline=SHADOW,
            outlineWidth=1,
        )

        if progress < 0.5:
            return
        if actorValue < targetValue:
            operator = "<"
        elif actorValue > targetValue:
            operator = ">"
        else:
            operator = "="
        humanValue = actorValue if self.active["actorIndex"] == 0 else targetValue
        opponentValue = targetValue if self.active["actorIndex"] == 0 else actorValue
        humanWins = (
            humanValue < opponentValue if reverse else humanValue > opponentValue
        )
        humanLoses = (
            humanValue > opponentValue if reverse else humanValue < opponentValue
        )
        if humanWins:
            operatorColor = GAME_GREEN
        elif humanLoses:
            operatorColor = GAME_RED
        else:
            operatorColor = GAME_YELLOW
        expression = HEADING_FONT.render(
            f"{actorValue} {operator} {targetValue}", True, operatorColor
        )
        expression.set_alpha(min(255, int((progress - 0.5) / 0.14 * 255)))
        WIN.blit(expression, expression.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        actorLabel = "YOUR HAND" if self.active["actorIndex"] == 0 else "OPPONENT"
        targetLabel = "YOUR HAND" if self.active.get("targetIndex") == 0 else "OPPONENT"
        _center_text(
            actorLabel,
            TINY_FONT,
            GAME_TEXT,
            (WIDTH // 2 - 150, HEIGHT // 2 + 112),
        )
        _center_text(
            targetLabel,
            TINY_FONT,
            GAME_TEXT,
            (WIDTH // 2 + 150, HEIGHT // 2 + 112),
        )

    def _drawPrince(self, progress, destination):
        discardedCard = self.active.get("discardedCard")
        if discardedCard is not None and progress >= 0.34:
            discardProgress = min(1.0, (progress - 0.34) / 0.34)
            discardCenter = (
                destination[0] + discardProgress * 85,
                destination[1] + discardProgress * 120,
            )
            self._drawCard(
                discardedCard,
                discardCenter,
                0.72,
                int(255 * (1 - discardProgress)),
                -35 * discardProgress,
            )

        drawnCard = self.active.get("drawnCard")
        if drawnCard is not None and progress >= 0.56:
            drawProgress = min(1.0, (progress - 0.56) / 0.35)
            drawCenter = self._lerp((WIDTH // 2, 440), destination, drawProgress)
            visibleCard = drawnCard if self.active.get("targetIndex") == 0 else "Back"
            self._drawCard(visibleCard, drawCenter, 0.72, 255, 8 * (1 - drawProgress))
            _center_text(
                "DRAW NEW CARD",
                BOLD_TINY_FONT,
                GAME_CYAN,
                (destination[0], destination[1] - 112),
                outline=SHADOW,
                outlineWidth=1,
            )

    def _drawKing(self, progress, actorCenter, destination):
        if progress < 0.4:
            return
        swapProgress = min(1.0, (progress - 0.4) / 0.46)
        showFaces = self.active.get("showSwapFaces")
        actorCard = self.active.get("heldCard") if showFaces else "Back"
        targetCard = self.active.get("targetCard") if showFaces else "Back"
        actorToTarget = self._lerp(actorCenter, destination, swapProgress)
        targetToActor = self._lerp(destination, actorCenter, swapProgress)
        arc = math.sin(swapProgress * math.pi) * 72
        self._drawCard(
            actorCard or "Back",
            (actorToTarget[0], actorToTarget[1] - arc),
            0.62,
            255,
            15 * (1 - swapProgress),
        )
        self._drawCard(
            targetCard or "Back",
            (targetToActor[0], targetToActor[1] + arc),
            0.62,
            255,
            -15 * (1 - swapProgress),
        )
        _center_text(
            "SWAP",
            TEXT_FONT,
            GAME_YELLOW,
            (WIDTH // 2, HEIGHT // 2),
            outline=SHADOW,
            outlineWidth=1,
        )

    def _drawBadge(self, progress, destination, label, color):
        if progress < 0.36:
            return
        reveal = min(1.0, (progress - 0.36) / 0.2)
        radius = int(38 + 18 * reveal + math.sin(progress * 24) * 4)
        badge = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(badge, (*color, int(235 * reveal)), (radius, radius), radius)
        pygame.draw.circle(badge, SHADOW, (radius, radius), radius, 5)
        pygame.draw.circle(badge, GAME_TEXT, (radius, radius), radius - 5, 2)
        WIN.blit(badge, badge.get_rect(center=destination))
        rendered = BOLD_TINY_FONT.render(label, True, PANEL_DARK)
        rendered.set_alpha(int(255 * reveal))
        WIN.blit(rendered, rendered.get_rect(center=destination))

    def _drawLink(self, progress, actorCenter, destination, label, color):
        if progress < 0.34:
            return
        linkProgress = min(1.0, (progress - 0.34) / 0.38)
        end = self._lerp(actorCenter, destination, linkProgress)
        pygame.draw.line(WIN, color, actorCenter, end, 7)
        for step in range(1, 5):
            point = self._lerp(actorCenter, end, step / 5)
            pygame.draw.circle(WIN, GAME_TEXT, (int(point[0]), int(point[1])), 5)
        midpoint = ((actorCenter[0] + end[0]) / 2, (actorCenter[1] + end[1]) / 2)
        _center_text(
            label,
            BOLD_TINY_FONT,
            color,
            midpoint,
            outline=SHADOW,
            outlineWidth=1,
        )

    def _drawCardinal(self, progress):
        targetIndex = self.active.get("targetIndex")
        target2Index = self.active.get("target2Index")
        if targetIndex is None or target2Index is None or progress < 0.36:
            return
        firstCenter = self._playerCenter(targetIndex)
        secondCenter = self._playerCenter(target2Index)
        swapProgress = min(1.0, (progress - 0.36) / 0.48)
        arc = math.sin(swapProgress * math.pi) * 68
        showFaces = self.active.get("showCardinalFaces")
        firstCard = self.active.get("targetCard") if showFaces else "Back"
        secondCard = self.active.get("target2Card") if showFaces else "Back"
        firstToSecond = self._lerp(firstCenter, secondCenter, swapProgress)
        secondToFirst = self._lerp(secondCenter, firstCenter, swapProgress)
        self._drawCard(
            firstCard or "Back",
            (firstToSecond[0], firstToSecond[1] - arc),
            0.58,
        )
        self._drawCard(
            secondCard or "Back",
            (secondToFirst[0], secondToFirst[1] + arc),
            0.58,
        )
        _center_text(
            "SWAP TWO HANDS",
            BOLD_TINY_FONT,
            GAME_YELLOW,
            (WIDTH // 2, HEIGHT // 2),
            outline=SHADOW,
            outlineWidth=1,
        )

    def _drawBaroness(self, progress):
        revealCards = self.active.get("revealCards", [])
        if progress < 0.28:
            return
        if len(revealCards) != 2 or not all(revealCards):
            destination = self._playerCenter(self.active["actorIndex"])
            self._drawBadge(progress, destination, "PEEK x2", GAME_CYAN)
            return
        flip = min(1.0, (progress - 0.28) / 0.3)
        panelRect = pygame.Rect(WIDTH // 2 - 270, HEIGHT // 2 - 160, 540, 320)
        self._drawOverlayPanel(panelRect, GAME_CYAN)
        widthScale = max(0.04, abs(1 - flip * 2))
        for index, cardName in enumerate(revealCards):
            imageName = "Back" if flip < 0.5 else cardName
            image = pygame.transform.smoothscale(
                FRAMED_CARDS[imageName],
                (max(2, int(FRAMED_CARD_WIDTH * 0.78 * widthScale)), int(FRAMED_CARD_HEIGHT * 0.78)),
            )
            center = (WIDTH // 2 - 135 + index * 270, HEIGHT // 2)
            imageRect = image.get_rect(center=center)
            WIN.blit(image, imageRect)
            if flip >= 0.5:
                _center_text(
                    cardName.upper(),
                    BOLD_TINY_FONT,
                    GAME_YELLOW,
                    (center[0], center[1] + 108),
                    outline=SHADOW,
                    outlineWidth=1,
                )
        _center_text(
            "TWO HANDS REVEALED",
            TEXT_FONT,
            GAME_CYAN,
            (WIDTH // 2, panelRect.y + 34),
            outline=SHADOW,
            outlineWidth=1,
        )

    def draw(self):
        if not self.isBusy():
            return

        progress = self._progress()
        actorIndex = self.active["actorIndex"]
        targetIndex = self.active.get("targetIndex")
        actorCenter = self._playerCenter(actorIndex)
        destination = (
            self._playerCenter(targetIndex)
            if targetIndex is not None
            else (WIDTH // 2, HEIGHT // 2)
        )

        travelProgress = min(1.0, progress / 0.34)
        cardCenter = self._lerp(actorCenter, destination, travelProgress)
        if progress < 0.7:
            alpha = 255
        else:
            alpha = int(255 * (1 - (progress - 0.7) / 0.3))
        scale = 0.72 + 0.35 * min(1.0, travelProgress)
        angle = (1 - travelProgress) * 14 * (-1 if actorIndex % 2 else 1)
        cardRect = self._drawCard(
            self.active["cardName"], cardCenter, scale, alpha, angle
        )

        cardName = self.active["cardName"]
        if cardName == "Guard":
            self._drawGuard(progress, destination)
        elif cardName == "Priest":
            self._drawHandReveal(progress, destination)
        elif cardName == "Cardinal":
            self._drawCardinal(progress)
        elif cardName == "Baron":
            self._drawBaron(progress)
        elif cardName == "Baroness":
            self._drawBaroness(progress)
        elif cardName == "Handmaid":
            self._drawBadge(progress, actorCenter, "PROTECTED", GAME_CYAN)
        elif cardName == "Sycophant" and targetIndex is not None:
            self._drawLink(
                progress, actorCenter, destination, "NEXT TARGET", GAME_ORANGE
            )
        elif cardName == "Prince":
            self._drawPrince(progress, destination)
        elif cardName == "Count":
            self._drawBadge(progress, actorCenter, "+1 FINAL", GAME_GREEN)
        elif cardName == "King" and targetIndex is not None:
            self._drawKing(progress, actorCenter, destination)
        elif cardName == "Constable":
            self._drawBadge(progress, actorCenter, "INSURED", GAME_CYAN)
        elif cardName == "Countess":
            self._drawBadge(progress, actorCenter, "SAFE DISCARD", GAME_PURPLE)
        elif cardName == "Queen":
            self._drawBaron(progress, reverse=True)
        elif cardName == "Princess":
            self._drawBadge(progress, actorCenter, "SELF KO", GAME_RED)
        elif cardName == "Bishop":
            self._drawGuard(progress, destination)
            if self.active.get("tokenAwarded"):
                self._drawBadge(progress, actorCenter, "+1 TOKEN", GAME_YELLOW)
        elif cardName == "Jester" and targetIndex is not None:
            self._drawLink(progress, actorCenter, destination, "BET", GAME_PINK)
        elif cardName == "Assassin":
            self._drawBadge(progress, actorCenter, "AMBUSH", GAME_RED)

        self._drawKnockout(progress)


class Button:
    def __init__(self, rect, text, *, color=None, accent=None, font=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.hovered = False
        self.color = color or ROSE
        self.accent = accent or GAME_YELLOW
        self.font = font or BUTTON_FONT

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self):
        _draw_chunky_button(
            self.rect,
            self.text,
            hovered=self.hovered,
            baseColor=self.color,
            accent=self.accent,
            font=self.font,
        )


class TextInput:
    def __init__(self, rect, placeholder, *, max_length=24, uppercase=False):
        self.rect = pygame.Rect(rect)
        self.placeholder = placeholder
        self.max_length = max_length
        self.uppercase = uppercase
        self.text = ""
        self.active = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            wasActive = self.active
            self.active = self.rect.collidepoint(event.pos)
            if self.active:
                pygame.key.start_text_input()
            elif wasActive:
                pygame.key.stop_text_input()
            return False
        if not self.active:
            return False
        if event.type == pygame.TEXTINPUT:
            value = event.text.upper() if self.uppercase else event.text
            self.text = (self.text + value)[: self.max_length]
            return False
        if event.type != pygame.KEYDOWN:
            return False
        if event.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return True
        return False

    def draw(self):
        pygame.draw.rect(WIN, SHADOW, self.rect.move(0, 5), border_radius=13)
        pygame.draw.rect(WIN, (4, 6, 13), self.rect.inflate(4, 4), border_radius=15)
        pygame.draw.rect(WIN, PANEL_DARK, self.rect, border_radius=12)
        border = GAME_YELLOW if self.active else GAME_PURPLE
        pygame.draw.rect(WIN, border, self.rect, 3, border_radius=12)
        pygame.draw.line(
            WIN,
            _lighten(PANEL_DARK, 24),
            (self.rect.x + 12, self.rect.y + 5),
            (self.rect.right - 12, self.rect.y + 5),
            1,
        )
        display_text = self.text or self.placeholder
        color = INK if self.text else MUTED
        rendered = TEXT_FONT.render(display_text, True, color)
        WIN.blit(
            rendered,
            (self.rect.x + 18, self.rect.centery - rendered.get_height() // 2),
        )
        if self.active and pygame.time.get_ticks() % 1000 < 500:
            cursor_width = rendered.get_width() if self.text else 0
            cursor_x = self.rect.x + 18 + cursor_width
            pygame.draw.line(
                WIN,
                GAME_YELLOW,
                (cursor_x, self.rect.y + 15),
                (cursor_x, self.rect.bottom - 15),
                3,
            )


class LoginScreen:
    def __init__(
        self, subtitle="Create a private table against the AI", buttonText="CREATE ROOM"
    ):
        self.subtitle = subtitle
        field_width = 470
        field_x = WIDTH // 2 - field_width // 2
        self.username = TextInput(
            (field_x, 410, field_width, 64), "Enter your name", max_length=20
        )
        self.roomCode = TextInput(
            (field_x, 515, field_width, 64),
            "Enter room code",
            max_length=12,
            uppercase=True,
        )
        self.playButton = Button(
            (WIDTH // 2 - 160, 635, 320, 68),
            buttonText,
            color=ROSE,
            accent=GAME_YELLOW,
        )

    def handle_event(self, event):
        submit = self.username.handle_event(event)
        submit = self.roomCode.handle_event(event) or submit
        submit = self.playButton.handle_event(event) or submit
        if submit:
            return self.username.text.strip(), self.roomCode.text.strip().upper()
        return None

    def draw(self, message=""):
        _draw_balatro_background()
        _blit_card(WIN, "Back", (76, 240), 1.15, 255, 14, shadow=True)
        _blit_card(WIN, "Princess", (924, 235), 1.12, 255, -13, shadow=True)
        _blit_card(WIN, "King", (82, 800), 1.1, 255, -11, shadow=True)
        _blit_card(WIN, "Guard", (922, 800), 1.12, 255, 12, shadow=True)

        panel = pygame.Rect(WIDTH // 2 - 330, 60, 660, 840)
        _draw_chunky_panel(panel, PANEL, GAME_YELLOW, radius=24, shadow=9, borderWidth=4)

        _center_text(
            "LOVE",
            TITLE_FONT,
            ROSE,
            (WIDTH // 2, 162),
            outline=SHADOW,
            outlineWidth=3,
        )
        _center_text(
            "LETTER",
            HEADING_FONT,
            GAME_YELLOW,
            (WIDTH // 2, 230),
            outline=SHADOW,
            outlineWidth=2,
        )
        chip = pygame.Rect(WIDTH // 2 - 125, 272, 250, 32)
        _draw_chunky_panel(chip, PANEL_DARK, GAME_PINK, radius=12, shadow=3, borderWidth=2, highlight=False)
        _center_text("BALATRO EDITION", BOLD_TINY_FONT, GAME_PINK, chip.center)
        _center_text(
            self.subtitle,
            SMALL_FONT,
            MUTED,
            (WIDTH // 2, 335),
        )
        _center_text("PLAYER NAME", BOLD_TINY_FONT, GAME_YELLOW, (WIDTH // 2, 388))
        _center_text("ROOM CODE", BOLD_TINY_FONT, GAME_YELLOW, (WIDTH // 2, 493))
        self.username.draw()
        self.roomCode.draw()
        self.playButton.draw()
        if message:
            _center_text(
                message,
                SMALL_FONT,
                GAME_RED,
                (WIDTH // 2, 742),
                outline=SHADOW,
                outlineWidth=1,
            )
        _center_text(
            "1 to 4 players  •  You vs 1-3 AI opponents",
            TINY_FONT,
            GAME_CYAN,
            (WIDTH // 2, 792),
        )
        _center_text(
            "Room code is a local table label only.",
            MICRO_FONT,
            MUTED,
            (WIDTH // 2, 824),
        )
        pygame.display.update()


class PlayerSelectionScreen:
    def __init__(self):
        self.selectedCount = 2
        tileWidth = 170
        gap = 24
        totalWidth = tileWidth * 3 + gap * 2
        startX = WIDTH // 2 - totalWidth // 2
        self.countButtons = {
            count: Button(
                (startX + (count - 2) * (tileWidth + gap), 368, tileWidth, 112),
                str(count),
                color=GAME_PURPLE,
                accent=GAME_YELLOW,
            )
            for count in range(2, 5)
        }
        self.startButton = Button(
            (WIDTH // 2 - 175, 705, 350, 70),
            "START GAME",
            color=GAME_GREEN,
            accent=GAME_YELLOW,
        )
        self.backButton = Button(
            (34, 28, 130, 48),
            "BACK",
            color=GAME_PURPLE,
            accent=GAME_CYAN,
            font=SMALL_FONT,
        )

    def handle_event(self, event):
        if self.backButton.handle_event(event):
            return "back"
        for count, button in self.countButtons.items():
            if button.handle_event(event):
                self.selectedCount = count
        if self.startButton.handle_event(event):
            return self.selectedCount
        return None

    def draw(self, username, roomCode):
        _draw_balatro_background()
        self.backButton.draw()
        panel = pygame.Rect(WIDTH // 2 - 330, 110, 660, 760)
        _draw_chunky_panel(panel, PANEL, GAME_CYAN, radius=24, shadow=9, borderWidth=4)

        _center_text(
            "CHOOSE YOUR TABLE",
            HEADING_FONT,
            GAME_YELLOW,
            (WIDTH // 2, 180),
            outline=SHADOW,
            outlineWidth=2,
        )
        roomChip = pygame.Rect(WIDTH // 2 - 105, 218, 210, 32)
        _draw_chunky_panel(roomChip, PANEL_DARK, GAME_PINK, radius=12, shadow=3, borderWidth=2, highlight=False)
        _center_text(f"ROOM  {roomCode}", BOLD_TINY_FONT, GAME_PINK, roomChip.center)
        _center_text(
            f"{username}, choose the total number of players",
            TEXT_FONT,
            GAME_TEXT,
            (WIDTH // 2, 300),
        )
        _center_text(
            "Empty seats will be controlled by AI players",
            SMALL_FONT,
            MUTED,
            (WIDTH // 2, 340),
        )

        for count, button in self.countButtons.items():
            selected = count == self.selectedCount
            drawRect = button.rect
            if selected:
                glow = 6 + int(2 * (math.sin(pygame.time.get_ticks() / 160.0) + 1))
                pygame.draw.rect(
                    WIN,
                    GAME_YELLOW,
                    drawRect.inflate(glow + 6, glow + 6),
                    4,
                    border_radius=18,
                )
            _draw_chunky_button(
                drawRect,
                str(count),
                hovered=button.hovered,
                baseColor=GAME_YELLOW if selected else GAME_PURPLE,
                accent=GAME_GREEN if selected else GAME_YELLOW,
                font=HEADING_FONT,
            )
            _center_text(
                "PLAYERS",
                BOLD_TINY_FONT,
                PANEL_DARK if selected else GAME_TEXT,
                (drawRect.centerx, drawRect.bottom - 22),
                outline=None,
            )

        aiCount = self.selectedCount - 1
        seatsY = 524
        seatChipWidth = 112
        seatGap = 12
        totalSeatWidth = self.selectedCount * seatChipWidth + (self.selectedCount - 1) * seatGap
        seatStart = WIDTH // 2 - totalSeatWidth // 2
        for index in range(self.selectedCount):
            seatRect = pygame.Rect(
                seatStart + index * (seatChipWidth + seatGap),
                seatsY,
                seatChipWidth,
                74,
            )
            fill = (28, 60, 58) if index == 0 else (42, 34, 78)
            border = GAME_GREEN if index == 0 else GAME_PURPLE
            _draw_chunky_panel(seatRect, fill, border, radius=12, shadow=4, borderWidth=2, highlight=False)
            label = "YOU" if index == 0 else f"AI {index}"
            _center_text(label, BOLD_TINY_FONT, GAME_TEXT, (seatRect.centerx, seatRect.y + 26))
            sublabel = username if index == 0 else f"Player {index + 1}"
            _center_text(sublabel[:13], MICRO_FONT, MUTED, (seatRect.centerx, seatRect.y + 50))

        _center_text(
            f"1 human + {aiCount} AI player{'s' if aiCount > 1 else ''}",
            SMALL_FONT,
            GAME_CYAN,
            (WIDTH // 2, 652),
        )
        self.startButton.draw()
        _center_text(
            "Press BACK or ESC to return to the login screen",
            MICRO_FONT,
            MUTED,
            (WIDTH // 2, 828),
        )
        pygame.display.update()


@dataclass(frozen=True)
class GameView:
    roomCode: str
    names: list[str]
    statuses: list[str]
    tokens: list[int]
    humanHand: list[str]
    currentPlayer: int
    remainingCards: int
    gameState: str
    selectedCardIndex: int
    winners: list[str]
    discardPiles: list[list[tuple[str, int]]]
    finalHands: list[list[str]]
    notifications: list[str]
    roundNumber: int = 0


def _status_prompt(view, aiPaused, onlineMode):
    if view.gameState == "WAITING_FOR_CARD":
        if view.currentPlayer == 0:
            return "YOUR TURN", GAME_GREEN
        return "OPPONENT TURN", GAME_ORANGE
    if view.gameState == "WAITING_FOR_TARGET":
        return "CHOOSE A TARGET", GAME_ORANGE
    if view.gameState == "WAITING_FOR_GUESS":
        return "CHOOSE A VALUE", GAME_CYAN
    if view.gameState == "WAITING_FOR_TURN":
        return "WAITING...", GAME_TEXT
    if view.gameState == "AI_TURN":
        return ("AI PAUSED", GAME_ORANGE) if aiPaused else ("AI THINKING", GAME_ORANGE)
    if view.gameState == "GAME_ENDED":
        return "ROUND OVER", GAME_YELLOW
    return "WAITING...", GAME_TEXT


def _draw_card_info_panel(rect, cardName, onlineMode):
    accent = _card_accent(cardName) if cardName else GAME_CYAN
    _draw_chunky_panel(rect, PANEL, accent, radius=14, shadow=5)
    title = BOLD_TINY_FONT.render("CARD INFO" if cardName else "TABLE TIPS", True, accent)
    WIN.blit(title, (rect.x + 14, rect.y + 12))
    pygame.draw.line(
        WIN,
        _mix(accent, PANEL, 0.5),
        (rect.x + 12, rect.y + 34),
        (rect.right - 12, rect.y + 34),
        1,
    )
    if cardName:
        value, description = CARD_INFO.get(cardName, (None, "A mysterious card."))
        chipRadius = 28
        chipCenter = (rect.centerx, rect.y + 76)
        pygame.draw.circle(WIN, SHADOW, (chipCenter[0] + 3, chipCenter[1] + 4), chipRadius)
        pygame.draw.circle(WIN, accent, chipCenter, chipRadius)
        pygame.draw.circle(WIN, SHADOW, chipCenter, chipRadius, 4)
        if value is not None:
            _center_text(
                str(value),
                BUTTON_FONT,
                PANEL_DARK,
                chipCenter,
            )
        _center_text(
            cardName.upper(),
            SMALL_FONT,
            GAME_TEXT,
            (rect.centerx, rect.y + 126),
            outline=SHADOW,
            outlineWidth=1,
        )
        lines = _wrap_text(description, TINY_FONT, rect.width - 30)
        for index, line in enumerate(lines):
            rendered = TINY_FONT.render(line, True, GAME_TEXT)
            WIN.blit(
                rendered,
                (rect.x + 15, rect.y + 158 + index * 23),
            )
        footer = "Click the card to play it" if not onlineMode else "Card details"
        _center_text(footer, MICRO_FONT, MUTED, (rect.centerx, rect.bottom - 20))
    else:
        tips = [
            "Play one card per turn.",
            "Follow the prompt at the bottom of the screen.",
            "Last player standing wins the round and a token.",
            "Hover a card to read its effect here.",
        ]
        if not onlineMode:
            tips.append("Right-click cancels a target or guess pick.")
            tips.append("Press H or RULES for the full card compendium.")
        y = rect.y + 52
        for tip in tips:
            lines = _wrap_text(tip, TINY_FONT, rect.width - 30)
            for line in lines:
                rendered = TINY_FONT.render(line, True, GAME_TEXT)
                WIN.blit(rendered, (rect.x + 15, y))
                y += 22
            y += 8


def _draw_help_overlay(onlineMode=False):
    WIN.blit(_DIM_SURFACE, (0, 0))
    panel = pygame.Rect(110, 58, 780, 884)
    _draw_chunky_panel(panel, PANEL, GAME_YELLOW, radius=22, shadow=9, borderWidth=4)
    _center_text(
        "CARD COMPENDIUM",
        HEADING_FONT,
        GAME_YELLOW,
        (WIDTH // 2, 102),
        outline=SHADOW,
        outlineWidth=2,
    )
    subtitle = (
        "8 card types in the standard online deck  •  Press H or RULES to close"
        if onlineMode
        else "17 card types in the offline extended deck  •  Press H or RULES to close"
    )
    _center_text(
        subtitle,
        MICRO_FONT,
        MUTED,
        (WIDTH // 2, 142),
    )
    if onlineMode:
        names = [
            "Guard",
            "Priest",
            "Baron",
            "Handmaid",
            "Prince",
            "King",
            "Countess",
            "Princess",
        ]
        columnCount = 1
        rowCount = 8
        columnWidth = 758
        rowHeight = 88
        startX = panel.x + 11
        startY = panel.y + 160
    else:
        names = [
            "Assassin",
            "Jester",
            "Guard",
            "Priest",
            "Cardinal",
            "Baron",
            "Baroness",
            "Handmaid",
            "Sycophant",
            "Prince",
            "Count",
            "King",
            "Constable",
            "Countess",
            "Queen",
            "Princess",
            "Bishop",
        ]
        columnCount = 2
        rowCount = 9
        columnWidth = 352
        rowHeight = 80
        startX = panel.x + 22
        startY = panel.y + 152
    for index, name in enumerate(names):
        column = index // rowCount
        row = index % rowCount
        x = startX + column * (columnWidth + 12)
        y = startY + row * rowHeight
        cardRect = pygame.Rect(x, y, columnWidth, rowHeight - 4)
        accent = _card_accent(name)
        _draw_chunky_panel(
            cardRect,
            (16, 23, 42),
            _mix(accent, PANEL, 0.45),
            radius=10,
            shadow=2,
            borderWidth=1,
            highlight=False,
        )
        value, description = CARD_INFO[name]
        chipCenter = (cardRect.x + 25, cardRect.y + 21)
        pygame.draw.circle(WIN, accent, chipCenter, 16)
        pygame.draw.circle(WIN, SHADOW, chipCenter, 16, 2)
        _center_text(str(value), BOLD_TINY_FONT, PANEL_DARK, chipCenter)
        renderedName = BOLD_TINY_FONT.render(name.upper(), True, GAME_TEXT)
        WIN.blit(renderedName, (cardRect.x + 48, cardRect.y + 9))
        lines = _wrap_text(description, MICRO_FONT, columnWidth - 58)
        for lineIndex, line in enumerate(lines[:3]):
            rendered = MICRO_FONT.render(line, True, MUTED)
            WIN.blit(
                rendered,
                (cardRect.x + 48, cardRect.y + 28 + lineIndex * 14),
            )


def draw_game_screen(
    view,
    mousePos,
    validTargets,
    gameLog,
    aiPaused,
    aiSpeed,
    gameEffects,
    viewingDiscardIndex=None,
    onlineMode=False,
    showHelp=False,
):
    _draw_balatro_background()
    cardRects = []
    playerRects = []
    numberButtons = []
    discardButtons = []
    aiControlButtons = []
    hoveredCardName = None
    now = pygame.time.get_ticks()

    # Top bar
    pygame.draw.rect(WIN, SHADOW, (0, 5, WIDTH, 92))
    pygame.draw.rect(WIN, PANEL_DARK, (0, 0, WIDTH, 88), border_radius=0)
    pygame.draw.line(WIN, (4, 6, 13), (0, 88), (WIDTH, 88), 5)
    pygame.draw.line(WIN, GAME_PINK, (0, 88), (WIDTH, 88), 2)
    loveRect = _blit_text(
        WIN,
        "LOVE",
        TOP_TITLE_FONT,
        ROSE,
        (24, 42),
        anchor="midleft",
        outline=SHADOW,
        outlineWidth=2,
    )
    _blit_text(
        WIN,
        "LETTER",
        TOP_TITLE_FONT,
        GAME_YELLOW,
        (loveRect.right + 8, 42),
        anchor="midleft",
        outline=SHADOW,
        outlineWidth=2,
    )

    roomRound = f"ROOM  {view.roomCode}"
    if view.roundNumber > 0:
        roomRound += f"  •  ROUND {view.roundNumber}"
    roomSurface = BOLD_TINY_FONT.render(roomRound, True, GAME_CYAN)
    roomChip = pygame.Rect(0, 0, roomSurface.get_width() + 34, 34)
    roomChip.center = (WIDTH // 2 + 40, 44)
    _draw_chunky_panel(roomChip, PANEL, GAME_CYAN, radius=12, shadow=3, borderWidth=2, highlight=False)
    _center_text(roomRound, BOLD_TINY_FONT, GAME_CYAN, roomChip.center)

    deckText = f"DECK  {view.remainingCards}"
    deckSurface = BOLD_TINY_FONT.render(deckText, True, GAME_YELLOW)
    deckChip = pygame.Rect(0, 0, max(126, deckSurface.get_width() + 30), 34)
    deckChip.midright = (WIDTH - 22, 44)
    _draw_chunky_panel(deckChip, PANEL, GAME_YELLOW, radius=12, shadow=3, borderWidth=2, highlight=False)
    _center_text(deckText, BOLD_TINY_FONT, GAME_YELLOW, deckChip.center)

    # Left-top table status panel
    statusRect = pygame.Rect(22, 108, 230, 150)
    _draw_chunky_panel(statusRect, PANEL, GAME_PURPLE, radius=14, shadow=5)
    WIN.blit(BOLD_TINY_FONT.render("TABLE STATUS", True, GAME_CYAN), (statusRect.x + 14, statusRect.y + 12))
    pygame.draw.line(
        WIN,
        _mix(GAME_PURPLE, PANEL, 0.5),
        (statusRect.x + 12, statusRect.y + 34),
        (statusRect.right - 12, statusRect.y + 34),
        1,
    )
    statusLabel, statusColor = _status_prompt(view, aiPaused, onlineMode)
    _center_text(
        statusLabel,
        SMALL_FONT,
        statusColor,
        (statusRect.centerx, statusRect.y + 72),
        outline=SHADOW,
        outlineWidth=1,
    )
    subStatus = (
        f"ROUND {view.roundNumber}"
        if view.roundNumber > 0
        else f"{len(view.names)} PLAYERS"
    )
    _center_text(
        subStatus,
        TINY_FONT,
        MUTED,
        (statusRect.centerx, statusRect.y + 116),
    )

    if not onlineMode:
        controlsRect = pygame.Rect(748, 108, 230, 150)
        _draw_chunky_panel(controlsRect, PANEL, GAME_PURPLE, radius=14, shadow=5)
        WIN.blit(BOLD_TINY_FONT.render("AI CONTROL", True, GAME_CYAN), (controlsRect.x + 14, controlsRect.y + 12))
        pauseRect = pygame.Rect(760, 138, 206, 32)
        _draw_chunky_button(
            pauseRect,
            "RESUME AI" if aiPaused else "PAUSE AI",
            hovered=pauseRect.collidepoint(mousePos),
            baseColor=GAME_GREEN if aiPaused else GAME_PURPLE,
            accent=GAME_CYAN,
            font=BOLD_TINY_FONT,
        )
        aiControlButtons.append(("pause", None, pauseRect))

        speedWidth = 66
        speedGap = 4
        for index, speed in enumerate(("SLOW", "NORMAL", "FAST")):
            speedRect = pygame.Rect(
                760 + index * (speedWidth + speedGap), 176, speedWidth, 28
            )
            active = speed == aiSpeed
            hovered = speedRect.collidepoint(mousePos)
            base = GAME_CYAN if active else PANEL_DARK
            if hovered and not active:
                base = _lighten(PANEL_DARK, 24)
            pygame.draw.rect(WIN, SHADOW, speedRect.move(0, 3), border_radius=8)
            pygame.draw.rect(WIN, (4, 6, 13), speedRect.inflate(2, 2), border_radius=9)
            pygame.draw.rect(WIN, base, speedRect, border_radius=7)
            pygame.draw.rect(WIN, GAME_CYAN if active else GAME_PURPLE, speedRect, 2, border_radius=7)
            _center_text(
                speed,
                MICRO_FONT,
                PANEL_DARK if active else GAME_TEXT,
                speedRect.center,
            )
            aiControlButtons.append(("speed", speed, speedRect))

        canCancel = view.gameState in ("WAITING_FOR_TARGET", "WAITING_FOR_GUESS")
        if canCancel:
            helpRect = pygame.Rect(760, 212, 98, 32)
            cancelRect = pygame.Rect(864, 212, 102, 32)
        else:
            helpRect = pygame.Rect(760, 212, 206, 32)
            cancelRect = None
        _draw_chunky_button(
            helpRect,
            "RULES",
            hovered=helpRect.collidepoint(mousePos),
            baseColor=GAME_ORANGE,
            accent=GAME_YELLOW,
            font=BOLD_TINY_FONT,
        )
        aiControlButtons.append(("help", None, helpRect))
        if cancelRect is not None:
            _draw_chunky_button(
                cancelRect,
                "CANCEL",
                hovered=cancelRect.collidepoint(mousePos),
                baseColor=GAME_RED,
                accent=GAME_YELLOW,
                font=BOLD_TINY_FONT,
            )
            aiControlButtons.append(("cancel", None, cancelRect))
    else:
        onlineRect = pygame.Rect(748, 108, 230, 150)
        _draw_chunky_panel(onlineRect, PANEL, GAME_PURPLE, radius=14, shadow=5)
        WIN.blit(BOLD_TINY_FONT.render("ONLINE TABLE", True, GAME_CYAN), (onlineRect.x + 14, onlineRect.y + 12))
        _center_text(
            f"ROOM {view.roomCode}",
            BOLD_TINY_FONT,
            GAME_PINK,
            (onlineRect.centerx, onlineRect.y + 58),
        )
        _center_text(
            "ESC leaves table",
            MICRO_FONT,
            MUTED,
            (onlineRect.centerx, onlineRect.y + 84),
        )
        canCancel = view.gameState in ("WAITING_FOR_TARGET", "WAITING_FOR_GUESS")
        if canCancel:
            helpRect = pygame.Rect(760, 212, 98, 32)
            cancelRect = pygame.Rect(864, 212, 102, 32)
        else:
            helpRect = pygame.Rect(760, 212, 206, 32)
            cancelRect = None
        _draw_chunky_button(
            helpRect,
            "RULES",
            hovered=helpRect.collidepoint(mousePos),
            baseColor=GAME_ORANGE,
            accent=GAME_YELLOW,
            font=BOLD_TINY_FONT,
        )
        aiControlButtons.append(("help", None, helpRect))
        if cancelRect is not None:
            _draw_chunky_button(
                cancelRect,
                "CANCEL",
                hovered=cancelRect.collidepoint(mousePos),
                baseColor=GAME_RED,
                accent=GAME_YELLOW,
                font=BOLD_TINY_FONT,
            )
            aiControlButtons.append(("cancel", None, cancelRect))

    gameLog.draw(view.notifications)

    # Player panels
    for index, name in enumerate(view.names[:4]):
        offset = gameEffects.playerOffset(index)
        rect = _player_panel_rect(index, offset)
        status = view.statuses[index]
        isKO = status == "KO"
        isProtected = status == "Protected"
        isTarget = index in validTargets
        isCurrent = index == view.currentPlayer
        targetHover = isTarget and rect.collidepoint(mousePos)
        flashColor = gameEffects.targetFlash(index)

        if isKO:
            fill, border = (48, 24, 38), GAME_RED
        elif isTarget:
            fill, border = (68, 44, 24), GAME_YELLOW if targetHover else GAME_ORANGE
        elif isCurrent:
            fill, border = (22, 44, 58), GAME_CYAN
        else:
            fill, border = PANEL, GAME_PURPLE

        if isProtected:
            pulse = (math.sin(now / (170 * EFFECT_TIME_SCALE)) + 1) / 2
            for ring in range(3):
                shieldSize = 14 + ring * 10 + pulse * 5
                shieldRect = rect.inflate(shieldSize, shieldSize)
                shieldColor = (
                    min(255, GAME_CYAN[0] + ring * 15),
                    min(255, GAME_CYAN[1] + ring * 8),
                    255,
                )
                pygame.draw.ellipse(WIN, shieldColor, shieldRect, 2)

        if isCurrent or targetHover:
            pulse = int(3 + 2 * (math.sin(now / 130.0) + 1))
            glowColor = GAME_YELLOW if targetHover else _mix(border, PANEL, 0.35)
            pygame.draw.rect(
                WIN,
                glowColor,
                rect.inflate(pulse + 4, pulse + 4),
                2,
                border_radius=18,
            )

        _draw_chunky_panel(
            rect,
            fill,
            border,
            radius=15,
            shadow=6,
            borderWidth=4 if targetHover else 3,
        )
        if flashColor is not None:
            flash = pygame.Surface(rect.size, pygame.SRCALPHA)
            flash.fill(flashColor)
            WIN.blit(flash, rect)
        if isTarget:
            playerRects.append((index, rect))

        nameColor = MUTED if isKO else GAME_TEXT
        _center_text(
            name,
            SMALL_FONT,
            nameColor,
            (rect.centerx, rect.y + 26),
            outline=SHADOW,
            outlineWidth=1,
        )
        if isKO:
            statusLabel, statusColor = "KNOCKED OUT", GAME_RED
        elif isTarget:
            statusLabel, statusColor = "TARGET", GAME_YELLOW
        elif isProtected:
            statusLabel, statusColor = "PROTECTED", GAME_CYAN
        elif isCurrent:
            statusLabel = "YOUR TURN" if index == 0 else "ACTIVE"
            statusColor = GAME_GREEN
        else:
            statusLabel, statusColor = "ACTIVE", GAME_MUTED
        pillWidth = BOLD_TINY_FONT.size(statusLabel)[0] + 20
        pillRect = pygame.Rect(0, 0, pillWidth, 24)
        pillRect.center = (rect.centerx, rect.y + 57)
        pygame.draw.rect(WIN, (10, 15, 30), pillRect, border_radius=10)
        pygame.draw.rect(WIN, statusColor, pillRect, 1, border_radius=10)
        _center_text(statusLabel, BOLD_TINY_FONT, statusColor, pillRect.center)

        tokenCenter = (rect.x + 48, rect.y + 112)
        pygame.draw.circle(WIN, SHADOW, (tokenCenter[0] + 2, tokenCenter[1] + 3), 20)
        pygame.draw.circle(WIN, GAME_YELLOW, tokenCenter, 20)
        pygame.draw.circle(WIN, SHADOW, tokenCenter, 20, 3)
        pygame.draw.circle(WIN, _lighten(GAME_YELLOW, 55), tokenCenter, 14, 2)
        _center_text(
            str(view.tokens[index]),
            SMALL_FONT,
            PANEL_DARK,
            tokenCenter,
        )
        _blit_text(
            WIN,
            "TOKENS",
            BOLD_TINY_FONT,
            GAME_YELLOW,
            (rect.x + 74, rect.y + 112),
            anchor="midleft",
        )

        if index != 0 and not isKO:
            smallRect = SMALL_CARD_BACK.get_rect(
                midright=(rect.right - 12, rect.y + 108)
            )
            pygame.draw.rect(
                WIN,
                SHADOW,
                smallRect.move(3, 4),
                border_radius=10,
            )
            WIN.blit(SMALL_CARD_BACK, smallRect)

        buttonX = rect.right + 8 if rect.x < 100 else rect.x - 54
        discardRect = pygame.Rect(buttonX, rect.y + 8, 46, 46)
        discardButtons.append((index, discardRect))
        discardHovered = discardRect.collidepoint(mousePos)
        discardColor = GAME_ORANGE if discardHovered else GAME_PURPLE
        pygame.draw.rect(WIN, SHADOW, discardRect.move(2, 4), border_radius=10)
        pygame.draw.rect(WIN, (4, 6, 13), discardRect.inflate(3, 3), border_radius=11)
        pygame.draw.rect(WIN, discardColor, discardRect, border_radius=9)
        pygame.draw.rect(WIN, GAME_CYAN if discardHovered else GAME_PINK, discardRect, 2, border_radius=9)
        _center_text(
            str(len(view.discardPiles[index])),
            BOLD_TINY_FONT,
            GAME_TEXT,
            (discardRect.centerx, discardRect.centery - 4),
            outline=SHADOW,
            outlineWidth=1,
        )
        _center_text(
            "USED",
            MICRO_FONT,
            GAME_TEXT if not discardHovered else PANEL_DARK,
            (discardRect.centerx, discardRect.bottom + 9),
        )

    # Center deck
    deckY = 272
    stackOffset = 5
    stackWidth = FRAMED_CARD_WIDTH + stackOffset * 3
    deckX = WIDTH // 2 - stackWidth // 2
    if view.remainingCards > 0:
        for index in range(min(4, view.remainingCards)):
            offset = index * stackOffset
            if index == 0:
                pygame.draw.rect(
                    WIN,
                    GAME_SHADOW,
                    (deckX + offset + 5, deckY + offset + 7, FRAMED_CARD_WIDTH, FRAMED_CARD_HEIGHT),
                    border_radius=15,
                )
            WIN.blit(FRAMED_CARDS["Back"], (deckX + offset, deckY + offset))
    else:
        emptyRect = pygame.Rect(WIDTH // 2 - FRAMED_CARD_WIDTH // 2, deckY, FRAMED_CARD_WIDTH, FRAMED_CARD_HEIGHT)
        pygame.draw.rect(WIN, PANEL_DARK, emptyRect, border_radius=14)
        pygame.draw.rect(WIN, GAME_PURPLE, emptyRect, 3, border_radius=14)
        _center_text("EMPTY", BOLD_TINY_FONT, MUTED, emptyRect.center)

    deckChipCenter = (WIDTH // 2, deckY + FRAMED_CARD_HEIGHT - 8)
    pygame.draw.circle(WIN, SHADOW, (deckChipCenter[0] + 3, deckChipCenter[1] + 4), 24)
    pygame.draw.circle(WIN, GAME_YELLOW, deckChipCenter, 24)
    pygame.draw.circle(WIN, SHADOW, deckChipCenter, 24, 4)
    _center_text(
        str(view.remainingCards),
        SMALL_FONT,
        PANEL_DARK,
        deckChipCenter,
    )
    _center_text(
        "DECK",
        BOLD_TINY_FONT,
        GAME_YELLOW,
        (WIDTH // 2, deckY + FRAMED_CARD_HEIGHT + 28),
        outline=SHADOW,
        outlineWidth=1,
    )

    # Human hand
    handY = 690
    handCards = view.humanHand
    if handCards:
        spacing = 20
        totalWidth = len(handCards) * FRAMED_CARD_WIDTH + (len(handCards) - 1) * spacing
        startX = WIDTH // 2 - totalWidth // 2
        for cardIndex, cardName in enumerate(handCards):
            cardRect = pygame.Rect(
                startX + cardIndex * (FRAMED_CARD_WIDTH + spacing),
                handY,
                FRAMED_CARD_WIDTH,
                FRAMED_CARD_HEIGHT,
            )
            hoverRect = cardRect.inflate(20, 34)
            hovered = (
                hoverRect.collidepoint(mousePos)
                and view.gameState == "WAITING_FOR_CARD"
                and not gameEffects.isBusy()
            )
            selected = cardIndex == view.selectedCardIndex
            if hovered:
                hoveredCardName = cardName
            lift = 18 if hovered else 12 if selected else 0
            scale = 1.08 if hovered else 1.04 if selected else 1.0
            angle = (
                max(-7, min(7, (mousePos[0] - cardRect.centerx) / 12))
                if hovered
                else 0
            )
            image = FRAMED_CARDS.get(cardName, FRAMED_CARDS["Back"])
            transformed = pygame.transform.rotozoom(image, -angle, scale)
            displayRect = transformed.get_rect(
                center=(cardRect.centerx, cardRect.centery - lift)
            )
            cardRects.append(displayRect)
            pygame.draw.rect(WIN, SHADOW, displayRect.move(6, 8), border_radius=16)
            if hovered or selected:
                glow = 5 + int(2 * (math.sin(now / 120.0) + 1))
                glowColor = GAME_YELLOW if hovered else GAME_ORANGE
                pygame.draw.rect(
                    WIN,
                    glowColor,
                    displayRect.inflate(glow + 4, glow + 4),
                    3,
                    border_radius=18,
                )
            WIN.blit(transformed, displayRect)
            caption = f"{cardName} ({CARD_INFO.get(cardName, (0, ''))[0]})"
            captionWidth = TINY_FONT.size(caption)[0] + 18
            captionRect = pygame.Rect(0, 0, captionWidth, 24)
            captionRect.midtop = (displayRect.centerx, displayRect.bottom + 3)
            _draw_chunky_panel(
                captionRect,
                PANEL_DARK,
                _card_accent(cardName),
                radius=9,
                shadow=2,
                borderWidth=1,
                highlight=False,
            )
            _center_text(caption, TINY_FONT, GAME_TEXT, captionRect.center)

    # Right-bottom card info / tips
    selectedCardName = None
    if 0 <= view.selectedCardIndex < len(view.humanHand):
        selectedCardName = view.humanHand[view.selectedCardIndex]
    infoCardName = hoveredCardName or selectedCardName
    _draw_card_info_panel(
        pygame.Rect(748, 475, 230, 450),
        infoCardName,
        onlineMode,
    )

    if viewingDiscardIndex is not None and 0 <= viewingDiscardIndex < len(view.names):
        pile = view.discardPiles[viewingDiscardIndex]
        panelRect = pygame.Rect(WIDTH // 2 - 250, 365, 500, 255)
        _draw_chunky_panel(panelRect, PANEL, GAME_CYAN, radius=16, shadow=8, borderWidth=4)
        _center_text(
            f"{view.names[viewingDiscardIndex]}'s discards",
            SMALL_FONT,
            GAME_CYAN,
            (panelRect.centerx, panelRect.y + 30),
            outline=SHADOW,
            outlineWidth=1,
        )
        if not pile:
            _center_text("No cards played yet", TINY_FONT, MUTED, panelRect.center)
        visiblePile = pile[-8:]
        if visiblePile:
            cardWidthSmall = 48
            gap = 8
            totalPileWidth = len(visiblePile) * cardWidthSmall + (len(visiblePile) - 1) * gap
            pileStart = panelRect.centerx - totalPileWidth // 2
            for cardIndex, (cardName, value) in enumerate(visiblePile):
                mini = pygame.transform.smoothscale(
                    FRAMED_CARDS.get(cardName, FRAMED_CARDS["Back"]),
                    (cardWidthSmall, 72),
                )
                miniRect = mini.get_rect(
                    midtop=(pileStart + cardIndex * (cardWidthSmall + gap) + cardWidthSmall // 2, panelRect.y + 62)
                )
                pygame.draw.rect(WIN, SHADOW, miniRect.move(2, 3), border_radius=6)
                WIN.blit(mini, miniRect)
        _center_text(
            "Click the pile button again to close",
            MICRO_FONT,
            MUTED,
            (panelRect.centerx, panelRect.bottom - 22),
        )

    if view.gameState == "WAITING_FOR_GUESS":
        WIN.blit(_DIM_SURFACE, (0, 0))
        modalRect = pygame.Rect(WIDTH // 2 - 310, 408, 620, 184)
        _draw_chunky_panel(modalRect, PANEL, GAME_YELLOW, radius=18, shadow=8, borderWidth=4)
        _center_text(
            "GUESS THE CARD VALUE",
            SMALL_FONT,
            GAME_YELLOW,
            (modalRect.centerx, modalRect.y + 32),
            outline=SHADOW,
            outlineWidth=1,
        )
        _center_text(
            "Pick a value from 2 to 8",
            MICRO_FONT,
            MUTED,
            (modalRect.centerx, modalRect.y + 58),
        )
        buttonWidth = 62
        spacing = 10
        totalWidth = 7 * buttonWidth + 6 * spacing
        startX = WIDTH // 2 - totalWidth // 2
        for number in range(2, 9):
            rect = pygame.Rect(
                startX + (number - 2) * (buttonWidth + spacing),
                modalRect.y + 82,
                buttonWidth,
                68,
            )
            hovered = rect.collidepoint(mousePos)
            _draw_chunky_button(
                rect,
                str(number),
                hovered=hovered,
                baseColor=GAME_YELLOW if hovered else GAME_PURPLE,
                accent=GAME_PINK,
                font=BUTTON_FONT,
            )
            numberButtons.append((number, rect))

    prompts = {
        "WAITING_FOR_CARD": ("Choose a card", GAME_GREEN),
        "WAITING_FOR_TARGET": ("Choose a player", GAME_ORANGE),
        "WAITING_FOR_GUESS": (
            "Guess the card (2-8)" if onlineMode else "Guess the AI card (2-8)",
            GAME_CYAN,
        ),
        "WAITING_FOR_TURN": ("Waiting for another player...", GAME_TEXT),
        "AI_TURN": (
            "AI paused" if aiPaused else "AI is thinking...",
            GAME_ORANGE if aiPaused else GAME_TEXT,
        ),
    }
    activeCardName = gameEffects.currentCardName()
    if activeCardName is not None:
        prompt, color = (f"{activeCardName} played!", GAME_YELLOW)
    else:
        prompt, color = prompts.get(view.gameState, ("Waiting...", GAME_TEXT))
    promptWidth = max(240, SMALL_FONT.size(prompt)[0] + 52)
    promptRect = pygame.Rect(0, 0, promptWidth, 40)
    promptRect.center = (WIDTH // 2, 946)
    _draw_chunky_panel(
        promptRect,
        PANEL_DARK,
        color,
        radius=14,
        shadow=4,
        borderWidth=2,
        highlight=False,
    )
    _center_text(
        prompt,
        SMALL_FONT,
        color,
        promptRect.center,
        outline=SHADOW,
        outlineWidth=1,
    )

    hint = "ESC: menu"
    if not onlineMode and view.gameState in ("WAITING_FOR_TARGET", "WAITING_FOR_GUESS"):
        hint += "   |   Right-click: cancel pick"
    _blit_text(
        WIN,
        hint,
        MICRO_FONT,
        MUTED,
        (22, 975),
        anchor="midleft",
    )

    gameEffects.draw()
    if showHelp:
        _draw_help_overlay(onlineMode)
    pygame.display.update()
    return cardRects, playerRects, numberButtons, discardButtons, aiControlButtons


class GameEndScreen:
    def __init__(self):
        self.playAgainButton = Button(
            (WIDTH // 2 - 295, 780, 270, 68),
            "PLAY AGAIN",
            color=GAME_GREEN,
            accent=GAME_YELLOW,
        )
        self.menuButton = Button(
            (WIDTH // 2 + 25, 780, 270, 68),
            "MAIN MENU",
            color=GAME_PURPLE,
            accent=GAME_CYAN,
        )
        self.gameLog = GameLog(END_GAME_LOG_RECT)
        self.startedAt = None

    def handle_event(self, event, view, mousePos):
        self.gameLog.handle_event(event, view.notifications, mousePos)
        if self.playAgainButton.handle_event(event):
            return "play_again"
        if self.menuButton.handle_event(event):
            return "menu"
        return None

    def reset(self):
        self.gameLog.reset()
        self.startedAt = None

    def start(self, view):
        self.gameLog.reset()
        self.startedAt = pygame.time.get_ticks()

    def draw(self, view):
        if self.startedAt is None:
            self.start(view)
        elapsed = (pygame.time.get_ticks() - self.startedAt) / EFFECT_TIME_SCALE
        revealStart = 350
        revealInterval = 400
        revealDuration = 300
        tokenStart = revealStart + len(view.names) * revealInterval + 300
        tokenDuration = 750

        _draw_balatro_background()
        t = pygame.time.get_ticks() / 1000.0
        for index in range(26):
            x = (index * 83 + 41 + int(math.sin(t * 0.6 + index) * 18)) % WIDTH
            y = (index * 137 + 79 + int(math.cos(t * 0.5 + index) * 14)) % HEIGHT
            color = (GAME_YELLOW, GAME_PINK, GAME_CYAN)[index % 3]
            size = 3 + index % 3
            pygame.draw.polygon(
                WIN,
                color,
                [(x, y - size), (x + size, y), (x, y + size), (x - size, y)],
            )

        _center_text(
            "ROUND COMPLETE",
            BOLD_TINY_FONT,
            GAME_CYAN,
            (WIDTH // 2, 102),
            outline=SHADOW,
            outlineWidth=1,
        )
        _center_text(
            "WINNER!",
            TITLE_FONT,
            GAME_YELLOW,
            (WIDTH // 2, 188),
            outline=SHADOW,
            outlineWidth=3,
        )
        winnerText = " & ".join(view.winners) if view.winners else "No winner"
        winnerSurface = HEADING_FONT.render(winnerText, True, GAME_PINK)
        winnerRect = winnerSurface.get_rect(center=(WIDTH // 2, 274))
        _blit_text(
            WIN,
            winnerText,
            HEADING_FONT,
            GAME_PINK,
            (WIDTH // 2, 274),
            anchor="center",
            outline=SHADOW,
            outlineWidth=2,
        )
        if CROWN_IMAGE is not None:
            WIN.blit(CROWN_IMAGE, (winnerRect.left - 68, winnerRect.centery - 21))
            WIN.blit(CROWN_IMAGE, (winnerRect.right + 8, winnerRect.centery - 21))
        roomText = f"ROOM  {view.roomCode}"
        if view.roundNumber > 0:
            roomText += f"  •  ROUND {view.roundNumber}"
        _center_text(roomText, MICRO_FONT, MUTED, (WIDTH // 2, 326))

        scorePanel = pygame.Rect(60, 390, 400, 320)
        _draw_chunky_panel(scorePanel, PANEL, GAME_YELLOW, radius=16, shadow=7, borderWidth=4)
        _center_text(
            "FINAL SCORES",
            SMALL_FONT,
            GAME_CYAN,
            (scorePanel.centerx, scorePanel.y + 32),
            outline=SHADOW,
            outlineWidth=1,
        )
        for index, (name, tokens) in enumerate(zip(view.names, view.tokens)):
            rowY = scorePanel.y + 86 + index * 56
            if index % 2 == 0:
                rowRect = pygame.Rect(scorePanel.x + 14, rowY - 26, scorePanel.width - 28, 52)
                pygame.draw.rect(WIN, (15, 22, 42), rowRect, border_radius=9)
            color = GAME_YELLOW if name in view.winners else GAME_TEXT
            tokenDelay = tokenStart + index * 120
            tokenAwarded = elapsed >= tokenDelay + tokenDuration
            displayedTokens = (
                tokens - 1
                if name in view.winners and not tokenAwarded and tokens > 0
                else tokens
            )
            tokenCenter = (scorePanel.x + 42, rowY + 4)
            pygame.draw.circle(WIN, SHADOW, (tokenCenter[0] + 2, tokenCenter[1] + 3), 16)
            pygame.draw.circle(WIN, GAME_YELLOW, tokenCenter, 16)
            pygame.draw.circle(WIN, SHADOW, tokenCenter, 16, 3)
            _center_text(str(displayedTokens), BOLD_TINY_FONT, PANEL_DARK, tokenCenter)

            scoreText = TINY_FONT.render(
                f"{name}: {displayedTokens} token{'s' if displayedTokens != 1 else ''}",
                True,
                color,
            )
            WIN.blit(scoreText, (scorePanel.x + 68, rowY - 4))

            hand = view.finalHands[index][0] if view.finalHands[index] else None
            if hand is None and view.discardPiles[index]:
                hand = view.discardPiles[index][-1][0]
            playerRevealAt = revealStart + index * revealInterval
            revealProgress = max(
                0.0,
                min(1.0, (elapsed - playerRevealAt) / revealDuration),
            )
            if revealProgress < 0.5:
                cardImage = FRAMED_CARDS["Back"]
            else:
                cardImage = FRAMED_CARDS.get(hand, FRAMED_CARDS["Back"])
            flipWidth = max(2, int(42 * abs(1 - revealProgress * 2)))
            miniCard = pygame.transform.smoothscale(cardImage, (flipWidth, 62))
            miniRect = miniCard.get_rect(center=(scorePanel.right - 42, rowY + 4))
            WIN.blit(miniCard, miniRect)

            handLabel = hand if revealProgress >= 1 and hand else "Hidden"
            handText = MICRO_FONT.render(f"Final: {handLabel}", True, MUTED)
            WIN.blit(
                handText,
                (scorePanel.x + 68, rowY + 17),
            )

            if (
                name in view.winners
                and tokenDelay <= elapsed < tokenDelay + tokenDuration
            ):
                progress = (elapsed - tokenDelay) / tokenDuration
                eased = 1 - (1 - progress) ** 3
                startX, startY = WIDTH // 2, 300
                endX, endY = scorePanel.x + 42, rowY + 4
                tokenX = int(startX + (endX - startX) * eased)
                tokenY = int(
                    startY + (endY - startY) * eased - math.sin(progress * math.pi) * 80
                )
                radius = 18 + int(math.sin(progress * math.pi) * 5)
                pygame.draw.circle(WIN, SHADOW, (tokenX + 3, tokenY + 4), radius)
                pygame.draw.circle(WIN, GAME_YELLOW, (tokenX, tokenY), radius)
                pygame.draw.circle(WIN, GOLD, (tokenX, tokenY), radius, 4)
                _center_text("T", SMALL_FONT, PANEL_DARK, (tokenX, tokenY))

        self.gameLog.draw(view.notifications)
        self.playAgainButton.draw()
        self.menuButton.draw()
        pygame.display.update()
