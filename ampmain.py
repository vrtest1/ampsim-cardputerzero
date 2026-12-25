#!/usr/bin/env python3
"""AMPSIM - ギターアンプシミュレーターの画面（CardputerZero + USB オーディオインターフェース）。

音は ampd（C++）が処理し、この画面は標準入出力でやり取りするだけ。
  実機:           python3 ampmain.py
  画面の確認(Mac): python3 ampmain.py --shot out.png [--sound 2] [--sel 0] [--state ok|wait|error|help]
"""
import argparse
import json
import math
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))

W, H = 320, 170
CONF = os.path.expanduser("~/.config/cardputerzero-ampsim/config.json")
KNOBS = ["Gain", "Bass", "Mid", "Treble", "Presence", "Master", "Gate", "Reverb"]
LABELS = ["GAIN", "BASS", "MID", "TREBLE", "PRES", "MASTER", "GATE", "REVERB"]
VOICES = ["Clean", "Thrash", "Angus", "JIMI", "Van"]       # 回路（ampd の voice 番号）
CABS, BANDS = ["2x12", "4x12"], ["低め", "中域", "高域"]
# 2 ページ目の項目。値の並びはノブ 8 個のあとに続く
VOICE, CAB, BOOST, BAND, ECHO, TIME, REPEAT = range(8, 15)
LABELS2 = ["回路", "キャビ", "BOOST", "音域", "ECHO", "TIME", "REPEAT"]
CHOICES = {VOICE: VOICES, CAB: CABS, BAND: BANDS}
LIMITS = {VOICE: (0, 4), CAB: (0, 1), BAND: (0, 2), TIME: (50, 780)}      # ほかは 0..10
# 名前, 色, 初期値: ノブ 8 個 + 回路, キャビネット, ブースト, 音域, エコー, 間隔 ms, 繰り返し
SOUNDS = [
    ("Clean", (110, 200, 255), [4.0, 5.0, 5.5, 6.0, 5.0, 5.0, 1.5, 3.0, 0, 0, 0.0, 1, 0.0, 300, 4.0]),
    ("Thrash", (235, 90, 80), [6.5, 5.0, 6.0, 6.5, 5.5, 5.0, 5.0, 0.0, 1, 1, 0.0, 1, 0.0, 300, 4.0]),
    ("KK", (255, 70, 60), [8.5, 5.0, 8.0, 6.5, 7.0, 5.0, 6.5, 0.0, 1, 1, 0.0, 1, 0.0, 300, 4.0]),
    ("Angus", (255, 170, 50), [6.0, 4.0, 7.0, 6.5, 1.0, 7.5, 1.5, 0.0, 2, 1, 0.0, 1, 0.0, 300, 4.0]),
    ("JIMI", (200, 120, 255), [5.0, 5.0, 7.0, 7.0, 6.0, 6.5, 3.0, 0.0, 3, 1, 0.0, 1, 0.0, 300, 4.0]),
    ("Van", (255, 225, 70), [7.0, 5.0, 6.0, 6.0, 6.0, 6.5, 3.0, 1.5, 4, 1, 0.0, 1, 4.0, 300, 4.0]),
    # リッチー・ブラックモア風。Van と同じ回路で、歪みを控えめにして Master で押す
    ("RB", (90, 215, 150), [5.5, 4.0, 7.0, 6.5, 5.0, 7.5, 3.0, 1.0, 4, 1, 0.0, 1, 4.0, 300, 4.0]),
]
# v1.1.0 までの GATE の初期値。ピックアップの雑音のすぐ上で、ゲートが勝手に開いていた。動かしていない人は新しい値にする
OLD_GATE = {"JIMI": 2.0, "RB": 2.0}
BUILTIN, USERS = len(SOUNDS), 3                # 1〜7 が内蔵、8 9 0 がユーザー音色
# 8 9 0 に最初から入れておく音。S で上書きできる
USER_SOUNDS = [
    ("BLUES", (100, 225, 225), [7.5, 4.5, 6.5, 5.5, 4.5, 3.5, 1.0, 3.0, 0, 0, 3.0, 1, 1.5, 120, 1.0]),
    ("ROCK", (240, 130, 190), [4.5, 4.5, 6.5, 6.0, 3.0, 7.0, 1.5, 1.0, 2, 1, 0.0, 1, 0.0, 300, 4.0]),
    ("LEAD", (190, 210, 110), [6.0, 5.0, 7.0, 5.5, 4.5, 6.5, 2.5, 2.5, 4, 1, 2.0, 1, 4.0, 420, 4.0]),
]
SOUND_KEYS = "1234567890"
NAME_MAX = 6
IN_ITEM, OUT_ITEM = 100, 101                   # 選べる項目: 0-14（上の並び）、IN、OUT
PAGES = [list(range(8)) + [IN_ITEM, OUT_ITEM], list(range(8, 15)) + [IN_ITEM, OUT_ITEM]]
IN_RANGE, OUT_RANGE = (-24.0, 36.0), (-60.0, 0.0)
OUT_DEFAULT = -18.0
BG, PANEL, LINE = (12, 13, 17), (27, 29, 36), (52, 56, 68)
TXT, DIM = (232, 234, 238), (136, 142, 156)
RED, GREEN, YELLOW = (255, 70, 60), (70, 210, 110), (250, 200, 60)
NOTES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]
# チューニングの種類: 6 弦から順に MIDI 番号
TUNINGS = [("レギュラー", (40, 45, 50, 55, 59, 64)), ("半音下げ", (39, 44, 49, 54, 58, 63)),
           ("1音下げ", (38, 43, 48, 53, 57, 62)), ("ドロップD", (38, 45, 50, 55, 59, 64)),
           ("ドロップC", (36, 43, 48, 53, 57, 62)), ("ドロップB", (35, 42, 47, 52, 56, 61))]
