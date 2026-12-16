"""Little jointed figures that act out short scenes in the profile cards.

A figure is drawn facing right with its feet at (0, 0). Every joint is a
nested <g> whose origin sits on the joint, so a CSS rotate() bends it in
place. A scene builds a timeline for each figure; render() turns the
timeline into keyframes that loop every LOOP seconds.
"""

import math

LOOP = 20.0
START = 2.2
THIGH = SHIN = 8.0
HIP = 16.0

JOINTS = ["lt", "ls", "rt", "rs", "la", "lf", "ra", "rf", "tor", "head"]


def pose(**kw):
    base = dict(lt=3, ls=-4, rt=-4, rs=-3, la=-8, lf=14, ra=8, rf=14, tor=0, head=0)
    base.update(kw)
    return base


def mirror(p, **kw):
    out = dict(p)
    for a, b in (("lt", "rt"), ("ls", "rs"), ("la", "ra"), ("lf", "rf")):
        out[a], out[b] = p[b], p[a]
    out.update(kw)
    return out


STAND = pose(m="idle")
WALK_A = pose(lt=26, ls=-6, rt=-22, rs=-34, la=-22, lf=16, ra=22, rf=24, tor=4, m="walk")
WALK_P = pose(lt=4, ls=-6, rt=-4, rs=-48, la=0, lf=16, ra=0, rf=16, tor=4, m="walk")
WALK_B = mirror(WALK_A)
WALK_Q = mirror(WALK_P)
CROUCH = pose(lt=58, ls=-100, rt=52, rs=-96, la=-38, lf=22, ra=-30, rf=22, tor=20, m="crouch")
REACH = pose(lt=58, ls=-100, rt=52, rs=-96, la=48, lf=24, ra=54, rf=24, tor=30, m="crouch")
AIR = pose(lt=18, ls=-30, rt=6, rs=-44, la=150, lf=10, ra=162, rf=10, tor=-4, m="air")
CHEER = pose(la=158, lf=6, ra=170, rf=6, tor=-3, head=-6, m="cheer")
HIGHFIVE = pose(ra=150, rf=4, la=-12, tor=5, m="highfive")
DANCE_A = pose(lt=24, ls=-40, rt=-6, rs=-6, la=140, lf=40, ra=30, rf=95, tor=-9, head=-10, m="danceA")
DANCE_B = pose(lt=-6, ls=-6, rt=24, rs=-40, la=30, lf=95, ra=140, rf=40, tor=9, head=10, m="danceB")
SIT_EDGE = pose(lt=86, ls=-82, rt=80, rs=-78, la=-40, lf=6, ra=-32, rf=6, tor=-8, y=HIP - 1, m="sitedge")
SIT_FLOOR = pose(lt=84, ls=-6, rt=78, rs=-14, la=-46, lf=4, ra=-38, rf=4, tor=-14, y=HIP - 2.2, m="sitfloor")
SLEEP = {**SIT_FLOOR, "m": "sleep"}
CARRY = dict(la=68, lf=42, ra=74, rf=40)
BALANCE = dict(la=-84, lf=-6, ra=92, rf=6, m="balance")
WAVE_UP = dict(ra=150, rf=28, m="waveup")
WAVE_DN = dict(ra=150, rf=-22, m="wavedn")


def foot_y(t, s):
    a, b = math.radians(t), math.radians(t + s)
    return THIGH * math.cos(a) + SHIN * math.cos(b)


def body_y(p):
    if "y" in p:
        return p["y"]
    return HIP - max(foot_y(p["lt"], p["ls"]), foot_y(p["rt"], p["rs"]))


