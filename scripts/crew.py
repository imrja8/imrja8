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


STAND = pose()
WALK_A = pose(lt=26, ls=-6, rt=-22, rs=-34, la=-22, lf=16, ra=22, rf=24, tor=4)
WALK_P = pose(lt=4, ls=-6, rt=-4, rs=-48, la=0, lf=16, ra=0, rf=16, tor=4)
WALK_B = mirror(WALK_A)
WALK_Q = mirror(WALK_P)
CROUCH = pose(lt=58, ls=-100, rt=52, rs=-96, la=-38, lf=22, ra=-30, rf=22, tor=20)
REACH = pose(lt=58, ls=-100, rt=52, rs=-96, la=48, lf=24, ra=54, rf=24, tor=30)
AIR = pose(lt=18, ls=-30, rt=6, rs=-44, la=150, lf=10, ra=162, rf=10, tor=-4)
CHEER = pose(la=158, lf=6, ra=170, rf=6, tor=-3, head=-6)
HIGHFIVE = pose(ra=150, rf=4, la=-12, tor=5)
DANCE_A = pose(lt=24, ls=-40, rt=-6, rs=-6, la=140, lf=40, ra=30, rf=95, tor=-9, head=-10)
DANCE_B = pose(lt=-6, ls=-6, rt=24, rs=-40, la=30, lf=95, ra=140, rf=40, tor=9, head=10)
SIT_EDGE = pose(lt=86, ls=-82, rt=80, rs=-78, la=-40, lf=6, ra=-32, rf=6, tor=-8, y=HIP - 1)
SIT_FLOOR = pose(lt=84, ls=-6, rt=78, rs=-14, la=-46, lf=4, ra=-38, rf=4, tor=-14, y=HIP - 2.2)
CARRY = dict(la=68, lf=42, ra=74, rf=40)
BALANCE = dict(la=-84, lf=-6, ra=92, rf=6)
WAVE_UP = dict(ra=150, rf=28)
WAVE_DN = dict(ra=150, rf=-22)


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
        self.X, self.J, self.F, self.B = [(0, 0)], [(0, 0)], [(0, face)], [(0, 0)]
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
        self.cur = full

    def hold(self):
        self._set(self.t, dict(self.cur))

    def go(self, p, dt):
        self.hold()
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

    def sit(self, d, edge=True, swing=True):
        base = SIT_EDGE if edge else SIT_FLOOR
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
        css = ""

        def frames(name, pts, fn):
            seen = {}
            for t, v in sorted(pts, key=lambda p: p[0]):
                seen[round(t / LOOP * 100, 3)] = v
            if 0 not in seen:
                seen[0] = pts[0][1]
            body = "".join(f"{pct}%{{{fn(v)}}}" for pct, v in sorted(seen.items()))
            return f"@keyframes {name}{{{body}}}"

        def anim(name):
            return f'style="animation:{name} {LOOP}s ease-in-out {START:.1f}s infinite"'

        rot = {j: (lambda v, j=j: f"transform:rotate({-v if j[0] in 'lr' else v:.1f}deg)") for j in JOINTS}
        for j in JOINTS:
            css += frames(f"{k}{j}", self.tr[j], rot[j])
        css += frames(f"{k}y", self.tr["y"], lambda v: f"transform:translateY({v:.2f}px)")
        css += frames(f"{k}X", self.X, lambda v: f"transform:translateX({v / self.scale:.2f}px)")
        css += frames(f"{k}J", self.J, lambda v: f"transform:translateY({v:.1f}px)")
        css += frames(f"{k}F", self.F, lambda v: f"transform:scaleX({v})")
        css += frames(f"{k}B", self.B, lambda v: f"opacity:{v}")

        def limb(a, b, back):
            op = ' opacity=".5"' if back else ""
            return (f'<g {anim(k + a)}{op}><path d="M0 0V{THIGH if a[1] == "t" else 7}"/>'
                    f'<g transform="translate(0 {THIGH if a[1] == "t" else 7})"><g {anim(k + b)}><path d="M0 0V{SHIN if a[1] == "t" else 7}"/></g></g></g>')

        head = (f'<g transform="translate(0 -12.5)"><g {anim(k + "head")}>'
                f'<g class="af" stroke="none"><circle cx="0" cy="-5" r="4.9"/></g>'
                f'<circle cx="1.9" cy="-5.6" r=".95" fill="{card_fill}" stroke="none"/>'
                f'<circle cx="4.0" cy="-5.6" r=".95" fill="{card_fill}" stroke="none"/></g></g>')
        box = (f'<g style="opacity:0;animation:{k}B {LOOP}s ease-in-out {START:.1f}s infinite"><g class="af" stroke="none">'
               f'<rect x="10.5" y="-6" width="11" height="9"/></g>'
               f'<path d="M10.5 -3.2h11" stroke="{card_fill}" stroke-width="1"/></g>')
        torso = (f'<g {anim(k + "tor")}>'
                 f'<g transform="translate(0 -11)">{limb("la", "lf", True)}</g>'
                 f'<path d="M0 0V-12.5"/>{head}'
                 f'<g transform="translate(0 -11)">{box}{limb("ra", "rf", False)}</g></g>')
        body = (f'<g transform="translate(0 -{HIP})">{limb("lt", "ls", True)}{torso}{limb("rt", "rs", False)}</g>')
        g = (f'<g transform="translate({self.x0:.1f} {self.ground:.1f}) scale({self.scale})">'
             f'<g class="figin"><g {anim(k + "X")}><g {anim(k + "J")}><g {anim(k + "F")}><g {anim(k + "y")}>'
             f'<g class="as" fill="none" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">{body}</g>'
             f'</g></g></g></g></g></g>')
        return g, css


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
            shape = (f'<g class="af"><rect x="-5.5" y="-9" width="11" height="9"/></g>'
                     f'<path d="M-5.5 -6.2h11" stroke="{card_fill}" stroke-width="1"/>')
        else:
            shape = '<g class="as" stroke-width="1.6" stroke-linecap="round">' + "".join(
                f'<path d="M{3 * math.cos(a):.1f} {3 * math.sin(a):.1f}L{7 * math.cos(a):.1f} {7 * math.sin(a):.1f}"/>'
                for a in [i * math.pi / 4 for i in range(8)]) + "</g>"
        g = (f'<g transform="translate({self.x:.1f} {self.y:.1f}) scale({self.scale})">'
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


# ---------- scenes ----------
# Each returns (figures, props). x and ground are card coordinates.

def scene_deploy(lo, hi, ground, s=1.05, sitter=None):
    """Carry a box from lo to hi, put it down, it ships, cheer, walk back."""
    f = Fig(lo, ground, scale=s)
    f.wait(.8)
    picked = f.pick()
    f.walk(hi - lo, arms=CARRY, speed=36)
    dropped = f.drop()
    f.cheer(1.0)
    f.walk(lo - hi, speed=46)
    f.turn(1)
    props = [box_until(lo + 16 * s, ground, 0.0, picked, s), box_ship(hi + 16 * s, ground, dropped, s)]
    return [f], props, {"picked": picked, "dropped": dropped}


def scene_highfive(lo, hi, ground, s=1.05):
    a, b = Fig(lo, ground, 1, s), Fig(hi, ground, -1, s)
    meet = (hi - lo - 15 * s) / 2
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
    css += ".figin{opacity:0;animation:pop .6s ease-out 1.4s forwards}"
    return body, css
