"""Storm / shrinking zone ("cercle") for the CD offline server.

Phases come from the client's own table ``data/cd_tables/ca_info_drama.json``
(dumped live from the client; 8 phases 1000..1007, 25.5 min at speed 1.0).

Model (same state machine the sister revival uses, re-implemented here):
  * phase: wait ``wait`` seconds, then shrink for ``shrink`` seconds from the current
    circle (cx, cz, r) to the next one (nx, nz, nr);
  * the next centre is picked at random inside ``(r - nr) * ratio`` of the current
    centre, clamped to |x|,|z| <= max(2500, 16500 - nr);
  * while shrinking the current circle is linearly interpolated (clients too);
  * once per second, ``pending_damage`` is set: fighters outside the current circle
    take ``max(1, round(hurt * damage_mult))`` HP (no shield), handled by the server;
  * every change (start, new phase, shrink start/end) raises ``dirty`` and the caller
    sends ``S_FIGHT_UPDATE_POISON_STATUS`` built by ``message()``.

Time is wall-clock ``time.time()`` in seconds; reset with ``set_time`` is not needed.
"""
import json
import math
import os
import random
import time

DEFAULT_SAFE_DEPTH = 200


class Storm:
    def __init__(self, table_path, center=(0.0, 0.0), speed=1.0, damage_mult=1.0,
                 fight_id=1, safe_depth=DEFAULT_SAFE_DEPTH, first_phase_full_map=True):
        speed = max(0.1, float(speed or 1.0))
        self.damage_mult = float(damage_mult if damage_mult is not None else 1.0)
        self.fight_id = fight_id
        self.safe_depth = safe_depth
        self.first_phase_full_map = first_phase_full_map
        with open(table_path, encoding="utf-8") as f:
            table = json.load(f)
        rows = sorted(table.items(), key=lambda kv: int(kv[0]))
        self.phases = [{
            "id": int(k),
            "wait": max(1, int(round(float(r.get("wait_time", 0)) / speed))),
            "shrink": max(0, int(round(float(r.get("shrink_last_time", 0)) / speed))),
            "next_radius": float(r.get("next_safe_radius", 0)),
            "safe_radius": float(r.get("safe_radius", 0)),
            "hurt": float(r.get("hurt", 0) or 0),
            "ratio": float(r.get("ratio", 0) or 0),
        } for k, r in rows]
        first = self.phases[0]
        self.cx, self.cz = float(center[0]), float(center[1])
        self.r = float(first["safe_radius"]) if first["safe_radius"] else 34000.0
        self.nx, self.nz, self.nr = self.cx, self.cz, self.r
        self.idx = 0
        self.t_phase = 0.0
        self.shrinking = False
        self.started = False
        self.finished = False
        self.next_damage = 0.0
        self.dirty = False
        self.pending_damage = False
        self.rng = random.Random()

    # ------------------------------------------------------------------ helpers
    @property
    def phase(self):
        return self.phases[self.idx]

    def current(self, now):
        """Current circle as (x, z, radius); interpolated while shrinking."""
        if not self.shrinking:
            return self.cx, self.cz, self.r
        ph = self.phase
        f = (now - self.t_phase - ph["wait"]) / max(0.01, float(ph["shrink"]))
        f = min(1.0, max(0.0, f))
        return (self.cx + (self.nx - self.cx) * f,
                self.cz + (self.nz - self.cz) * f,
                self.r + (self.nr - self.r) * f)

    def target(self):
        """Centre of the next safe circle as (x, z, radius)."""
        return self.nx, self.nz, self.nr

    def outside(self, pos, now, margin=0.0):
        x, z, r = self.current(now)
        if r <= 0.0:
            return True
        return (pos[0] - x) ** 2 + (pos[2] - z) ** 2 > (r + margin) ** 2

    def outside_next(self, pos, factor=0.85):
        return (pos[0] - self.nx) ** 2 + (pos[2] - self.nz) ** 2 > (self.nr * factor) ** 2

    def time_left(self, now):
        """Seconds until the end of the last shrink."""
        if not self.started:
            return float(sum(p["wait"] + p["shrink"] for p in self.phases))
        if self.finished:
            return 0.0
        left = self.phase["wait"] + self.phase["shrink"] - (now - self.t_phase)
        return max(0.0, left) + float(sum(p["wait"] + p["shrink"] for p in self.phases[self.idx + 1:]))

    def damage_now(self):
        """HP per second for fighters outside the circle in the current phase."""
        hurt = self.phases[-1]["hurt"] if self.finished else self.phase["hurt"]
        if hurt <= 0:
            return 0
        return max(1, int(round(hurt * self.damage_mult)))

    # ------------------------------------------------------------------ lifecycle
    def start(self, now=None):
        now = time.time() if now is None else float(now)
        self.started = True
        self.idx = 0
        self.t_phase = now
        self.shrinking = False
        self.finished = False
        self.next_damage = now + 1.0
        self.dirty = True
        self._pick_next()

    def _pick_next(self):
        ph = self.phase
        nr = ph["next_radius"]
        reach = max(0.0, (self.r - nr) * ph["ratio"])
        bound = max(2500.0, 16500.0 - nr)
        x = z = 0.0
        for _ in range(50):
            ang = self.rng.uniform(0, 2 * math.pi)
            d = reach * math.sqrt(self.rng.random())
            x, z = self.cx + math.cos(ang) * d, self.cz + math.sin(ang) * d
            if abs(x) <= bound and abs(z) <= bound:
                break
        else:
            x = max(-bound, min(bound, self.cx))
            z = max(-bound, min(bound, self.cz))
        self.nx, self.nz, self.nr = x, z, nr
        if ph["shrink"] == 0 and nr == self.r:
            # nothing to shrink to (first full-map phase): next circle is the current one
            self.nx, self.nz, self.nr = self.cx, self.cz, self.r

    def _begin_phase(self, idx, now):
        self.idx = idx
        self.t_phase = now
        self.shrinking = False
        self._pick_next()
        self.dirty = True

    def _end_phase(self, now):
        self.cx, self.cz, self.r = self.nx, self.nz, self.nr
        self.shrinking = False
        self.dirty = True
        if self.idx + 1 < len(self.phases):
            self._begin_phase(self.idx + 1, now)
        else:
            self.finished = True

    def tick(self, now=None):
        """Advance the state machine; sets self.dirty / self.pending_damage."""
        if not self.started:
            return
        now = time.time() if now is None else float(now)
        if not self.finished:
            t = now - self.t_phase
            ph = self.phase
            if not self.shrinking:
                if t >= ph["wait"]:
                    if ph["shrink"] > 0 and (self.idx > 0 or not self.first_phase_full_map):
                        self.shrinking = True
                        self.dirty = True
                    else:
                        self._end_phase(now)
            elif t >= ph["wait"] + ph["shrink"]:
                self._end_phase(now)
        if now >= self.next_damage:
            # keep the 1 Hz cadence without drifting when a tick was late
            while self.next_damage <= now:
                self.next_damage += 1.0
            self.pending_damage = True

    # ------------------------------------------------------------------ wire message
    def message(self, now=None):
        """S_FIGHT_UPDATE_POISON_STATUS body for the current state."""
        now = time.time() if now is None else float(now)
        ph = self.phase
        t = now - self.t_phase
        msg = {
            "fight_id": self.fight_id, "show_center": 0, "safe_depth": int(self.safe_depth),
            "cur_x": int(self.cx), "cur_z": int(self.cz), "cur_radius": int(self.r),
            "next_x": int(self.nx), "next_z": int(self.nz), "next_radius": int(self.nr),
        }
        if not self.started:
            msg.update(start_time=0, wait_time=float(ph["wait"]), in_time=0.0, shrink_time=0)
        elif self.idx == 0 and not self.finished and self.first_phase_full_map:
            msg.update(start_time=0, wait_time=max(0.1, float(ph["wait"]) - t), in_time=0.0, shrink_time=0)
        elif self.finished:
            msg.update(start_time=int(now), wait_time=0.0, in_time=0.0, shrink_time=0)
        elif self.shrinking:
            msg.update(start_time=int(now), wait_time=0.0, in_time=max(0.05, t - ph["wait"]),
                       shrink_time=int(ph["shrink"]))
        else:
            msg.update(start_time=int(now), wait_time=max(0.1, float(ph["wait"]) - t), in_time=0.0,
                       shrink_time=int(ph["shrink"]))
        return msg


def load_storm_from_env(data_dir, **kwargs):
    """Create a Storm from env knobs: CDR_CIRCLE_SPEED, CDR_ZONE_DAMAGE; None if CDR_STORM_OFF=1."""
    if os.environ.get("CDR_STORM_OFF", "0") == "1":
        return None
    speed = float(os.environ.get("CDR_CIRCLE_SPEED", "1.0") or 1.0)
    mult = float(os.environ.get("CDR_ZONE_DAMAGE", "1.0") or 1.0)
    return Storm(os.path.join(data_dir, "cd_tables", "ca_info_drama.json"),
                 speed=speed, damage_mult=mult, **kwargs)