class Fig:
    n = 0

    def __init__(self, x, ground, face=1, scale=1.05):
        Fig.n += 1
        self.key = f"f{Fig.n}"
        self.x0, self.ground, self.face0, self.scale = x, ground, face, scale
        self.t, self.x, self.face = 0.0, 0.0, face
        self.tr = {j: [] for j in JOINTS + ["y"]}
        self.X, self.J, self.F, self.B, self.M = [(0, 0)], [(0, 0)], [(0, face)], [(0, 0)], []
        self.cur = dict(STAND)
        self._set(0, STAND)

    # timeline primitives
    def _set(self, t, p):
        full = {**self.cur, **p}
        if "y" not in p:
            full.pop("y", None)
        for j in JOINTS:
            self.tr[j].append((t, full[j]))
        self.tr["y"].append((t, body_y(full)))
        self.M.append((t, full.get("m", "idle")))
        self.cur = full

    def hold(self):
        self._set(self.t, dict(self.cur))

    def go(self, p, dt):
        self.hold()
        self.M.append((self.t, {**self.cur, **p}.get("m", "idle")))
        self.t += dt
        self._set(self.t, p)
        return self

    # actions
    def wait(self, d):
        self.hold()
        self.t += d
        self.hold()
        return self

    def until(self, t):
        if t > self.t:
            self.wait(t - self.t)
        return self

    def turn(self, face=None):
        face = -self.face if face is None else face
        if face != self.face:
            self.hold()
            self.F += [(self.t, self.face), (self.t + .06, face)]
            self.face = face
            self.t += .06
        return self

    def walk(self, dx, speed=42.0, arms=None, wobble=False):
        self.turn(1 if dx > 0 else -1)
        d = abs(dx) / speed / self.scale
        n = max(4, round(d / .15))
        q = d / n
        seq = [WALK_A, WALK_P, WALK_B, WALK_Q]
        self.hold()
        self.M.append((self.t, (arms or {}).get("m", "walk")))
        self.X.append((self.t, self.x))
        for i in range(1, n + 1):
            p = dict(seq[i % 4])
            if arms:
                p.update(arms)
            if wobble:
                p["tor"] = 6 if i % 4 < 2 else -6
            self._set(self.t + i * q, p)
            self.X.append((self.t + i * q, self.x + dx * i / n))
        self.t += d
        self.x += dx
        rest = dict(STAND)
        if arms:
            rest.update(arms)
        self.go(rest, .2)
        return self

    def jump(self, h=12, keep=None):
        crouch, air = dict(CROUCH), dict(AIR)
        if keep:
            crouch.update(keep)
            air.update(keep)
        self.go(crouch, .16)
        t0 = self.t
        self.J.append((t0, 0))
        self._set(t0 + .12, air)
        self.J.append((t0 + .28, -h))
        self.J.append((t0 + .52, 0))
        self._set(t0 + .52, crouch)
        self.t = t0 + .52
        rest = dict(STAND)
        if keep:
            rest.update(keep)
        self.go(rest, .22)
        return self

    def wave(self, d=1.4):
        self.go({**STAND, **WAVE_UP}, .25)
        k = 0
        while d > 0:
            step = min(.24, d)
            self.go({**STAND, **(WAVE_DN if k % 2 == 0 else WAVE_UP)}, step)
            d -= step
            k += 1
        self.go(STAND, .25)
        return self

    def cheer(self, d=1.2, hops=2):
        self.go(CHEER, .22)
        for _ in range(hops):
            self.J += [(self.t, 0), (self.t + .18, -5), (self.t + .36, 0)]
            self.t += .36
            self.hold()
        self.wait(max(0, d - hops * .36))
        self.go(STAND, .25)
        return self

    def highfive(self, d=.9):
        self.go(HIGHFIVE, .28)
        hit = self.t
        self.wait(d)
        self.go(STAND, .25)
        return hit

    def dance(self, d=2.4):
        k = 0
        end = self.t + d
        while self.t + .32 <= end:
            self.J += [(self.t, 0), (self.t + .16, -3), (self.t + .32, 0)]
            self.go(DANCE_A if k % 2 == 0 else DANCE_B, .32)
            k += 1
        self.go(STAND, .25)
        return self

    def sit(self, d, edge=True, swing=True, base=None):
        base = base or (SIT_EDGE if edge else SIT_FLOOR)
        self.go(base, .45)
        end = self.t + d
        k = 0
        while self.t + .5 <= end:
            if swing and edge:
                self.go({**base, "ls": base["ls"] + (14 if k % 2 else -14), "rs": base["rs"] + (-14 if k % 2 else 14)}, .5)
            elif swing:
                self.go({**base, "head": 8 if k % 2 else -4}, .5)
            else:
                self.wait(.5)
            k += 1
        self.until(end)
        self.go(STAND, .45)
        return self

    def pick(self):
        self.go(REACH, .3)
        at = self.t
        self.B += [(at, 0), (at + .05, 1)]
        self.go({**STAND, **CARRY}, .3)
        return at

    def drop(self):
        self.go(REACH, .3)
        at = self.t
        self.B += [(at, 1), (at + .05, 0)]
        self.go(STAND, .3)
        return at

    # render
    def finish(self):
        assert self.t <= LOOP + 1e-6, (self.key, self.t)
        assert abs(self.x) < .01, (self.key, self.x)
        self.turn(self.face0)
        self.until(LOOP)
        self.X.append((LOOP, 0))
        self.J.append((LOOP, 0))
        self.F.append((LOOP, self.face0))
        self.B.append((LOOP, 0))

    def render(self, card_fill):
        self.finish()
        k = self.key

        def frames(name, pts, fn):
            seen = {}
            for t, v in sorted(pts, key=lambda p: p[0]):
                seen[round(t / LOOP * 100, 3)] = v
            if 0 not in seen:
                seen[0] = pts[0][1]
            body = "".join(f"{pct}%{{{fn(v)}}}" for pct, v in sorted(seen.items()))
            return f"@keyframes {name}{{{body}}}"

        def anim(name, timing="ease-in-out"):
            return f'style="animation:{name} {LOOP}s {timing} {START:.1f}s infinite both"'

        css = frames(f"{k}X", self.X, lambda v: f"transform:translateX({v / self.scale:.2f}px)")
        css += frames(f"{k}J", self.J, lambda v: f"transform:translateY({v:.1f}px)")
        css += frames(f"{k}F", self.F, lambda v: f"transform:scaleX({v})")
        css += frames(f"{k}B", self.B, lambda v: f"opacity:{v}")

        modes = sorted(self.M + [(LOOP, self.M[-1][1] if self.M else "idle")], key=lambda m: m[0])
        sprites = ""
        for mode in dict.fromkeys(m for _, m in modes):
            css += frames(f"{k}m{mode}", modes, lambda v, mode=mode: f"opacity:{1 if v == mode else 0}")
            sprites += f'<g {anim(f"{k}m{mode}", "step-end")}>{sprite(mode, card_fill)}</g>'

        box = (f'<g style="opacity:0;animation:{k}B {LOOP}s step-end {START:.1f}s infinite">'
               f'{px([(0, r) for r in (-1, 0, 1, 2)] + [(7, r) for r in (-1, 0, 1, 2)])}'
               f'{px([(c, r) for r in (-4, -3, -2) for c in range(0, 8)])}'
               f'{px([(3, -4), (4, -4)], card_fill, cls="")}</g>')
        g = (f'<g transform="translate({self.x0:.1f} {self.ground:.1f}) scale({self.scale})">'
             f'<g class="figin" shape-rendering="crispEdges"><g {anim(k + "X")}><g {anim(k + "J")}><g {anim(k + "F")}>'
             f'{sprites}{box}</g></g></g></g></g>')
        return g, css


