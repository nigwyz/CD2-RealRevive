# 03 — Storm circle, airdrops, EndGame & victory/results

Decompiled source: `work/btrevival-src/serveur` (pycdc 0.8.4 output of `C:\BT Revival\serveur\*.pyc`).
Config: `C:\BT Revival\serveur\config.py`. Data: `C:\BT Revival\serveur\data\tables\*.json`, protocol `C:\BT Revival\serveur\data\protos.json`.
Two pycdc mis-decompilations were checked against the real Python 3.11 bytecode (using `C:\BT Revival\python\python.exe` + `dis`):
1. `cercle.py:155` bot timer init is really `if getattr(f,'hors_zone_depuis',None) is None or dist < (f.hors_zone_dist or 1e18) - 100.0: ...` (not a nested condition).
2. `partie.py:1058` airdrop gate is really `any((not h.in_plane for h in humains if h.alive))` (the `not h.alive` in the decompiled text is wrong; bytecode tests `alive` then yields `not in_plane`).

---

## 1. Call graph (where circle / airdrops / endgame are driven)

| Event | Call site |
|---|---|
| Circle created (normal Battle Royale) | `partie.py:166` `cercle.Cercle(self, ((b0+b1)/2, (b2+b3)/2))` if `config.BATTLE_CIRCLE`; forced `None` for duels (`partie.py:186`) |
| Circle started | `partie.py:647-648` `Bataille.start_match()` (after PREPARE time / island); `endgame.py:545` `EndGameEnLigne.start_match()` calls `cercle.start()` then `largage(self)` |
| Circle ticked | `partie.py:1015-1018` in `Bataille.tick(dt)` (20 Hz dedicated loop, `en_ligne.py:80`); `cercle.tick()` then `if self.over: return` |
| Circle state re-sent on join / rejoin | `partie.py:391-392` in `accueillir()` → `cercle.send()` (broadcast, no `a=` target) |
| Airdrop tick + launch | `partie.py:1054` `largages.tick(self)` every 1 s; `partie.py:1055-1060` phase trigger, `asyncio.ensure_future(largages.launch(self))` |
| Chest/airdrop open | `handlers.py:585-589` `C_FIGHT_OPEN_TREASURE` (requires `p.alive`) → `partie.py:899-907` `open_treasure` → `largages.open_` |
| Airdrop resync on join | `partie.py:408-412` re-sends ADD_AIRDROP_TIP + AOI_UPDATE_TREASURE + SYNC_AIRDROP_POS to the arriving player only |
| EndGame construction | `handlers/match.py:51-57` `team_mode == 14` → `jeu_en_ligne.rechercher(..., classique={'mode':14,'remplir':False})`; dedicated game server instantiates `EndGameEnLigne(joueurs)` (`endgame.py:504`); Showdown EndGame days via `endgame.creer_showdown` (`endgame.py:647-652`) |
| EndGame tick | same `Bataille.tick`; `ruines()` overridden (`endgame.py:599-606`) calls `pieces_dans_la_tempete` |
| Kills / zone deaths | `cercle.py:167` `combat.zone_damage` → `combat.py:705-706` → `apply_damage` → `kill` (`combat.py:313`); `kill` calls `battle.peut_reapparaitre` (`combat.py:334-335`), `mort_avec_reapparition` (`combat.py:341-342`) or `battle.finish(False,...)` (`combat.py:352-353`) |
| Player quit | `handlers.py:767-783` `C_FIGHT_QUIT` → `Bataille.abandon()` / `ClassiqueEnLigne.depart_humain` → `_quitter` (`classique_en_ligne.py:248-277`) |
| Result back to lobby | `handlers/match.py:105-109` `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` → `jeu_en_ligne.resultat(sess)` (`jeu_en_ligne.py:536`) → `appliquer()` (`jeu_en_ligne.py:571`) → `appliquer_endgame` (`jeu_en_ligne.py:706`) / `appliquer_classique` (`jeu_en_ligne.py:675`) |
| Test commands | `triche.py:583-590` `#zone` (advances `t_phase` past wait+shrink+1), `triche.py:623-629` `#largage` → `largages.launch`, `triche.py:645-646,698-785` `#finale [n]`, `triche.py:652-657` `#victoire` |

`bataille/lame.py` is the Frost Blade melee weapon (dash charges, `C_FIGHT_CLOSE_COMBAT_HIT`); it has **no** role in circle/airdrop/endgame/victory. `bataille/rappel.py` is the Duo/Squad teammate-recall system (separate from EndGame Recharge, see §9).

Dead tables: `ca_info_death_mode_zone.json` (18 named circular zones: center [x,z], radius 2000-3500, category 1-4, Chinese zone_name e.g. 天堂酒庄) and `ca_info_conquer_zone.json` (5 elemental control zones: world_pos [x,y,z], lower/higher y band, radius_xz 86, buffs wind/soil/water/fire/ray) are **never read** by any decompiled server file (grep over all sources). Only `ca_info_drama`, `ca_info_revive_points`, `ca_info_vehicle_points`, `ca_info_grading`, `ca_info_item`, `ca_info_gun`, `ca_info_structure_level`, `ca_info_buff`, etc. are used.

---

## 2. Circle model — `bataille/cercle.py`

### 2.1 Phase table (`data/tables/ca_info_drama.json`)

Loaded via `gamedata.table('ca_info_drama')` (keys normalised to `int`, `gamedata.py:65`), lines `cercle.py:27-32`.
`Cercle.__init__` keeps only `id, wait, shrink, next_radius, hurt, ratio`; it ignores `safe_radius` (except phase 1000 for initial radius), `start_time` and `poision_weather` (typo in the table). Weather is never sent to clients by the server.

| phase id | safe_radius | next_safe_radius | wait_time | shrink_last_time | hurt | ratio | poision_weather (ignored) | start_time (ignored) |
|---|---|---|---|---|---|---|---|---|
| 1000 | 34000 | 34000 | 60 | 0 | 0 | 0.0001 | `wind` | 0 |
| 1001 | 34000 | 12288 | 200 | 180 | 1 | 0.8 | `rain, wind` | 60 |
| 1002 | 12288 | 6144 | 150 | 90 | 2 | 1.0 | `snow, wind, rain` | 440 |
| 1003 | 6144 | 4096 | 120 | 90 | 3 | 1.0 | `lightning, snow, wind, rain` | 680 |
| 1004 | 4096 | 2048 | 120 | 90 | 5 | 1.0 | `lightning, snow, wind, rain` | 890 |
| 1005 | 2048 | 1024 | 120 | 60 | 5 | 1.0 | `lightning, snow, wind, rain` | 1100 |
| 1006 | 1024 | 512 | 90 | 40 | 5 | 1.0 | `lightning, snow, wind, rain` | 1280 |
| 1007 | 512 | 0 | 90 | 30 | 5 | 1.0 | `lightning, snow, wind, rain` | 1410 |

Notes:
- Unit scale is decimetres (10 u = 1 m): initial radius 34000 u = 3400 m.
- `cercle.py:27-28`: `speed = max(0.1, config.BATTLE_CIRCLE_SPEED)` (default `1.0`, `config.py:43`); each phase stores `wait = max(1, int(round(wait_time / speed)))`, `shrink = int(round(shrink_last_time / speed))`, `next_radius = float(next_safe_radius)`, raw `hurt`, raw `ratio`.
- With speed 1.0 the schedule sums to **1530 s = 25.5 min** (sum of table start_time 1410 + phase 1007 shrink 30 + wait 90). With `BATTLE_CIRCLE_SPEED = 1.7` (config comment: ~15 min) each phase is rounded individually (e.g. wait 60→35, 200→118, 180→106, 150→88, 90→53, 120→71, 40→24, 30→18; total ≈ 900 s). Note phase 1007 `shrink_last_time` 30 is rounded, and `shrink=0` for 1000 gives `max(1,...)` only for wait.
- `start_time` column mirrors cumulative start times (60, 440, 680, 890, 1100, 1280, 1410) but is not used.
- `Cercle.__init__`: `self.cx, self.cz = center`, `self.r = float(first['safe_radius'])` = 34000, `nx,nz,nr = cx,cz,r`, `idx=0`, `t_phase=0.0`, `shrinking=False`, `started=False`, `finished=False`, `next_damage=0.0` (`cercle.py:25-38`).
- Normal BR center: `partie.py:166` uses midpoint of `map_bounds()` computed from `ca_info_vehicle_points` + `ca_info_revive_points` (`partie.py:59-66,1160-1166`). With current tables: bounds x ∈ [-14570.35, 14809.44], z ∈ [-15848.4, 14664.21], centre ≈ **(119.5, -592.1)**. Caller may pass any centre; `Cercle` itself just uses it.

### 2.2 State machine & timing (`elapsed = time.perf_counter() - _perf0`, `partie.py:1006`)

- `start()` (`cercle.py:75-80`): `started=True`, `idx=0`, `t_phase=elapsed`, `next_damage=elapsed+1.0`, `send()`.
- `tick()` (`cercle.py:114-133`):
  - no-op if `not started` or `battle.over`.
  - if not `finished`: `t = now - t_phase`; `ph = self.phase`.
    - if not `shrinking` and `t >= ph['wait']`: if `ph['shrink'] > 0 and (self.idx > 0 or not self.CARTE_ENTIERE)` → `shrinking=True; send()`. Else `_end_phase()` immediately.
      - Normal BR (`CARTE_ENTIERE=True`): phase 1000 (shrink=0, idx=0) simply waits 60 s then `_end_phase()` advances to 1001; from idx 1 onward every phase has shrink>0.
      - `CercleEndGame` (`CARTE_ENTIERE=False`): idx 0 shrinks immediately after its wait (45 s).
    - elif `shrinking` and `t >= ph['wait'] + ph['shrink']` → `_end_phase()`.
  - damage block is independent of `finished`: `if now >= next_damage: next_damage = now + 1.0; missions.hors_zone(battle); self.damage()` (`cercle.py:130-133`). Note `next_damage += 1.0` is actually `= now + 1.0` (drift-free relative to tick, 1 Hz).
