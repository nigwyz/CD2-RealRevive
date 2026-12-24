# 04 — Bots & AI (BT Revival, server-side)

Source tree: `work/btrevival-src/serveur/` (pycdc 0.8.4 output from `C:\BT Revival\serveur\*.pyc`).
All paths below are relative to `serveur/`. Line numbers refer to the decompiled `.py` files under `work/btrevival-src/serveur/`.
Units: game coordinates are decimetres-ish ("u"); `1 m = 10 u` (300 m = 3000 u). "BR" = battle royale (`duel is None`).

---

## 1. Config switches (config.py:49–65)

| Key | Value | Effect / where read |
|---|---|---|
| `BATTLE_BOTS` | `99` | Number of bot opponents (`partie.py:300–308`, env override `BT_ESSAI_BOTS`). 99 bots + 1 human = 100. `0` disables bots and the island. Also sizes classement (`classement.py:399–401`: `max(CLASSEMENT_JOUEURS, BATTLE_BOTS+30)`). |
| `BATTLE_BOT_ACCURACY` | `0.30` (reference) | Aim-error divisor base; read only in `ia/tir.py:48–52`. |
| `BATTLE_BOT_DAMAGE` | `1.0` | Damage multiplier vs humans and bots, `ia/tir.py:362`. |
| `BATTLE_BOT_ATTRITION` | `True` | **Dead switch** — not referenced anywhere in code. Comment says all bots are on map and fight for real. |
| `BATTLE_BOT_VIEW_DISTANCE` | `300` m | AOI radius = `300*10 = 3000 u`, `ia/directeur.py:118–124`; reused by human-vs-human AOI `bataille/vues.py:25–28`. `0` = all shown. |
| `BATTLE_ILE_BOTS` | `10` | Bots shown on pre-lobby island, `bataille/ile.py:22–28`. `0` = none. Endgame overrides to 1000. |
| `BATTLE_BOT_VIEW_MAX` | `24` | Max bots spawned on a client (nearest, with hysteresis); `0` = no cap, `ia/directeur.py:110–116`. Original game: 20. |
| `CLASSEMENT_JOUEURS` | `300` | Size of `saves/classement.json` roster (`classement.py:399–401`). |
| `CLASSEMENT_ADVERSAIRES_A_TON_NIVEAU` | `True` | Match bots by points proximity; `False` = random (`classement.py:502–522`). |

Related globals: `BATTLE_AIRPLANE=True`, `BATTLE_PREPARE_TIME=30`, `BATTLE_CIRCLE=True`, `BATTLE_CIRCLE_SPEED=1.0`, `BATTLE_ZONE_DAMAGE=1.0`, `BATTLE_BUILD_COST=5`, `BATTLE_BUILD_START_HP=0.10`, `BATTLE_BUILD_TIME=3.0`, `BATTLE_START_MATERIALS=0`, `BATTLE_STARTER_KIT=False` (config.py:25–47).

---

## 2. Bot creation, roster, identities, ranks

### 2.1 Classement roster (`classement.py`)

- File: `saves/classement.json`, version 1, season `S05`, seed `GRAINE = 20261016` (`classement.py:40–50`).
- `_taille_voulue` → `max(CLASSEMENT_JOUEURS=300, BATTLE_BOTS+30, minimum)` (`classement.py:399–401`).
- `_creer_bot(i, nom)` (`classement.py:337–350`): deterministic `random.Random(GRAINE*1000 + i)`; `uid = UID_BOTS(800001) + i`; `genre`, `cid` random from `gd.CIDS`; skill `s = clamp(gauss(0.58, 0.17), 0.25, 1.0)`; `niveau = clamp(int(8 + 80*s + gauss(0,15)), 1, 100)`; `tenue` = random complete outfit for gender from `_tenues(genre)` (all `type==3, slot=='clothes_all'` items installed for the gender, `classement.py:290–299`); `style` = sum of outfit item scores + random; `popularite` Pareto.
- Names: `_noms(n)` (`classement.py:256–288`) starts from `bataille/bots.py:19 NAMES` (~100 lore names: Mistral, Brindille, Castor, Zéphyr, … Galet), then generates variants with suffixes (`Rapide`, `Sauvage`, …), prefixes (`Capitaine`, `Agent`, …), `_tags` (`FR`, `Pro`, …), numeric suffixes, `x...x`, `JoueurN`, shuffled with the fixed seed. Length ≤ 14 chars.
- Per-mode stats (`classement.py:304–335`): `points = int(POINTS_DEPART(1000) + 8500 * ((s-0.25)/0.75)^1.6 * uniform(0.8,1.2))`, clamped to `[1000, SOMMET-1=8999]`; victories/top10/top25/elims derived from `s` powers. Modes `'1'` solo (100%), `'2'` duo (35%), `'3'` squad (60%), `'4'` empty. Duel stats separate (`_stats_duel_depart`, `6500 * (...)^1.7`). Top players are bumped to 9000–11800 ("Invincible artilleur"/"Artilleur suprême", `_sommet`, `_sommet_duel`).
- `apparence(profil)` (`classement.py:492–500`): base battle template for `genre` with `clothes_all` replaced by the profile's `tenue` if valid, `clothes_base = cid`, filtered through `gd.game_item_ok`.

### 2.2 Selecting bots for a match