# ---------- pixel critter ----------
# A bean-shaped pixel critter on a P-sized grid, feet on (0, 0), facing right.
# Columns run left to right (body in 1..6), row 0 is the antenna, row 7 the feet.

P = 4.2

BODY = [
    "....#...",
    "..####..",
    ".######.",
    ".######.",
    ".######.",
    ".######.",
    "..####..",
]
EYES = [(3, 3), (5, 3)]


def px(cells, fill=None, cls="af", dy=0):
    paint = f' fill="{fill}"' if fill else ""
    rects = "".join(f'<rect x="{(c - 4) * P:.2f}" y="{(r - 8 + dy) * P:.2f}" width="{P + .06:.2f}" height="{P + .06:.2f}"{paint}/>'
                    for c, r in cells)
    return f'<g class="{cls}">{rects}</g>' if cls else rects


def body(card_fill, dy=0):
    cells = [(c, r) for r, row in enumerate(BODY) for c, ch in enumerate(row) if ch == "#" and (c, r) not in EYES]
    return (px(cells, dy=dy) + px(EYES, card_fill, cls="", dy=dy) +
            f'<g class="blinkpx">{px(EYES, dy=dy)}</g>')


def flip(a, b):
    """Two frames that swap every 0.18s."""
    return f'<g class="pxa">{a}</g><g class="pxb">{b}</g>'