IN_TUNE = 3.0                                  # この範囲（セント）なら「合った」
HELP = [
    "1〜0 / Tab   音の切り替え（8・9・0 は自分の音）",
    "Z・C（← →）  ノブ・IN・OUT を選ぶ",
    "F・X（↑ ↓）  値を変える（長押しで連続）",
    "Fn+S / Fn+D  音量を下げる / 上げる",
    "P            2ページ目（回路・ブースト・エコー）",
    "S / N        自分の音として保存 / 名前を変える",
    "T / R        チューナー / 初期化",
    "Space        消音 / 解除",
    "O / D        音質 8倍・4倍 / 機器を選ぶ",
    "L            日本語 / English",
    "Esc を 2回   終了",
]
# 画面の英訳。日本語の文がそのままキー（書き忘れは tests/tuning_test.py が見つける）
EN = {
    "低め": "Low", "中域": "Mid", "高域": "High", "回路": "AMP", "キャビ": "CAB", "音域": "BAND", "変更": "edited",
    "レギュラー": "Standard", "半音下げ": "Half step down", "1音下げ": "Whole step down",
    "ドロップD": "Drop D", "ドロップC": "Drop C", "ドロップB": "Drop B",
    "1〜0 / Tab   音の切り替え（8・9・0 は自分の音）": "1-0 / Tab    Choose a sound (8 9 0: yours)",
    "Z・C（← →）  ノブ・IN・OUT を選ぶ": "Z / C (← →)  Select a knob, IN or OUT",
    "F・X（↑ ↓）  値を変える（長押しで連続）": "F / X (↑ ↓)  Change it (hold to repeat)",
    "Fn+S / Fn+D  音量を下げる / 上げる": "Fn+S / Fn+D  Volume down / up",
    "P            2ページ目（回路・ブースト・エコー）": "P            Page 2: amp, cab, boost, echo",
    "S / N        自分の音として保存 / 名前を変える": "S / N        Save as your sound / rename",
    "T / R        チューナー / 初期化": "T / R        Tuner / reset",
    "Space        消音 / 解除": "Space        Mute on / off",
    "O / D        音質 8倍・4倍 / 機器を選ぶ": "O / D        Quality 8x, 4x / audio device",
    "L            日本語 / English": "L            日本語 / English",
    "Esc を 2回   終了": "Esc twice    Quit",
    "全部の音を初期値に戻しました": "All sounds reset", "%s を初期値に戻しました": "%s reset", "%s を保存しました": "%s saved",
    "空きです。S でいまの音を保存できます": "Empty. Press S to save this sound here", "もう一度 Esc で終了": "Press Esc again to quit",
    "名前を変えられるのは 8・9・0 の音です": "Only sounds 8, 9 and 0 can be renamed",
    "使用中: %s（つながっているのは1台）": "Using %s (the only device)", "音質 %d倍": "Quality %dx", "入出力: ": "Audio: ",
    "合いました": "In tune", "%d弦を %s に": "String %d to %s", "低い → 締める": "Low: tighten", "高い → ゆるめる": "High: loosen",
    "1本ずつ弾いてください": "Play one string", "%d弦": "#%d",
    "T 戻る   Z/C 種類   F/X 基準   Space 音を%s": "T Back   Z/C Tuning   F/X Pitch   Space Sound %s", "消す": "off", "出す": "on",
    "%d倍  CPU %d%%": "%dx  CPU %d%%", "  音切れ %d": "  Drops %d", "消音中（Space で解除）": "MUTED (Space to unmute)",
    "Z/C 選ぶ  F/X 変える  P %dページ目  S 保存  T チューナー  H ヘルプ": "Z/C Select  F/X Change  P Page %d  S Save  T Tuner  H Help",
    "H で閉じる": "H: close", "%s のいまの設定を保存": "Save the current %s settings",
    "上書きするならもう一度 %s": "Press %s again to overwrite", "空き": "Empty",
    "8・9・0 で保存先を選ぶ    Esc やめる": "8 / 9 / 0  Choose a slot    Esc  Cancel",
    "名前（%d文字まで）": "Name (up to %d characters)", "Enter 決定    Backspace 消す": "Enter  OK    Backspace  Delete",
    "Tab 大文字/小文字（いま%s）": "Tab  Upper / lower case (now %s)", "小文字": "lower", "大文字": "UPPER",
    "初期値に戻しますか？": "Reset to the default settings?", "1   %s だけ": "1   Only %s", "2   全部の音": "2   All sounds",
    "IN・OUT は変わりません    Esc やめる": "IN and OUT stay as they are    Esc  Cancel",
    "どのオーディオ機器を使いますか？": "Which audio device?", "F/X 選ぶ    Enter 決定    Esc 終了": "F/X  Select    Enter  OK    Esc  Quit",
    "音の準備中": "Starting", "USB を初期化しています（10秒ほど）": "Resetting USB (about 10 seconds)",
    "機器が見つかりません": "No audio device", "音が止まりました": "Audio stopped",
    "USB オーディオ機器をつないで Enter を押してください": "Connect a USB audio interface, then press Enter",
    "Enter やり直し    Esc 終了": "Enter  Retry    Esc  Quit",
}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def valid(values, base):
    """保存されていた値を範囲内に直す。短ければ（古い設定）残りは base から補う"""
    out = []
    for i, d in enumerate(base):
        lo, hi = LIMITS.get(i, (0.0, 10.0))
        v = clamp(float(values[i]), lo, hi) if i < len(values) else d
        out.append(int(v) if i in LIMITS else float(v))
    return out


class Tuning:
    """検出した周波数から、表示する音名とずれを決める。少しならして、弾き終わっても 1.2 秒は残す"""

    def __init__(self):
        self.recent, self.note, self.cents, self.freq, self.seen, self.heard = [], None, 0.0, 0.0, -9.0, -9.0

    def feed(self, freq, now, a4=440.0):
        if now - self.heard > 1.2:
            self.recent, self.note = [], None
        if freq <= 0:
            return
        self.heard = now
        m = 69 + 12 * math.log2(freq / a4)
        if self.recent and abs(m - self.recent[-1]) > 0.7:      # 別の弦に移った
            self.recent = []
        self.recent = (self.recent + [m])[-5:]
        if len(self.recent) < 2:                                # 1 回だけの検出は信じない
            return
        mid = sorted(self.recent)[len(self.recent) // 2]
        if self.note is None or abs(mid - self.note) > 0.55:    # 音名の境目でちらつかせない
            self.note = round(mid)
        self.cents, self.freq, self.seen = 100 * (mid - self.note), freq, now

    def target(self, strings):
        """いちばん近い弦（番号 0 = 6 弦）と、そこまでのずれ（セント）。3 半音より遠ければ None"""
        pos = self.note * 100 + self.cents
        i = min(range(6), key=lambda k: abs(strings[k] * 100 - pos))
        off = pos - strings[i] * 100
        return (i, off) if abs(off) <= 300 else (None, self.cents)

    def active(self, now):
        return self.note is not None and now - self.seen < 1.2


def system_lang():
    """本体の言語設定が日本語なら ja、ほかは en"""
    v = next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(k)), "")
    return "ja" if v.startswith("ja") else "en"