- `create_bots(battle, n)` (`bataille/bots.py:84–101`) calls `classement.adversaires(role, team_mode, n, points=battle.points_adversaires)` (`classement.py:502–522`):
  - target `pts` = `battle.points_adversaires` if set (ClassiqueEnLigne sets the average of queued players' classement points, `bataille/classique_en_ligne.py:64–65`), else the local player's points in mode `team_mode` (or `1000`).
  - If `CLASSEMENT_ADVERSAIRES_A_TON_NIVEAU`: sort all bots in mode `str(team_mode)` by `|bot.points - pts| + uniform(0, 400)`, take first `n`. Else shuffle.
  - Missing bots are generated on demand (`_completer`), up to `n+30`.
- Structure: fight_id/log; `meilleur_niveau(f)` applied to every bot (`bots.py:98`).

### 2.3 `_new_bot(battle, name, i, profil)` (`bots.py:53–76`)

- `unit_id = battle.units.alloc()` — allocator starts at 1000 and **pre-increments** (`bataille/monde.py:296–304`), so first human is 1001, bots follow. `uid = profil['uid']` (800001+) for classement bots, else `900000+i`.
- `Fighter(unit_id, nom, gender, cid, is_bot=True, uid=...)` (`monde.py:44–141`): base `hp=100/max_hp=100`, `shield=0/max_shield=100`, `live_state=LIVE_ALIVE(1)`, `equipe=0`, `membre=0`, `using_slot=100`, etc.
- Appearance: `classement.apparence(profil)` if profile, else `bot_appearance(gender, cid)` (`bots.py:32–51`: random complete `clothes_all` installed for gender from `gd.base_items()`, `clothes_base=cid`; pool cached; fallback `tpl['clothes_all']=3000`). Guarantees 11/11 pieces (`gd.game_item_ok` filter).
- Equipment: slot `SLOT_HOE=100` gets item `1011` (hoe) with `bullet_num=100`; `using_slot=100`. `f.dir = random 0..360`, `ai = cerveau.Mind()`, `ai.heading = dir`.
- If not `sans_construction`: `bag[COMMON_MATERIAL(7020)] = Stack(random.randint(0, 60))` — bots start BR with 0–60 build materials. No guns at spawn.
- `f.classement = profil['uid']` (used for end-of-match stats); `ai.skill = profil['habilete']` when profiled.

### 2.4 Skill & personality (`meilleur_niveau`, `bots.py:125–138`)

Applied to **all** BR bots (since 24/10/2026) on top of profile skill:

```
h = (float(getattr(f,'habilete_sd', ai.skill)) - 0.25) / 0.75
ai.skill     = SD_HABILETE(0.65) + (1.0 - 0.65) * clamp(h,0,1)   # 0.65..1.0, median ~0.85+
ai.builder   = uniform(0.9, 1.0)
ai.aggression= clamp(gauss(0.66, 0.08), 0.5, 0.85)
ai.caution   = clamp(gauss(0.5, 0.08), 0.35, 0.65)
ai.looter    = uniform(0.55, 0.8)
```

`Mind.__init__` defaults (before override): `skill=gauss(0.6,0.17)`, `aggression=gauss(0.72,0.15)`, `caution=gauss(0.4,0.15)`, `builder=gauss(0.65,0.2)`, `looter=gauss(0.6,0.2)`, `rotation=uniform(0.8,1.25)` (`cerveau.py:51–60`, `cerveau.py:249–256`). `ai.tournoi=True` only in Showdown.

### 2.5 Mode variations

- **BT Showdown** (`create_bots_showdown`, `bots.py:103–123`): iterates `battle.showdown['adversaires']`, per-bot `random.Random(graine*1000 + n)` for cid/gender/outfit, `uid = 700000 + n` (700001.. for non-account entries), `showdown_n`, `habilete_sd`; `ai.tournoi=True`; `f.classement=None`; `meilleur_niveau` still applied then `joueur_de_tournoi` sets `tournoi`.
- **ClassiqueEnLigne** (duo/squad): `nombre_bots` (`classique_en_ligne.py:75–85`) = free slots in human teams that accept bot fill (`remplir`) + complete bot-only teams to `100/taille`. `apres_bots` (`classique_en_ligne.py:104–127`): fills human teams after their human members (`f.equipe=n`, `f.membre=…`, `ai.equipe_joueurs=True`), remaining bots form full teams numbered after human teams. Solo: `100 - len(joueurs)`.
- **EndGame / EndGame Recharge**: `PLACES=10`, bots = `10 - len(joueurs)` (`bataille/endgame.py:505–534`), every bot gets `ia/endgame.preparer_bot` (`endgame.py:66–79`): `ai.endgame=True`, `builder>=uniform(.92,1)`, `looter=uniform(.1,.2)`, `aggression=clamp(gauss(.7,.08),.55,.9)`, `caution=clamp(gauss(.5,.08),.35,.65)`, `rotation=uniform(1.5,2.1)`, `hauteur=uniform(.3,1)`. Overrides `nombre_bots`. At `largage` all get `equiper()` = 100 hp/100 shield, 2500 materials, construction level 3, duel loadout with AWP instead of Uzi (`endgame.py:70–76, 308–342, 386–403`).
- **Duel 1v1** (`bataille/duel.py:187–224`): one bot from `classement.adversaire_duel(role)` (closest 5 by duel points with noise 0–300, `classement.py:639–655`); on dedicated game server `adversaire_duel_points(pts)`. `_new_bot(..., 0, prof)`, placed on arena point 1, `landed=True`, `next_think=1e9`, `aggression=0.95`, `looter=0`, `builder=0.95`, `caution=0.35`, `ai.buildfight=True`, `ai.bf=buildfight.Etat()`. Skill **not** remapped by `meilleur_niveau` here (raw profile `habilete` 0.25–1.0). Arena builds unbreakable; match is 100 hp / 100 shield, construction level 3 (`duel.py:41–42`).
- **Sans construction**: `preparer_bots` (`bataille/sans_construction.py:55–62`) removes `COMMON_MATERIAL` and sets `ai.builder=0`; `construction.place` also refuses when `battle.sans_construction`.
- **Admin `#bot`** (`triche.py:175,286` → `bots.create_one`, `bots.py:144–163`): creates a bot immediately with `_new_bot` (+`meilleur_niveau`), gives `objets.random_weapon_bot()` + `ammo_for(w)*2` in a free slot; `using_slot=slot`, placed near the player by the cheat handler.

---

## 3. Pre-lobby island, plane, jump, landing

### 3.1 Pre-lobby island (`bataille/ile.py`)

- Created only if `BATTLE_AIRPLANE` and no duel and `BATTLE_BOTS>0` (`partie.py:190`), centred on `ISLAND_POS = (13722.47, 780.0, -9725.0)` (`partie.py:37`).
- Ticked during `STAGE_PREPARE` only (`partie.py:1010–1011`), after the player has started moving (`any(h.moved)` and oracle pilot connection; `ile.py:42–44`).
- Count = `BATTLE_ILE_BOTS` (10), or **1000** if EndGame (`ile.py:22–28`). Appearance interval `uniform(0.4, 1.6)` s (0.2–0.5 EndGame). Spawns one by one (`ile.py:49–55`).
- Picks an alive unspawned bot still `in_plane`, not already on the island (`ile.py:63–93`); random point in a 360 u radius disk around island centre; uses the **same bot object** that will later be in the plane (same name/outfit).
- Placement: if navigation map loaded → `nv.atterrissage(x,z,principale=False)` (ground layer, any component) else `oracle.ground_from_sky('ile', x, z, cb)` sets y when answered; `ai.y_uncertain` toggles. Calls `d.spawn(f)` (spawned to all clients) and movement uses the normal `mouvement.update` with `ai.tier=0` (probes + ground queries) — no special code path.
- Wandering (`ile.py:105–121`): pauses 1–6 s; then `goal` = random point on island disk, `goal_reason='ile'`, speed randomly `walk|run|run|sprint`; occasionally crouches (`pose=2` with p=0.15 when arriving). Position sent every `ENVOI=0.1` s (10 Hz). No damage possible (`Partie.damage_enabled()` is false until `STAGE_START`, `partie.py:322–325`).
- At takeoff `Ile.fin()` (`ile.py:123–141`): clears `sur_ile`, goal; `d.hide(f)` unless `battle.endgame` (EndGame keeps them visible until largage). They remain `in_plane=True` meanwhile.

### 3.2 Airline & jump planning (`bots.plan_jumps`, `bots.py:184–226`; `partie.start_match`, `partie.py:638–669`)

- After `BATTLE_PREPARE_TIME = 30 s` prep (or `start_at=0` if no plane), `start_match()` creates the plane:
  - Map bounds from `ca_info_vehicle_points`/`revive_points` (fallback ±12000). Airline centre = bounds centre + `uniform(-2500,2500)` on x,z; random heading angle; endpoints = centre ± unit*`PLANE_HALF=14500 u`; altitude `PLANE_Y=8000`; speed `PLANE_SPEED=600 u/s`. Flight length 29000 u → **`dur ≈ 48.3 s`**.
  - Human players put `in_plane=True` at point A, `player_state=11`, `parachute_state=6`.
  - Broadcast `S_FIGHT_AIRLINE_START` with `before_para=2`, `force_jump_time=now+dur-8`, then `bots.plan_jumps`.
- For each bot:
  - **Player-team bot** (`ai.equipe_joueurs`): `jump_at=None`, `attend_chef=True`, `saut_secours = t0 + max(2.5, dur - 4.0)`. It waits for a human teammate to jump via `equipes.saut(p)` (`equipes.py:225–238`): `saut_avec = player.uid`, `jump_at = elapsed + uniform(0.3,1.2)`, random polar offset radius `uniform(60,160)` u (`ATTERRIT_PRES`). If nobody jumps, when `now >= saut_secours` and no human teammate remains out of plane (disconnected/left), `sauter_seul` (`bots.py:228–238`) jumps immediately with random landing offset `gauss(0, GLIDE=1600)` around current plane pos.
  - **Team bots (bot-only Duo/Squad)**: share a plan per `f.equipe` (`plans` dict). First bot draws `t = clamp(Beta(1.6,2.2)*dur, 2.5, dur-3.0)`. Teammates reuse the same jump time + `uniform(0,0.6)` jitter, landing target ± `EQUIPE_ECART=150 u` per axis, landing time +0..1 s.
  - **Solo bot jump time**: `t = min(dur-3.0, max(2.5, Beta(1.6, 2.2) * dur))`, `jump_at = t0 + t`. Jump point `J = A + (B-A)*(t/dur)`.
  - **Landing target**: 25% uniform random anywhere in map bounds; else `J + perpendicular * gauss(0, GLIDE*2 = 3200 u) + forward * uniform(0, 0.6*GLIDE = 960 u)`, clamped to bounds.
  - **Expected fall duration** = `(8000 - 1000(OPEN_AT) - 1000) / FREE_FALL(330) + 1000 / CHUTE(75)` = 18.18 + 13.33 = **31.52 s**; `land_at = jump_at + fall * uniform(0.85, 1.15)`.
  - Air constants (`bots.py:22–30`): `FREE_FALL=330`, `CHUTE=75`, `OPEN_AT=1000`, `PLONGEE=360`, `PLONGEE_ECART=0.06`, `PLONGEE_VOILE=100`, `PLONGEE_TANGAGE=-75`, `OUVERTURE_ETALEE=200`, `GLIDE=1600`, `AIR_VIEW=6000`, `AIR_SEND=0.2`, `ATTERRISSAGE_ARME=0.6`.
- **No-plane fallback** (`land_without_plane`, `bots.py:258–269`): each bot gets `in_air=True`, `jump_at=now`, `land_at=now+uniform(0.5,4.0)`, random `land_target` inside bounds.

### 3.3 Tick / visible jump & parachute (`bots.tick_air`, `bots.py:274–334`, `_tick_visible_air`, `bots.py:411–462`)

- Each frame, for every unlanded alive bot:
  - If `in_plane` and `now >= jump_at`: leaves plane → `in_air=True`. A bot with `saut_avec` is handled by `equipes._bots_en_vol` (positioned at chef + offset + 30 u in y while chef in air; when chef lands, `bots.atterrir_pres`, `bots.py:240–256`, snaps to `ecart_vol` and nav/oracle landing, `y_uncertain` if unknown).
  - Visible flight begins only if `battle.plane is not None`, jump point is `< AIR_VIEW=6000 u` from a human camera (`_near_camera`), AND there is room under `BATTLE_BOT_VIEW_MAX` (`_room_to_show` counts alive spawned bots, `bots.py:340–354`). `_start_air` (`bots.py:375–401`) spawns the bot at plane pos −30 y in `player_state=12` freefall, sets `ai.air` (`ouvre=OPEN_AT+uniform(0,200)` for EndGame drops), heading to landing target, sends `S_FIGHT_PLAYER_INIT` with parachute move fields (`parachute_state=1`, `free_drop_state=1`, `parachute_type=1`, velocities, yaw/pitch/roll), marks `spawned=True`, records per-human `affiche_chez`/`vus`, `client_equips`.
  - Visible flight sim (`_tick_visible_air`): ground height `gy` fetched by `_ask_ground` (nav `atterrissage` radius 10 then 60, else oracle `sol_naturel` chain: `terrain('t')` then `ground('g')` at relief+12 then sky `'h'`; `oracle.py:123–137`). `open_y = (gy or 1100) + ouvre`; above it freefall speed 330, below canopy 75. Horizontal speed `hs = min(325 if free else 200, dist / t_left)` toward landing target (so it steers onto target); position updated kinematically; heading points to target while dist>30. State codes sent: 1 freefall, 2 canopy, 4 near ground (`y <= gy+35`), 5 landed (`y<=gy+0.5`), then final `player_state=13` armed with `arme_affichable(f)` and `ai.landed=True`, `in_air=False`, `next_think = now + uniform(0.3,1.2)`. Sends `S_FIGHT_PLAYER_UPDATE` at `AIR_SEND=0.2 s` (5 Hz) or on state change. If `gy` unknown when `y < 700`, it becomes current y and `y_uncertain=True`.
- **Invisible fall is not simulated**: bots that jump far from cameras or over cap skip `_start_air` and simply wait until `land_at`.

### 3.4 Landing resolution / oracle fallback (`tick_air`, `bots.py:302–334`; `land_now`, `bots.py:165–179`)

- When `now >= ai.land_at` and navigation map loaded:
  - Try `nv.atterrissage(x, z)` then radius 60 (`navigation.py:279–314`: nearest column whose top layer is open-sky, not water, in principal component, `sous_bloquee` false, `haut[c] <= y[s]+4*ech`).
  - Found → `land_now(x, pt_y+0.5, z)` (teleport, `landed=True`, `y_uncertain=False`, `next_think=elapsed+uniform(0.2,1.5)`, `spawn_if_near` triggers next visibility pass).
  - Not found → `land_oracle=True` and two seconds before `land_at` ask `oracle.sol_naturel(('atterrissage', uid), x, z, cb)`; callback: `y=None` → retry: `land_asked=False`, `land_at = now+1.0`, `land_retry++`; after 3 failures → **hard fallback** at `(x, current human's y or 1200.0, z)` with `y_uncertain=True`. Success → `land_now(x, y+0.5, z)`.
- If no navigation map (`navigation.carte()` None: file missing/loading, `BT_SANS_CARTE=1`, or 1v1): every landing uses the oracle path (`sol_naturel`) with the same retry/fallback; `y_uncertain` stays true until `request_ground` resolves it (see §4.7).
- When a bot enters simulation after landing, `next_think` is 0.2–1.5 s later; at first successful `request_ground` with nav map loaded, `y_uncertain=False`.

---

## 4. AI architecture

### 4.1 Frame loop & director

- Server battle loop runs at **20 Hz** (`FRAME_DT=0.05`, `bataille/session.py:10,144`; `bataille/en_ligne.py:30`), `dt` clamped to 0.2 s.
- `Bataille.tick` calls `bots.tick(self, dt)` only when `stage == STAGE_START` (`partie.py:1032–1034`), i.e. after plane takeoff / match start; during prepare only `ile.tick`.
- `bots.tick` = `tick_air()` then `Directeur.tick(dt)` (`bots.py:464–468`). `Directeur` is created lazily per battle (`bots.directeur`, `bots.py:78–82`) and holds: `Oracle`, spatial grid, LOS cache, item claims, engagement map (`engages`: human uid → set of bot uids; `engaged`), `finale.Regulateur`, `fin_de_partie`, nav budget.
- `Directeur.tick` (`ia/directeur.py:965–1035`):
  1. updates human velocities from last pos; applies deferred impacts (`appliquer_impacts`).
  2. resets per-tick nav budget (`NAV_BUDGET=900` A* nodes) and timer (`NAV_TEMPS=0.004 s` pathfinding CPU per tick).
  3. `buildfight.fermetures_dues` (wall edits waiting on bot shots), `regulateur.maj(now)` once/s, `fin_de_partie = finale.phase_tardive(self)`.
  4. rebuilds spatial hash grid (`CELL=1000 u`) of `en_jeu` fighters not in plane (bots only after landed; `directeur.py:226–240`).
  5. resumes unfinished path searches (`reprendre_trajets`).
  6. loops all bots landed (`_tick_bot`) or downed (`_tick_a_terre`). Exceptions logged, `next_think = now+1.0`.
  7. stores `engages`/`engaged`; builds `enquetes` counter (bots currently investigating/chasing per target uid, caps investigate at 3); `hunt(now)`; `chasse_bots(now)`; `update_visibility(now)`; `mesure_formes.tick` (debug); `oracle.flush()`; nav stats every 30 s.

### 4.2 Level of detail & cadence (`ia/directeur.py:27–61, 1100–1158`)

Distance `d = dist_to_player(f)` to **nearest human camera/focus** (after death a human's focus follows the killer or nearest living bot, `foyers`, `directeur.py:152–190`; cached per tick).

| Tier | Distance | Think period `THINK` | State send `SEND` | Move step | Ground query |
|---|---|---|---|---|---|
| 0 | `d < 3500 u` (350 m) | 0.25 s (±20%) = 4 Hz | 0.1 s (10 Hz); **0.05 s (20 Hz)** if `envoi_rapide` | every frame `dt` | `0.15 s` (`GROUND_EVERY[0]`) |
| 1 | `3500 ≤ d < 9000 u` | 0.6 s | 0.35 s | every other tick when hidden (`PAS_CACHES=2`, `directeur.py:1144–1146`), accumulated dt | `0.4 s` |
| 2 | `≥ 9000 u` | 1.5 s | 1.5 s | every 10th tick (`tick_no % 10 == unit_id % 10`), `dt*10 + idle` (`directeur.py:1140–1143`) | `2.0 s` |

- `envoi_rapide` (`directeur.py:1082–1098`): tier 0 and (`d < PROCHE_RAPIDE=600 u`, or `d < PROCHE=1500 u` and target is human and bot is in `buildfight` or action `combat/couvert/poursuite`). Gives 20 Hz position updates.
- `ai.tier` recomputed every tick in `_tick_bot` from `d`; default `tier=2` (`cerveau.py:68`).
- Each think (`_tick_bot`, `directeur.py:1113–1131`): `perceive(f, now, think_dt)` → `perception.forget` → `buildfight_br` (state transitions) → either `buildfight.decide`+`act` or `cerveau.decide`+`comportements.apply` → cancel revive (`secourt`) / recall (`rappel_balise`) if action changed → `tir.update` (unless reviving/recalling) → movement (`mouvement.update`) at LOD stride → `send_state` if spawned & due.
- Stun (`f.etourdi > now`): zero velocity, no think, still sends state at `SEND[tier]` (`directeur.py:1104–1110`). Trap effects on bots: `mecanismes.etourdir/geler/_controler/_repousser` set `f.etourdi` instead of physics (`mecanismes.py:132–188`).
- Shot/state budget: spawn/hide at most `SPAWN_PER_STEP=2` per visibility pass (5 Hz) (`directeur.py:49,765–819`).
- "hunt" (`directeur.py:1432–1452`): every 25–45 s per human, if no bot contact (`p.contact_a`) for `HUNT_QUIET=90 s` and human not in plane/air, one random bot within `HUNT_RADIUS=1800 u` (not combat/heal/zone) is given a noise of the human's position (accuracy 120 u) so it comes to investigate.
- "chasse_bots" (`directeur.py:1352–1377`): every `uniform(4,8)` s, if `regulateur.k > 1.2` (too many survivors), up to `int(1+(k-1)*3)` idle hidden bots get a fake noise (accuracy 150 u) of the nearest other hidden bot within `CHASSE_BOTS_RAYON=3000 u` → they seek and fight each other off-screen.

### 4.3 Perception & memory (`ia/perception.py`, `ia/directeur.py:1379–1430`)

- `VIEW_RANGE=2600 u`; FOV half-angle `FOV_HALF=70°` (`FOV_BUSY=60°` while action `pillage` or `soin`); outside FOV only `NEAR_SENSE=140 u` (360° proximity sense). Only bots landed are perceived as bots; humans in plane/air ignored.
- Grid neighbours scanned within 2600 u. Close contacts `< ENTENDU_PRES=350 u` generate auto-noise (`note_noise`, accuracy 25 u) at most every 2 s.
- LOS is measured with oracle rays (`has_los`, `directeur.py:269–287`): eye `pos.y+15` → chest `pos.y+11` (both fighters); if blocked, also eye → head `pos.y+16.5`. Cache: refresh every `LOS_AT=0.25 s` (if either is human) or `LOS_AT_BOTS=0.5 s` (both bots); stale after `LOS_PERIME=0.5 / 1.0 s`; invalidated by movement > `LOS_BOUGE=20 / 60 u` or re-requested at > `LOS_REDEMANDE=8 / 30 u`; free-space margin `LOS_MARGE=4 u`. While a fresh measurement is pending, previous visibility is kept for `VUE_GARDEE=0.6 s` (`directeur.py:1407–1409`).
- Awareness gauge 0→1.5 (`awareness_rate`, `perception.py:56–70`):
  - `base = 650/(dist+300)`, ×3 if target shooting (`now - tir_a < 1 s` human; `now - ai.next_shot < 0.6` bot), ×1.6 if moving (>10 u/s), ×0.55 if crouched (`pose==2`) and not shooting, ×0.35 if outside FOV; × `(0.65 + 0.7*skill)`; integrated by `think_dt`. Visible when `awareness >= 1.0`; decays `0.1/s` when unseen/out of FOV.
- Noise (`note_noise`): position = true pos + gauss(0, accuracy) in x,z; contact gets `awareness>=0.45`, `heard_at=now`; noise position overwrites only while not visible. Shot noise radius per weapon class (`armes.HEARING`): pompe 1300, flammes 400, pistolet 1100, mitraillette 1200, fusil 1600, precision 2500, explosif 2000, outil 250 u. Accuracy = `20 + 0.08*dist` (`directeur.noise`, `directeur.py:509–519`). Player construction noise radius `PLAYER_NOISE['construction']=650`. `on_hit` (`directeur.py:536–548`): `note_damage` puts approximate attacker pos (5% distance error), `awareness>=0.85`, `hurt_me_at=now`, sets `hurt_at`, `last_attacker`; cancels heal; `next_think=min(next_think, now+0.1)` (reaction within 0.1 s).
- Forget after `FORGET_AFTER=35 s` since last seen/heard/hurt; `target_id` cleared if contact forgotten (`perception.py:103–109`).

### 4.4 Far-away approximation & survivor regulator

- `approximated(a,b)` (`directeur.py:347–384`): True if both are bots and neither is spawned (`finale.cache`), or `min(dist_to_player(a), dist_to_player(b)) >= TIER_DIST[0]` (3500 u). In that case LOS is estimated instead of oracle rays:
  - With nav map: `formes.vue(battle, eye, chest, nv)` (true relief/shape raycast) and any structure blocking (`construction.premiere_piece`) ⇒ False. Else probabilistic by distance `VUE_LOIN = [(300,0.97),(800,0.90),(1600,0.75),(inf,0.55)]`; without nav map `.8/.5/.3/.15` at 300/800/1600 u.
  - ×0.35 if either bot action is `couvert/fuite/soin`; ×0.5 if either is in hidden-box (`now < ai.boite`).
  - If both bots and dist > `REGULE_LOIN=500 u`: `p *= regulateur.k` (min(0.95,...)); if both bots with nav map: `p *= clamp(k, REGULE_PRES=0.4, 1.0)`.
  - Deterministic per pair per 3 s (`hash((min_uid,max_uid,int(now//3)))%1000/1000 < p`), cached 1.5 s.
- Approximation also weakens bot accuracy: `hit probability × 0.75`; vs a bot target `ph *= min(1, 0.05 + 0.95*k)` (`tir.py:337–340`).
- `finale.Regulateur` (`ia/finale.py:24–89`): every 1 s, target survivors `cible = depart * fraction(phase) / 99`. Curves (`CIBLE`, `CIBLE_SD`, `CIBLE_EG`), e.g. BR: phase 1001→99, 1002→62, 1003→45, 1004→33, 1005→24, 1006→18, 1007→12, 'fin'→6 (linear interpolation inside phase; `depart` = bots at battle start). Error `err = (vivants - cible)/max(3 (EG) or 6, cible)`; `k = clamp(1 + (8.0 if err<0 else 4.0)*err, 0.03, 2.5)`. Before last phase, if `vivants <= 12` (BR/Showdown) or `<= 3` (EndGame), `k = max(1.0, k)` (never slow late fights below natural). `k` feeds bot-vs-bot engagement scores, LOS approximation and chase.
- `phase_tardive` (`finale.py:98–109`): true if circle phase id >= `TARDIVE_PHASE=1004` (Showdown: `1003`), or alive fighters <= `TARDIVE_VIVANTS=40` once circle started. Triggers endgame behaviours/hidden boxing.

### 4.5 Decision making — utility AI (`ia/cerveau.py`)

Actions: `combat, poursuite, enquete, couvert, soin, pillage, zone, fuite, attente, suivre, relever, rappeler` (`cerveau.py:20`). `decide()` (`cerveau.py:478–491`) calls `score_actions()`, picks argmax, with overrides: if `scores['zone'] > 0.95` and not in combat → `zone`; if `combat` while currently outside the zone and target >250 u or hp+shield<60 → `zone`. `STICKY=0.08` added to current action's score (`cerveau.py:474–475`). `ai.set_action` records `action_since`. `ai.target_id` persists only for combat/couvert/fuite/zone.

Key scoring formulas (`cerveau.py:312–476`):

- `hp = (f.hp + f.shield*0.6)/100`; `gear = gear_level(f)` (`cerveau.py:174–188`): +0.45×normalized best gun score, +0.15×ammo (2 capacities), +0.10 if ≥2 guns, +0.15×heals count/4, +0.15×shield/50.
- Target selection `pick_target` (`cerveau.py:193–225`): over known enemies (alive, not teammates; non-visible only if seen_at <1.2 s); downed enemies only within `A_TERRE_ACHEVER=600 u`; score `1/(1+dist/600)` +0.6 if hurt bot in last 4 s +0.25×(1-(hp+shield)/200) +0.15 if current target; ×`player_target_factor(f,o)` for human targets (1.0 until 4 bots already engaged with that human (`MAX_ON_PLAYER=4`), else 0.5 — `directeur.py:203–211`); ×0.3 if downed.
- `combat` base = `0.5 + 0.35*aggression + 0.2*hurt + 0.15*fin_de_partie`; +0.25 if target consuming/weak (<60 ehp)/reloading. If no gun ×0.25. If gun doesn't fit (`fit<=0`) and not hurt: ×`0.5+0.4*aggression`. One-time per-contact decision (`c.decided`): avoids fight for 10–25 s with probability `evite = 0.2*(1-aggression)` (+0.5*(1-k) for bot targets when approximated, or +0.35*(1-k) for tournament bot far >500 u); if hurt or well-geared keeps fighting. When not hurt and currently avoiding and dist>220 u → ×0.15. Long-gun engagement range `engage = clamp(500 + 900*aggression*max(gear,0.4), ..., min(1500, max long-gun range*0.95))`; if dist > engage ×0.35; if pillaging with gear<0.4 and dist>250 ×0.5. If hp<0.35 ×`(1-0.6*caution)`. Bot-vs-bot regulation: if approximated and dist>500 ×`min(1.3, 0.25+0.75*k)`; else if late game or tournament and not hurt: at dist>500 (endgame >150 both) ×`0.45+0.55*min(1.2,k)` (or `0.15+0.85*k` tournoi/endgame). Downed target: score capped ≤0.75. All-in (`PROCHE_SOIN=300`, hp<0.55, gun, target visible/recent/hurt): score forced ≥1.3, sets `tout_pour_tout` timer.
- `fuite`: if hp<0.3 and hurt and (no gun or hp < target ehp/100): `0.55+0.35*caution`; also any known enemy within `ECART=500 u` that isn't avoided or hurt us in last 3 s sets `fuite ≥0.8` and `ecart_uid`.
- `poursuite`: for non-visible contacts with age <18 s, dist<`CHASE_MAX=1800 u`, `awareness>=0.9`: `(0.3+0.45*aggression)*(1-age/18)*(0.5+0.5*gear)` (×player factor); best kept.
- `enquete`: for heard contacts (<25 s) within `INVESTIGATE_MAX=2200 u`: avoidance probability `0.2 + 0.8*(dist/2200) - 0.25*aggression` (+0.5*(1-k) bots approximated); if not avoided: `(0.25+0.4*aggression)*(1-age/25)*max(gear,0.35)`; ×player factor or ×min(1.5,k); if dist<350 u and has gun at least 0.7. Only ≤3 bots per uid (`ENQUETE_MAX=3`, checked in tick) may investigate; stop distance in behaviour `160 + 250*(1-aggression)` (`comportements.py:152`); search lasts `SEARCH_TIME=(4,9)` s wandering within 60 u of last pos, then avoids 10–20 s (`comportements.py:161–178`).
- `couvert`: if hurt in last `TOUCHE_REAGIT=2.0 s` with last_attacker: `0.3 + 0.45*caution + 0.25*(1-hp)`, +0.25 if hp<0.6.
- `soin`: if hp < `100*(0.35+0.35*caution)` with med item (4001/4002) or shield<40 with shield item (4101/4102/4103) and hp>60, and no known enemy visible within `PROCHE_SOIN=300 u` / recently (2.5 s): `(0.85 if no recent seen <350 u/2.5 s else 0.3) * (1.2 - hp)`.
- `pillage`: `(0.15 + 0.6*looter*(1-gear)) * (1.0 if elapsed-start <600 s else 0.7)`; halved after `fin_de_partie` (`cerveau.py:467–469`).
- `zone`: `0.25 + 0.8*urgency` (`zone_urgency`, `cerveau.py:274–298`): 1.0 if outside current circle with margin −150 u (inside is safer margin 150); 0 once inside `max(next_r*0.92/0.85, 250 u)`; else `urgency = clamp((ratio-0.35)/0.65,0,1)` with `ratio = need * AVANCE_ZONE[1.6 BR / 2.2 tournoi] * ai.rotation / time_left`, `need=(dist_to_next_center - next_r*0.85)/RUN_SPEED(42)`; `time_left = wait+shrink - t_phase` (endgame caps it by `endgame.avant_dehors`); `ai.rotation` 0.8–1.25 BR, 1.5–2.1 EndGame. Force-switch to `zone` when score >0.95 unless currently fighting (`decide`, `cerveau.py:482–487`).
- `attente`: `0.12 (+0.1 if gear>0.6)`; +0.2 after fin_de_partie.
- `suivre` (bot teammate of humans, `chef()`): if distance to nearest living grounded human teammate > `SUIVRE_LOIN=450` or (teammate shot/hit within `SUIVRE_COMBAT_S=4 s` and dist>200): `0.45 + 0.5*clamp((dh-450)/1550)`, ≥0.9 if aiding; halves `pillage/enquete/poursuite/attente` scores. Behaviour target = teammate pos + 90 u at angle `90°*membre+45°` (`comportements.py:477–492`).
- `relever` (Duo/Squad revive, `a_relever`): nearest human or bot teammate `LIVE_DYING` within `RELEVER_MAX=2500 u` not already being revived/claimed; score `0.95` (or `0.45` under fire).
- `rappeler` (`rappel.de`): go pick up eliminated teammate's balloon then activate beacon; scores 0.8 / 1.15 in progress / 0.4 under fire (`cerveau.py:457–466`).
- Hurt reaction (`now - ai.hurt_at < 3 s`): `enquete/pillage/attente` ×0.3.
- `fin_de_partie = clamp(1 - vivants/100)` adds combat aggressiveness late.

### 4.6 Behaviours (`ia/comportements.py`)

`apply(d,f,now)` (`comportements.py:29–42`) dispatches action to goal/pose/face, keeps loot goals inside next circle (`rester_dans_la_zone`), calls `finale.sortir` (opens own box wall with an edit if the goal is outside its 1-cell box) and periodic `recolter`.

- `combat_` (`74–130`): face target (known pos if not visible); picks `best_gun`; crouches. If target is weak/consuming/reloading or bot has >60 ehp advantage and dist<900 and hp+shield>50 (or all-in): close to 30 u + perpendicular strafe `±min(40, 0.15*dist)` (sprint if >150). If out of preferred range or LOS false: close to `0.7*pref_max` plus flank ±`min(250, 0.25*dist)`, sprint if >1.5×pref_max. Snipers back off if dist <0.6×pref_min. Sniper with skill>0.35: stand and crouch. Else strafe: far (>600 u): 30% chance strafe per 1.5–3 s, 70 u lateral; near: 85% chance per 0.35–1.2 s, 40 u; else stand, crouch probability 45% far / 15% near.
- `poursuite`: run/sprint to last known pos, search within 40 u (`_search`).
- `enquete`: move toward heard pos, stop at `160+250*(1-aggression)`.
- `couvert` (`180–218`): faces attacker; if `try_build_cover` succeeds → crouch; else looks for nearest cover point `abri_contre` via nav (`nv.abri`, cached 2.5 s, re-evaluated if attacker moved >80 u); if >600 u from attacker, runs to a point 250 u further away plus 250 u lateral; else strafes ±120 u; sprint.
- `fuite`: sprint to point `random(400,700)` u in the opposite direction with 150 u lateral bias; cached goal until done.
- `soin` (`239–270`): stand still, crouch; tries `abri_contre` if visible threat; item choice: hp<50 → 4002 then 4001; hp<75 → 4001 then 4002; shield<60 → 4101, 4103, 4102; uses real `soins.start` with duration + margin (`soins.duration`). Heal cancels on hit (`cancel_heal`).
- `pillage` (`382–423`): real item pickup loop (`pick_item` → `bot_pick` when ≤`PICK_DIST=22 u` and same floor ±25 u); `LOOT_MAX=25 s` timeout then ignore item 60 s (`LOOT_OUBLI`); claims via `d.claim`; otherwise wanders to a random point 120–450 u away biased 80 u toward next zone centre, every 6–12 s `recolter`, every 5–11 s `abstract_find`; optionally targets a building floor (`_maison_a_piller`, 75% chance per new pillage goal when nav map loaded: nearby building in `butin_carte.buildings_near(…, 450)`, not visited in 240 s, prefer interior points, ±8 u jitter).
- `zone`: target point inside next circle at `keep = r*uniform(0.35,0.65)` toward its centre if r>300 else `r*uniform(0,0.4)`; sprint if outside current radius; `endgame.rotation_protegee` and `endgame.debloquer`.
- `suivre/relever/rappeler` as above; `attente` (`581–605`): idle, random 60 u reposition (8%), random heading jitter, crouch 40% (60% late game); in late game boxes itself if threatened (`finale.boxer`).
- `recolter` (`425–436`): every `(6,12)` s while pillaging/waiting/zone/investigating/chasing, adds `random.randint(30,60)` `COMMON_MATERIAL` until 900 → bots effectively have infinite build materials over time, far from chests/loot.
- `item_value` (`343–380`): guns only if `objets.arme_pour_bot(iid)` (excludes `gun_type` in `TYPES_RAYON={7,12,13,18}`, `objets.py:151–154`); value 1.0 if no gun; duplicate gun 0; 3-gun limit (must free a slot / replace worse); ammo 0.55 if any owned gun uses that `bullet_type` else 0.05; `COMMON_MATERIAL` 0.25×builder if <300 stack; heal/shield 0.45 if total <6 else 0.05; grenades 0.2; score = value/(1+dist/200), min acceptance 0.12.

### 4.7 Movement & physics (`ia/mouvement.py`)

- Speeds `SPEEDS = {walk:18, run:42, sprint:56, crouch:26, a_terre:7}` u/s (`mouvement.py:27`). Turn rate 420°/s toward goal/face; arrive radius 10 u.
- Velocity smoothing: accelerate toward desired vector `k=min(1, dt*7)`, decelerate `k=min(1, dt*9)`.
- With nav map loaded: follows A* path points via `suivre_chemin` (see 4.8); body collision via `Carte.deplacer` / `formes` (`avancer` uses `formes.contourner` when shapes loaded: step-around obstacles at 30/60/90° both sides, up to `PAS_MAX=2 u` sub-steps; nearest free spot `degager` radius 14 u).
- Without nav map:
  - Steering by ring of 7 probe rays at ±30/60/90° around desired heading, length `PROBE_LEN=38 u`, height `PROBE_H=13 u`, issued every `PROBE_EVERY=(0.22 s tier0, 0.5 s tier1)`; response fraction `free` from oracle `'p'`/`'r'`; score = `0.6*cos(angle_to_desired) + free*1.0 − 0.9 if free<0.45` (+0.05 straight); pick best bucket. Ray also feeds shared decor memory (`memoire.verifier_paroi`: a second ray at +15 u height hitting at same point ⇒ real wall, remembered).
  - Void check for straight buckets: oracle ground query at 30 u ahead (`VIDE_SONDE=30`, `VIDE_HAUTEUR=60`), marks a direction as pit if no ground 60 u below feet.
  - Exact-direction short ray (`demander_regard`, 16 u, 0.25 s in tier1) and probe fallback stop movement if obstacle within `DIST_OBSTACLE=7 u` (`obstacle_devant`).
  - Decor memory (`ia/memoire.py`): shared per battle, grid 25 u cells, max 48 points/cell, dedupe 2.5 u, body radius 5 u, body band 4–17 u above feet; points removed when decor destroyed. Blocks step axis-by-axis if a known point lies in body cylinder.
  - Tier2 hidden bots avoid entering known building floor cells (`entre_batiment`, `butin_carte.dans_batiment`, `mouvement.py:699–705`).
- Grounding:
  - On nav map: `sol_carte` at every step (`mouvement.py:428–449`): layer under feet via `Carte.couche`; surface height via `formes.sol` if shapes loaded; `poser_y` snaps or starts a fall if drop > `CHUTE_MIN=4 u`.
  - Without map: `request_ground` every `GROUND_EVERY[tier]` (`directeur.py:386–458`): if `y_uncertain`, query `sol_naturel`; else `oracle.ground('g')` from feet+`SOL_DESSUS=22 u`, fallback `'h'` from sky; accepts if height change within ±`MONTEE_MIN..MONTEE_MAX` (14–45 u, growing with distance) and avoids snaps near structures; suspected big drop `> CHUTE_SUSPECTE=60 u` asks `terrain('t')`: if relief is 20 u+ higher and ≤ feet+14, it moves the bot onto relief (`relief (chute evitee)`) else confirms fall (`sol`); `poser_y` fall: gravity 230 u/s², max 650 u/s, landing damage if height in metres >10.5: `combat.fall_damage` = `int((m - 10.5)*5)` damage (`mouvement.py:302–376`, `combat.py:698–703`).
  - `verifier_terrain` every 0.5–1 s for tiers 0/1 without nav map: oracle terrain; if bot is > `RELIEF_PROFOND=25 u` under terrain, restore to last good pos (`dernier_bon`) within `RETOUR_MAX=120 u` or snap to terrain y (`directeur.py:460–507`).
  - Stuck: if goal progress <25 u over `STUCK_TIME=2.5 s` → `on_stuck` picks random goal 80–200 u away, blocks old goal 3–6 s (`mouvement.py:219–231, 389–397`). With nav map: `passage_bloque` closes the blocked layer-edge for all bots for `NAV_BLOQUE=30 s` (`battle.nav_bloques`), after 3 repeats asks a detour `DETOUR_CASES=(3,8)` BFS up to 400 nodes, or if hidden teleports to center of a later path cell (`poser_sur_trajet`, only when not spawned), or teleports to nearest main-component layer (`Carte.rejoindre`) if on isolated surface (`poser_ailleurs`, only if not spawned; `mouvement.py:471–650`).
- `step` when `ai.goal` reached: stops, clears goal.

### 4.8 Navigation data & world models (`ia/navigation.py`, `ia/formes.py`, `ia/oracle.py`, `ia/mesure_formes.py`)

- **Navigation map** `data/navigation.bin` (`carte_jeu.donnee('navigation','.bin')`): magic `BTNAV`, version + JSON header + LZMA payload; grid of 25 u cells (2.5 m), aligned to building walls; 0–16 stand-able layers per cell (ground, floors, roofs) with 4-neighbour links (walk/drop), sub-cells 3×3 (`sous_bloquee` bitmask) capture rocks/walls inside a cell; flags `EAU, COUVERT, PENTE, PRINCIPALE`; macro grid 200 u with representative layers and macro links; nearest open-sky landing layer `atterrissage`; `vue` estimate (not used for pathing); `abri` nearest cover point (`comportements.abri_contre`).
  - Pathfinding: `chemin_pas()` generator yields every 64 (local) / 256 (macro) node expansions; A* weight 1.25, edge cost 1.0 walk, 1.8 fall link, +0.4 slope; budgets `BUDGET_LOCAL=1500`, `BUDGET_MACRO=5000`; straight-line shortcut test `ligne` up to `LOCAL_MAX=56` cells; macro route for dist>24; partial paths re-planned; smoothing; `viser` looks 8 u ahead along current segment (max 6 u lateral).
  - Per-tick CPU budget `NAV_TEMPS=0.004 s` and node budget `NAV_BUDGET=900`; out-of-budget searches are stored in `Directeur.trajets_en_cours` and resumed next tick (`reprendre_trajets`); abandoned if bot no longer needs it or is combat/buildfight.
  - Path requests are made only when goal moved >30 u (`NAV_BUT_BOUGE`), stale >10 s (`NAV_REPLAN`), flagged `chemin_refaire`, or partial path ended; retry after 1.5 s.
  - Map disabled in 1v1 (`navigation.carte(battle)` returns None when `battle.duel`), by env `BT_SANS_CARTE`, or if file missing (falls back to §4.7 old steering).
- **Collision shapes** `data/formes_<carte>.bin` (`ia/formes.py`): real client collision shapes (relief grid 20 u + 2.5 u column slices [y0,y1,shape_id]); capsule `RAYON=4`, `MARCHE=3.5`, `HAUT=17`, slope 53°, step-up `SAUT=18`, `CHUTE_SANS=25 u`, `PAS_MAX=2 u`, `degager` radius 14 u. Used for `avancer` collision, foot height, and `formes.vue` LOS for far fights. Destroyed decor shapes removed via `formes.oublier` (called from `decor.destroy`) stored in `battle.formes_detruites`. Disabled in 1v1 / env `BT_SANS_FORMES`; fallback navigation map or no collision.
- **Oracle** (`ia/oracle.py`): batched geometry queries sent to a human's client (the server has no 3D decor): kinds `'g'` ground under (x,y,z), `'r'` ray to first obstacle (fraction free), `'h'` ground seen from sky, `'t'` terrain relief only, `'p'` movement probe through simplified far collisions (falls back to `'r'` if client unsupported → `'v'` line-of-sight legacy). Questions accumulate in per-session per-kind dicts keyed by (kind,key); latest same-key replaces earlier. Sent up to `MAX_BATCH = {g:600, r:400, h:1500, t:600, p:400}` per flush, one request of each type in flight per session; timeout `{g:1, r:1, h:3, t:1, p:1}` s; one `flush` per director tick. Routed to the human whose camera "covers" the points best (`_repondant`, distance ≤ `PORTEE=3500 u` for all points, minimizing max distance) else `battle.pilote()` (host). If no session in range → immediate `cb(None)` (degraded). Tracks `supports_new` by testing `g/r` reply lengths; 30 s performance report (`_ask` / `rapport`). `ground_from_sky` is `'h'`; `sol_naturel` chains `'t'` → `'g'` at `t+12` → `'h'` (so it never lands on roofs/tree tops).
- **Debug** `mesure_formes.py` (env-driven shape/LOS measurements, every 20 s report) — no gameplay effect by default.

### 4.9 Buildfight (BR build combats + 1v1) (`ia/buildfight.py`, `ia/directeur.py:1160–1305`, `ia/finale.py`)

- **Entering buildfight in BR** (`Directeur.buildfight_br`, `directeur.py:1160–1235`): disabled in duel (duel bots have `ai.buildfight=True` from start). Requires `ai.spawned` and `tier==0` (within 350 m) unless already in `bf_br` (`_bf_suivre`). Trigger: action in `combat/couvert/poursuite` or attacked by human within 2 s; target alive, grounded (not in_air/plane), and if bot target it must be spawned (visible). Distance ≤ `BF_ENTREE=450 u`; if `builder < 0.3` or dist > `BF_ENTREE_DIST=1500 u`, can still enter if materials ≥ `BF_MATERIAUX=60` (close) / `BF_MATERIAUX_DIST=30`; otherwise require materials ≥ threshold. Target must be visible or hurt bot <2 s. Limits: `BF_MAX_BOT=2` bots may buildfight the same bot target, `BF_MAX_JOUEUR=4` bots may buildfight the same human, `BF_MAX_ENTREE_BOTS=6` bots in bot-targeted buildfights total; bot-vs-bot entry gated by `regulateur.k` (`random() > k` → refuse) and by `c.hurt_me_at` within 3 s; optional `legacy` guard: `if not zone_urgency >= 0.5: require best_gun` when not close. Style `'duel'` if close and fewer than `BF_MAX=2` bots already dueling that target else `'distance'` (original comment name).
- **Endgame/late-game buildfight**: if `fin_de_partie` (`phase_tardive`), requires `builder ≥0.3`, materials ≥ `BF_MATERIAUX_FIN=40`, zone urgency <0.35, then picks target via `finale.cible_finale(…, BF_ENTREE_FIN=900 u)` (player or **spawned** bot, seen/hurt/entendu 5 s, score `1/(1+dist/300)+0.5 if hurt<3 s`). Entry refusal random `min(1,k)*0.6` if bot not defending; `ai.bf_refus = now + uniform(2.5,5.0)`; caps: all `en_bf` < `BF_MAX_FIN[0]=8` (normal) / `[1]=12` (tournament); per-target bot count < `BF_MAX_JOUEUR_FIN=3`. Style `'finale'`.
- **State** (`buildfight.Etat`, `buildfight.py:100–160`): mode default `'approche'`; fields for rush/tower/pont/box/eye/poison/pressure/heal plan/salves/combo/expansion. Modes: `approche, rampe, 90, pont, hauteur, box, soin, oeil, pousse, assaut, casse, evasion, descente, boxfight, agrandir, feu, abri, ouverture` (`decide/act`, `buildfight.py:505–606, 1056–1091`).
- **Core constants** (`buildfight.py:45–98`): piece placement delay `PIECE_DELAI=(0.09,0.2)` s (`BR (0.16,0.3)`), edit delay `EDIT_DELAI=(0.08,0.18)` (`BR (0.13,0.25)`), `DIST_RAMPE=750`, `DIST_90=350`, `DIST_TENIR=100`, `DIST_CONTACT=45`, `BOX_MAX=5 s`, `DANGER=75`, `DANGER_TOUCHE=130`, `DANGER_BR=60`, `DANGER_CRITIQUE=40`, `SOIN_OK=(85,70)`, `POUSSE=90`, `COUP_OEIL=((0.8,1.4),(0.45,0.9))` s, `COMBO_TIR=(0.8,1.3)`, `COMBO_PAUSE=(0.25,0.7)`, `GUERRE_MAX=(6,9)` s, `PLAN=(2.5,4.5)`, `PLAN_BR=(4,9)`, `PLAN_FINALE=(5,9)`, `TENIR_BOX=(8,20)` scaled by 1/k and aggression, `AGRANDIR_APRES=(7,14)` and `AGRANDIR_MAX=2`, `TOUT_DUREE=2.0`, `REPRISE=4.0` / `REPRISE_PV=50`, `BARGE` etc. Rebuilding after own piece destroyed: `partie.reaction_casse` delays bot `box_prochaine`/`next_build`/`bf.prochaine_piece` by `uniform(0.45,0.9)` s (`partie.py:1254–1263`).
- **Mode choice summary** (BR `choisir_br`/`plan_br`, `buildfight.py:671–758`): weighted random plan every 4–9 s among `pression` (0.35+0.35*builder +0.4 if enemy above), `hauteur` (dist-based), `tenir` (0.15+0.35*caution +0.45 if finale & far +0.3 if own hp<120 −0.25 if k>1.2), `assaut` (0.15 +0.6 if enemy weak +0.5 if mats<20 +0.2 if dist<200); recent plans penalized (×0.45+0.15*i, weights squared). Danger branch: if hp≤60 (or hp≤110 with 50 damage lost in window) → box/heal/flee/assault depending on enemy closeness, mats (≥15), being boxed; if a `sniper` weapon etc. When far (`> DIST_PROCHE=450`) long-range "feu" phase cycle (salvo → climb 1–2 levels → advance → rush) with `PORTEE_COURTE=600`, `RUSH_PV=90`, etc.; at ≤450 switches to close `duel` style if fewer than 2 bots already dueling that target, else keeps range.
- **Endgame late behaviour** (`finale.py:154–254`, `endgame.py:211–241`): hidden bots enter "abstract box": `ai.boite = now + uniform(20,45)` s, consumes 25 materials once (on spawn check no actual structures) and reduces far-LOS probability ×0.5 (`finale.boxer`, `finale.py:154–189`). Spawned bots in late game box with **real** structures: 4 walls around their 50 u cell + roof (wall toward threat first), pacing `BOX_DELAI=(0.22,0.4)` s; if bot is in a different cell it walks to cell centre first; can open its own walls with edits (`finale.sortir`, `passage`, `buildfight.fermer_oeil/fermer_combo`). Hidden bots box only after materials ≥30. EndGame always uses `endgame.rotation_protegee` (places a wall on threat side each cell when threat is ≥55° off route, roof if enemy higher or hurt recently, at most every 0.3–0.55 s, min materials 120) and `endgame.debloquer` (break blocking own/other piece or teleport 220 u forward along map layer if stuck 10 s) (`endgame.py:129–241`).
- **1v1 Buildfight bot**: identical `buildfight` module with `ai.buildfight=True`, arena structures unbreakable (`duel.incassable`, `duel.py:53–57`), `duel.NIVEAU_CONSTRUCTION=3`, `duel.MATERIAUX=999` (`duel.py:40–42`); bots use `reaction_casse` etc. Bot is aggressive builder/rusher (`aggression=.95, builder=.95`), falls back to rebuild after falling from builds (`decide` sees `atterri` within 1 s → clears box/rush and `reprise_jusqu=now+4 s`).
- Pieces created via `construction.place` (`ia/construction.py:319–354`): grid `GN_W=50, GN_H=35` u, wall=8001 (sub variants), floor=8002 (sub 0..3 + 21–26, 290–293 triangles), ramp=8003 (31,32,41,42); cost `COST=5` materials (`BATTLE_BUILD_COST` 5), real `Structure` added to `battle.structures` with progressive HP (`structure_hp`, start `0.10*max_hp` growing over `BATTLE_BUILD_TIME=3.0 s`; level from `battle.niveau_construction()` or 1), sent with `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW`; triggers build animation to nearby clients (`S_FIGHT_ACTION` action 21, `OUTIL_CONSTRUCTION=-1` shown as weapon/tool in hand). Edits (`construction.editer`) produce real modified pieces and stone `S_FIGHT_INFORM_STRUCT_EDIT` (or send-queue `fermetures`); bots' wall edits are kept pending until their current shot is displayed to avoid shooting through walls that just closed (`fermetures`, `fermetures_dues`, `buildfight.py:300–331`).
- `build_cover` (simple non-buildfight reaction, `construction.py:801–831`): under fire, probability `0.25 + 0.7*builder` (else next try in 3 s), materials ≥5; builds wall toward attacker (plus adjacent side if attacker >25° off cell axis), second wall at upper level if eye line exceeds level, optionally ramp with p=`builder*0.8` if attacker is >30 u higher or <250 u away; cooldown 2.5–5 s; sends noise radius 650 u.

### 4.10 End-of-match / survival helpers

- `finale.menace` (`finale.py:115–132`): bot is "threatened" (→ boxes when idle/healing) if ehp<120, or EndGame just after drop (`prise_de_position`: endgame and `now-jump_at<55 s`), or zone finished / phase id ≥ `ZONE_BOX=1006`, or any known contact seen/heard/hurt recently (`MENACE_RECENTE=10 s`) within `MENACE_DIST=900 u`.
- `fin_de_partie` is broadcast to bots; bots transition from looting to building/boxing/aggressive buildfight as above; `regulateur` keeps ~target survivors (see §4.4), so late zones have roughly the target counts alive (BR 1004→33, 1005→24, 1006→18, 1007→12, fin→6; EndGame 1005→99, 1006→80, 1007→52, 1008→32, 1009→20, 1010→12, fin→6).

---

## 5. Combat model

### 5.1 Weapon classes (`ia/armes.py:10–16`)

`CLASS_BY_TYPE` maps `gun_type` → class: 1 pistolet; 2 pompe; 3/15 mitraillette; 4/16/10/13/18 fusil; 5/9/12 precision; 6/14 explosif; 7 flammes; tools 1011/1001/1002/1003 → outil. Per class `(pref_min, pref_max, max_range)` u:

| class | pref_min | pref_max | max_range | spread° | burst (lo,hi) | hearing u | pref score |
|---|---|---|---|---|---|---|---|
| pompe | 0 | 140 | 260 | 5.0 | 1 | 1300 | 1.00 |
| flammes | 0 | 60 | 90 | 8.0 | 6–14 | 400 | 0.60 |
| pistolet | 40 | 300 | 480 | 1.1 | 1–3 | 1100 | 0.55 |
| mitraillette | 40 | 320 | 520 | 1.5 | 5–12 | 1200 | 0.85 |
| fusil | 150 | 900 | 1400 | 0.8 | 3–8 | 1600 | 0.90 |
| precision | 450 | 2200 | 2800 | 0.2 | 1 | 2500 | 0.95 |
| explosif | 220 | 750 | 1000 | 1.2 | 1 | 2000 | 0.70 |
| outil | 0 | 15 | 25 | 3.0 | 1 | 250 | 0.00 |

`Profil` (`armes.py:18–63`): reads `ca_info_gun` (`shoot_anim_time`, `capacity`, `reload_time`, `single_reload_time`, `bullet_num_per_shot`, `max_damage`, `bullet_type`, `boom_range`) and item rarity; `semi_auto_delay` {pistolet .28, pompe/precision/explosif 0}; `full_auto` if mitraillette/fusil/flammes and interval<0.2; `fit(dist)`: 1 inside [pref_min,pref_max], 0.55+0.45*d/pref_min below, linear decay ×0.8 to 0 at max_range, 0 beyond; `dps = damage*pellets/max(interval, semi_auto_delay, .05)`; `score(dist) = PREFERENCE*(0.75+0.06*rarity)*fit`. Burst length (`armes.burst_length`): if class fusil/pistolet and dist > `TAP_DIST=450` → random choice (1,1,2); else `clamp(lo + (hi-lo)*near*random(0.6,1), lo, hi)` where `near = clamp(1 - dist/pref_max)`.

### 5.2 Aim error (`ia/tir.py:48–88`)

Global scale `S = max(0.2, BATTLE_BOT_ACCURACY / 0.30)^0.8` (0.30 → 1.0; 0.15 → 0.57; 0.60 → 1.74). Error in **degrees (std-dev)**:

```
floor = spread * ((1.65 if BR else 1.35) - 0.6*skill)
if BR and classe=='precision': floor *= SNIPER_PLANCHER(2.0)
if moving (|vel|>20 u/s): floor *= 1.7
if crouched (pose==2):    floor *= 0.75
loin = clamp((dist-200)/(450-200))           if BR and classe=='fusil'
     = 1 if BR and dist > 450 else 0         (for pistolet/other)
if BR and spray==0 and not moving and loin>0 and classe in ('fusil','pistolet'):
    floor *= 1 + ((0.12 fusil / 0.55 pistolet) - 1) * loin
floor += min(6, spray) * (0.35 if full_auto else 0.6) * (1.2 - 0.5*skill)
start = ((8.0 if BR else 6.5) + 3.0*(1.0 - skill)) * (1.0 if dist > 150 else 1.3)
tau   = (1.6 if BR else 1.25) - 0.8*skill
if loin>0: k = 1 + ((0.42 fusil / 0.6 other) - 1)*loin; start *= k; tau *= k
if sniper (BR precision): tau *= 1.4
t   = max(0, now - aim_since)
err = floor + (start - floor) * exp(-t / max(0.15, tau))
lag = lerp(lagp, by skill)  ; lagp = (0.26,0.15) fusil else (0.22,0.12)
err += min(7.0, deg(target_lateral / max(dist,60)) * lag * (1.5 if sniper))   # BR only
if tournoi: err /= 1.0  (no-op constant)
err /= S
```

`target_lateral` = target velocity perpendicular to shooter-target line (u/s), from `directeur.lateral_speed` (`vx,vz` of human or bot `ai.vel`; `directeur.py:213–224`). `spray` = shots since start of burst/aim (reset on burst start, reload, weapon switch, new target). `t` resets each new target (`tir.update`: `aim_since=now`), so every new target starts at `start` error and converges with time constant `tau` (~0.9 s for skill 0.85, 0.4–0.53 for BR sniper etc.).

### 5.3 Hit probability (`ia/tir.py:90–97, 331–340`)

```
sig = max(0.05, err_deg) * sqrt(2)
ax = deg(atan(half_w / max(dist,5)))
ay = deg(atan(half_h / max(dist,5)))
P_hit = erf(ax/sig) * erf(ay/sig)
```
Silhouette half extents: standing `(4.5, 9.0)` u (~0.9 m × 1.8 m); downed `(8.0, 3.0)`; head-only exposed `(3.0, 3.0)` (when only head visible, `tete_seule`, head height 16.5). In BR, fusil at dist>200: `P = min(P, PLAFOND_FUSIL=0.6)`. Approximated LOS: `P *= 0.75`; bot target: `P *= min(1, 0.05+0.95*k)`.

Per pellet (`p.pellets = bullet_num_per_shot`): `hits = count(random() < P)`; head-split for landed hits: `p_tete = (0.03 + 0.12*skill) * (1 if dist<900 else 0.6)` (BR; duel `0.05+0.2*skill`), ×0.5 for BR precision; each hit becomes head with that probability (unless `tete_seule` where all hits are head). Damage: `bullet_damage(item_id, part, dist) = max_damage * (2.0 if HIT_HEAD else 1.0)` (`combat.py:21, 211–215`) — **distance-independent**, torso only. Total `dmg = (2*head_hits + body_hits) * max_damage`, then `*= BATTLE_BOT_DAMAGE` and `max(1, dmg)`; one `apply_damage` call for all pellets per shot (head part takes precedence if any head hit). `BATTLE_BOT_ACCURACY` shifts error via `S` roughly linearly^0.8 in degrees; at 0.30, skill 0.85, stationary, first shot vs stationary target at 300 u with a rifle (spread .8): floor ≈ 0.8*(1.65−0.51)=0.91°, start ≈ (8+0.45)=8.45°, converges to ~0.9° in ~0.8 s; P_hit at 300 u with err 0.9° ≈ erf(atan(4.5/300)=0.86°/1.27)*erf(1.72°/1.27) ≈ 0.56*0.91 ≈ 0.51 per bullet (then plateau fall by spray).

### 5.4 Firing loop (`ia/tir.py:102–404`)

- Called every frame for landed bots not reviving/recalling (`directeur._tick_bot` 1136–1137). Only acts for actions `combat, couvert, fuite, poursuite, zone` with a `target_id`; `fuite` stops aiming after 3 s without hurt; target must be `en_jeu`, known contact, and if human not in air/plane; if target not visible shoots only within `VISEE_GARDEE=3.0 s` (dist>450) or 0.6 s (close) since last seen; in `zone` action doesn't shoot beyond `ZONE_TIR=600 u` unless hurt recently.
- Reload: `start_reload` uses `single_reload*missing` or `reload_time*uniform(1,1.15)`; `finish_reload` moves ammo from `bag[bullet_type]` into gun; reload progress announced via `S_FIGHT_START_RELOAD` (`near`).
- Weapon choice `choose_weapon`: buildfight uses `buildfight.choisir_arme`; else best `p.score(dist)` among guns with ammo (`ammo_total = gun bullets + bag stack`); empty gun penalized ×0.6. `dist` measured to blocking structure if a structure blocks target (`blocking_structure`).
- Weapon switching `ensure_weapon`: switch delay `SWITCH_TIME=0.9*uniform(0.8,1.3)` s (buildfight 0.6), return from build tool adds min 0.15 s; extra `RETOUR_ARME` after tool: pompe 0.25, mitraillette 0.35, others 0.45 (×0.9–1.25). **A weapon not yet displayed to clients (`ai.arme_affichee != eq.unit_id`) cannot fire**: the server waits for `d.show_weapon(f)` push to return; this closes the "invisible gun" exploit.
- On new target (`aim_uid != tgt.unit_id`): sets `aim_since=now`, `react_until = now + reaction_time`, resets `spray`, `burst_left`.
  - `reaction_time(ai) = max(0.18, gauss(0.78 - 0.5*skill, 0.08))` s (skill 0.85 → ~0.36 s; skill 0.25 → ~0.65 s). Wait applies per target acquisition.
- **Anti-invisibility fairness**: against a human target, if the bot has been spawned on that human's client for less than `AFFICHE_AVANT_TIR=1.5 s` (`d.affiche_depuis(f,tgt)`), the bot does not fire; it records `shot_player_at` and expedites the next visibility push (`directeur.py:251–256`). So damage cannot arrive from a bot not yet visible to the victim for 1.5 s.
- Wall/LOS checks before firing: if a structure blocks the line (`wall = blocking_structure`): bot shoots the wall (`fire_structure`); if wall belongs to the bot and within 120 u, holds fire until it can peek (`ai.peek_open`/`sortie_mur_ouvert` + `ligne_de_tir` from opening); own/target recent edit blocks shot (`ouverture_recente` with `latence_edit(ai)=0.3→0.15 s` by skill); without structures requires `has_los` (approximated where applicable).
- Long gun sniper discipline: classes fusil/precision/pistolet at dist>450 in BR: must be stopped (velocity ≤20 u/s) and aimed at least `VISEE_MIN=0.6 s` (`VISEE_MIN_SNIPER=1.1` for precision) before firing.
- Burst: when `burst_left<=0` draws `armes.burst_length(p,dist)`; each shot decrements; gap = `max(interval, semi_auto_delay*uniform(0.9,1.5))`; at burst end: if fusil/pistolet and dist>450, extra `TAP_PAUSE=uniform(0.16,0.3)`; else extra `uniform(0.25,0.55)+dist/3000` s. Emits `EVENT_FIRE_END`.
- Shot event (`fire`): decrements gun `bullet_num`, `shots_fired++`; computes hit point scatter: on hit, target point = target pos + y offset (CHEST 11, TETE 16.5, A_TERRE_H 3) with ±[1.5 head / 4 body] jitter; on miss, Gaussian scatter σ=max(4–6 u, err_rad*dist), target y offset + gauss. `trace_libre` pulls hit point back if a structure cuts line. Pushes `S_FIGHT_EVENT` `EVENT_FIRE_START=9` (with start/target coords, `bullet_key`, equip uid) to nearby viewers; `noise(f, class, HEARING[class])`. For bot targets: `apply_damage` immediately (visible hit visual only if `dist_to_player(f) < EVENT_RANGE=7000 u`). For **human targets**: damage deferred (`impact_differe`) until `now + combat.retard_affichage(tgt)`: clamp 0.10–0.35 s derived from human's net (`srtt*1.5 + drtt*4` ms; default net (20,5) → 0.10 s; `combat.py:31–47`). At application (`appliquer_impacts`, `directeur.py:315–345`): re-checks whether a structure now lies between bot eye and human chest (then damages that structure `structure_damage(item) * pellets`), or a shield bubble (`mecanismes.bouclier_entre` → damages shield with `frapper`), else `combat.apply_damage`. This prevents damage through walls built during display lag.
- `fire_structure`: 90% hit chance per pellet (`hits=count(random()<0.9)`); jitter ±2 u (zeroed across wall axis for walls, ×0.3 for others); damage `structure_damage(item)*hits`. Uses gun ammo, noise, same shot event.

### 5.5 Damage application (`bataille/combat.py:259–365`)

- `apply_damage(battle, attacker, target, dmg, hit_part, weapon_item, hit_type, ...)`: no-op if battle over / `not damage_enabled()` (BR: stage must be START; duel: `duel.combat_ouvert()`), or both in same team (`coequipiers`), or target invincible. `dmg = int(round(dmg))`; shield absorbs first (`to_shield=min(shield,dmg)` unless `ignore_shield`), then hp; marks `touche_a`; attacker damage stats + `tirs_touches` (+`tirs_tete` if head, shoot type); pushes `update_vitals(target)` → `S_FIGHT_PLAYER_UPDATE` with hp/shield (to viewers only, if bot spawned); hit event `EVENT_SHOOT_HIT=2` if hit coords & equip; human attacker gets `EVENT_SHOW_HIT_INFO=8` numbers; bot target triggers `bots.on_hit` → perception/hurt reaction. If hp≤0: teams → `equipes.mettre_a_terre` (downed state instead of death); else `kill()`.
- `kill`: records live_state DEAD, rank `len(alive_fighters)+1` if no team respawn; announces `S_MSG_SYS_DEAD`; killer `kills++`, `sangsue` heals killer +50 hp (overflow shield), +150 `COMMON_MATERIAL` (or 2 fabrication in Sans construction), +1 ammo pack (`AMMO_PACK[bt]=45/45/30/15/4` ×1) for each distinct bullet type equipped (not in duel); headshot tracked. Bot death: `drop_bot_loot` (`combat.py:430–450`): all slots except hoe (one item per equip with its current `bullet_num`) + bag stacks (COMMON_MATERIAL capped 60 per stack), emptied inventory, at least 20 materials if empty, up to 12 entries burst via `objets.burst_items` (visible flag = `ai is None or ai.spawned`); corpse despawn after `DESPAWN_DELAY=6.0 s` (`S_FIGHT_UNIT_DESTROY`) unless respawned. Human death with >1 humans also drops loot.
- Bot shooting human uses `apply_damage` with the bot as attacker; bot taking damage triggers AI reaction. Human shots at bots: `on_player_hits` skips trajectory validation for `target.is_bot` (returns True) and applies summed pellet damage in one `apply_damage` per target (`combat.py:485–559`); human shots at humans validate start/impact against structures/teams.
- Damage fall/zone: `fall_damage` `int((height_m - 10.5)*5)` (only >10.5 m); `zone_damage` uses `ignore_shield=True`, per-second damage `max(1, round(hurt * BATTLE_ZONE_DAMAGE))` (phase hurt from `ca_info_drama`; endgame phases 2,4,6,8,10,10). Bot zone protection (`cercle.py:135–169`): before final zone closes (`Cercle.BOTS_PROTEGES=True`), outside bots take at most `hp-1` per tick (cannot die to zone) unless stuck outside for `COINCE_DEHORS=30 s`; hidden bots stuck outside >30 s are teleported inside current circle toward centre at radius `uniform(0.5,0.8)*r` (`remettre_dedans`). Bots take real fall damage from their own builds/decor when falling >10.5 m.

### 5.6 Tuning levers summary

- Accuracy: `BATTLE_BOT_ACCURACY` changes only `S` (all bots, all weapons) — error in degrees scales `1/S = (0.30/acc)^0.8`; also `ai.skill` (0.65–1.0 BR / 0.25–1.0 duel) affects floor/start/tau/lag/headshot chance/reaction time/awareness rate.
- Damage: `BATTLE_BOT_DAMAGE` multiplies total hit damage (all weapons, head and body) for bots only; default 1.0. Head multiplier 2.0 from `PART_MULT`.
- Number: `BATTLE_BOTS` also sets classement min size (`+30`) and is env-overridable via `BT_ESSAI_BOTS`.
- View: `BATTLE_BOT_VIEW_DISTANCE`, `BATTLE_BOT_VIEW_MAX`, `BATTLE_ILE_BOTS` (see §6).

---

## 6. View / streaming / area of interest

### 6.1 Bot visibility pass (`Directeur.update_visibility`, `directeur.py:765–853`)

- Runs every `VIS_EVERY=0.2 s` (5 Hz); `view_radius() = max(0, BATTLE_BOT_VIEW_DISTANCE)*10` (3000 u), forced to 0 (unlimited distance) when `battle.endgame` is true; `cap = view_max()` (24, 0=unlimited).
- Candidates: bots `en_jeu`, landed, with `ai`, and either `not y_uncertain` or already spawned. For each: `forced = uid in engaged` (currently in `combat`/`poursuite` targeting a human), or shot at a human within `SHOT_KEEP=6.0 s`, or spectated (`spectateur.regardes`), or `ai.equipe_joueurs` (player-team bot always shown). Forced candidates get priority 0 (always kept, ignore radius/cap). Others priority 1.
- Single-focus/multi-focus default path: sorted by `(priority, distance)`; a candidate is kept if distance < `r * HIDE_FACTOR(1.15)` when already spawned else < r (unlimited if r=0); and per-camera count `< cap + (2 if already spawned)`. Then diff: spawned bots not in keep → `hide(f)` (sends `S_FIGHT_UNIT_DESTROY`); not-spawned bots in keep → `spawn(f)` (sends `S_FIGHT_PLAYER_INIT`), limited to `SPAWN_PER_STEP=2` spawns per pass. Hysteresis 1.15 prevents flicker at the boundary; +2 slots avoid thrash.
- Multi-human AOI (`_visibilite_par_joueur`, `directeur.py:821–853`): when >1 human and `BT_VUE_COMMUNE` env not set, each human has its own visible set computed from its own camera focus: forced if in that human's `engages`, the human spectates it, co-teammates, or it targets/shoots that human; otherwise nearest up to cap within radius; spawn/despawn messages sent per human session only (`spawn(f,h)` / `hide(f,h)`), with total creations per pass `SPAWN_PER_STEP * len(humains)`.
- `spawn(f)` (`directeur.py:684–712`): pushes `S_FIGHT_PLAYER_INIT` (`player_init` includes full appearance, equip list, hp/shield, `is_robot=1`, `move_syn_src=2`, sync_sn) to all (or just h); on first spawn initializes `affiche_a`, per-human `affiche_chez` times, `ai.client_equips`, `ai.vus`. `hide(f)` (`directeur.py:713–728`): removes from `vus`/`affiche_chez`, sends destroy; if no viewers left `ai.spawned=False` and clears `client_equips`.
- Bot state pushes `push_bot` (`directeur.py:741–758`): with 2+ humans sends only to sessions whose human has the bot in `vus`; otherwise broadcast. `sync_equips` diffs `ai.client_equips` vs current equips to send `S_FIGHT_ADD_EQUIP`/`S_FIGHT_DEL_EQUIP` only to viewers; `on_inventory_changed` auto-equips best gun (`show_weapon` pushes `using_weapon_unit_id`). `update_vitals` for bots only pushes if `ai.spawned` (`partie.py:327–342`). Events (`push_near`/`event_near`) gated by `ai.spawned` and `dist_to_player < EVENT_RANGE=7000 u`.
- `send_state` (`directeur.py:855–916`): push `S_FIGHT_PLAYER_UPDATE` (pos, dir, `move_v` smoothed via `allure`, `move_v_inc=1`, `sync_sn`, `avatar_basic.move_state` run/walk and `pose`, jump_state transitions START/FALL/END derived from `ai.chute` and `ai.saut_aff`, `pitch_angle=0`). Immobile suppression (`immobile`, `directeur.py:876–889`): skip resend if pose/pos/heading unchanged within 1 s and not aiming/buildfighting/recently evented (`IMMOBILE_GARDE=1.0`, `IMMOBILE_POS=0.05`, `IMMOBILE_CAP=0.5`). Ground snapping of height for visible bots (`monter`, `poser_y`); diagnostic `noter_saut` logs suspicious speed/jumps.
- **Hidden bots never stop simulating**: every landed bot (spawned or not) is ticked at its LOD tier: perception (using approximated LOS if far/off-screen), decisions, movement (with nav map or old probes), shooting (hits vs other bots/humans are computed for real; vs bots the hit visuals are omitted when off-screen: `visible = hit if dist<7000 or not tgt.is_bot else None`), building (hidden bots still place real structures?—`construction.place` works regardless of `ai.spawned`, and the structure is broadcast to all players with `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW`; hidden bots in late game use abstract `ai.boite` instead when `finale.boxer`), healing, looting (`abstract_find`), zone avoidance, teammate revive, and even fighting each other (regulated by `regulateur.k` and `chasse_bots`). They only stop sending per-bot packets (initial/update/events/equips) to clients. When a hidden bot becomes visible again, `spawn` resends the full `S_FIGHT_PLAYER_INIT`.
- **Damage by unseen bot**: `combat.apply_damage` for a human victim calls `_tireur_pas_affiche` (`combat.py:236–257`): logs warning and immediately `d.spawn(attacker, target)` (or to all if single human), so the attacker pops in at the moment its damage lands (never "killed by nobody"). Visibility latency for shooting is enforced separately by `AFFICHE_AVANT_TIR=1.5 s`.
- Visibility admission during air (`_room_to_show`, `bots.py:340–349`): visible parachutes only spawn while `spawned_count < cap` (BATTLE_BOT_VIEW_MAX); `_start_air` sets `ai.spawned=True` and `vus` so they count; landed hidden bots enter the normal visibility pass via `spawn_if_near` (sets `next_vis`).
- Human-vs-human AOI (`vues.py`): analogous system for humans only when ≥`SEUIL=12` humans (`BT_VUES_SEUIL`), at radius `BATTLE_BOT_VIEW_DISTANCE` with margin 1.15, update `MAJ_S=0.25 s`, combat retention `COMBAT_S=10 s`, line-of-fire retention `TIR_PORTEE=12000 u`, `TIR_COTE=250 u`; bots have their own AOI independent of `vues`; world messages (structures, loot, zone, kills) still go to all.

---

## 7. Loot, inventory, chests, scenery, building

- **Real ground loot** (`Directeur.bot_pick`, `directeur.py:564–600`): pickup radius `PICK_DIST=22 u`, same floor ±25 u; takes real `battle.items` objects (the player sees them disappear; `S_FIGHT_SCENE_ITEM_UPDATE`/`S_FIGHT_UNIT_DESTROY` broadcast). Claims `d.claims[item_uid] = f.unit_id` prevent two bots racing for same item (released on pickup; ignored if owner died). Guns: if bot holds ≥3 guns (`len(gs)>=3`) drops worst by `score()` on ground via `objets.drop_on_ground`; needs free equip slot; picks up with its current `bullet_num`. Other items go through `objets.give_stack`/`give_equip` (med kits 4001/4002, shields 4101/4102/4103, ammo, COMMON_MATERIAL 7020, etc.). Pickup timeout `LOOT_MAX=25 s`, ignore list 60 s (`LOOT_OUBLI`). `_choose_item` scores `item_value/(1+dist/200)` with acceptance >0.12 (`comportements.py:438–455`).
- **Simulated loot** (`Directeur.abstract_find`, `directeur.py:602–631`): called while pillaging every `FIND_EVERY=(5,11)` s (also in `pillage` when no real item). First gate `random() > 0.15 + 0.45*(1-gear) → nothing` (i.e. success probability 0.15–0.60, more when badly geared). Then: gives a random non-ray gun (`random_weapon_bot()`) to a free slot with ammo (full pack); or ammo for a random owned gun (`AMMO_PACK` 30/45/… per type); or random med/shield item (4001,4001,4002,4103,4101) ×1–3; or shield +25/25/50 capped 100; or 30 `COMMON_MATERIAL`. This is how bots "gear up" even where the map has no real loot loaded/spawned (real loot is only spawned in `LOOT_CELL=900 u` cells around **humans**, `partie.py:1061–1071`).
- **Passive harvesting** (`comportements.recolter`, `comportements.py:425–436`): whenever action ∈ pillage/attente/zone/enquete/poursuite, every `RECOLTE_EVERY=(6,12)` s, if materials < `MATERIAUX_MAX=900`, adds random 30–60 `COMMON_MATERIAL`. Combined with 0–60 starting materials and 5 per structure, bots never lack build materials late.
- **Chests / airdrops**: bots **never open chests or airdrops** (`open_chest`/`diamants_coffre` explicitly ignore `is_bot`, `partie.py:838–853`; loot spawning `spawn_loot_around` only around humans). They also do not consume grenades/utility via real mechanics (only weapons/meds/shields used; grenade items valued 0.2 for pickup but unused by AI code). They can be hit by chests? no. Traps/mecanismes affect bots: stun/freeze/control/bump simply set `f.etourdi`; bots don't trigger/pick trap items.
- **Healing**: bots carry real med/shield items and use `soins.start` with real duration (`soin` behaviour); their inventory items are in `equips` (non-gun items are equipped in slots 101–105 with `amount`); pickup of consumables via `objets.give_equip`. Items `4001` (bandage) ×5 / `4002` (medkit) / shields `4101/4102/4103`.
- **Inventory layout**: equips dict keyed by slot: `SLOT_HOE=100` always holds hoe item 1011; gun/consumable slots `EQUIP_SLOTS=(101..105)`; bag dict item_id→Stack (ammo types 2001–2006, materials 7020, etc.). 3-gun cap enforced at pickup; bots pick best gun `best_gun(f)` by `Profil.score()`; auto-switch with 0.9 s delay; weapon display sync.
- **Chest/scenery derivation issue**: bots get no real loot iteration around buildings except `_maison_a_piller` navigation hint; scenery harvesting is the abstract `recolter` add, no `decor.harvest` calls for bots (tool item 1011 has 50 structure damage vs structures/decor if they shoot/melee; `structure_damage(1011)=50` but AI doesn't use hoe offensively; bots use `fire_structure` with guns to break walls).
- **Structures**: bots build real pieces with `construction.place` (cost 5 materials, `BATTLE_BUILD_COST`), `battle.structures`, index/doublons/adjacence, collapse/effondrement handled by shared `Bataille.destroy_structures`; bots collide with all structures (own included) via `construction.deplacement`; they break others' walls by shooting (`fire_structure`) or in endgame by `endgame.casser`; they edit their own walls/floors/triangles to pass or peek (`construction.editer`, `finale.sortir`, `buildfight.ouvrir_pour_passer`, `fermer_oeil`, `fermer_combo`). Owner death/despawn: ruined structures cleaned by `Bataille.ruines` every `RUINES_VERIF=3 s` (`partie.py:1286–1324`): owner dead ≥45 s or bot owner >60 s old piece and > `RUINES_BOT_LOIN=1000 u` from its owner, only if piece group has no piece within `RUINES_LOIN=700 u` of any human camera focus; max `RUINES_MAX=150` pieces removed per pass. Destroyed structure triggers `reaction_casse` rebuild pacing for bot owner.
- **Bot death loot** see §5.5.

---

## 8. Classement integration / end-of-match accounting

- `classement.fin_bots` (`classement.py:570–597`) called from `Bataille.cloturer_classement` (`partie.py:1118–1130`) unless Showdown (separate account-server report) or EndGame (overridden no-op, `endgame.py:562–565`).
  - Ranks: bots that died already have `f.rank` from `combat.kill` (`len(alive_fighters)+1` at death time via `kill`; for teams handled in `equipes`). Survivors get free ranks sorted by `(-kills, -(hp+shield), random())`. Player rank excluded from assignments.
  - For each bot with `f.classement` profile: `classement.appliquer(bot['modes'][m], rank, total, kills, degats=f.damage, temps=death_time or elapsed, dist=move_dist/10, constructions=f.builds, materiaux=f.materials_gained)` with `m = mode(team_mode)` (`'1'..'4'`). Points: placement (`VICTOIRE=100` for 1st; ≤5% 60, ≤10% 45, ≤25% 25, ≤50% 10, else 0) + 10/elim (≤12 counted) − entry cost of current rank (`COUT={1:0,2:10,3:20,4:30,5:40,6:50,7:60,8:60}`, +1 per 50 pts above 9000); floor: winner ≥20, top ≥10% ≥0; never below 0. Stats updated (victories, top10/top25, elims, morts, degats, temps, dist, constructions, materiaux, tirs_touches, tirs_tete, elims_tete).
  - Virtual matches (`_virtuelles`, `classement.py:791–817`): 50% of other roster bots per mode play a virtual BR: shuffled, grouped by 100, rank sorted by `-(habilete + gauss(0,0.25))`, eliminations Poisson `(0.15+3.5*(1-x)^3)*n/100`, temps `1500*(1-x)+uniform(60,200)`, synthetic damage/distance/buildings; applied to their stats and saved (deferred save every `SAUVER_S=300 s`, `classement.py:43,473–482`).
  - Duel: `fin_duel`/`fin_duel_en_ligne` apply `appliquer_duel` to player and bot in `'duel'` mode (50 for win + 10/round − entry cost) + `_duels_virtuels` (24 pairs, logistic win prob `1/(1+exp(-(sx-sy)*8))`, scores 3–2/3) — `classement.py:657–673, 675–702`.
  - Showdown: `showdown.resultats_bots` (`showdown.py:183–205`) computes places via `places_adversaires` (dead bots keep rank; survivors ranked by `0.35*kills + 3*skill + ehp/200 + gauss(0,0.6)`; eliminates distributed with weights `1/(i+1)^1.1` scaled by remaining kills) and POSTs to account server `/v1/showdown/parties/<id>/bots`; `f.showdown_n` maps result to tournament seed. `f.classement=None` so no local classement changes.
- **CLASSEMENT bot as AI parameter**: profile `habilete` (0.25–1.0) is the only personality input; remapped by `meilleur_niveau` into `skill 0.65–1.0` for BR bots (and EndGame), while duel and Showdown may use raw `habilete_sd`/`habilete`; `niveau`, `genre`, `cid`, `tenue` are cosmetic. Higher points roster bots therefore get slightly better `skill` (stronger awareness, lower aim error, faster reactions/headshots, faster wall-edit latency), not directly more HP/damage.

---

## 9. Tuning cheat-sheet & notable behaviour fixes

- **To make bots easier**: lower `BATTLE_BOT_ACCURACY` (error multiplier `(0.30/acc)^0.8`), lower `BATTLE_BOT_DAMAGE`, lower `BATTLE_BOT_VIEW_MAX`/`VIEW_DISTANCE` for perf/AOI, or reduce `BATTLE_BOTS`/`CLASSEMENT_JOUEURS`. To make them deadlier: raise accuracy/damage; bot headshot p_tete already scales with skill (0.03+0.12×skill BR, up to ~15%/hit).
- **Bots never use chests/airdrops**, never open crates; all off-screen gearing is simulated (`abstract_find` + `recolter`). They do open real ground items and shoot/break real structures and each other.
- **Bot accuracy vs hidden targets**: approximated LOS reduces hit chance (×0.75) and, for bot targets, scales with `regulateur.k` (0.05+0.95k) — the regulator is the main dial for pacing late-game survivor counts.
- **Server-only physics**: without `data/formes_<carte>.bin`, bots use navigation map (`navigation.bin`) for pathing/collision and the oracle for local LOS/ground; without both, legacy probes/decor memory. In 1v1 nav/formes are intentionally disabled.
- **No bot damage outside STAGE_START**, no friendly fire; zone damage ignores shield; bots protected from zone death pre-final circle (unless stuck 30 s outside), hidden bots teleported back in.
- **Visibility safety**: bots can't shoot humans until shown 1.5 s; a hidden bot hitting a human is force-spawned on that victim immediately; bots that shot/attacked a human in last 6 s stay visible regardless of distance/cap; 24 bots max, 300 m radius (none in EndGame distance, cap only).
