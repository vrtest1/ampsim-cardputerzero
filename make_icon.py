"""ランチャー用アイコン 80x80:  python3 make_icon.py ampsim.png"""
import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg
pg.init()
K = 4
s = pg.Surface((80 * K, 80 * K), pg.SRCALPHA)
R = lambda c, r, rad=0: pg.draw.rect(s, c, [v * K for v in r], border_radius=rad * K)
R((30, 34, 44), (4, 4, 72, 72), 14)
R((70, 62, 54), (14, 12, 52, 47), 4)          # キャビネット
R((214, 178, 96), (17, 15, 46, 10), 2)        # 金色のパネル
for i in range(5):
    pg.draw.circle(s, (30, 26, 22), ((22 + i * 9) * K, 20 * K), 3 * K)
R((26, 24, 24), (17, 27, 46, 29), 2)          # スピーカーネット
for x in (29, 51):
    pg.draw.circle(s, (62, 60, 62), (x * K, 41.5 * K), 11 * K)
    pg.draw.circle(s, (36, 34, 36), (x * K, 41.5 * K), 8 * K)
    pg.draw.circle(s, (92, 88, 90), (x * K, 41.5 * K), 3 * K)
out = pg.transform.smoothscale(s, (80, 80))
t = pg.font.Font(None, 18).render("AMPSIM", True, (226, 230, 236))
out.blit(t, ((80 - t.get_width()) // 2, 62))
pg.image.save(out, sys.argv[1])