class Settings:
    """音ごとのノブの値、IN / OUT、最後に使った音を覚える"""

    def __init__(self, path=CONF):
        self.path, self.sound, self.gain_in, self.gain_out, self.os, self.card = path, 0, 0.0, OUT_DEFAULT, 8, ""
        self.tuning, self.a4, self.lang = 0, 440, system_lang()
        self.sounds = [list(x) for x in SOUNDS + USER_SOUNDS]   # 名前, 色, 初期値
        self.knobs = [list(x[2]) if x[2] else None for x in self.sounds]
        self.dirty_at = None
        try:
            with open(path) as f:
                d = json.load(f)
            self.lang = "en" if d.get("lang", "ja") == "en" else "ja"      # 言語の項目がないのは日本語だけだった版の設定
            self.gain_in = clamp(float(d.get("in", 0.0)), *IN_RANGE)
            self.gain_out = clamp(float(d.get("out", OUT_DEFAULT)), *OUT_RANGE)
            self.os = 4 if d.get("os") == 4 else 8
            self.card = str(d.get("card", ""))
            self.tuning = int(d.get("tuning", 0)) % len(TUNINGS)
            self.a4 = int(clamp(int(d.get("a4", 440)), 430, 450))
            for i, u in enumerate(d.get("user", [])[:USERS]):
                if u and u.get("name") and len(u["base"]) == len(SOUNDS[0][2]):
                    self.sounds[BUILTIN + i][0] = str(u["name"])[:NAME_MAX]
                    self.sounds[BUILTIN + i][2] = valid(u["base"], SOUNDS[0][2])
                    self.knobs[BUILTIN + i] = valid(u["now"], self.sounds[BUILTIN + i][2])
            for i, s in enumerate(SOUNDS):
                k = d.get("knobs", {}).get(s[0])
                if isinstance(k, list) and len(k) >= 8:
                    self.knobs[i] = valid(k, s[2])
                    if s[0] in OLD_GATE and self.knobs[i] == s[2][:6] + [OLD_GATE[s[0]]] + s[2][7:]:
                        self.knobs[i] = list(s[2])
            n = int(clamp(int(d.get("sound", 0)), 0, len(self.sounds) - 1))
            self.sound = n if self.knobs[n] else 0
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            pass

    @property
    def cur(self):
        return self.knobs[self.sound]

    @property
    def name(self):
        return self.sounds[self.sound][0]

    @property
    def color(self):
        return self.sounds[self.sound][1]

    @property
    def base(self):
        return self.sounds[self.sound][2]

    def store(self, slot, name):
        """いまの音を、ユーザー音色 slot（7..9）へ写す。写した値がその音の初期値になる"""
        self.sounds[slot][0], self.sounds[slot][2] = name, list(self.cur)
        self.knobs[slot] = list(self.cur)
        self.sound = slot
        self.touch()

    def touch(self):
        self.dirty_at = time.monotonic()

    def save(self, force=False):
        if self.dirty_at is None or (not force and time.monotonic() - self.dirty_at < 1.0):
            return
        self.dirty_at = None
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"sound": self.sound, "in": self.gain_in, "out": self.gain_out, "os": self.os, "card": self.card, "tuning": self.tuning, "a4": self.a4, "lang": self.lang,
                       "knobs": {s[0]: self.knobs[i] for i, s in enumerate(SOUNDS)},
                       "user": [{"name": self.sounds[i][0], "base": self.sounds[i][2], "now": self.knobs[i]} if self.knobs[i] else None
                                for i in range(BUILTIN, BUILTIN + USERS)]}, f, indent=1)
        os.replace(tmp, self.path)