def legs(*cols, row=7):
    return px([(c, row) for c in cols])


def sprite(mode, card_fill):
    b = body(card_fill)
    if mode == "walk":
        return b + flip(legs(1, 4), legs(3, 6))
    if mode == "balance":
        return b + px([(0, 4), (-1, 4), (7, 4), (8, 4)]) + flip(legs(1, 4), legs(3, 6))
    if mode == "crouch":
        return f'<g transform="scale(1.14 .8)">{b}{legs(1, 2, 5, 6)}</g>'
    if mode == "air":
        return f'<g transform="scale(.9 1.12)">{b}{legs(2, 5)}{px([(0, 2), (0, 3), (7, 2), (7, 3)])}</g>'
    if mode == "cheer":
        return b + legs(2, 5) + flip(px([(0, 3), (0, 2), (7, 3), (7, 2)]), px([(0, 2), (0, 1), (7, 2), (7, 1)]))
    if mode == "waveup":
        return b + legs(2, 5) + px([(7, 3), (7, 2), (7, 1)])
    if mode == "wavedn":
        return b + legs(2, 5) + px([(7, 4), (8, 3)])
    if mode == "highfive":
        return b + legs(2, 5) + px([(7, 3), (8, 2), (8, 1)])
    if mode == "danceA":
        return f'<g transform="translate({-P / 2:.2f} 0)">{b}{legs(1, 5)}{px([(0, 3), (0, 2), (7, 4), (8, 4)])}</g>'
    if mode == "danceB":
        return f'<g transform="translate({P / 2:.2f} 0)">{b}{legs(2, 6)}{px([(7, 3), (7, 2), (0, 4), (-1, 4)])}</g>'
    if mode == "sitfloor":
        return body(card_fill, dy=1) + legs(7, 8)
    if mode == "sleep":
        cells = [(c, r) for r, row in enumerate(BODY) for c, ch in enumerate(row) if ch == "#"]
        return px(cells, dy=1) + px([(2, 4), (3, 4), (5, 4), (6, 4)], card_fill, cls="", dy=1) + legs(7, 8)
    if mode == "sitedge":
        return body(card_fill, dy=1) + flip(legs(2, 5, row=8), legs(3, 4, row=8))
    return b + legs(2, 5)


