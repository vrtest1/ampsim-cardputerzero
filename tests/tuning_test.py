"""音名とずれの判定、チューナー・初期化のキー操作を、音の処理なしで試す（Mac でよい）"""
import os, sys
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["LC_ALL"] = "ja_JP.UTF-8"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ampmain as A, pygame as pg
hz = lambda m, c=0: 440 * 2 ** ((m - 69 + c / 100) / 12)
for name, st in A.TUNINGS:                       # 全チューニングの全弦を ±20 セントで
    t, now = A.Tuning(), 0.0
    for m in st:
        for c in (-20, 0, 20):
            now += 0.08; [t.feed(hz(m, c), now + i * 0.08) for i in range(6)]; now += 0.5
            assert t.active(now) and t.note == m and abs(t.cents - c) < 0.01, (name, m, c, t.note, t.cents)
t = A.Tuning(); t.feed(110, 0); assert not t.active(0); t.feed(110, .08); assert t.active(.08); t.feed(0, 1.0); assert t.active(1.0) and not t.active(1.4)
t.feed(0, 2); assert t.note is None
t = A.Tuning(); [t.feed(f, i * .08) for i, f in enumerate([110, 110, 220, 110, 110])]; assert t.note == 45     # 1 回だけの飛びは無視
t = A.Tuning(); [t.feed(432, i * .08, 432) for i in range(3)]; assert t.note == 69 and abs(t.cents) < .01
class Eng(A.Engine):
    def __init__(s): super().__init__(); s.log = []; s.state = "ok"; s.count = 1
    def send(s, x): s.log.append(x)
pg.display.init(); pg.font.init(); pg.display.set_mode((1, 1))
e = Eng(); a = A.App(pg, A.Settings("/tmp/none/x.json"), e); a.conf.save = lambda *k, **q: None
tap = lambda *k: [(a.key(x, True, 5.0), a.key(x, False, 5.0), a.draw(5.0)) for x in k]
tap("t"); assert a.tuner and e.log[-2:] == ["tuner 1", "mute 1"]
tap("space"); assert e.log[-1] == "mute 0"; tap("c"); assert a.conf.tuning == 1; tap("x"); assert a.conf.a4 == 439
v = a.conf.gain_out; tap("volumeup"); assert a.conf.gain_out == v + 1
tap("escape"); assert not a.tuner and not a.quit and e.log[-2:] == ["tuner 0", "mute 0"]
tap("space", "t", "t"); assert e.log[-1] == "mute 1"; tap("space")          # 元の消音状態に戻る
for s in range(7): tap(str(s + 1), "f")
tap("r", "1"); assert a.conf.knobs[6] == A.SOUNDS[6][2] and a.conf.knobs[0] != A.SOUNDS[0][2] and not a.reset_menu
tap("r", "escape"); assert a.conf.knobs[0] != A.SOUNDS[0][2] and not a.quit
tap("r", "2"); assert all(k == s[2] for k, s in zip(a.conf.knobs, A.SOUNDS)); assert a.conf.sound == 6
a.conf.knobs[0][0] = 9; assert A.SOUNDS[0][2][0] == 4.0
half = A.TUNINGS[1][1]
def near(m, c=0, st=half): t = A.Tuning(); [t.feed(hz(m, c), i * .08) for i in range(4)]; return t.target(st)
i, off = near(40); assert i == 0 and abs(off - 100) < .01          # 半音下げで E を弾いたら「高い」
i, off = near(39, 2); assert i == 0 and abs(off - 2) < .01
i, off = near(64); assert i == 5 and abs(off - 100) < .01
i, off = near(38, 0, A.TUNINGS[3][1]); assert i == 0 and abs(off) < .01
names = lambda i: " ".join(A.NOTES[m % 12] for m in A.TUNINGS[i][1])
assert names(4) == "C G C F A D" and names(5) == "B F# B E G# C#", (names(4), names(5))
assert near(72)[0] is None
# --- ユーザー音色
import json, tempfile
tap("8"); assert a.conf.sound == 7 and a.conf.name == "BLUES" and a.conf.cur == A.USER_SOUNDS[0][2] and "echo 1.5 120 1.0" in e.log and "boost 3.0 1" in e.log
tap("6", "p"); assert a.page == 1 and a.sel in A.PAGES[1]
a.sel = A.VOICE; tap("f"); assert a.conf.cur[A.VOICE] == 0 and a.held is None; tap("x"); assert a.conf.cur[A.VOICE] == 4
a.sel = A.TIME; tap("f"); assert a.conf.cur[A.TIME] == 310 and e.log[-1] == "echo 4.0 310 4.0"
a.sel = A.BOOST; tap("f", "f"); assert e.log[-1] == "boost 1.0 1"; a.sel = A.BAND; tap("f"); assert e.log[-1] == "boost 1.0 2"
a.sel = A.CAB; tap("f"); assert e.log[-1] == "cab 0"; van = list(a.conf.cur)
tap("s", "8", "8"); assert a.conf.sound == 7 and a.naming == "BLUES" and a.conf.cur == van
tap(*["backspace"] * 5); tap("s", "o", "l", "o", "tab", "h", "r", "t"); assert a.naming == "SOLOhr"; tap("backspace", "return"); assert a.conf.name == "SOLOh" and a.naming is None
tap("r", "1"); assert a.conf.cur == van; a.sel = A.BOOST; tap("f"); assert a.conf.cur != van; tap("backspace"); assert a.conf.cur == van
tap("1", "s", "8"); assert a.save_menu and a.overwrite == 7 and a.conf.knobs[7] == van; tap("escape"); assert not a.save_menu and a.conf.knobs[7] == van     # 1 回では上書きしない
tap("n"); assert a.naming is None; tap("8", "n", "escape"); assert a.conf.name == "SOLOh"
tap("s", "0", "0"); tap("return"); assert a.conf.sound == 9; tap("tab"); assert a.conf.sound == 0; tap("9"); assert a.conf.sound == 8 and a.conf.name == "ROCK"
f = os.path.join(tempfile.mkdtemp(), "c.json"); a.conf.path = f; a.conf.dirty_at = 0; tap("8"); A.Settings.save(a.conf, True); b = A.Settings(f)
assert b.sound == 7 and b.knobs == a.conf.knobs and b.sounds == a.conf.sounds
json.dump({"sound": 5, "out": -12, "knobs": {"Van": [1, 2, 3, 4, 5, 6, 7, 8]}}, open(f, "w")); b = A.Settings(f)      # 前の版の設定
assert b.sound == 5 and b.cur == [1, 2, 3, 4, 5, 6, 7, 8] + A.SOUNDS[5][2][8:] and b.gain_out == -12
json.dump({"sound": 7, "user": [None, {"name": "MINE", "base": van, "now": van}, None]}, open(f, "w")); b = A.Settings(f)      # 空きだけに入り、保存済みは残る
assert [x[0] for x in b.sounds[7:]] == ["BLUES", "MINE", "LEAD"] and b.knobs[8] == van and b.sound == 7
old = {s[0]: list(s[2]) for s in A.SOUNDS}; old["JIMI"][6] = 2.0; old["RB"][6] = 2.0; old["RB"][0] = 6.0      # JIMI は未変更、RB は GAIN を変えた人
json.dump({"knobs": old}, open(f, "w")); b = A.Settings(f); assert b.knobs[4] == A.SOUNDS[4][2] and b.knobs[4][6] == 3.0 and b.knobs[6][6] == 2.0 and b.knobs[6][0] == 6.0
# --- 言語
import ast, re
src = open(A.__file__, encoding="utf-8").read(); tree = ast.parse(src); jp = re.compile("[ぁ-んァ-ヶ一-龥]")
docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
used = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and jp.search(n.value)}
assert not used - set(A.EN) - {"日本語", "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"}, used - set(A.EN)
fmt = lambda s: re.findall("%[+.0-9]*[a-z%]", s)
for k, v in A.EN.items(): assert fmt(k) == fmt(v), (k, v)
for env, want in (("ja_JP.UTF-8", "ja"), ("en_US.UTF-8", "en"), ("C", "en")):
    os.environ["LC_ALL"] = env; assert A.Settings("/tmp/none/x").lang == want       # 新しく入れた人