- `_end_phase()` (`cercle.py:105-112`): sets `cx,cz,r = nx,nz,nr`, `shrinking=False`; if another phase exists → `_begin_phase(idx+1)`; else `finished=True; send()`.
- `_begin_phase(idx)` (`cercle.py:97-103`): `idx=idx`, `t_phase=elapsed`, `shrinking=False`, `_pick_next()`, log, `send()`.
- Before start: phase 0 is active with `nx,nz,nr = cx,cz,r` (no target chosen until `_begin_phase(1)`).
- `phase` property = `self.phases[self.idx]` (`cercle.py:40-42`).

### 2.3 Centre/radius interpolation

- `current()` (`cercle.py:44-51`): if not `shrinking` → `(cx, cz, r)`. If shrinking: `f = clamp((battle.elapsed - t_phase - ph['wait']) / max(0.01, ph['shrink']), 0, 1)`; returns `_lerp(cx, nx, f), _lerp(cz, nz, f), _lerp(r, nr, f)` where `_lerp(a,b,f)=a+(b-a)*f`. Linear in x, z, r over the shrink window (not smoothstep).
- `target()` (`cercle.py:53-56`) returns `(nx, nz, nr)` (the next safe circle).
- `outside(pos, margin=0.0)` (`cercle.py:58-62`): `r <= 0` → always True; else `(pos[0]-x)^2 + (pos[2]-z)^2 > (r+margin)^2` (horizontal only, y ignored).
- `outside_next(pos)` (`cercle.py:64-65`): outside `0.85*nr` around target centre (AI helper).
- `time_left()` (`cercle.py:67-73`): sum of remaining `wait+shrink` phases (all phases before start; current remainder + following phases otherwise). Not sent to clients.

### 2.4 Zone selection for next circle (normal `Cercle._pick_next`, `cercle.py:82-95`)