class Prop:
    """A box or spark placed in card coordinates, shown on the scene timeline."""
    n = 0

    def __init__(self, kind, x, y, frames, scale=1.05):
        Prop.n += 1
        self.key = f"q{Prop.n}"
        self.kind, self.x, self.y, self.frames, self.scale = kind, x, y, frames, scale

    def render(self, card_fill):
        k = self.key
        body = "".join(f"{round(t / LOOP * 100, 3)}%{{{css}}}" for t, css in sorted(self.frames, key=lambda f: f[0]))
        css = f"@keyframes {k}{{{body}}}"
        style = f'style="opacity:0;animation:{k} {LOOP}s ease-in-out {START:.1f}s infinite"'
        if self.kind == "box":
            shape = (px([(c, r) for r in (5, 6, 7) for c in range(2, 6)]) +
                     px([(3, 5), (4, 5)], card_fill, cls=""))
            shape = f'<g transform="translate(0 {P:.2f})">{shape}</g>'
        elif self.kind == "z":
            shape = '<g class="af">' + "".join(
                f'<rect x="{x * 2.6 - 5.2:.1f}" y="{y * 2.6 - 5.2:.1f}" width="2.7" height="2.7"/>'
                for x, y in [(0, 0), (1, 0), (2, 0), (3, 0), (2, 1), (1, 2), (0, 3), (1, 3), (2, 3), (3, 3)]) + "</g>"
        else:
            shape = '<g class="af">' + "".join(
                f'<rect x="{x - 1.2:.1f}" y="{y - 1.2:.1f}" width="2.4" height="2.4"/>'
                for x, y in [(0, -6), (0, 6), (-6, 0), (6, 0), (-4, -4), (4, -4), (-4, 4), (4, 4)]) + "</g>"
        g = (f'<g transform="translate({self.x:.1f} {self.y:.1f}) scale({self.scale})" shape-rendering="crispEdges">'
             f'<g {style}>{shape}</g></g>')
        return g, css


def spark(x, y, t, scale=1.05):
    return Prop("spark", x, y, [
        (0, "opacity:0;transform:scale(.2)"), (t - .01, "opacity:0;transform:scale(.2)"),
        (t + .12, "opacity:1;transform:scale(1)"), (t + .5, "opacity:0;transform:scale(1.5)"),
        (LOOP, "opacity:0;transform:scale(.2)")], scale)


def box_until(x, y, t_show, t_hide, scale=1.05):
    return Prop("box", x, y, [
        (0, "opacity:0;transform:translateY(-6px)"), (t_show, "opacity:0;transform:translateY(-6px)"),
        (t_show + .35, "opacity:1;transform:translateY(0)"), (t_hide, "opacity:1;transform:translateY(0)"),
        (t_hide + .05, "opacity:0;transform:translateY(0)"), (LOOP, "opacity:0;transform:translateY(0)")], scale)


def box_ship(x, y, t_land, scale=1.05):
    return Prop("box", x, y, [
        (0, "opacity:0;transform:translateY(0)"), (t_land - .01, "opacity:0;transform:translateY(0)"),
        (t_land, "opacity:1;transform:translateY(0)"), (t_land + .9, "opacity:1;transform:translateY(0)"),
        (t_land + 2.2, "opacity:0;transform:translateY(-26px)"), (LOOP, "opacity:0;transform:translateY(-26px)")], scale)


def box_stay(x, y, t_land, t_end, scale=1.05):
    return Prop("box", x, y, [
        (0, "opacity:0;transform:translateY(0)"), (t_land - .01, "opacity:0;transform:translateY(0)"),
        (t_land, "opacity:1;transform:translateY(0)"), (t_end, "opacity:1;transform:translateY(0)"),
        (t_end + .6, "opacity:0;transform:translateY(-18px)"), (LOOP, "opacity:0;transform:translateY(-18px)")], scale)


def snore(x, y, t, scale=1.05):
    return Prop("z", x, y, [
        (0, "opacity:0;transform:translate(0,0) scale(.6)"), (t, "opacity:0;transform:translate(0,0) scale(.6)"),
        (t + .4, "opacity:1;transform:translate(4px,-8px) scale(1)"),
        (t + 1.6, "opacity:0;transform:translate(10px,-22px) scale(1.2)"), (LOOP, "opacity:0;transform:translate(10px,-22px) scale(1.2)")], scale)


# ---------- scenes ----------
# Each returns (figures, props). x and ground are card coordinates.