class Engine:
    """run-ampd.sh を子プロセスとして動かす"""

    def __init__(self):
        self.proc = None
        self.state, self.error = "wait", ""      # wait / choose / ready / ok / error
        self.choices, self.card, self.name, self.count = [], "", "", 0
        self.level_in = self.level_out = -120.0
        self.clip_until = 0.0
        self.load = self.glitches = 0
        self.on_pitch = None

    def start(self, card="", ask=False):
        self.state, self.error, self.choices, self.name = "wait", "", [], ""
        self.load = self.glitches = 0
        cmd = [os.path.join(HERE, "run-ampd.sh"), "--meter"] + (["--card", card] if card else []) + (["--ask"] if ask else [])
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, bufsize=1)
        except OSError as e:
            self.state, self.error = "error", str(e)
            return
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        err = ""
        for line in proc.stdout:
            line = line.strip()
            if line.startswith("m "):
                try:
                    _, i, o, c, load, g = line.split()
                    self.level_in, self.level_out = float(i), float(o)
                    self.load, self.glitches = int(load), int(g)
                    if c == "1":
                        self.clip_until = time.monotonic() + 1.5
                except ValueError:
                    pass
            elif line.startswith("choice "):
                self.choices.append(line[7:].split("|", 1))
            elif line == "choose":
                self.state = "choose"
            elif line.startswith("device "):
                self.card, n, self.name = line[7:].split("|", 2)
                self.count = int(n)
                print(line, flush=True)
            elif line.startswith("t "):
                if self.on_pitch:
                    self.on_pitch(float(line[2:]))
            elif line == "ready":
                self.state = "ready"             # 画面側が設定を送ってから ok にする
            elif not line.startswith("ok "):
                print(line, flush=True)
                if line.startswith("error"):
                    err = line
        proc.wait()
        if proc is not self.proc:                # 機器を選び直して起動し直したあと
            return
        self.level_in = self.level_out = -120.0
        self.error = err or "ampd stopped"
        self.state = "error"

    def send(self, text):
        if self.proc and self.state in ("ready", "ok"):
            try:
                self.proc.stdin.write(text + "\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                pass

    def choose(self, card):
        self.state = "wait"
        try:
            self.proc.stdin.write(card + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    def rechoose(self):
        """いまの音を止めて、機器の一覧から選び直す"""
        old, self.proc = self.proc, None
        self.state = "wait"

        def work():
            self._stop(old)
            self.start(ask=True)
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        self._stop(self.proc)

    def _stop(self, proc):
        if not proc:
            return
        try:
            proc.stdin.close()              # 閉じるだけでも ampd は終わる
        except OSError:
            pass
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            print("ampd did not stop", flush=True)


class App:
    def __init__(self, pg, conf, engine):
        self.pg, self.conf, self.eng = pg, conf, engine
        from czui import config, status
        self.status, self.battery = status, status.Battery()
        jp = next((p for p in config.JP_FONTS if os.path.exists(p)), None)
        self.f = pg.font.Font(jp, 12)
        self.f_s = pg.font.Font(jp, 10)
        self.f_b = pg.font.Font(jp, 11)
        self.f_xs = pg.font.Font(jp, 9)
        self.f_xxs = pg.font.Font(jp, 7)
        self.f_l = pg.font.Font(jp, 17)
        self.f_big = pg.font.Font(jp, 46)
        self.c = pg.Surface((W, H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))   # 本体の画面と同じ RGB565
        self.key_full = self.key_head = self.key_meter = None
        self.sel, self.mute, self.help, self.row = 0, False, False, 0
        self.page, self.save_menu, self.overwrite, self.naming, self.lower = 0, False, None, None, False
        self.tuner, self.tuner_sound, self.reset_menu, self.pitch = False, False, False, Tuning()
        engine.on_pitch = lambda f: self.pitch.feed(f, time.monotonic(), self.conf.a4)
        self.toast, self.toast_until, self.esc_at = "", 0.0, -9.0
        self.show_in = self.show_out = -60.0
        self.cache, self.quit = {}, False
        self.held, self.held_at, self.next_rep = None, 0.0, 0.0

    # ---- 操作
    def say(self, text, secs=1.6):
        self.toast, self.toast_until = text, time.monotonic() + secs

    def send_all(self):
        c = self.conf
        self.send_mute()
        self.eng.send("tuner %d" % self.tuner)
        self.eng.send("os %d" % c.os)
        self.eng.send("in %.1f" % c.gain_in)
        self.eng.send("out %.1f" % c.gain_out)
        self.send_sound()

    def send_mute(self):
        """チューナー中は、Space で音を出すことにしない限り消音する"""
        self.eng.send("mute %d" % (not self.tuner_sound if self.tuner else self.mute))

    def show_tuner(self, on):
        self.tuner, self.tuner_sound, self.held, self.pitch = on, False, None, Tuning()
        self.eng.send("tuner %d" % on)
        self.send_mute()

    def tuner_key(self, name):
        c = self.conf
        if name in ("t", "return"):
            self.show_tuner(False)
        elif name == "space":
            self.tuner_sound = not self.tuner_sound
            self.send_mute()
        elif name in ("z", "left", "c", "right", "tab"):
            c.tuning = (c.tuning + (-1 if name in ("z", "left") else 1)) % len(TUNINGS)
            self.say(self.tr(TUNINGS[c.tuning][0]), 1.5)
            c.touch()
        elif name in ("f", "up", "x", "down"):
            c.a4 = int(clamp(c.a4 + (1 if name in ("f", "up") else -1), 430, 450))
            c.touch()

    def reset_key(self, name):
        if name == "1":
            self.reset_sound()
        elif name == "2":
            self.conf.knobs = [list(x[2]) if x[2] else None for x in self.conf.sounds]
            self.conf.touch()
            self.send_sound()
            self.say(self.tr("全部の音を初期値に戻しました"), 2.0)
        elif name != "r":
            return
        self.reset_menu = False

    def reset_sound(self):
        self.conf.knobs[self.conf.sound] = list(self.conf.base)
        self.conf.touch()
        self.send_sound()
        self.say(self.tr("%s を初期値に戻しました") % self.conf.name)

    def send_sound(self):
        k = self.conf.cur
        self.eng.send("voice %d" % k[VOICE])
        for n, v in zip(KNOBS, k):
            self.eng.send("set %s %.1f" % (n, v))
        for i in (CAB, BOOST, ECHO):
            self.send_extra(i)

    def send_extra(self, item):
        k = self.conf.cur
        if item == VOICE:
            self.send_sound()                    # ノブの値は回路ごとに持つので、まとめて送る
        elif item == CAB:
            self.eng.send("cab %d" % k[CAB])
        elif item in (BOOST, BAND):
            self.eng.send("boost %.1f %d" % (k[BOOST], k[BAND]))
        else:
            self.eng.send("echo %.1f %d %.1f" % (k[ECHO], k[TIME], k[REPEAT]))

    def save_key(self, name):
        """保存先を選ぶ。使用中の場所は、同じキーをもう一度押したときだけ上書きする"""
        if name not in ("8", "9", "0"):
            return
        slot = BUILTIN + "890".index(name)
        if self.conf.knobs[slot] and self.overwrite != slot:
            self.overwrite = slot
            return
        self.conf.store(slot, self.conf.sounds[slot][0] or "USER%d" % (slot - BUILTIN + 1))
        self.send_sound()
        self.save_menu, self.naming = False, self.conf.name

    def name_key(self, name):
        if name == "return":
            text = self.naming.strip()
            if text:
                self.conf.sounds[self.conf.sound][0] = text
                self.conf.touch()
                self.say(self.tr("%s を保存しました") % text)
            self.naming = None
        elif name == "backspace":
            self.naming = self.naming[:-1]
        elif name == "tab":
            self.lower = not self.lower
        elif len(self.naming) < NAME_MAX:
            if name == "space":
                self.naming += " "
            elif len(name) == 1 and (name.isalnum() or name in "-."):
                self.naming += name if self.lower else name.upper()

    def pick(self, i):
        if not self.conf.knobs[i]:
            self.say(self.tr("空きです。S でいまの音を保存できます"), 2.0)
        elif i != self.conf.sound:
            self.conf.sound = i
            self.conf.touch()
            self.send_sound()

    def change(self, item, step):
        c = self.conf
        if item == IN_ITEM:
            c.gain_in = clamp(c.gain_in + step, *IN_RANGE)
            self.eng.send("in %.1f" % c.gain_in)
        elif item == OUT_ITEM:
            c.gain_out = clamp(c.gain_out + step, *OUT_RANGE)
            self.eng.send("out %.1f" % c.gain_out)
        else:
            k = c.cur
            if item in CHOICES:
                k[item] = (k[item] + step) % len(CHOICES[item])
            elif item == TIME:
                k[item] = int(clamp(k[item] + 10 * step, *LIMITS[TIME]))
            else:
                k[item] = clamp(k[item] + 0.5 * step, 0.0, 10.0)
            if item < 8:
                self.eng.send("set %s %.1f" % (KNOBS[item], k[item]))
            else:
                self.send_extra(item)
        c.touch()

    def move(self, d):
        items = PAGES[self.page]
        self.sel = items[(items.index(self.sel) + d) % len(items)]

    def turn_page(self):
        i = PAGES[self.page].index(self.sel)
        self.page = 1 - self.page
        self.sel = self.sel if self.sel in (IN_ITEM, OUT_ITEM) else PAGES[self.page][min(i, 6)]

    def act(self, name):
        """繰り返してよい操作。該当しなければ False"""
        if name in ("f", "up"):
            self.change(self.sel, 1)
        elif name in ("x", "down"):
            self.change(self.sel, -1)
        elif name in ("volumeup", "="):
            self.change(OUT_ITEM, 1)
        elif name in ("volumedown", "-"):
            self.change(OUT_ITEM, -1)
        elif name in ("z", "left"):
            self.move(-1)
        elif name in ("c", "right"):
            self.move(1)
        else:
            return False
        return True

    def key(self, name, down, now):
        if not down:
            if name == self.held:
                self.held = None
            return
        if name == "escape":
            if self.help:
                self.help = False
            elif self.reset_menu or self.save_menu:
                self.reset_menu = self.save_menu = False
            elif self.naming is not None:
                self.naming = None
            elif self.tuner and self.eng.state == "ok":
                self.show_tuner(False)
            elif self.eng.state in ("error", "choose") or now - self.esc_at < 2.0:
                self.quit = True
            else:
                self.esc_at = now
                self.say(self.tr("もう一度 Esc で終了"), 2.0)
            return
        if self.naming is not None and self.eng.state == "ok":
            self.name_key(name)
            return
        if name == "h":
            self.help = not self.help
            return
        if name == "l":
            self.conf.lang = "ja" if self.conf.lang == "en" else "en"
            self.conf.touch()
            self.say("English" if self.conf.lang == "en" else "日本語")
            return
        if self.help:
            return
        if self.eng.state == "error":
            if name == "return":
                self.eng.start(self.conf.card)
            return
        if self.eng.state == "choose":
            ch = self.eng.choices
            if name in ("f", "up"):
                self.row = (self.row - 1) % len(ch)
            elif name in ("x", "down", "tab"):
                self.row = (self.row + 1) % len(ch)
            elif name.isdigit() and 1 <= int(name) <= len(ch):
                self.row = int(name) - 1
            elif name in ("return", "space"):
                self.conf.card = ch[self.row % len(ch)][0]
                self.conf.touch()
                self.eng.choose(self.conf.card)
            return
        if self.reset_menu:
            self.reset_key(name)
            return
        if self.save_menu:
            self.save_key(name)
            return
        if self.tuner:
            if name in ("volumeup", "volumedown"):
                self.act(name)
            else:
                self.tuner_key(name)
            return
        if name == "t" and self.eng.state == "ok":
            self.show_tuner(True)
        elif name == "r":
            self.reset_menu, self.held = True, None
        elif name == "s":
            self.save_menu, self.overwrite, self.held = True, None, None
        elif name == "n":
            if self.conf.sound >= BUILTIN:
                self.naming, self.held = self.conf.name, None
            else:
                self.say(self.tr("名前を変えられるのは 8・9・0 の音です"), 2.0)
        elif name == "p":
            self.turn_page()
        elif name in ("f", "x", "up", "down") and self.sel in CHOICES:
            self.act(name)                       # 回路などは長押しで流れないようにする
        elif self.act(name):
            self.held, self.held_at, self.next_rep = name, now, now + 0.4
        elif len(name) == 1 and name in SOUND_KEYS:
            self.pick(SOUND_KEYS.index(name))
        elif name == "tab":
            used = [i for i, k in enumerate(self.conf.knobs) if k]
            self.pick(used[(used.index(self.conf.sound) + 1) % len(used)])
        elif name == "backspace":
            self.reset_sound()
        elif name == "space":
            self.mute = not self.mute
            self.send_mute()
        elif name == "d":
            if self.eng.state == "ok" and self.eng.count > 1:
                self.row = 0
                self.eng.rechoose()
            elif self.eng.state == "ok":
                self.say(self.tr("使用中: %s（つながっているのは1台）") % self.eng.name, 2.5)
        elif name == "o":
            self.conf.os = 4 if self.conf.os == 8 else 8
            self.conf.touch()
            self.eng.send("os %d" % self.conf.os)
            self.say(self.tr("音質 %d倍") % self.conf.os)

    def tick(self, now):
        if self.eng.state == "ready":
            self.eng.state = "ok"
            self.send_all()
            self.say(self.tr("入出力: ") + self.eng.name, 3.0)
        if self.held and now >= self.next_rep:
            self.act(self.held)
            self.next_rep = now + (0.05 if now - self.held_at > 1.5 else 0.1)
        # メーターは上がるときは即、下がるときはゆっくり
        self.show_in = max(self.eng.level_in - self.conf.gain_in, self.show_in - 3.0)
        self.show_out = max(self.eng.level_out, self.show_out - 3.0)
        self.conf.save()

    # ---- 描画
    def tr(self, s):
        return EN.get(s, s) if self.conf.lang == "en" else s

    def text(self, font, s, col, x, y, align=0):
        t = font.render(s, True, col)
        self.c.blit(t, (x - (t.get_width() * align) // 2, y))
        return t.get_width()

    def knob(self, value, col, selected, default):
        key = (round(value * 2), col, selected, default)
        if key not in self.cache:
            pg, k = self.pg, 4
            s = pg.Surface((36 * k, 36 * k))
            s.fill(PANEL)
            m = 18 * k
            for i in range(41):                      # 目盛りの弧
                a = math.radians(225 - 270 * i / 40)
                on = i / 40 <= value / 10 + 1e-6 and value > 0
                pg.draw.circle(s, col if on else LINE, (m + math.cos(a) * 15.5 * k, m - math.sin(a) * 15.5 * k), 1.3 * k)
            a = math.radians(225 - 27 * default)     # 初期位置の目印
            pg.draw.circle(s, PANEL, (m + math.cos(a) * 15.5 * k, m - math.sin(a) * 15.5 * k), 3.4 * k)
            pg.draw.circle(s, (255, 255, 255), (m + math.cos(a) * 15.5 * k, m - math.sin(a) * 15.5 * k), 2.1 * k)
            pg.draw.circle(s, (70, 74, 88) if selected else (46, 49, 60), (m, m), 11.5 * k)
            pg.draw.circle(s, (92, 98, 116) if selected else (62, 66, 80), (m, m - k), 9.5 * k)
            a = math.radians(225 - 27 * value)
            pg.draw.line(s, TXT, (m + math.cos(a) * 3 * k, m - math.sin(a) * 3 * k),
                         (m + math.cos(a) * 10 * k, m - math.sin(a) * 10 * k), 2 * k)
            self.cache[key] = pg.transform.smoothscale(s, (36, 36))
        return self.cache[key]

    def meter(self, y, item, label, level, gain, clip):
        pg, c = self.pg, self.c
        sel = self.sel == item
        col = self.conf.color
        pg.draw.rect(c, PANEL, (4, y, 312, 17), border_radius=3)
        if sel:
            pg.draw.rect(c, col, (4, y, 312, 17), 1, border_radius=3)
        self.text(self.f_s, label, TXT if sel else DIM, 10, y + 1)
        x0, w = 36, 200
        n = 50
        lit = int(clamp((level + 60) / 60, 0, 1) * n + 0.5)
        for i in range(n):
            db = -60 + 60 * (i + 0.5) / n
            base = RED if db > -3 else YELLOW if db > -12 else GREEN
            pg.draw.rect(c, base if i < lit else (44, 47, 57), (x0 + i * w // n, y + 5, 3, 7))
        if clip:
            pg.draw.rect(c, RED, (242, y + 3, 28, 11), border_radius=2)
            self.text(self.f_xs, "CLIP", (255, 255, 255), 256, y + 1, 1)
        self.text(self.f_s, "%+.0f dB" % gain if item == IN_ITEM else "%.0f dB" % gain, TXT if sel else DIM, 311, y + 1, 2)

    def draw_tuner(self, now):
        pg, c, conf, p = self.pg, self.c, self.conf, self.pitch
        c.fill(BG)
        self.text(self.f, "TUNER", GREEN, 5, -1)
        self.status.draw(c, self.f_s, DIM, W - 5, 1, self.battery)
        name, strings = self.tr(TUNINGS[conf.tuning][0]), TUNINGS[conf.tuning][1]
        self.text(self.f_s, "%s   A=%dHz" % (name, conf.a4), TXT, W // 2 - 10, 1, 1)
        on = p.active(now)
        hit, off = p.target(strings) if on else (None, 0.0)
        ok = hit is not None and abs(off) <= IN_TUNE
        col = GREEN if ok else YELLOW if on else LINE
        # 目盛り（±50 セント）
        x0, y0, half = W // 2, 100, 140
        pg.draw.rect(c, PANEL, (x0 - half - 8, y0 - 16, 2 * half + 16, 30), border_radius=5)
        w = int(half * IN_TUNE / 50)
        pg.draw.rect(c, (24, 92, 50), (x0 - w, y0 - 13, 2 * w + 1, 24))
        for i in range(-10, 11):
            h = 9 if i % 5 == 0 else 5
            pg.draw.line(c, DIM if i % 5 == 0 else LINE, (x0 + i * half // 10, y0 - h), (x0 + i * half // 10, y0 + h - 2))
        if on:
            x = x0 + int(clamp(off, -50, 50) * half / 50)
            pg.draw.rect(c, col, (x - 2, y0 - 15, 5, 28), border_radius=2)
            big = self.f_big.render(NOTES[p.note % 12], True, col)
            c.blit(big, (x0 - big.get_width() // 2, 48 - big.get_height() // 2))
            self.text(self.f_s, "%.1f Hz" % p.freq, DIM, 54, 40, 1)
            self.text(self.f, self.tr("合いました") if ok else "%+.0f" % off, col, 266, 24, 1)
            if hit is not None and not ok:
                self.text(self.f_s, self.tr("%d弦を %s に") % (6 - hit, NOTES[strings[hit] % 12]), TXT, 266, 42, 1)
                self.text(self.f_s, self.tr("低い → 締める") if off < 0 else self.tr("高い → ゆるめる"), TXT, 266, 57, 1)
        else:
            self.text(self.f_l, self.tr("1本ずつ弾いてください"), DIM, x0, 38, 1)
        # 弦
        for i, m in enumerate(strings):
            near = i == hit
            x = 12 + i * 50
            pg.draw.rect(c, col if near else PANEL, (x, 122, 46, 25), border_radius=4)
            self.text(self.f_xs, self.tr("%d弦") % (6 - i), (30, 30, 36) if near else DIM, x + 4, 127)
            self.text(self.f, NOTES[m % 12], (16, 16, 20) if near else TXT, x + 34, 125, 1)
        if now < self.toast_until:                    # 種類を変えたら大きく知らせる
            self.box((40, 22, 240, 58))
            self.text(self.f_l, self.toast, GREEN, x0, 24, 1)
            self.text(self.f, "  ".join(NOTES[m % 12] for m in strings), TXT, x0, 54, 1)
        self.text(self.f_s, self.tr("T 戻る   Z/C 種類   F/X 基準   Space 音を%s") % (self.tr("消す") if self.tuner_sound else self.tr("出す")), DIM, x0, 154, 1)

    def draw_head(self):
        pg, c, conf = self.pg, self.c, self.conf
        col = conf.color
        pg.draw.rect(c, BG, (0, 0, W, 17))
        self.text(self.f, "AMPSIM", col, 5, -1)
        left = self.status.draw(c, self.f_s, DIM, W - 5, 1, self.battery)
        if self.eng.state == "ok":
            info = self.tr("%d倍  CPU %d%%") % (conf.os, self.eng.load)
            if self.eng.glitches:
                info += self.tr("  音切れ %d") % self.eng.glitches
            self.text(self.f_s, info, YELLOW if self.eng.glitches else DIM, min(left - 10, 230), 1, 2)

    def draw_meters(self, now):
        self.meter(114, IN_ITEM, "IN", self.show_in, self.conf.gain_in, now < self.eng.clip_until)
        self.meter(133, OUT_ITEM, "OUT", self.show_out, self.conf.gain_out, False)

    def update(self, now):
        """変わったところだけ描き、描いた行の範囲（上, 下）の一覧を返す。
        画面全体を毎回描くと、共有メモリの取り合いで音の計算が約 1.5 倍遅くなり、音切れの原因になる"""
        conf, eng, p = self.conf, self.eng, self.pitch
        tuner = self.tuner and eng.state == "ok" and not self.help
        waiting = eng.state in ("wait", "error")
        full = (conf.lang, conf.sound, tuple(conf.cur), tuple(x[0] for x in conf.sounds), self.page, self.save_menu, self.overwrite, self.naming, self.lower, self.sel, conf.gain_in, conf.gain_out, self.mute, self.help, self.reset_menu,
                eng.state, eng.error, self.row, len(eng.choices), self.toast if now < self.toast_until else "", conf.tuning, conf.a4,
                self.tuner_sound, tuner, int(now * 2) if waiting else 0)
        if tuner:
            on = p.active(now)
            full += (on, on and (p.note, round(p.cents), round(p.freq, 1)))
        head = (int(time.time()), conf.os, eng.load, eng.glitches)
        n = lambda v: int(clamp((v + 60) / 60, 0, 1) * 50 + 0.5)
        meter = (n(self.show_in), n(self.show_out), now < eng.clip_until)
        plain = not (tuner or self.help or self.reset_menu or self.save_menu or self.naming is not None or eng.state != "ok")
        rows = []
        if full != self.key_full or (not plain and head[0] != (self.key_head or (0,))[0]):
            self.draw(now)
            rows = [(0, H)]
        elif plain:
            if head != self.key_head:
                self.draw_head()
                rows.append((0, 17))
            if meter != self.key_meter:
                self.draw_meters(now)
                rows.append((114, 151))
        else:
            head = self.key_head
        self.key_full, self.key_head, self.key_meter = full, head, meter
        return rows

    def draw(self, now):
        if self.tuner and self.eng.state == "ok" and not self.help:
            self.draw_tuner(now)
            return self.c
        pg, c, conf = self.pg, self.c, self.conf
        name, col = conf.name, conf.color
        c.fill(BG)
        self.draw_head()
        # 音のボタン
        names = [x[0] if x[2] else "" for x in conf.sounds]
        font = self.f_s if sum(self.f_s.size(n)[0] for n in names) + 10 * 9 + 18 <= 312 else self.f_xs
        wide = [font.size(n)[0] + 9 for n in names]
        gap = (312 - sum(wide)) / len(names)
        x = 4.0
        for i, n in enumerate(names):
            on, x0, x1 = i == conf.sound, int(x), int(x + wide[i] + gap) - 2
            pg.draw.rect(c, conf.sounds[i][1] if on else PANEL, (x0, 17, x1 - x0, 19), border_radius=3)
            self.text(self.f_xxs, SOUND_KEYS[i], (30, 30, 36) if on else DIM, x0 + 2, 16)
            if n:
                self.text(font, n, (16, 16, 20) if on else TXT, (x0 + 6 + x1) // 2, 26 - font.get_height() // 2, 1)
            x += wide[i] + gap
        # ノブ
        pg.draw.rect(c, PANEL, (4, 40, 312, 70), border_radius=5)
        for i, item in enumerate(PAGES[self.page][:-2]):
            v, x, sel = conf.cur[item], 6 + i * 39 - (i // 4), self.sel == item
            label = self.tr(LABELS2[i]) if self.page else LABELS[i]
            self.text(self.f_xs, label, col if sel else DIM, x + 18, 41, 1)
            if item in CHOICES:
                changed = v != conf.base[item]
                pg.draw.rect(c, (46, 49, 60), (x, 62, 36, 22), border_radius=3)
                self.text(self.f_s, self.tr(CHOICES[item][v]), TXT, x + 18, 73 - self.f_s.get_height() // 2, 1)
                self.text(self.f_xs, self.tr("変更") if changed else "", DIM, x + 18, 92, 1)
            else:
                part = (lambda q: (q - 50) / 73) if item == TIME else (lambda q: q)
                c.blit(self.knob(part(v), col, sel, part(conf.base[item])), (x, 54))
                self.text(self.f, "%d" % v if item == TIME else "%.1f" % v, col if sel else TXT, x + 18, 90, 1)
            if sel:
                pg.draw.rect(c, col, (x - 1, 41, 38, 68), 1, border_radius=4)
        self.draw_meters(now)
        # 下の帯
        if now < self.toast_until:
            self.text(self.f_s, self.toast, YELLOW, W // 2, 154, 1)
        elif self.mute:
            self.text(self.f_s, self.tr("消音中（Space で解除）"), RED, W // 2, 154, 1)
        else:
            self.text(self.f_s, self.tr("Z/C 選ぶ  F/X 変える  P %dページ目  S 保存  T チューナー  H ヘルプ") % (2 - self.page), DIM, W // 2, 154, 1)

        if self.help:
            self.box((8, 6, 304, 158))
            for i, l in enumerate(HELP):
                k, _, v = self.tr(l).partition("  ")
                self.text(self.f_s, k.strip(), col, 18, 7 + i * 14)
                self.text(self.f_s, v.strip(), TXT, 112, 7 + i * 14)
            self.text(self.f_s, self.tr("H で閉じる"), DIM, 300, 145, 2)
        elif self.save_menu:
            self.box((30, 26, 260, 112))
            self.text(self.f, self.tr("%s のいまの設定を保存") % name, TXT, W // 2, 30, 1)
            for i in range(USERS):
                n, uc = conf.sounds[BUILTIN + i][0], conf.sounds[BUILTIN + i][1]
                self.text(self.f, "890"[i], uc, 70, 51 + i * 19)
                again = self.overwrite == BUILTIN + i
                self.text(self.f, self.tr("上書きするならもう一度 %s") % "890"[i] if again else n or self.tr("空き"), RED if again else TXT if n else DIM, 92, 51 + i * 19)
            self.text(self.f_s, self.tr("8・9・0 で保存先を選ぶ    Esc やめる"), DIM, W // 2, 116, 1)
        elif self.naming is not None:
            self.box((40, 38, 240, 88))
            self.text(self.f, self.tr("名前（%d文字まで）") % NAME_MAX, DIM, W // 2, 42, 1)
            self.text(self.f_l, self.naming + "_", col, W // 2, 60, 1)
            self.text(self.f_s, self.tr("Enter 決定    Backspace 消す"), TXT, W // 2, 88, 1)
            self.text(self.f_s, self.tr("Tab 大文字/小文字（いま%s）") % (self.tr("小文字") if self.lower else self.tr("大文字")), DIM, W // 2, 104, 1)
        elif self.reset_menu:
            self.box((40, 34, 240, 96))
            self.text(self.f, self.tr("初期値に戻しますか？"), TXT, W // 2, 40, 1)
            self.text(self.f, self.tr("1   %s だけ") % name, col, 92, 62)
            self.text(self.f, self.tr("2   全部の音"), TXT, 92, 81)
            self.text(self.f_s, self.tr("IN・OUT は変わりません    Esc やめる"), DIM, W // 2, 108, 1)
        elif self.eng.state == "choose":
            self.box((20, 24, 280, 124))
            self.text(self.f, self.tr("どのオーディオ機器を使いますか？"), TXT, W // 2, 28, 1)
            top = clamp(self.row - 3, 0, max(0, len(self.eng.choices) - 4))
            for i, (_, n) in enumerate(self.eng.choices[top:top + 4]):
                on, y = i + top == self.row, 48 + i * 19
                pg.draw.rect(c, col if on else PANEL, (28, y, 264, 17), border_radius=3)
                self.text(self.f_s, "%d  %s" % (i + top + 1, n[:38]), (16, 16, 20) if on else TXT, 34, y + 1)
            self.text(self.f_s, self.tr("F/X 選ぶ    Enter 決定    Esc 終了"), DIM, W // 2, 129, 1)
        elif self.eng.state in ("wait", "error"):
            self.box((26, 46, 268, 78))
            if self.eng.state == "wait":
                self.text(self.f_l, self.tr("音の準備中") + "." * (int(now * 2) % 4), TXT, 108, 58)
                self.text(self.f_s, self.tr("USB を初期化しています（10秒ほど）"), DIM, W // 2, 92, 1)
            else:
                lost = "no USB" in self.eng.error
                self.text(self.f_l, self.tr("機器が見つかりません") if lost else self.tr("音が止まりました"), RED, W // 2, 52, 1)
                self.text(self.f_s, self.tr("USB オーディオ機器をつないで Enter を押してください"), TXT, W // 2, 80, 1)
                self.text(self.f_s, self.tr("Enter やり直し    Esc 終了"), DIM, W // 2, 100, 1)
        return c

    def box(self, r):
        self.pg.draw.rect(self.c, (18, 20, 26), r, border_radius=6)
        self.pg.draw.rect(self.c, LINE, r, 1, border_radius=6)


def show(backend, surface, rows):
    """描いた行だけを画面へ送る。形式が違う画面では共通部品の方法で全体を送る"""
    if not rows:
        return
    if getattr(backend, "bpp", 0) == 16 and backend.rotate == 0 and (backend.w, backend.h) == (W, H):
        np = backend.np
        px = np.frombuffer(surface.get_buffer(), dtype=np.uint16).reshape(H, -1)
        for a, b in rows:
            backend.view[a:b, :W] = px[a:b, :W]
    else:
        backend.present(surface)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fb", default="/dev/fb0")
    ap.add_argument("--shot")
    ap.add_argument("--sound", type=int, default=2)
    ap.add_argument("--sel", type=int, default=0)
    ap.add_argument("--state", default="ok")
    ap.add_argument("--lang", choices=["ja", "en"])
    args = ap.parse_args()
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame as pg
    pg.display.init()
    pg.font.init()
    pg.display.set_mode((1, 1))

    if args.shot:
        eng = Engine()
        app = App(pg, Settings("/nonexistent"), eng)
        app.conf.sound, app.sel, app.conf.lang = args.sound, args.sel, args.lang or app.conf.lang
        if args.state.startswith("tuner"):              # 例: tuner82.0（Hz）、tuner0（無音）
            app.conf.tuning = args.sound % len(TUNINGS)
            app.toast, app.toast_until = app.tr(TUNINGS[app.conf.tuning][0]), 1e18 if args.sel else 0
            for _ in range(3):
                app.pitch.feed(float(args.state[5:]), time.monotonic(), 440)
            app.tuner, args.state = True, "ok"
        app.reset_menu = args.state == "reset"
        if args.state in ("save", "name", "page2", "users"):
            app.conf.sound = 0; app.conf.store(7, "LEAD"); app.conf.knobs[7][BOOST], app.conf.knobs[7][VOICE] = 4.0, 2
            app.conf.store(9, "SOLO-2")
            app.conf.sound = args.sound
            app.save_menu, app.page = args.state == "save", int(args.state == "page2")
            app.overwrite, app.naming, args.state = 7, "LEAD" if args.state == "name" else None, "ok"
        eng.state, eng.load, eng.error = ("ok" if args.state in ("help", "reset") else args.state), 64, "error no USB audio device"
        app.help = args.state == "help"
        eng.choices = [["S24c", "PreSonus Studio 24c"], ["M2", "MOTU M2"]]
        app.show_in, app.show_out = -8.0, -14.0
        eng.clip_until = 1e18 if args.sel == IN_ITEM else 0
        pg.image.save(app.draw(time.monotonic()), args.shot)
        return

    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {0, 1, 2})           # コア 3 は音の処理に空けておく
    subprocess.run([os.path.join(HERE, "amp"), "stop"], stdout=subprocess.DEVNULL)   # コマンド版が動いていたら交代
    from czui.backend import FBBackend
    backend = FBBackend(args.fb)
    eng = Engine()
    app = App(pg, Settings(), eng)
    try:
        show(backend, app.c, app.update(time.monotonic()))
        eng.start(app.conf.card)
        last = 0.0
        while not app.quit:
            now = time.monotonic()
            evs = backend.events()
            for name, down in evs:
                app.key(name, down, now)
            if evs or now - last >= (0.06 if app.tuner else 0.1):
                app.tick(now)
                show(backend, app.c, app.update(now))
                last = now
            elif app.held:
                app.tick(now)
            time.sleep(0.02)
    finally:
        app.conf.save(force=True)
        eng.stop()
        backend.close()


if __name__ == "__main__":
    main()
