"""CardputerZero の画面とキーボード。/dev/fb0 に直接描き、キーは evdev から読む。
Terminal=false のアプリの間はランチャーが止まるので、終了まで画面を占有できる。"""
import glob
import mmap
import os
import struct

import pygame

from . import config


# Linux input keycodes -> pygame-style key names
LINUX_KEYS = {
    1: "escape", 2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6", 8: "7", 9: "8",
    10: "9", 11: "0", 12: "-", 13: "=", 14: "backspace", 15: "tab",
    16: "q", 17: "w", 18: "e", 19: "r", 20: "t", 21: "y", 22: "u", 23: "i",
    24: "o", 25: "p", 26: "[", 27: "]", 28: "return", 30: "a", 31: "s", 32: "d", 33: "f",
    34: "g", 35: "h", 36: "j", 37: "k", 38: "l", 39: ";", 40: "'", 43: "\\", 44: "z", 45: "x",
    46: "c", 47: "v", 48: "b", 49: "n", 50: "m", 51: ",", 52: ".", 53: "/",
    57: "space", 103: "up", 105: "left", 106: "right", 108: "down",
    59: "f1", 60: "f2", 61: "f3",
    # sym layer (matches the key legends): sym+R = 71 "-" (vol down), sym+T = 72 "+" (vol up)
    71: "-", 72: "=",
    114: "volumedown", 115: "volumeup",       # fn+S / fn+D, as in the stock apps
    # 389 = CardputerZero fn key (modifier only, ignored)
}
EVENT_FMT = "llHHi"           # struct input_event (native long = 8 on aarch64)
EVENT_SIZE = struct.calcsize(EVENT_FMT)


def _sys(fb, name):
    with open("/sys/class/graphics/%s/%s" % (fb, name)) as f:
        return f.read().strip()


def find_keyboards():
    """Input devices that report letter keys (EV_KEY with KEY_Q)."""
    devs = []
    try:
        text = open("/proc/bus/input/devices").read()
    except OSError:
        return sorted(glob.glob("/dev/input/event*"))
    for block in text.split("\n\n"):
        handlers = [l for l in block.splitlines() if l.startswith("H: Handlers=")]
        keybits = [l for l in block.splitlines() if l.startswith("B: KEY=")]
        if not handlers or not keybits:
            continue
        ev = [h for h in handlers[0].split("=", 1)[1].split() if h.startswith("event")]
        words = keybits[0].split("=", 1)[1].split()
        # bit 16 (KEY_Q) lives in the last (lowest) word
        if ev and words and int(words[-1], 16) & (1 << 16):
            devs.append("/dev/input/" + ev[0])
    return devs


class FBBackend:
    def __init__(self, fbdev="/dev/fb0", rotate=0):
        import numpy as np
        self.np = np
        fb = os.path.basename(fbdev)
        self.w, self.h = (int(v) for v in _sys(fb, "virtual_size").split(","))
        self.bpp = int(_sys(fb, "bits_per_pixel"))
        try:
            self.stride = int(_sys(fb, "stride"))
        except OSError:
            self.stride = self.w * self.bpp // 8
        self.rotate = rotate
        if rotate == 0 and (self.w, self.h) == (config.HEIGHT, config.WIDTH):
            self.rotate = 90
        self.fd = os.open(fbdev, os.O_RDWR)
        self.size = self.stride * self.h
        self.mm = mmap.mmap(self.fd, self.size, mmap.MAP_SHARED, mmap.PROT_WRITE | mmap.PROT_READ)
        self.saved = self.mm[:]          # restore launcher image on exit
        dtype = np.uint16 if self.bpp == 16 else np.uint32
        self.view = np.frombuffer(self.mm, dtype=dtype).reshape(self.h, self.stride * 8 // self.bpp)
        print("fb: %s %dx%d %dbpp stride %d rotate %d" % (fbdev, self.w, self.h, self.bpp, self.stride, self.rotate))

        self.kbds = []
        for path in find_keyboards():
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                self.kbds.append(fd)
                print("keyboard:", path)
            except OSError as e:
                print("cannot open", path, e)
        if not self.kbds:
            print("WARNING: no keyboard device readable (add user to 'input' group?)")

    def present(self, surface):
        np = self.np
        rgb = pygame.surfarray.pixels3d(surface)      # (w, h, 3), x-major
        img = rgb.transpose(1, 0, 2)                  # (h, w, 3)
        if self.rotate == 90:
            img = np.rot90(img, 3)
        elif self.rotate == 180:
            img = img[::-1, ::-1]
        elif self.rotate == 270:
            img = np.rot90(img, 1)
        r = img[..., 0].astype(np.uint32)
        g = img[..., 1].astype(np.uint32)
        b = img[..., 2].astype(np.uint32)
        del rgb
        h, w = img.shape[:2]
        h, w = min(h, self.h), min(w, self.w)
        if self.bpp == 16:
            px = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            self.view[:h, :w] = px[:h, :w].astype(np.uint16)
        else:
            self.view[:h, :w] = ((r << 16) | (g << 8) | b | 0xFF000000)[:h, :w]

    def events(self):
        """(name, down) for key presses and releases (no auto-repeat)."""
        out = []
        for fd in self.kbds:
            while True:
                try:
                    data = os.read(fd, EVENT_SIZE * 32)
                except OSError:
                    break
                if not data:
                    break
                for i in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
                    _, _, typ, code, value = struct.unpack_from(EVENT_FMT, data, i)
                    if typ == 1 and value in (0, 1):
                        name = LINUX_KEYS.get(code)
                        if name:
                            out.append((name, value == 1))
        return out

    def close(self):
        try:
            self.view = None                 # drop numpy view before closing the mmap
            self.mm[:] = self.saved          # restore what the launcher had drawn
            self.mm.close()
            os.close(self.fd)
        except (OSError, ValueError, BufferError) as e:
            print("fb close:", e)
        for fd in self.kbds:
            os.close(fd)