os.environ["LC_ALL"] = "en_US.UTF-8"; json.dump({"sound": 5}, open(f, "w")); assert A.Settings(f).lang == "ja"      # 前の版から使っている人
a.conf.sound = 7; a.conf.lang = "ja"; tap("l"); assert a.conf.lang == "en"; a.conf.path = f; A.Settings.save(a.conf, True); assert A.Settings(f).lang == "en"
tap("n", "l"); assert a.conf.lang == "en" and a.naming.endswith("l"); tap("escape")      # 名前の入力中は文字
seen, wide = set(), []; raw = A.App.text
def text(self, font, s, col, x, y, align=0):
    w = font.size(s)[0]; left = x - w * align // 2
    if self.conf.lang == "en" and s != "日本語 / English": seen.add(s)
    if left < 0 or left + w > A.W: wide.append((self.conf.lang, s, left, left + w))
    return raw(self, font, s, col, x, y, align)
A.App.text = text
for lang in ("ja", "en"):                        # 全部の画面を両方の言語で描き、はみ出しと訳し忘れを見る
    b = A.App(pg, A.Settings("/tmp/none/x"), Eng()); b.conf.lang = lang; b.conf.save = lambda *k, **q: None; d = lambda: b.draw(5.0)
    hit = lambda *k: [(b.key(x, True, 5.0), b.key(x, False, 5.0), d()) for x in k]
    b.eng.glitches = 12; b.eng.name = "PreSonus Studio 24c"; d()
    hit("p", "f", "f", "h", "h", "8", "s", "8", "8", "tab", "tab", "return", "r", "2", "r", "1", "n", "escape", "1", "n", "d", "o", "space", "backspace", "escape")
    for item in A.CHOICES:
        b.page, b.sel = 1, item
        for _ in range(5): hit("f")
    hit("t")
    for i in range(6):
        for c in (-60, 0, 60):
            b.pitch = A.Tuning(); [b.pitch.feed(hz(A.TUNINGS[b.conf.tuning][1][2], c), 5.0, 440) for _ in range(4)]; b.toast_until = 0; d()
        hit("space", "c")
    hit("t")
    for st, err in (("wait", ""), ("error", "error no USB audio device"), ("error", "ampd stopped"), ("choose", "")):
        b.eng.state, b.eng.error, b.eng.choices = st, err, [["S24c", "PreSonus Studio 24c"], ["M2", "MOTU M2"]]; d()
assert not wide, wide; assert not [x for x in seen if jp.search(x)], [x for x in seen if jp.search(x)]
print("strings", len(A.EN), "drawn in English", len(seen)); print("ALL PASS")