def scene_deploy(lo, hi, ground, s=1.05, sitter=None, box_dy=0):
    """Carry a box from lo to hi, put it down, it ships, cheer, walk back."""
    f = Fig(lo, ground, scale=s)
    f.wait(.8)
    picked = f.pick()
    f.walk(hi - lo, arms=CARRY, speed=36)
    dropped = f.drop()
    f.cheer(1.0)
    f.walk(lo - hi, speed=46)
    f.turn(1)
    props = [box_until(lo + 30 * s, ground + box_dy, 0.0, picked, s), box_ship(hi + 30 * s, ground + box_dy, dropped, s)]
    return [f], props, {"picked": picked, "dropped": dropped}


def scene_highfive(lo, hi, ground, s=1.05):
    a, b = Fig(lo, ground, 1, s), Fig(hi, ground, -1, s)
    meet = (hi - lo - 40 * s) / 2
    for f in (a, b):
        f.wait(1.0)
    a.walk(meet)
    b.walk(-meet)
    t = max(a.t, b.t)
    a.until(t)
    b.until(t)
    hit = a.highfive()
    b.highfive()
    for f in (a, b):
        f.jump(10)
        f.dance(2.6)
        f.wait(.4)
    a.walk(-meet, speed=46)
    b.walk(meet, speed=46)
    a.turn(1)
    b.turn(-1)
    mid = lo + (hi - lo) / 2
    return [a, b], [spark(mid, ground - 42 * s, hit, s)], {}


def scene_chill(lo, hi, ground, s=1.05):
    """Sits on the floor, stretches, looks around, sits back down."""
    f = Fig((lo + hi) / 2, ground, scale=s)
    f.sit(6.0, edge=False)
    f.go(CHEER, .4).wait(.8)
    f.go(STAND, .35)
    f.turn().wait(.7).turn().wait(.5)
    f.sit(max(0, LOOP - f.t - 1.0), edge=False)
    return [f], [], {}


def scene_dancer(lo, hi, ground, s=1.05):
    f = Fig((lo + hi) / 2, ground, scale=s)
    f.wait(.6)
    f.dance(2.6)
    f.turn().wait(.3).turn().wait(.3)
    f.jump(13)
    f.walk((hi - lo) / 2 - 6)
    f.wave(1.2)
    f.walk(-((hi - lo) / 2 - 6))
    f.turn(1)
    f.dance(1.9)
    f.cheer(.9)
    return [f], [], {}


def scene_explore(lo, hi, ground, s=1.05):
    f = Fig(lo, ground, scale=s)
    f.wait(.5)
    f.walk((hi - lo) * .55)
    f.turn().wait(.5).turn().wait(.4)
    f.walk((hi - lo) * .45)
    f.jump(12)
    f.jump(9)
    f.wave(1.0)
    f.walk(-(hi - lo))
    f.turn(1)
    f.cheer(.8)
    return [f], [], {}


def scene_card_deploy(lo, hi, ground, s=1.05):
    """Carries a box across the card, drops it and it ships."""
    return scene_deploy(lo, hi - 34 * s, ground, s, box_dy=-P * s)


def scene_chase(lo, hi, ground, s=1.05):
    """One runs ahead, the other chases, then they swap and race back."""
    gap = 34 * s
    d = hi - lo - gap
    a, b = Fig(lo, ground, 1, s), Fig(lo + gap, ground, 1, s)
    b.wait(.6).walk(d, speed=64)
    a.wait(1.1).walk(d, speed=64)
    t = max(a.t, b.t)
    a.until(t)
    b.until(t)
    b.jump(12)
    a.jump(12)
    a.cheer(.8)
    b.wave(.9)
    a.turn(-1).wait(.4)
    a.walk(-d, speed=64)
    b.wait(.9).walk(-d, speed=64)
    a.jump(9)
    b.jump(9)
    return [a, b], [], {}


