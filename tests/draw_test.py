"""部分描画の結果が、毎回全体を描いた場合と 1 画素も違わないことを確かめ、描く時間も比べる"""
import os, sys, time, random
os.environ["SDL_VIDEODRIVER"] = "dummy"
for d in (os.path.dirname(os.path.abspath(__file__)) + "/..", os.path.expanduser("~/ampsim")): sys.path.insert(0, d)
if len(sys.argv) > 1: sys.path.insert(0, sys.argv[1])
import ampmain as A, pygame as pg
pg.display.init(); pg.font.init(); pg.display.set_mode((1, 1)); random.seed(4)
def mk(): e = A.Engine(); e.state, e.count, e.send = "ok", 1, lambda x: None; a = A.App(pg, A.Settings("/tmp/none/x"), e); a.conf.save = lambda *k, **q: None; return a
a, b = mk(), mk(); real = time.time; now = 100.0; wall = [1.7e9]; A.time.time = lambda: wall[0]
a.battery.read = b.battery.read = lambda: (87, False)
import datetime
class DT(datetime.datetime):
    @classmethod
    def now(cls, tz=None): return datetime.datetime.fromtimestamp(wall[0])
a.status.datetime.datetime = DT; a.status.time.time = lambda: wall[0]; a.status.time.monotonic = lambda: wall[0]
keys = ["l", "1", "3", "5", "7", "f", "x", "z", "c", "space", "h", "h", "t", "t", "r", "escape", "volumeup", "o", "backspace", "p", "p", "s", "8", "0", "n", "return", "escape"]; part = tot = 0
for i in range(900):
    now += 0.1; wall[0] += 0.1
    if random.random() < 0.15:
        k = random.choice(keys)
        for q in (a, b): q.key(k, True, now); q.key(k, False, now); q.quit = False; q.esc_at = -9
    li, lo, cl, f = random.uniform(-70, 0), random.uniform(-70, 0), random.random() < .03, random.choice([0, 82.4, 110, 146])
    for q in (a, b):
        q.eng.level_in, q.eng.level_out, q.eng.load = li, lo, 60 + i // 40
        if cl: q.eng.clip_until = now + 1.5
        if q.tuner: q.pitch.feed(f, now)
        q.tick(now)
    rows = a.update(now); b.draw(now); tot += 1; part += rows != [(0, A.H)]
    # ヘルプなどを重ねている間は、裏のメーターを毎回は更新しない（1 秒ごと）ので比べない
    if (a.help or a.reset_menu or a.save_menu or a.naming is not None) and rows != [(0, A.H)]: over = globals().get('over', 0) + 1; continue
    assert bytes(a.c.get_buffer()) == bytes(b.c.get_buffer()), ("differs at", i, rows)
print("PASS identical frames", tot, "partial", part, "overlay skipped", over)
A.time.time = real
