"""実機での通し試験。キーを模擬し、画面には描かない。設定は一時ファイルを使う"""
import os, sys, time, subprocess, threading
sys.path.insert(0, os.path.expanduser("~/ampsim"))
os.environ["SDL_VIDEODRIVER"] = "dummy"
import ampmain
ampmain.CONF = "/tmp/ampsim-test.json"
ampmain.Settings.__init__.__defaults__ = (ampmain.CONF,)
import czui.backend as B
apps, q, marks = [], [], []
class Fake:
    def __init__(self, fb): pass
    def present(self, s): marks.append(time.monotonic())
    def events(self):
        out = q[:]; del q[:]; return out
    def close(self): pass
B.FBBackend = Fake
o = ampmain.App.__init__
def init(self, *a): o(self, *a); apps.append(self)
ampmain.App.__init__ = init
fails = []
def check(n, ok, info=""): print("PASS" if ok else "FAIL", n, info, flush=True); ok or fails.append(n)
def tap(*k, hold=0.05):
    for x in k: q.append((x, True)); time.sleep(hold); q.append((x, False)); time.sleep(0.06)
def wait(st, t):
    e = time.monotonic() + t
    while time.monotonic() < e and apps[0].eng.state != st: time.sleep(0.05)
    return apps[0].eng.state == st
def drive():
    try:
        while not apps: time.sleep(0.05)
        a = apps[0]; c = a.conf; t = time.monotonic()
        check("start", wait("ok", 25), "%.1fs" % (time.monotonic() - t))
        check("auto device", a.eng.count == 1 and "24c" in a.eng.name, a.eng.name); tap("d"); check("d with one device", a.toast.startswith(("使用中", "Using")) and a.eng.state == "ok"); tap("volumedown", hold=2.0); check("hold repeats", c.gain_out < -30, c.gain_out)
        for i in range(10): tap("1234567890"[i]); time.sleep(1.1); print(" ", a.conf.sounds[i][0], "cpu", a.eng.load, "glitch", a.eng.glitches, flush=True)
        tap("3", "x", "x"); check("knob down", c.knobs[2][0] == 7.5, c.knobs[2][0])
        tap("backspace"); check("reset", c.knobs[2] == ampmain.SOUNDS[2][2])
        tap("space"); time.sleep(0.5); check("mute", a.mute and a.eng.level_out < -100, a.eng.level_out); tap("space"); time.sleep(0.4); print("  unmuted", a.eng.level_out)
        seen = []; f = a.eng.on_pitch; a.eng.on_pitch = lambda v: (seen.append(v), f(v))
        tap("t"); time.sleep(2); check("tuner runs", len(seen) > 12 and a.tuner, len(seen)); check("tuner mutes", a.eng.level_out < -100, a.eng.level_out)
        k = a.conf.tuning; tap("c"); check("tuning key", a.conf.tuning == (k + 1) % len(ampmain.TUNINGS)); tap("t"); n0 = len(seen); time.sleep(.5); check("tuner stops", len(seen) - n0 <= 1)
        tap("6", "p"); a.sel = ampmain.BOOST; tap("f", hold=1.2); a.sel = ampmain.TIME; tap("f"); time.sleep(1.2); check("boost + echo load", a.eng.load < 85, a.eng.load)
        tap("s", "8", "8", "return"); check("saved to 8", a.conf.sound == 7 and a.eng.state == "ok"); tap("p", "3", "backspace")
        g = c.lang; tap("l"); check("language", c.lang != g and a.toast in ("English", "日本語")); tap("l")
        tap("o"); time.sleep(2); check("os 4", c.os == 4 and a.eng.load < 60, a.eng.load); tap("o"); time.sleep(1)
        n = len(marks); time.sleep(2); print("  fps", (len(marks) - n) / 2, "glitches", a.eng.glitches, flush=True)
        subprocess.run(["pkill", "-9", "-x", "ampd"]); check("crash seen", wait("error", 5), a.eng.error)
        tap("return"); time.sleep(0.2); check("restart", wait("ok", 25)); time.sleep(4); check("sound back", a.eng.glitches == 0, a.eng.glitches); check("load", a.eng.load > 0, a.eng.load)
        tap("escape", "escape")
    except Exception as e: check("exception " + repr(e), False); os._exit(2)
threading.Thread(target=drive, daemon=True).start()
sys.argv = ["ampmain.py"]; ampmain.main()
check("ampd gone", subprocess.run(["pgrep", "-x", "ampd"], stdout=subprocess.DEVNULL).returncode == 1)
print("governor", open("/sys/devices/system/cpu/cpufreq/policy0/scaling_governor").read().strip())
os.remove(ampmain.CONF); print("FAILED" if fails else "ALL PASS", fails)