def scene_builder(lo, hi, ground, s=1.05):
    """Stacks two boxes, cheers, then they get shipped."""
    f = Fig(lo, ground, scale=s)
    d = hi - lo - 60 * s
    drop_x = lo + d + 30 * s
    props = []
    for k in range(2):
        f.wait(.4)
        picked = f.pick()
        props.append(box_until(lo + 30 * s, ground - P * s, 0.0 if k == 0 else picked - 2.5, picked, s))
        f.walk(d, arms=CARRY, speed=40)
        dropped = f.drop()
        props.append((drop_x, ground - P * s - k * 3 * P * s, dropped))
        f.walk(-d, speed=48)
    f.turn(1).cheer(1.0)
    end = f.t + .4
    out = [p for p in props if isinstance(p, Prop)]
    out += [box_stay(x, y, t, end, s) for x, y, t in [p for p in props if not isinstance(p, Prop)]]
    return [f], out, {}


def scene_nap(lo, hi, ground, s=1.05):
    """Naps with z's floating up, wakes, stretches, strolls, naps again."""
    x = (lo + hi) / 2
    f = Fig(x, ground, scale=s)
    f.sit(7.0, edge=False, swing=False, base=SLEEP)
    zs = [snore(x + 16 * s, ground - 30 * s, t, s) for t in (1.0, 2.6, 4.2, 5.8)]
    f.go(CHEER, .4).wait(1.0)
    f.go(STAND, .3)
    f.walk((hi - lo) / 2 - 10, speed=40)
    f.jump(10)
    f.walk(-((hi - lo) / 2 - 10), speed=40)
    f.turn(1)
    t0 = f.t
    f.sit(max(0, LOOP - f.t - 1.0), edge=False, swing=False, base=SLEEP)
    zs += [snore(x + 16 * s, ground - 30 * s, t, s) for t in (t0 + 1.0, t0 + 2.6) if t + 1.6 < LOOP]
    return [f], zs, {}


def scene_edge_sitter(x, ground, s=1.05, wave_at=None, roam=60):
    f = Fig(x, ground, scale=s)
    f.sit(4.5, edge=True)
    if wave_at:
        f.until(wave_at)
    f.wave(1.4)
    if roam:
        f.walk(roam)
        f.jump(9)
        f.walk(-roam)
        f.turn(1)
    else:
        f.cheer(1.2)
    f.sit(max(0, LOOP - f.t - .95), edge=True)
    return [f], [], {}


def scene_tightrope(lo, hi, ground, s=1.05):
    f = Fig(lo, ground, scale=s)
    f.wait(.8)
    f.walk(hi - lo, speed=36, arms=BALANCE, wobble=True)
    f.go({**STAND, **BALANCE, "tor": 10}, .3).go({**STAND, **BALANCE, "tor": -10}, .4)
    f.go({**STAND, **BALANCE}, .3)
    f.cheer(1.0)
    f.walk(lo - hi, speed=36, arms=BALANCE, wobble=True)
    f.turn(1)
    return [f], [], {}


SCENES = {
    "deploy": scene_deploy,
    "highfive": scene_highfive,
    "chill": scene_chill,
    "dancer": scene_dancer,
    "explore": scene_explore,
    "deploy_card": scene_card_deploy,
    "chase": scene_chase,
    "builder": scene_builder,
    "nap": scene_nap,
}


def render_all(figs, props, card_fill):
    body, css = "", ""
    for p in props:
        g, c = p.render(card_fill)
        body += g
        css += c
    for f in figs:
        g, c = f.render(card_fill)
        body += g
        css += c
    css += (".figin{opacity:0;animation:pop .6s ease-out 1.4s forwards}"
            ".pxa{animation:pxa .36s step-end infinite}.pxb{animation:pxa .36s step-end -.18s infinite}"
            "@keyframes pxa{0%{opacity:1}50%{opacity:0}}"
            ".blinkpx{opacity:0;animation:blinkpx 4.2s step-end infinite}"
            "@keyframes blinkpx{0%{opacity:0}94%{opacity:1}97%{opacity:0}}")
    return body, css
