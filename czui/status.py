"""Small battery + clock indicator (top right of the screen).

    from czui import status
    bat = status.Battery()                 # cached reader (fake 87% on a Mac)
    x = status.draw(surf, font, colour, right_x, y, bat)   # -> left edge used
"""
import datetime
import glob
import os
import time

import pygame

IS_LINUX = os.path.exists("/sys/class/power_supply")
LOW = 15


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


class Battery:
    """Reads the bq27220 fuel gauge at most every 5 s."""

    def __init__(self, every=5.0):
        self.every = every
        self._t = -1e9
        self._pct, self._chg = None, False

    def read(self):
        now = time.monotonic()
        if now - self._t >= self.every:
            self._t = now
            if not IS_LINUX:
                self._pct, self._chg = 87, False
            else:
                self._pct, self._chg = None, False
                for ps in glob.glob("/sys/class/power_supply/*"):
                    if _read(ps + "/type") == "Battery":
                        cap = _read(ps + "/capacity")
                        if cap and cap.lstrip("-").isdigit():
                            self._pct = max(0, min(100, int(cap)))
                        self._chg = _read(ps + "/status") in ("Charging", "Full")
                        break
        return self._pct, self._chg


def clock(surf, font, col, right, y):
    """HH:MM with a blinking colon, right-aligned at `right`. Returns left x."""
    now = datetime.datetime.now()
    hh, mm = now.strftime("%H"), now.strftime("%M")
    # Hours, colon and minutes are drawn separately at fixed places, so the colon
    # blinking never moves the digits (with proportional fonts ":" and " " differ in width).
    xm = right - font.size(mm)[0]
    xc = xm - font.size(":")[0]
    xh = xc - font.size(hh)[0]
    surf.blit(font.render(hh, True, col), (xh, y))
    if now.second % 2 == 0:
        surf.blit(font.render(":", True, col), (xc, y))
    surf.blit(font.render(mm, True, col), (xm, y))
    return xh


def battery(surf, font, col, right, y, pct, charging, dim=None, bg=(0, 0, 0), text=True):
    """Battery icon (+ percent), right-aligned at `right`. Returns left x.
    Blinks between col and dim at <= 15 % when not charging."""
    if pct is not None and pct <= LOW and not charging and int(time.time() * 2) % 2:
        col = dim or col
    x = right
    if text:
        img = font.render("%s%%" % ("--" if pct is None else pct), True, col)
        x -= img.get_width()
        surf.blit(img, (x, y))
        x -= 5
    bw, bh = 15, 7
    by = y + (font.get_height() - bh) // 2
    x -= bw + 2
    pygame.draw.rect(surf, col, (x, by, bw, bh), 1)
    pygame.draw.rect(surf, col, (x + bw, by + 2, 2, 3))
    if pct is not None:
        fw = round((bw - 4) * pct / 100)
        if fw > 0:
            pygame.draw.rect(surf, col, (x + 2, by + 2, fw, bh - 4))
    if charging:
        cx = x + bw // 2
        pts = [(cx + 1, by - 2), (cx - 3, by + 4), (cx, by + 4), (cx - 1, by + bh + 1), (cx + 3, by + 2), (cx, by + 2)]
        pygame.draw.polygon(surf, bg, pts)
        pygame.draw.polygon(surf, col, pts, 1)
    return x


def draw(surf, font, col, right, y, bat, dim=None, bg=(0, 0, 0), gap=8):
    """Battery icon + percent, then clock, right-aligned. Returns left x."""
    pct, chg = bat.read() if isinstance(bat, Battery) else bat
    x = clock(surf, font, col, right, y)
    return battery(surf, font, col, x - gap, y, pct, chg, dim, bg)


def width(font, gap=8):
    """Width draw() will use (for reserving space)."""
    return font.size("00:00")[0] + gap + font.size("100%")[0] + 5 + 17