Called only from `_begin_phase(idx)` (so first target is chosen when leaving phase 1000, using phase 1001's `next_radius=12288`, `ratio=0.8`):
```
nr    = phase['next_radius']                       # target radius
reach = max(0.0, (self.r - nr) * phase['ratio'])   # max centre displacement from current centre
bound = max(2500.0, 16500.0 - nr)                  # hard |x|,|z| clamp (map half-extent assumed 16500)
for 50 tries:
    ang = U(0, 2π); d = reach * sqrt(U(0,1))       # uniform in disk of radius reach
    x = cx + cos(ang)*d; z = cz + sin(ang)*d
    accept if |x| <= bound and |z| <= bound
else fallback: (clamp(cx,-bound,bound), clamp(cz,-bound,bound))
nx,nz,nr = x,z,nr
```
Constraints:
- `ratio` ≤ 1 so new centre is within `(r-nr)*ratio` of old centre → target circle is fully contained in current circle (with margin when ratio < 1). For phase 1001 extra margin: reach = (34000-12288)*0.8 = 17369.6 but `bound = 16500-12288 = 4212`, so the `|x|,|z| <= 4212` clamp dominates.
- Derived reach / bound per transition (speed-independent):
  - 1000→1001: nr 12288, ratio 0.8, reach 17369.6, bound 4212 (first real random placement).
  - 1001→1002: nr 6144, ratio 1.0, reach 6144, bound 10356.
  - 1002→1003: nr 4096, reach 2048, bound 12404.
  - 1003→1004: nr 2048, reach 2048, bound 14452.
  - 1004→1005: nr 1024, reach 1024, bound 15476.
  - 1005→1006: nr 512, reach 512, bound 15988.
  - 1006→1007: nr 0, reach 512, bound 16500.
- No terrain/navigation check and no "within current circle" test beyond the geometry above; may land in water/off-land on the big map.

### 2.5 Client messages — `Cercle.send()` → `S_FIGHT_UPDATE_POISON_STATUS` (`cercle.py:197-213`)

Proto (`protos.json`): cmd 23 subcmd 122, body:
`start_time INT32, wait_time FLOAT, in_time FLOAT, shrink_time INT32, cur_x INT32, cur_z INT32, cur_radius INT32, next_x INT32, next_z INT32, next_radius INT32, fight_id INT32, show_center UINT8, safe_depth INT32`.

Server fills (`cercle.py:199-213`):
- always: `fight_id`, `show_center = 0`, `safe_depth = int(config.BATTLE_SAFE_DEPTH)` (default **200**, `config.py:46`; dm depth under ground for the client's "weakened signal underground" warning — server only echoes it), `cur_x=int(cx), cur_z=int(cz), cur_radius=int(r)`, `next_x=int(nx), next_z=int(nz), next_radius=int(nr)`.
- branch `not started` (only possible via `accueillir` during PREPARE, since `start()` sets `started=True` before calling `send`): `start_time=0`, `wait_time = ph['wait'] + max(0, battle.start_at - elapsed)`, `in_time=0.0`, `shrink_time=0`.
- branch `idx == 0 and not finished and CARTE_ENTIERE` (normal BR initial 60 s wait): `start_time=0`, `wait_time=max(0.1, ph['wait'] - t)`, `in_time=0.0`, `shrink_time=0`.
- branch `finished`: `start_time=int(time.time())`, `wait_time=0.0, in_time=0.0, shrink_time=0` (cur/next both = last circle, radius 0 for normal; cur = target of last phase).
- branch `shrinking`: `start_time=int(time.time())`, `wait_time=0.0`, `in_time=max(0.05, t - ph['wait'])`, `shrink_time=ph['shrink']`.
- branch waiting in phase >0: `start_time=int(time.time())`, `wait_time=max(0.1, ph['wait'] - t)`, `in_time=0.0`, `shrink_time=ph['shrink']`.
- `start_time` is wall-clock Unix seconds (`time.time()`), not battle elapsed; `wait_time`/`in_time` are seconds relative to receipt; all coordinates/radii truncated to int decimetres.
- Sent on `start()`, at every phase transition (`_begin_phase`/`_end_phase`), at shrink start, and on every join/rejoin (`accueillir` → `push` to all sessions).

---

## 3. Damage outside the circle

### 3.1 Per-tick formula (`cercle.py:130-169`, `combat.py:705-706,259-311`)

- Trigger: once per second while `cercle.started` and not `battle.over`; first tick at `start()+1.0 s`.
- `missions.hors_zone(battle)` runs just before damage: for each human `p` alive, not `in_plane`, with circle: if `cercle.outside(p.pos)` increment mission counter `hors_zone` (weekly pass mission 3903, `missions.py:300-306`).
- `damage()`:
  - `hurt = self.phases[-1]['hurt']` if `finished` else `self.phase['hurt']`.
  - if `hurt <= 0`: return.
  - `dmg = max(1, int(round(hurt * float(config.BATTLE_ZONE_DAMAGE))))` (`BATTLE_ZONE_DAMAGE = 1.0`, `config.py:44`).
  - Effective per-second HP damage normal BR: phase 1000: 0; 1001: 1; 1002: 2; 1003: 3; 1004–1007 (and after finish): **5 HP/s**. With multiplier m: `round(hurt*m)` per second (min 1).
- Target filter (`cercle.py:141-145`, bytecode-verified):
  ```
  for f in fighters.values():
      if f.alive or f.live_state == LIVE_DYING:        # LIVE_ALIVE=1, LIVE_DYING=2, LIVE_DEAD=3 (monde.py:9,143-145)
          if f.in_plane or f.in_air: continue          # parachuting / in aircraft are exempt
      # dead-and-grounded fighters fall through here; combat.apply_damage then returns 0 for LIVE_DEAD
      if not self.outside(f.pos):
          f.hors_zone_depuis = None; f.hors_zone_dist = None
          continue
  ```
  So: living or downed fighters on the ground take zone damage; players/bots in plane or parachute are skipped while airborne (and `in_air` is cleared on `C_FIGHT_END_PARACHUTE`/implicit landing, `partie.py:788-812`). Inside → bot "outside since" tracking cleared.
- Shield handling: `combat.zone_damage(battle, f, dmg)` = `apply_damage(battle, None, f, dmg, HIT_BODY, 0, hit_type=HIT_TYPE_POISON(6), hurt_reason=HURT_ZONE(3), dead_reason=DEAD_POISON(1), ignore_shield=True)` (`combat.py:705-706`). With `ignore_shield=True`, `to_shield = 0`, so **zone damage bypasses shield completely** and hits HP only: `to_hp = min(hp, dmg)` (`combat.py:275-279`). (`apply_damage` returns 0 if `battle.over`, `not battle.damage_enabled()` [stage != STAGE_START, duel closed], `target.invincible` [env `BT_ESSAI_INVINCIBLE`, `monde.py:92`], or `coequipiers(attacker,target)` — attacker is None so no friendly-fire check). It also skips any damage if target not alive and not `LIVE_DYING` (`combat.py:265-267`).
- On HP ≤ 0 (`combat.py:306-310`): if team mode (`equipes_jeu` exists; Duo/Squad only), `equipes.mettre_a_terre` may knock the player down instead (`equipes.py:361-402`, returns True → no kill this tick; downed players continue taking zone damage next ticks and bleed out per `SAIGNEMENT_S = (45,30,20)` s, `equipes.py:54,349-358`). Otherwise `combat.kill(battle, target, attacker=None, weapon_item=0, hit_body, hurt_reason=HURT_ZONE(3), dead_reason=DEAD_POISON(1))`. In EndGame (Solo, no equipes_jeu) and normal Solo, zone deaths are direct deaths.
- Death side effects (`combat.py:313-398`): `live_state=LIVE_DEAD`, hp/shield=0, `killer=''`, `dead_reason=1`, `rank = len(alive_fighters())+1` if not respawnable, `update_vitals` → `S_FIGHT_PLAYER_UPDATE {unit_id, avatar_basic{hp,shield,max_hp,max_shield,live_state}}`, `annoncer_elimination` → broadcast `S_MSG_SYS_DEAD {hurt_reason:3, gun_name:'', rebound:0, hit_part:2, killer:'', victim:<name>, dying:0, killer_uid:0, victim_uid:<uid>, kill_distance:0, gun_appearance:0, trap_id:0}`; no killer → no `kills++`, no sangsue, no `S_FIGHT_KILL_NOTICE`. Then `push_counts()` → `S_FIGHT_PLAYER_NUM {alive_num, total_num, kill_num, alive_team_num}` (`partie.py:593-604`); for humans `battle.finish(False, killer='', dead_reason=1, f=victim)` → `S_FIGHT_OVER` (see §5.4); for bots `check_victory()`.
- `apply_damage` also checks `battle.over` after each fighter in `Cercle.damage` loop (`cercle.py:168-169` `if self.battle.over: return`).

### 3.2 Bot protection / anti-cheat flags in `Cercle` (`cercle.py:17-24,150-169,171-195`)

Class attributes:
- `CARTE_ENTIERE = True` (normal BR; `CercleEndGame` overrides to `False`, `endgame.py:194`): controls whether phase 0 is a whole-map wait with no shrink (`tick` condition `idx > 0 or not CARTE_ENTIERE`) and changes the `send()` branch (`idx == 0` wait-only message).
- `BOTS_PROTEGES = True` (normal BR; `CercleEndGame` overrides to `False`, `endgame.py:195`): protects bots from early zone death.
- `COINCE_DEHORS = 30.0` seconds: grace before a stuck bot is teleported inside.

Bot protection block (`if f.is_bot and not self.finished and self.BOTS_PROTEGES`, `cercle.py:149-166`, semantics verified from bytecode):
```
d = dmg
if bot and not finished and BOTS_PROTEGES:
    x,z,_ = self.current(); dist = hypot(bot.pos[0]-x, bot.pos[2]-z)
    if bot.hors_zone_depuis is None or dist < (bot.hors_zone_dist or 1e18) - 100.0:
        bot.hors_zone_depuis = now; bot.hors_zone_dist = dist   # start / reset 30 s timer when approaching centre by >100 u
    coince = now - bot.hors_zone_depuis > 30.0
    if coince:
        if bot.ai is not None and not bot.ai.spawned:           # bot not visible/active on any client (far away)
            remettre_dedans(bot); continue                      # teleport inside, no damage
    if not coince:
        d = min(dmg, bot.hp - 1)                                # bots never drop below 1 HP from zone before finished
        if d <= 0: continue
combat.zone_damage(battle, f, d)
```
So during the normal game: a bot that stays outside takes damage capped to leave ≥1 HP; if it has been outside for >30 s without closing ≥100 u toward the centre and is a non-spawned AI, it is teleported inside the current circle (`remettre_dedans`). Once `finished` (phase 1007's shrink completed, radius 0) or when `BOTS_PROTEGES=False` (EndGame), bots take full zone damage and die. Note: if a bot is "coince" but `ai.spawned` is True, it takes full `dmg` (because `not coince` is false); only non-spawned bots are teleported. `hors_zone_depuis` is only created in `Cercle.damage` (not in `Fighter.__init__`), which is why the `is None` branch matters.

`remettre_dedans(f)` (`cercle.py:171-195`): on the radial line centre→bot, places `f.pos[0] = x + dx*k, f.pos[2] = z + dz*k` with `k = max(0, r * uniform(0.5, 0.8)) / hypot(dx,dz)` (i.e. 50–80 % of current radius from centre); clears `hors_zone_depuis/hors_zone_dist`; resets AI (`y_uncertain=True`, `goal/chute/nav/chemin=None`); queries `navigation.carte(battle).atterrissage(x,z)` and if found sets `pos=[x, y+0.5, z]`, `ai.ground_y=y`, `y_uncertain=False`; logs "coince hors de la zone, remis dedans".

Other validity/anti-cheat context:
- Positions used by circle come from server-side `Fighter.pos`, updated by movement handlers; `handlers.py:115-177` `_trop_rapide`/`_pas_refuse` reject movement > `VITESSE_MAX 200.0` u/s over 1 s window (`VITESSE_MAX*dt + SAUT_MAX 150.0`, margin 80), teleport player back with `S_FIGHT_GO`, reject wall crossing via `construction.mur_traverse`, with `RECADRAGE` for SRTT; exceptions: `in_air`, `eject`, `rush`, first 3 s after ejection, 20 s after free-fall start (`VOL_LIBRE_S=20`), and `lame.libre` (Frost Blade dash 1 s). Circle itself performs no replay/position validation; it trusts `f.pos`.
- `Cercle.damage` uses `list(self.battle.fighters.values())` snapshot so kills during loop are safe.
- EndGame `CercleEndGame` sets `BOTS_PROTEGES=False` so the zone kills bots exactly like players (docstring `ia/endgame.py:18`).

---

## 4. Airdrops — `bataille/largages.py`

### 4.1 Constants
`ITEM = 9102` (空投宝箱 "airdrop chest"), `HP = 100`, `DROP_HEIGHT = 3000.0` (300 m), `FALL_SPEED = 100.0` u/s → **30 s** descent, `PHASES = (1002, 1004, 1006)` (zone phase ids), `DIST = (600.0, 1500.0)` (60–150 m from a living human), `OPEN_RANGE = 150.0` (15 m horizontal), `REMOVE_DELAY = 15.0` s. Enabled by `config.BATTLE_AIRDROPS = True` (`config.py:45`, `largages.enabled()` 48-49).

### 4.2 Trigger (`partie.py:1054-1060`)
Every 1 s in `Bataille.tick`, after `largages.tick`:
```
if enabled() and cercle is not None and cercle.started and not self.sans_butin:
    ph = cercle.phase['id']
    if ph in (1002,1004,1006) and ph not in self._airdrop_phases:
        if any(not h.in_plane for h in humains if h.alive):   # at least one living human not in plane
            self._airdrop_phases.add(ph)                      # one drop per phase max
            asyncio.ensure_future(largages.launch(self))
```
- Triggered as soon as the phase becomes current (start of the wait window of 1002/1004/1006), i.e. 3 drops per full normal BR match. `sans_butin` blocks it for EndGame (`endgame.py:517,621`); Sans construction instead strips materials from loot via `objets.sans_materiaux` (`objets.py:230-236`). Not triggered in PREPARE (circle not started), nor duels (circle None).
- Also callable by test command `#largage` (`triche.py:623-629`), which requires stage 2 and not in plane and bypasses `_airdrop_phases`/`sans_butin`.

### 4.3 Launch & placement (`largages.py:68-115`)
- `_proche(battle)`: random living human with `not h.in_plane`, else `battle.player`.
- `_spot(battle, in_zone=True, p=None)`: `ang=U(0,2π)`, `d=U(600,1500)`, point `p.pos + d*(cos,sin)`. If `in_zone` and circle started: from target `(nx,nz,nr)=cercle.target()`, if distance from target centre > `nr*0.8`, clamp onto `0.8*nr` around target centre. So first 4 candidates are guaranteed inside 80 % of the next safe zone; the next 4 are unrestricted fallback attempts.
- `launch(battle)` (async): `p=_proche`; `sess=battle.jeu_pres_de(p)` (p's own session when >1 human, else host `pilote()`, `partie.py:266-274`); returns if sess None / battle.over / p None. Builds `pts = 4 in-zone + 4 unrestricted`; `heights = await sess.ground_heights(pts)` (oracle uses that player's loaded terrain); picks the first `(y, ok)` with ok; if none logs "largage annule (sol inconnu)" and aborts. Re-checks `battle.over`. Allocates `ld = Largage(battle.units.alloc(), (x,y,z))` where `y` is ground height; stores in `battle.largages[uid]`.
- `Largage.__init__`: `pos=(x, ground_y, z)`, `hp=100`, `landed=False`, `opened=False`, `t0=time.time()`, `land_at=t0 + 3000/100 = t0+30 s` (wall clock, not battle.elapsed).
- `Largage.info(landed=None, hp=None, force_destroy=0)` (`largages.py:43-45`): `{unit_id, item_id:9102, pos_x, pos_y: (pos[1] if landed else pos[1]+3000), pos_z, lay_dir:0, hp, is_airdrop:1, landed: 0/1, landed_pass: int(time.time()-land_at) if landed else -1, hit_appearance:0, disappear_time:0, start_countdown_time:0, force_destroy, use_state:0, create_time: float(t0)}`.

### 4.4 Messages
Launch sequence (broadcast to all human sessions, `push` no target):
1. `S_FIGHT_AIRDROP_LAUNCH {item_id: 9102}` (cmd 23 subcmd 172; "announce + sound").
2. `S_FIGHT_ADD_AIRDROP_TIP {pos_x, pos_z, unit_id, create_time:int(t0), item_id:9102, no_timeout:1, is_open:0, disappear_time:0, start_countdown_time:0, use_state:0}` (subcmd 187; map marker).
3. `S_FIGHT_AOI_UPDATE_TREASURE` with `ld.info()` (subcmd 157; crate entity airborne: `pos_y = ground+3000`, `is_airdrop=1`, `landed=0`).
4. `sync(battle, ld)` → `S_FIGHT_SYNC_AIRDROP_POS {unit_id, pos: ld.pos (=ground target point), quat:[0,0,0,1], speed:(0,100,0), time_ts:int(now), time_ms:int(now%1*1000), hp:100, landed:0, item_id:9102}` (cmd 27 subcmd 197). `pos` is the ground landing point; the client derives current altitude from `speed`; server calls this because the client has no ground detection for airdrops (module docstring).

Landing (`largages.tick` every 1 s, `largages.py:121-129`): for each non-landed crate with `time.time() >= ld.land_at` (≈30 s): `ld.landed=True`; `sync()` broadcast again with `landed:1` (pos still ground point, speed still `(0,100,0)`); log. No new `AOI_UPDATE_TREASURE` is sent at landing (only the sync).
Reconnect (`partie.py:408-412`): for each `not ld.opened` crate, to that player only: `S_FIGHT_ADD_AIRDROP_TIP` (fresh `create_time=int(ld.t0)`), `S_FIGHT_AOI_UPDATE_TREASURE ld.info()`, `S_FIGHT_SYNC_AIRDROP_POS`.

### 4.5 Opening & loot (`largages.py:131-150`, `partie.py:837-907`)
- Client sends `C_FIGHT_OPEN_TREASURE` after its 2 s interaction; `C_FIGHT_START_OPEN_TREASURE`/`C_FIGHT_CANCEL_OPEN_TREASURE` are explicitly ignored (`handlers.py:401-403`). Handler checks `p.alive` → `open_treasure` → `largages.open_(battle, f, unit_id)`.
- `open_` conditions: `ld` exists, `not ld.opened`, `ld.landed`, `f.dist(ld.pos) <= 150.0` (horizontal distance, `monde.py:156-162`). Else returns False silently.
- On open: `opened=True`, `hp=0`, broadcast `S_FIGHT_AOI_UPDATE_TREASURE ld.info()` (hp 0, landed 1), `objets.burst_items(battle, f.unit_id, ld.pos, loot())`, `missions.largage(battle, f)` (`largages` counter +1, `missions.py:234-237`), broadcast `S_FIGHT_DEL_AIRDROP_TIP {unit_id}`, schedule `_remove` after 15 s → pops crate and broadcasts `S_FIGHT_UNIT_DESTROY {unit_id}` (if not over), and `battle.diamants_coffre(f)` (`partie.py:837-855`): for human non-salon, `tirage_gros_lot(f)` (local mode: pass; online: POST `/v1/jeu/coffre/tirage` with unique key, server may announce 500000 jackpot with `bt_gros_lot`), then `random.random() < gros_lot.COFFRE_CHANCE` (**0.5**) → **+25 diamonds** (`COFFRE_DIAMANTS=25`, `gros_lot.py:15`), added to `f.diamants_partie` and credited via `crediter_coffre` (local: role diamond + `S_GAME_UPDATE_AVATAR_INFO`; online: POST `/v1/jeu/coffre` to account server, `en_ligne.py:199-206`).
- Loot burst: `objets.burst_items` places items at `around(src_pos, 10, 30)` u from crate and broadcasts `S_FIGHT_BURST_ITEMS {unit_id: f.unit_id, items:[SceneItem.info(src=(x, y+10, z))...]}` (`objets.py:273-290`).
- `loot()` (`largages.py:51-66`):
  - `t = objets.loot_tables()`: `by_rarity`, `special`, `exotic` from `ca_info_*` via `battle_items()` (`objets.py:111-140`; rarity weights irrelevant here).
  - One **rarity-5 (legendary) common weapon** `w` (random from `by_rarity[5]`, fallback highest non-empty rarity) with full capacity `bullet_num = gun_info(w)['capacity']`, plus `ammo_for(w, 2)` → 2 identical stacks of `randint(n, 2n)` bullets (or fixed 16 for `carabine`; `AMMO_PACK` = {2001:45, 2002:45, 2003:30, 2005:15, 2006:4}, `objets.py:60,177-188`).
  - One **special or exotic weapon** from `t['exotic'] + t['special']` (families EXOTIC = dcp/arch/flame/laser/photon/gatling; SPECIAL = trpg/storm/plasma/pricker, `objets.py:57-58`) with capacity and `ammo_for(s)` (1 stack).
  - `(4101, 1)` shield potion (护盾合剂, +50 shield), `(4002, 1)` medkit (急救包, full heal), `(COMMON_MATERIAL=7020, 60)` materials.
  - Filtered to `battle_items()`; `sans_materiaux` strips materials in Sans construction.

---

## 5. EndGame / EndGame Recharge — `bataille/endgame.py`

### 5.1 Modes & constants (`endgame.py:66-100`)
- `MODE = 14`, `PLACES = 10`, `ATTENTE_S = 60.0`, `PREPARATION_S = 25.0` (`start_at`, island wait before drop), `MATERIAUX = 2500`, `NIVEAU_CONSTRUCTION = 3`, `PV, BOUCLIER = duel.PV, duel.BOUCLIER = 100, 100` (`duel.py:42`), `AWP = 1502` replacing `1313` (Uzi) in `duel.ARMES = (1213 pump, 1413 SCAR, 1313→1502 AWP)` (`duel.py:37`, `endgame.py:73-74`).
- `SOINS = duel.SOINS = ((4002,2),(4103,6))` (2 medkits, 6 small shield potions); `MUNITIONS` = duel `((2005,30),(2002,180),(2001,200))` with `(2001,200)` replaced by `(2003,30)` (7.62 ammo for AWP) (`endgame.py:75-76`).
- `COLA, COLAS = 20010, 3` (cola launcher trap ×3 for humans); `RAYON_DEPART = 2048.0` (radius of ca_info_drama phase 1005); `TERRE_MIN = 0.9`; `MARGE_CARTE = 1500.0`; `LARGAGE_HAUTEUR = 3200.0`; `LARGAGE_RAYON = 0.85`; `LARGAGE_ECART = 0.3`; `VIES = 3`; `REAPPARITION_S = 5.0`; `REAPPARITION_HAUTEUR = 1300.0`; `REAPPARITION_RAYON = 0.75`; `REAPPARITION_ZONE_MIN = 150.0`; `DERNIERE_ZONE = 1010`; `TEMPETE_MARGE = 600.0`; `TEMPETE_PRES = 300.0`; `TEMPETE_MAX = 300`.
- `PHASES` (hardcoded, **not** read from `ca_info_drama`, **not** scaled by `BATTLE_CIRCLE_SPEED`, `endgame.py:79`):

| id | wait | shrink | next_radius | hurt | deborde | max centre offset `portee` from current centre |
|---|---|---|---|---|---|---|
| 1005 | 40 | 45 | 1024.0 | 2 | 0.0 | (2048-1024)+0 = 1024.0 |
| 1006 | 25 | 40 | 512.0 | 4 | 0.5 | (1024-512)+0.5*512 = 768.0 |
| 1007 | 20 | 35 | 320.0 | 6 | 1.0 | (512-320)+1.0*320 = 512.0 |
| 1008 | 10 | 30 | 192.0 | 8 | 1.2 | (320-192)+1.2*192 = 358.4 |
| 1009 | 5 | 30 | 96.0 | 10 | 1.2 | (192-96)+1.2*96 = 211.2 |
| 1010 | 5 | 40 | 0.0 | 10 | 0.0 | 96*0.85 = 81.6 (special rule nr<=0) |

Total endgame circle time = 40+45+25+40+20+35+10+30+5+30+5+40 = **325 s (5 min 25 s)**. Damage per second (with `BATTLE_ZONE_DAMAGE=1.0`): 2, 4, 6, 8, 10, 10 (last phase and after finish: 10); bots are **not** protected (`BOTS_PROTEGES=False`).

- Random loadout tables (`endgame.py:91-96`): `CASE1=('pump','ts','revolver')` fallback 1213; `CASE2=('ak47','scar')` fallback 1413; `CASE3=(('awp','sasr','vss','carabine'), ('sg','tsg','plasma'))` fallback 1502; `SECOURS_CASES=(1213,1413,1502)`; `CONSOMMABLES=((4001,5) bandages, (4002,2) medkits, (4101,2) shield potions, (4102,1) shield drink, (4103,6) small shield, (1801,3) grenades, (1804,2) freeze grenades, (1805,2) molotov)` — 2 distinct entries sampled; `BALLES = {'pump':30,'ts':30,'revolver':60,'ak47':150,'scar':180,'awp':30,'sasr':45,'vss':90,'carabine':16,'sg':180,'tsg':180,'plasma':120}` (per bullet type, summed and capped by `objets.max_stack(bt)`; missing family uses `AMMO_PACK.get(bt,30)`).

### 5.2 Classes & match wiring
- `EndGameEnLigne(ClassiqueEnLigne)` (`endgame.py:504-607`): class attrs `endgame=True`, `recharge=True`, `NOM_MODE='EndGame'`, `MODE_CLASSEMENT='endgame'`, `CARTE_POINTS=False`. `__init__(joueurs)`: `ClassiqueEnLigne.__init__(self, 1, joueurs)` (Solo, 100-slot class but `nombre_bots()` overridden to `max(0, 10 - len(joueurs))`), `_reapparitions=True`, `niveau_impose=3`, `sans_butin=True`, `pv_pleins=True`, `butin_des_elimines=False`, `airline=None`, `start_at=25.0`, `cercle=CercleEndGame(self, zone_de_depart(self))` (log "zone de depart en (x,z), rayon 2048"). `apres_bots()` calls `ia_endgame.preparer_bot` on every bot.
- `ShowdownEndGame(ShowdownEnLigne)` (`endgame.py:609-644`): `endgame=True` (no `recharge`, so no lives/respawn and fixed 1v1 loadout `ordre=1`), same `niveau_impose=3`, `sans_butin`, `pv_pleins`, `butin_des_elimines=False`, `airline=None`, `start_at=25.0`, `CercleEndGame(zone_de_depart)`, `start_match = EndGameEnLigne.start_match`, `ruines` storm cleanup; bots prepared on first join; 15 participants come from tournament backend. `creer_showdown(lancement, joueurs)` picks ShowdownEndGame when `lancement['mode']=='endgame'`.

### 5.3 Departure zone (`zone_de_depart`, `endgame.py:139-167`)
- Env override `BT_ENDGAME_ZONE="x,z"` → immediate `(x,z)`.
- Else `nv = navigation.carte(battle)`; `b = battle.map_bounds()` (map points, see §2.1). If `nv`:
  - up to **300** random candidates `x ∈ [b0+1500, b1-1500]`, `z ∈ [b2+1500, b3-1500]` (current bounds → x ∈ [-13070,13309], z ∈ [-14348,13164]).
  - candidate must be landable: `nv.atterrissage(x, z, rayon=4)` not None.
  - `part_de_terre(nv, x, z, RAYON_DEPART=2048)` (`endgame.py:126-137`): 64 uniform samples in the disk, fraction where `nv.atterrissage(px,pz,rayon=2)` succeeds; accept immediately if `t >= TERRE_MIN (0.9)`; otherwise keep best `t`.
  - Return best candidate if any.
- If no `nv` or no landable candidate: random point from `map_points()` = `ca_info_vehicle_points` + `ca_info_revive_points`; else map-bounds centre (≈ (119.5,-592.1)).

### 5.4 `CercleEndGame` (`endgame.py:191-216`)
- Inherits `Cercle`; class attrs `CARTE_ENTIERE=False`, `BOTS_PROTEGES=False`.
- `__init__(battle, centre)`: calls `Cercle.__init__` (which picks centre, radius 34000 from drama) then overrides `self.phases = [dict(p) for p in PHASES]`, `self.r = RAYON_DEPART (2048)`, `nx,nz,nr = cx,cz,2048`. (No speed scaling; `wait/shrink` used raw.)
- `start()`: `started=True`, `next_damage=elapsed+1.0`, `_begin_phase(0)` (so it picks phase 0's next target at once: radius 1024, `zone_suivante` portee 1024; `send()` with `idx=0`, `CARTE_ENTIERE=False`, not shrinking → wait branch: `start_time=int(time.time()), wait_time=40.0, in_time=0.0, shrink_time=45`).
- `_pick_next()`: `nr = float(phase['next_radius'])`; `self.nx, self.nz = zone_suivante(battle, cx, cz, r, nr, phase.get('deborde', 0.0))`; `nr = nr`.
- `_begin_phase(idx)`: calls base, then if `phases[idx]['id'] >= 1010` and `battle.recharge` → `battle.fermer_reapparitions()` (see §5.7).
- Zone next-centre selection `zone_suivante` (`endgame.py:169-189`): `portee = r*0.85 if nr <= 0 else max(0, r - nr + deborde*nr)`; up to 60 candidates uniform in disk of radius `portee` around current centre; require landable `rayon=2` and `part_de_terre(nv,x,z,max(nr,120),n=40) >= 0.9`; return first good, else best, else current centre. If `nv` is None returns the first random point unchecked. Because `deborde>0` for 1006-1009, the next circle may extend outside the current one ("moving" final circles); the final 1010 centre is within 81.6 u of the 1009 centre and shrinks to radius 0.
- Damage messages and logic are inherited from `Cercle`; message `S_FIGHT_UPDATE_POISON_STATUS` has `cur/next` etc. from `Cercle.send`.

### 5.5 Match start & drop (`endgame.py:386-403`, `536-548`)
- Island phase: `start_at=25 s`; `Ile.nombre()` returns **1000** bots visible on island for EndGame with spawn cadence `APPARITION_ENDGAME=(0.2,0.5)` s (`ile.py:20-24,48`), hidden at finish except EndGame keeps them (`ile.py:131-138`).
- `EndGameEnLigne.start_match()`: `stage=STAGE_START`, `now=time.time()`, `ile.fin()`, push `S_FIGHT_STATE_INFO {stage:2, start_stage_time:int(now)}`, `vues.activer()`, `cercle.start()`, `largage(self)`, `push_counts()`, log.
- `largage(battle)` (`endgame.py:386-403`):
  - `cx,cz,r = cercle.current()` (= departure centre, 2048); `hauteur = altitude_largage` (`endgame.py:219-232`): 48 random samples in disk radius r, `haut = max(1200.0, p[1] for landable samples rayon 4)`, result `min(PLANE_Y=8000, haut + 3200)`.
  - `vivants = [f for f in fighters.values() if f.alive and not sorti]`; `points = points_de_largage(cx,cz,r,len(vivants))` (`endgame.py:234-250`): for each of n, up to 30 attempts draw uniform point in `0.85*r` (1740.8 u) and accept if distance to all previous ≥ `ecart*(1 - essai/30)` where `ecart = 0.3*r = 614.4`; else keep last draw; finally `random.shuffle(points)` so player/bot assignment is random.
  - `places = ia_endgame.places_d_atterrissage(battle, bots)` (AI landing targets, `ia/endgame.py:81-120`: candidates in 0.85r landable, score `hauteur_gout * normalized altitude + 0.6*proximity to next-zone centre + U(0,0.35) - 1.5 if closer than 450 to taken`).
  - For `(f,(x,z)) in zip(vivants,points)`: `equiper(battle,f)`; bots: `ia_endgame.preparer_bot(f)`, `larguer_bot(battle,f,(x,hauteur,z), places.get(f.unit_id,(x,z)))`; humans: `larguer_joueur(battle,f,(x,hauteur,z))`.
- `larguer_joueur(battle,p,pos)` (`endgame.py:344-367`): `in_plane=False`, `in_air=True`, `saut_a=elapsed`, `etat_parachute=AIR_STATE_FREE_DROP(1)`, `pos=pos`, `vitesse_ref=None`, `last_road_pos=None`. If `p.sess is None or p.sess.closed` (absent): place on ground via nav `atterrissage(x,z,rayon=40)` (in_air=False, pos y+0.5), log. Otherwise: if `p in battle.cavaliers()` (flying mount parachute cosmetic item 907, `partie.py:671-680`) push `S_FIGHT_GO {unit_id,x,y,z,move_dir:-1.0}`; push `S_FIGHT_START_PARACHUTE {player_unit_id, state:1(AIR_STATE_FREE_DROP), type:1, renter:0, action:0, pos_x,pos_y,pos_z, time_ts:int(t), time_ms:int(t%1*1000)}` to p; if not cavalier `battle._recreer_chez_les_autres(p)` (`S_FIGHT_UNIT_DESTROY` + `S_FIGHT_PLAYER_INIT` to others, or `vues.recreer`). No plane messages (`airline=None`, no `S_FIGHT_AIRLINE_START`).
- `larguer_bot(battle,f,pos,cible)` (`endgame.py:369-384`): sets `in_plane=False`, `in_air=True`, pos, `ai.sur_ile=False`, `ai.jump_at=now`, `ai.land_target=cible`, `land_asked=False`, `ai.land_at = now + (pos[1]-1000-OPEN_AT)/PLONGEE + OPEN_AT/PLONGEE_VOILE` (from bots constants), and `bots._start_air(...)` if bot spawned or room to show (shown via `bots.tick_air`).
- `remettre_ia(f)` (`endgame.py:450-465`): resets all `cerveau.Mind()` attributes except `('skill','aggression','caution','builder','looter','tournoi','rotation','ville')`; clears `air,recherche,saut_avec,nav,chemin,land_target`, sets flags `land_asked,land_oracle,y_uncertain,attend_chef=False`, `land_retry=0`. Used on bot respawn and by `rappel.ramener` (`rappel.py:423`).

### 5.6 Equipment (`equiper`, `equipement_aleatoire`, `signal`, `endgame.py:252-342`)
- `signal(battle, f, **d)` (`endgame.py:299-306`): for humans only, push `S_FIGHT_WIZ_CMD_RESP {'resp': msgpack.packb({'bt_endgame': d}, use_bin_type=False)}` to f. If `battle.recharge`: `d` additionally gets `vies=max(0,vies_de(f))`, `vies_max=3`, `recharge=1 if battle.reapparitions_ouvertes() else 0`.
- `equiper(battle, f)`:
  1. `signal(battle,f, ordre=0 if recharge else 1, niveau_fixe=3)` → client patch reads `bt_endgame` to reorder weapon slots / fix build level.
  2. Removes every equip except `SLOT_HOE=100` (`objets.del_equip`), clears every bag item except `COMMON_MATERIAL=7020` (`objets.set_stack(...,0)`).
  3. Loadout: recharge → `equipement_aleatoire()`; otherwise duel kit `ARMES=(1213,1413,1502)` + `SOINS=((4002,2),(4103,6))` and `MUNITIONS=((2005,30),(2002,180),(2003,30))`.
  4. `equipement_aleatoire()` (`endgame.py:254-289`): 3 weapon slots: `arme_au_hasard(CASE1,1213)`, `arme_au_hasard(CASE2,1413)`, `arme_au_hasard(random.choice(CASE3),1502)`. `armes_de(famille)` collects all `battle_items` with `type==1`, not `HORS_BUTIN={1401,1402,1403}`, `gun_info['gun_name']==famille`, `gd.battle_item_ok`, sorted by rarity ascending; `arme_au_hasard` picks a random non-empty family, then a random rarity item. Plus `random.sample(CONSOMMABLES, 2)` (item_id, qty). Cases returned `[(item_id,1)x3] + 2 consumables`; ammo dict per `bullet_type`: sum `BALLES.get(fam, AMMO_PACK.get(bt,30))`, capped at `max_stack(bt)`, returned sorted.
  5. `zip(objets.EQUIP_SLOTS (101..105), cases)`: `objets.new_equip` + `send_add_equip` (5 slots: 3 weapons + 2 consumables; consumables sit in equip slots 104/105).
  6. Ammo stacks via `set_stack`; `COMMON_MATERIAL=2500`; for humans, top up trap `20010` (cola) to **3** (`pieges.donner_piege`).
  7. `soins.stop(f,battle)`; `hp=100, shield=100`, `live_state=LIVE_ALIVE`, `build_skill_level=3`; bots get `using_slot=EQUIP_SLOTS[0]`; humans get `battle.update_vitals(f, build_skill_level=3)`.
- Structures: `pv_pleins=True` → `structure_hp(..., plein=True)` returns `(max_hp, max_hp, 0.0)` (`partie.py:76-97`), so EndGame builds are full HP immediately; build level forced to 3 via `niveau_impose=3` (`partie.py:313-320`).

### 5.7 Respawn lives (EndGame Recharge only) (`endgame.py:291-297,405-502,567-597`)
- `vies_de(f) = getattr(f,'vies',3)`; `en_attente(f) = getattr(f,'reapparition',None) is not None and not f.sorti`; `alive_fighters()` overrides to return fighters with `f.alive or en_attente(f)` (`endgame.py:589-592`) — players waiting to respawn count as remaining players for `S_FIGHT_PLAYER_NUM`, placement and victory checks.
- `peut_reapparaitre(f)` (`endgame.py:570-573`, called by `combat.kill` before rank assignment): `self._reapparitions and not self.over and self.stage == STAGE_START and not f.sorti and vies_de(f) > 1 and self.cercle is not None and self.cercle.started`. So with 3 lives: deaths at vies 3 and 2 respawn; death at vies 1 is final. `CercleEndGame._begin_phase` at phase 1010 calls `fermer_reapparitions()` when `battle.recharge` → `_reapparitions=False`, signals humans alive or waiting with `bt_endgame {'annonce':'derniere_zone'}` (plus vies keys); those already waiting still finish their timer (`reapparaitre` does not check `_reapparitions`).
- `combat.kill`: `reapparait = peut is not None and peut(victim)`. If respawnable, rank is **not** assigned; `annoncer_elimination` still runs (kill feed `S_MSG_SYS_DEAD`, killer `kills+=1`, `sangsue`, headshot count, `missions.elimination`, `series`, `S_FIGHT_KILL_NOTICE`), then `battle.mort_avec_reapparition(victim, killer, dead_reason)` and `push_counts()` → return (`combat.py:334-344`).
- `mort_avec_reapparition` (`endgame.py:440-448`): `f.vies = vies_de(f) - 1`; `f.reapparition = elapsed + 5.0`; `signal(battle,f, mort={'dans':5.0, 'tueur': killer.name or '', 'raison': int(dead_reason or 0)})`; `loop.call_later(5.0, reapparaitre, battle, f, f.reapparition)` (token guard). No `S_FIGHT_OVER` on these deaths; client shows respawn countdown from `bt_endgame`.
- `reapparaitre(battle, f, jeton)` (`endgame.py:467-502`): if token != `f.reapparition` → return; `f.reapparition=None`; if `battle.over` → return; if `f.sorti` or not in `fighters` → `check_victory()`; clear `soins`, `regen`, `killer/death_time/rank=0`, `tue_par/regarde`; `hp=100, shield=100, live_state=LIVE_ALIVE`.
  - Spawn point `point_de_reapparition(battle)` (`endgame.py:405-423`): uses current circle `(cx,cz,r)` unless `nr >= 150.0` (target next circle radius), in which case uses target `(nx,nz,nr)`; samples up to 30 points uniform in disk radius `0.75*r` around that centre, returns first landable (`nv.atterrissage(x,z,rayon=3)` not None), else last sample.
  - Altitude `altitude_reapparition` (`endgame.py:425-438`): 17 probes within 400 u, `haut = max(1200.0, landable y)`, returns `min(8000, haut+1300)`.
  - Bot: `battle.despawn_fighter(f)` (pushes `S_FIGHT_UNIT_DESTROY`), `remettre_ia(f)`, `equiper`, random offset distance `U(0,300)` around spawn point at respawn altitude, `larguer_bot(battle,f,(px,alt,pz),(x,z))` (chute libre, lands toward x,z).
  - Human: `soins.liberer_client(battle,f)` (clears `S_USE_CONSUME`), push `S_FIGHT_PLAYER_UPDATE {unit_id, avatar_basic{hp,shield,max_hp,max_shield,live_state}}`, `signal(battle,f, renaissance=1)`, `equiper`, `larguer_joueur(battle,f,(x,alt,z))` (same `S_FIGHT_START_PARACHUTE` flow as initial drop; client revives on LIVE_ALIVE / handles parachute).
  - `battle.push_counts()`, log, `battle.check_victory()`.
- No spectator while waiting to respawn: `spectateur.reapparaitra(h)` (`spectateur.py:140-149`) blocks `C_FIGHT_FOLLOW_PLAYER`/watch changes when `reapparition` set (client would ignore `S_FIGHT_START_PARACHUTE` in spectator mode).

### 5.8 EndGame storm cleanup & loot rules
- `EndGameEnLigne.ruines()` (`endgame.py:599-606`): calls normal `ClassiqueEnLigne.ruines` (abandoned structures), then `pieces_dans_la_tempete(battle)` (`endgame.py:101-116`): keep structure if its cell centre `(idx[0]+0.5)*GN_W, (idx[2]+0.5)*GN_W` is within `(current radius + 600)^2` of current circle centre OR any alive fighter is within 300 u; remove connected groups with no kept piece, max 300 pieces per call via `battle.groupes_a_retirer` (`partie.py:1325`), broadcast destroy updates.
- `butin_des_elimines=False` → `combat.drop_bot_loot` empties inventory (except hoe) then returns without `burst_items` (`combat.py:446-449`); `sangsue` still heals killer 50 HP/150 mats/ammo (`combat.py:399-428`); `sans_butin=True` → no loot spawning (`partie.py:940`) and no airdrops; `EndGame` has no chests/loot.
- EndGame `cloturer_classement()` sets `_classe_bots=True` so bots' results are not posted to the BR ranking (`endgame.py:562-565`).

---

## 6. Victory, placement & results

### 6.1 Triggers (`partie.py:1073-1097`, `endgame.py:594-597`, `classique_en_ligne.py:353-356`)
- `Bataille.check_victory()`:
  - returns if `player is None` or `over` or duel.
  - `vivants = alive_fighters()`; `humains = [h for h in humains() if h.alive]`.
  - `len(vivants)==1 and humains` → `finish(True, f=humains[0])` (human wins; note if multiple humans alive? only one can be `vivants[0]`, `humains[0]` is the alive human; in Solo only 1).
  - `not humains` and `len(vivants) <= 1` → `end_spectate(vivants[0] if vivants else None)`.
- EndGame override `EndGameEnLigne.check_victory()` (`endgame.py:594-597`): `if any(en_attente(f) for f in fighters.values()): return` → victory/finish is delayed until all pending respawns are resolved; else `ClassiqueEnLigne.check_victory` → (no equipes_jeu in Solo) `Bataille.check_victory`.
- Zone does not directly end the game; it kills players until one fighter/life remains. Final circle `finished` only sets permanent 10 HP/s zone damage for EndGame (5/s normal), ensuring resolution.
- `finish(win, killer, dead_reason, f)` (`partie.py:1634-1662`): returns if `over` or `p is None` or `p.sorti`. Sets `p.sorti=True`; if `p is self.player`: `player_out=True`; if win → `self.over=True`; `soins.stop`; `total = max(1, len(self.fighters))`; `rank = 1 if win else len(self.alive_fighters()) + 1`; `p.rank=rank`; ensures `road_map` has at least `[x,z]`; computes bonus/gains; pushes `S_FIGHT_OVER` to p; if win pushes `S_FIGHT_END {winner:p.name, timeout:15, team_mode:1}` broadcast (no `a=`) — note for Solo `team_mode` hardcoded 1; logs; `resultat_classe(rank,total,f=p)`; `missions.fin(self, rank, win, f=p)`; if win `cloturer_classement()`; `recompenser(p,gold,live_exp+kill_exp+rank_exp,rank,win)`.
- `end_spectate(winner)` (`partie.py:1088-1097`): sets `over=True`; if winner: broadcast `S_FIGHT_END {winner:winner.name, timeout:15, team_mode: self.team_mode if equipes_jeu else 1}`; `cloturer_classement()`. Used when all humans are dead/spectating and only a bot (or nobody) remains; also called from `equipes.verifier_fin` for bot-only winning team.
- Final placement (`combat.kill` lines 334-337): for a non-respawnable death, `victim.rank = len(battle.alive_fighters()) + 1` (if not already ranked). In EndGame `alive_fighters()` includes respawn-waiting fighters, so final rank accounts for them. In `EndGame` a human with lives left who dies gets no rank and no `S_FIGHT_OVER`; only final death does. `_quitter` (quit mid-match, `classique_en_ligne.py:248-277`) sets `rang = max(1, len(alive_fighters()))`, `f.rank=rang`, `hp=0/LIVE_DEAD`, no drop in EndGame? (drop_bot_loot still called, but `butin_des_elimines=False` suppresses items), `S_FIGHT_UNIT_DESTROY`, counts, resultat_classe, missions.fin(false), recompenser(0,0,...), check_victory.
- Bots that survive to the end: `combat.kill` bot path assigns rank via alive count; when the last human dies or last bot wins, victory is via `finish`/`end_spectate`; `classement.fin_bots` ranks remaining bots by `(-kills, -(hp+shield), random)` only in non-EndGame (`EndGame.cloturer_classement` skips bots).

### 6.2 `S_FIGHT_OVER` fields (`partie.py:1654`, proto cmd 23 subcmd 135)
Fields actually populated by `Bataille.finish`:
`is_win (1/0)`, `total (min(127, len(fighters)))`, `rank (min(127, rank))`, `timeout:15`, `killer` (killer name string, `''` on win or environment), `reward` (= gold), `dead_reason` (0 default/weapon, 1 poison/zone, 2 fall), `team_mode:1`, `team_remain:0`, `reconnect:0`, `road_map` (last 200 floats `[x,z,...]`), `kill_map:[]`, `kill` (`p.kills`), `human_damage` (`p.damage`), `build_num` (`p.builds`), `move_dist` (`int(p.move_dist/10)` metres), `collect_material_num` (`p.materials_gained`), `building_damaged:0`, `first_fight:0`, `gender`, `live_exp` (always **0**), `kill_exp` (`20 * kills`), `rank_exp` (`50 + (100 if win else 10)` + `round((live_exp+kill_exp+rank_exp) * min(1.0, bonus_exp))`), `battle_gold_num` (= gold), `level` (`role['lv']` or card lv), `exp` (`role['exp']` or card exp), `appearance` (`p.appearance`), `alive_team_num` (`len(alive_fighters())`; for Solo equal to survivors), `death_time` (unix seconds if not win else 0). Proto has ~68 fields (flags, kill_pos, medal_commit, etc.); all others left absent/default.
- Gold: `50 + 20*kills + (200 if win else 0)`; doubled if `or_double` card (`partie.py:1664-1673`). XP passed to `recompenser` = `live_exp+kill_exp+rank_exp`.
- Team modes (Duo/Squad) use `equipes.ecran_fin` `S_FIGHT_OVER` with `rank` of team, `team_remain`, `rescure_count`, `live_exp/kill_exp/rank_exp`, and `S_FIGHT_TEAM_INFORM_RESULT` (`equipes.py:608-640`); EndGame is Solo so uses the single-player path above.
- `S_FIGHT_END` (cmd 23 subcmd 173): `{winner: VARSTR, timeout: INT16=15, team_mode: INT8=1}`. Sent broadcast on human win (`partie.py:1656`) or `end_spectate` (winner bot) with `team_mode=1` when no equipes_jeu (`partie.py:1095`). Team win sends `S_FIGHT_END {winner: chef.name, timeout:15, team_mode:b.team_mode}` to all sessions (`equipes.py:588`).

### 6.3 EndGame / Ranked result flow back to lobby
- `EndGameEnLigne.resultat_classe` = `ClassiqueEnLigne.resultat_classe` (`classique_en_ligne.py:374-406`): once per human (`f.classe`), if `stage==STAGE_START`, creates/updates `RESULTATS[cle]` (ticket from `joueurs[cle]`), `r.update(place, total)`, `compte = joueurs[cle]['compte']`; if no account → `r['classement_erreur']='compte inconnu'`; else builds body `{'compte', 'cle': sha256(ticket)[:40], 'mode': 'endgame' (MODE_CLASSEMENT), 'place', 'total': max(place,total), 'elims': min(99,kills), 'doubles': False (CARTE_POINTS=False)}` and async POST `/v1/jeu/classement/classique`; response stored `r['classement'] = {'avant','points','placement','eliminations','doubles'}` or `r['classement_erreur']`.
- `EndGameEnLigne._resultat`/`_annuler` add `r['endgame']=True` to the per-ticket result (`endgame.py:550-560`).
- `recompenser` (`classique_en_ligne.py:408-420`, inherited): stores `jeu=True, place=rang, victoire=win, eliminations, degats, constructions, temps, dist, materiaux, degats_constructions, tirs_touches, tirs_tete, elims_tete, missions=getattr(p,'missions',None), equipe=0`, `or`, `exp`; calls `gros_lot(p, r, 'EndGame')` if not `parti` (only if `elapsed >= DUREE_MIN 120` and account; `gros_lot.EN_LIGNE` table, `en_ligne.py:187-197`); `_fini_si_complet` marks `r['etat']='fini'` when `jeu` and ranking present/error; else schedules `_fini_sans_classement` after `CLASSEMENT_ATTENTE_S=8.0 s`.
- Missions for EndGame (`missions.py:326-343`): `place_missions(place, total)` (`endgame.py:118-124`): `1 if place<=1 else min(100, ceil(place*100/total))` (total = `len(fighters)` e.g. 10); values get `place` converted (top 2 at 10 → 20 = top20; at 15 top 3 → 20), `place_endgame = original place`, `endgame=1` flag; objectives compute `endgame_victoires` (original place==1) and `endgame_top3` (<=3) from `place_endgame` (`objectifs.py:220-225`); top10/top3/victoires use converted place. Online save: `lobby.missions_apres_partie(sess, dict(r['missions'], endgame=1, place_endgame=r.get('place')))` (`jeu_en_ligne.py:719`).
- Return to lobby: client leaves battle → `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` (`handlers/match.py:105-109`) → `jeu_en_ligne.resultat(sess)` polls game server `/resultat?cle=...` up to `RESULTAT_S` (1.5 s interval), then `_appliquer_une_fois` → `appliquer` → `appliquer_endgame` (`jeu_en_ligne.py:706-736`):
  - `role['gold'] += r['or']`; `progression.gagner_exp(role, r['exp'])` returns diamonds from levels; missions; `classement.fin_classique_en_ligne(role, r, sess)` (mode `ENDGAME`, `team_mode` in `S_GAME_UPDATE_GRADING` set to `DUEL_TEAM_MODE=11`, no recent-history record; applies stats, overrides points with `r['classement']['points']` if present, consumes `Points x2` if `doubles`); `accounts.save_account`; `_diamants_niveau` sends `S_GAME_UPDATE_AVATAR_INFO` and level-up banner; `S_GAME_UPDATE_GRADING` sent by `fin_classique_en_ligne` with `{ori_grading, ori_sub_grading, ori_score, grading, sub_grading, score, team_mode}`; message if `classement_erreur`; `_cadeaux` (Christmas gifts) and `_gros_lot`.
  - If player died/disconnected, `jeu_en_ligne.reprendre` / `lire_plus_tard` applies the result later; cancelled tickets (`etat: 'annule'`, e.g. joined after takeoff `raison:'decolle'`) show banner "La partie avait déjà commencé quand ton jeu l'a rejointe : elle ne compte pas." (`jeu_en_ligne.py:449-459`).
- Local/non-dedicated player victory (`Bataille.finish` → `recompenser`, `partie.py:1681-1698`): adds gold/exp to local `role`, `progression.gagner_exp`, `accounts.save_account`, `annoncer_niveau` → lobby `S_GAME_UPDATE_AVATAR_INFO`, `gros_lot_solo`; ranking via `classement.fin_joueur` sends `S_GAME_UPDATE_GRADING` to lobby (`classement.py:542-568`).

---

## 7. "Dawn Star" / winner title / top rank

- Protocol (`data/protos.json`):
  - `S_FIGHT_DAWN_STAR`: cmd 27 subcmd 210, module `fight2_pto`, empty body, direction S.
  - `C_FIGHT_DAWN_STAR_QUIT`: cmd 27 subcmd 64, module `fight2_pto`, body `[INT8 is_quit]`, direction C.
  - Also present but unused: `S_FIGHT_PREPARE_WIN` (cmd 27 subcmd 179, empty), `S_FIGHT_END_TIMESTAMP` (cmd 27 subcmd 120, `ts`), `S_FIGHT_AURORA_AIRDROP_*`, `S_FIGHT_REBORN_*` (the original game's generic reborn/revive protocol).
- The decompiled server **never sends `S_FIGHT_DAWN_STAR`** and registers **no handler for `C_FIGHT_DAWN_STAR_QUIT`** (grep across all `.py` sources). `core.Session.dispatch` (`core.py:149-159`) logs unknown message names and drops messages with no handler in `HANDLERS` silently (debug log `[NON GERE]`), so a client sending `C_FIGHT_DAWN_STAR_QUIT` gets no reply. There is no server-side "Dawn Star" flag/title on victory.
- The victory "title" the client can display is carried by `S_FIGHT_END.winner` (winner's name) plus `S_FIGHT_OVER` (`rank`, `is_win`, etc.). Nothing else is sent for the winner display; `S_FIGHT_OVER` fields like `has_wonderful`, `win_row`, `medal_count`, `kill_hunt_num`, `has_best_show` are never set.
- Rank titles (`data/tables/ca_info_grading.json`, 25 rows): grading1 1..8 Chinese names; rows 24-25 have score 9000: row 24 `grading1=7` 暗月枪神 (Dark Moon Gun God), row 25 `grading1=8` **破晓至尊 (Dawn Supreme / "Supreme de l'Aube")**. Server mapping (`classement.py:1231-1237`):
  `NOMS_RANGS = {1:'Bronze',2:'Argent',3:'Or',4:'Platine',5:'Diamant',6:"Maître d'armes",7:'Invincible artilleur',8:'Artilleur suprême'}`; EN `{...,7:'Invincible Gunner',8:'Supreme Gunner'}`; sub-grades I..VI.
  `palier()` returns `(7,1)` for points ≥ `SOMMET=9000`, `(8,1)` only if `points >= 9000` **and** the uid is in `supremes(role, mode)` = top `SUPREMES=5` players of that mode's leaderboard who all have ≥9000 (`classement.py:105-114,917-923`); below 9000 grade from `ca_info_grading` score thresholds (`_paliers`, `classement.py:92-103`), start `POINTS_DEPART=1000`. Grade 8 is named "Supreme de l'Aube" in French docs and Chinese 破晓至尊; this is the only "Dawn" title in the server, and it is a ranking grade, not a per-match winner title.

---

## 8. Anti-cheat / bot-protection flags summary

| Flag | Value | Effect | Ref |
|---|---|---|---|
| `CARTE_ENTIERE` | True in `Cercle`, False in `CercleEndGame` | phase 0 whole-map wait without shrink & special initial `S_FIGHT_UPDATE_POISON_STATUS` branch; False → phase 0 shrinks | `cercle.py:23,123,205`; `endgame.py:194` |
| `BOTS_PROTEGES` | True in `Cercle`, False in `CercleEndGame` | bots capped at 1 HP (before finished) and non-spawned bots teleported inside after `COINCE_DEHORS`; False → full damage | `cercle.py:24,150-166`; `endgame.py:195` |
| `COINCE_DEHORS` | 30.0 s | bot outside timer; approach by >100 u resets timer | `cercle.py:17,155-163` |
| `BATTLE_CIRCLE` | True | creates circle in `Bataille.__init__` | `config.py:42`; `partie.py:166` |
| `BATTLE_CIRCLE_SPEED` | 1.0 | divides `wait_time`/`shrink_last_time` (normal BR only; not EndGame) | `config.py:43`; `cercle.py:27-28` |
| `BATTLE_ZONE_DAMAGE` | 1.0 | multiplier on `hurt` | `config.py:44`; `cercle.py:139` |
| `BATTLE_AIRDROPS` | True | enables airdrop trigger | `config.py:45`; `largages.py:48-49` |
| `BATTLE_SAFE_DEPTH` | 200 | sent as `safe_depth` in `S_FIGHT_UPDATE_POISON_STATUS` | `config.py:46`; `cercle.py:201` |
| `ignore_shield=True` | zone damage | bypasses shield, HP only | `combat.py:275,705-706` |
| `BT_ESSAI_INVINCIBLE` | env | `Fighter.invincible` blocks all `apply_damage` | `monde.py:92`; `combat.py:268-269` |
| movement anti-cheat | `VITESSE_MAX=200`, `SAUT_MAX=150`, `VITESSE_FENETRE=1.0`, `VITESSE_MARGE=80`, `VOL_LIBRE_S=20` | speed/wall validation; teleports back via `S_FIGHT_GO` | `handlers.py:109-177` |
| test cheats | config `COMMANDES_TRICHE=False` | `#zone`, `#largage`, `#finale`, `#victoire` in `triche.py` | `triche.py:583-657` |

---

## 9. Other revive/recall systems in scope (`rappel.py`, `equipes.py`) vs EndGame Recharge

- **EndGame Recharge** (above) is the only per-player life/respawn system for Solo/EndGame: `VIES=3`, 5 s timer, free-fall respawn above next zone, disabled at phase 1010, state sent via `S_FIGHT_WIZ_CMD_RESP`/`bt_endgame` (`mort{ dans,tueur,raison }`, `renaissance=1`, `annonce='derniere_zone'`, `vies`, `vies_max=3`, `recharge`), player revives via `LIVE_ALIVE` → `S_FIGHT_PLAYER_UPDATE` → `S_FIGHT_START_PARACHUTE` (client `EVENT_REBORN` path; no `S_FIGHT_OVER` on intermediate deaths).
- **`bataille/rappel.py`** is teammate recall for Duo/Escouade only (`creer(battle)` returns None if `equipes_jeu is None` or `config.BATTLE_RAPPEL` False, `rappel.py:615-620`); EndGame/Solo has no `equipes_jeu` → `battle.rappel=None` (`a_la_connexion` sends `S_FIGHT_SMALLMAP_REBORN_POINT {'ids': []}` on join, `rappel.py:622-630`). Rules/numbers: 13 revive emitters from `ca_info_revive_points` (`UTILISATIONS=1`, `DUREE_BALLON=240 s`, `ACTIVATION_S=4.8 s`, `PORTEE=50` + `MARGE=45`, `HAUT_MAX=150`, `RETOUR_MIN/MAX=300/420`, `HAUTEUR_RETOUR=1000`, `PV_RETOUR=100`, `BOUCLIER_RETOUR=0`, reward weapon `1111` revolver + `(2001,45)` ammo + 100 materials, `PARACHUTE_RAPPEL=6`); closes when circle phase id ≥ `FIN_PHASE=1005` (`rappel.tic`, `rappel.py:554-564`) — i.e. before EndGame phase range; uses `S_FIGHT_AOI_REBORN_POINT`, `S_FIGHT_SMALLMAP_REBORN_POINT`, `S_FIGHT_AOI_DEAD_BALLOON`, `S_FIGHT_PLAYER_REVIVE_STATE`, `S_FIGHT_OP_REBORN_POINT_RESULT`, `S_FIGHT_OP_REBORN_SUCC`, `S_FIGHT_TEAM_MEMBER_UPDATE` extra `{revive_state, revive_outdate_time}`, and `bt_rappel` (`retour:1`, `annonce:'fin'`).
- **`equipes.py`** downed state (`LIVE_DYING`): `SECOURS_S=9.5 s`, `SECOURS_DIST=35`, `SECOURS_PV=30`, `A_TERRE_PV=100`, bleed `SAIGNEMENT_S=(45,30,20)`; kicks in only when `equipes_jeu` exists; zone damage on downed players can finish them (`apply_damage` allows `LIVE_DYING`, `combat.py:265-267`).
- **`lame.py`**: unrelated Frost Blade weapon (`SIGNAL=-780`, `A_CHARGE/A_DASH/A_ELAN/A_TOUCHE = 4/1/2/3`, 3 charges, 20 s recharge, `bt_lame` via `S_FIGHT_WIZ_CMD_RESP`); no interactions with circle/airdrop/endgame.

---

## 10. Loose ends / quirks worth knowing

- `cercle.py:205` normal BR phase 0 sends `next_radius = 34000` (equal to current) until phase 1001 begins; the first real target is picked at t = wait(phase 1000) = 60 s (scaled).
- `_begin_phase` always calls `_pick_next` for the *entering* phase, so the "next" target is chosen from the just-reached radius using the *new* phase's `next_radius`/`ratio`/`deborde`; the phase's own `wait`/`shrink` then run towards it.
- No player-specific circle message; `S_FIGHT_UPDATE_POISON_STATUS` is broadcast to all human sessions.
- In normal BR the circle has 34000 radius for first 60 s; damage starts at phase 1001 with hurt=1; the "final" 1007 shrink drives radius 512→0 in 30 s (speed 1.0) then permanent 5 HP/s.
- `endgame.largage` only zips `vivants` with `points`; dead/sorti fighters get no equipment at start; bots' inventory is emptied and replaced like humans.
- `EndGameEnLigne.__init__` calls `Bataille.__init__` with `game_mode=16` (game_mode hardcoded in `ClassiqueEnLigne.__init__`, `classique_en_ligne.py:48`); mode 14 is only the lobby/queue key and `MODE_CLASSEMENT='endgame'`.
- Local `Cercle` logs phase transitions in French: `partie %d : zone phase %d, rayon %d -> %d en (%.0f, %.0f)`.
- Data table `ca_info_drama` `poision_weather` list never sent; client may animate weather from its own table/phase id. `start_time` column unused.
- `ca_info_death_mode_zone` / `ca_info_conquer_zone` are unreferenced leftovers for other game modes (mode 14 in `ca_info_game_mode` is actually "3-team battlefield" in the original client table, not EndGame — EndGame is a BT Revival custom mode reusing lobby team_mode 14 and classement mode `'endgame'`).
