# 02 — Battle Royale match lifecycle & orchestration (BT Revival local server)

Scope: decompiled Python 3.11 server from `C:\BT Revival\serveur\*.pyc`, decompiled tree
`C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur` (pycdc 0.8.4), config `C:\BT Revival\serveur\config.py`,
data tables `C:\BT Revival\serveur\data\tables`.

References below are **relative to `work/btrevival-src/serveur/`** unless prefixed, except `config.py` which is
`C:\BT Revival\serveur\config.py`. Every number/line was cross-checked against `pycdas` disassembly of the original
`.pyc` where the decompiled source is obviously malformed (see §1.1 for the list of pycdc bugs found).

---

## 1. Executive summary (what actually happens in one match)

1. Lobby (gate TCP `47101`) receives `C_GAME_START_MATCH2`. For the non-online paths (and Classic when
   `BT_CLASSIQUE_LOCAL=1`) `handlers/match.py:93` constructs `Bataille(sess, game_mode, team_mode, ...)`:
   fight id counter, random `login_key`, `PENDING[login_key]=battle`, fixed `BATTLE_ID=1016`,
   scene `carte_jeu.NOM` (default `demo_4096`), `ISLAND_POS=(13722.47, 780.0, -9725.0)`, stage 1 (`PREPARE`),
   `start_at=30 s` (`BATTLE_PREPARE_TIME`), 99 bots planned (`BATTLE_BOTS`), one `Cercle`, one `Ile`.
   Lobby replies `S_GAME_MATCH_SUCCESS` + `S_GAME_SWITCH_TO_BATTLE{ip, port:47200, login_key, tcp_port:47201}`.
2. Client opens TCP `127.0.0.1:47201` (`BattleSession`, kind `'bataille'`). Server immediately sends
   `S_SYS_BATTLE_ENCRYPT_SEED` (encryption disabled, seeds 0). Client sends `C_FIGHT_REQ_LOGIN` (or
   `C_FIGHT_REQ_RELOGIN`) with `login_key`; server looks it up in `PENDING`, creates the player `Fighter` and 99
   bot `Fighter`s on first join, sends `S_FIGHT_JOIN_FIGHT` directly, then a burst of `S_FIGHT_*` messages queued
   into frames, and starts the 20 Hz `frame_loop` (only the host `battle.session` connection drives `battle.tick`).
3. **PREPARE phase (stage 1)** runs from battle-object creation until `elapsed >= start_at` (30 s). During it,
   `Ile.tick` spawns up to 10 cosmetic bots around `ISLAND_POS` (radius 360), only after the human has moved and
   only while a `pilote` (host connection) exists. `S_FIGHT_WAIT_BEFORE_START`, `S_FIGHT_AIRLINE_PREPARE`,
   `S_FIGHT_STATE_INFO{stage:1}`, poison status etc. are sent at join.
4. At `elapsed >= 30 s`, `Bataille.tick` calls `start_match()`: stage becomes 2 (`START`), broadcasts
   `S_FIGHT_STATE_INFO{stage:2, start_stage_time: now}`, activates human visibility filter `Vues`, starts the storm (`Cercle.start()`, first `S_FIGHT_UPDATE_POISON_STATUS`), hides the
   island bots (`Ile.fin()`), puts every alive human in the plane (`in_plane=True`, `player_state=11`), computes a
   random 29 000 u long straight flight line at `y=8000`, speed 600 u/s (**48.33 s** flight), broadcasts
   `S_FIGHT_AIRLINE_START`, and calls `bots.plan_jumps`.
5. During the flight `tick_plane` moves all in-plane humans along the line, broadcasts
   `S_FIGHT_AIRLINE_UPDATE` every **2.0 s** (position, `left_player_num`), and at flight end (or when the client
   sends `C_FIGHT_START_PARACHUTE` earlier) transitions humans to `in_air`; at the end it broadcasts
   `S_FIGHT_AIRLINE_LEAVE` and force-ejects anyone still aboard.
6. Jump/parachute is entirely client-driven: `C_FIGHT_START_PARACHUTE` → `S_FIGHT_START_PARACHUTE` (to self) +
   relay `S_FIGHT_PLAYER_UPDATE{player_state:12,...}` to others; `C_FIGHT_UPDATE_PARACHUTE_STATE` updates `pos` and
   relays air state; `C_FIGHT_END_PARACHUTE` lands the player → `S_FIGHT_PLAYER_UPDATE{player_state:13}` to self,
   destroy+re-create for other humans (`S_FIGHT_UNIT_DESTROY` + `S_FIGHT_PLAYER_INIT`), loot generation
   (`spawn_loot_around`, async, client-oracle ground raycasts).
7. Landed gameplay: 20 Hz server tick runs storm damage once per second, bots AI (`bots.tick`), spectator camera,
   Vues, oracle flush, and a per-second block (road map, AOI-grid delta, missions, structure-ruin cleanup, airdrop
   landing/launch, loot generation around players). Inputs arrive as C_FIGHT messages on the same TCP connection
   and are validated/applied immediately, then relayed in the next `S_FIGHT_FRAME`.
8. Storm: 8 phases from `ca_info_drama` (1000..1007), total **1530 s = 25 min 30 s** at
   `BATTLE_CIRCLE_SPEED=1.0`, radii 34000→12288→6144→4096→2048→1024→512→0 centred inside map bounds; out-of-zone
   damage 0/1/2/3/5/5/5/5 HP/s (shield ignored). Airdrops at storm phases 1002/1004/1006.
9. End: last human standing → `S_FIGHT_OVER` + `S_FIGHT_END` (+ rewards applied to local role); on player death in
   solo, `S_FIGHT_OVER{is_win:0}` is sent immediately but the battle keeps simulating bots until ≤1 bot is alive
   (spectator mode), then `S_FIGHT_END{winner:bot}`. `C_FIGHT_QUIT` removes the ticket, `abandon()` records the
   player as eliminated at current rank if stage is START.

---

## 1.1 Decompilation caveats verified against `pycdas`

Decompiled files look clean but pycdc mis-rendered several constructs that matter for lifecycle/orchestration.
Verified facts (use these, not the literal decompiled text):

| File:line (decompiled) | Problem | Actual bytecode behaviour (`pycdas`) |
|---|---|---|
| `bataille/session.py:141-146` (`frame_loop`) | `if battle.session is self: pass` then `try: battle.tick()` at wrong indent | `battle.tick(min(0.2, gap))` is **inside** `if self.battle is not None and self.battle.session is self:`; `flush_frame`, `perf.frame`, `writer.drain` follow unconditionally. |
| `bataille/partie.py:229-235` (`push_sessions`) | two `return` statements inside/after the `for s in sessions` loop | No early return: loop sends encoded `buf` to **every** session (`push_brut` if available else `push`). |
| `bataille/partie.py:1181-1210` (`_flush_oracle`, `_do_ground`, `_do_los`) | `try/finally` split around `await`; `elif` nesting lost | One try/finally per coroutine: busy flag set, cleared in `finally` even on exception during `await`. Logic otherwise as described. |
| `bataille/partie.py:1058` (`tick`, airdrop condition) | `any(not h.in_plane for h in humains if not h.alive)` | Real genexpr (dis line 1180): `any(h.alive and not h.in_plane for h in humains)`. |
| `bataille/cercle.py:121-129` (`Cercle.tick`) | `elif self.shrinking ...` indented under `if not self.shrinking` (dead) | `elif` belongs to `if not self.shrinking:` at the top level: when shrinking and `t >= wait + shrink` → `_end_phase()`. Verified dis lines 1056-1120. |
| `bataille/cercle.py:142-144` (`Cercle.damage`) | `if f.alive or not f.live_state != LIVE_DYING:` then nested `if in_plane/in_air: continue` | Actual: `if not f.alive and f.live_state != LIVE_DYING: continue` then `if f.in_plane or f.in_air: continue`. So LIVE_DEAD is skipped, LIVE_DYING is processed; verified dis lines 1231-1249. |
| `bataille/partie.py:1543-1551` (`create_structures`) | body silently dropped by pycdc (8 lines vs 599 bytecode instrs, orig. lines 1669-1755) | Only the final `S_FIGHT_CREATE_STRUCT_RESULT` push survived. Real constants/names show validation (vehicles/case occupied/duel/sans_construction), `structure_hp`, `Structure`, `construction.register`, `reculer_bots`, material deduction, construction `envoyer` etc. Not a
  match-lifecycle blocker; note when reading build code. |
| `bataille/en_ligne.py:88-123, 154-169` | `pass` placeholders; file ends with `# WARNING: Decompyle incomplete` | Reconstructed `PartieDediee._boucle` and `oublier` from dis (see §5.2). `DuelEnLigne.__init__`, `surveiller`, `_ecran_de_fin` are complete in dis. |
| `bataille/partie.py:1170-1290` (`_grid_ids` etc.) | none | Verified dis: `(rx+dx+10000) << 16 | (rz+dz+10000)`, ranges 17x17. |

Other files with the same trailing `# WARNING: Decompyle incomplete` (outside core scope): `classement.py:1276`,
`defis.py:141`, `jeu_en_ligne.py:747`, `handlers/equipe_jeu.py:567`.

---

## 2. Network entry & battle object creation

### 2.1 Ports / server processes (`serveur_local.py`, `config.py`)

| Endpoint | Address | Kind | Notes |
|---|---|---|---|
| HTTP | `127.0.0.1:47080` | – | `http_handle`, `serveur_local.py:122-260`, started `:293` |
| Login | `127.0.0.1:47100` | `core.Session(kind='login')` | `login_conn` `serveur_local.py:262-265`, config `GAME_PORT` |
| Gate/lobby | `127.0.0.1:47101` | `core.Session(kind='passerelle')` | `gate_conn` `:267-270`, config `GATE_PORT` |
| Battle | `127.0.0.1:47201` | `BattleSession(kind='bataille')` | `battle_conn` `:272-275`, config `BATTLE_TCP_PORT`; KCP/UDP `BATTLE_PORT=47200` is advertised but unused (client forced TCP; config comments `config.py:4-7`) |

Startup (`serveur_local.py:277-305`): logging, `precise_timers` (Windows timer 0.5 ms/1 ms, `:65-94`), `reseau`,
`souris`, `manette`, `amis`, `nuage`, `clans`, `jeu_en_ligne`, AI preloads (`formes`, `navigation`), HTTP/login/gate/
battle servers. `bataille.handlers` imported at `serveur_local.py:38` (registers all `C_FIGHT_*` in `core.HANDLERS`).
No Nagle on all game sockets (`no_delay`, `serveur_local.py:111-120`, `battle_conn:272-274`).

Wire framing (`core.Session.run` `core.py:76-120`, `core.Session.send` `:60-74`):
`u16 LE length (includes the 2 length bytes) | nex payload`; `TRAME_MIN=5`; up to `DECODAGE_MAX=20` undecodable
messages close the connection (`core.py:140-148`). Encryption off: `rc4_in/out` stay `None`; seed message
`S_SYS_GAME_ENCRYPT_SEED` (`core.py:123`) or `S_SYS_BATTLE_ENCRYPT_SEED` (`bataille/session.py:68-69`) always says
`need_encrypt:0, in_seed:0, out_seed:0, need_handshake:0`. `nex.py` implements nex `u16 cmd | u8 sub | tagged fields`
with protocol tables from `data/protos.json`.

### 2.2 Lobby → battle creation (`handlers/match.py`)

`C_GAME_START_MATCH2` (`handlers/match.py:27-98`):
- `match_queues[0].game_mode` default 16, `team_modes` default `[1]`, `team_mode = team_modes[0] or 1`.
  If `game_mode == 16` and any of `(1,2,3)` in `team_modes`, `team_mode = max(classiques)` (`match.py:33-35`).
- team_mode constants: `DUEL_TEAM_MODE=11` (`bataille/duel.py:30`), `showdown.TEAM_MODE=12` (`showdown.py:28`),
  `defis.TEAM_MODE=13` (`defis.py:23`), EndGame `14` (`match.py:20`), Classic modes 1/2/3, Sans construction
  21/22/23 (`jeu_en_ligne.py:51`).
- `team_mode == 13` (defis): `defis.rechercher` (online challenge server) else `S_GAME_CANCEL_MATCH` + `S_MSG_TELL`.
- `team_mode == 14` (EndGame) or `12` (Showdown): jumps to `jeu_en_ligne.rechercher(...)` (online game server);
  no local fallback.
- Classic (`game_mode==16`, team_mode 1/2/3) and Sans construction (21/22/23): if not `BT_CLASSIQUE_LOCAL=1`
  (`classique_local()` `match.py:22-25`) and `jeu_en_ligne.disponible()` (requires launcher token/API,
  `jeu_en_ligne.py:75-78`) → online matchmaking; if online unavailable → `S_GAME_CANCEL_MATCH` + `S_MSG_TELL`
  (`match.py:65-90`). With `BT_CLASSIQUE_LOCAL=1` (or non-Classic game modes/duel) the code reaches the local
  constructors:
  - Sans construction local test: `SansConstructionLocale(sess, game_mode, team_mode)` (`match.py:75-83`,
    `bataille/sans_construction.py:100-114`), same `S_GAME_MATCH_SUCCESS` + `S_GAME_SWITCH_TO_BATTLE`.
  - Otherwise `Bataille(sess, game_mode, team_mode, duel=duel, showdown=tournoi)` (`match.py:93-98`). `duel` is
    true only for team_mode 11; in practice this is the local Classic (BT_CLASSIQUE_LOCAL=1) and 1v1 Buildfight
    (team_mode 11) path. `sess.state['battle']=b`; `amis_jeu.debut_partie(sess)`; sends
    `S_GAME_MATCH_SUCCESS {'game_mode','team_mode'}` then
    `S_GAME_SWITCH_TO_BATTLE {'ip':'127.0.0.1', 'port':47200, 'login_key':b.login_key, 'tcp_port':47201}`.
  - `#rejoindre` cheat (`handlers/chat.py:44-66`) injects an invite ticket into the newest running battle
    (`b.invites[cle]`, `PENDING[cle]=b`) and sends the same two lobby messages.
- `C_GAME_CANCEL_MATCH`/`C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE`/`C_GAME_BATTLE_CONN_FAIL`/`C_GAME_CONFIRM_RECONNECT_BATTLE`
  are in `match.py:100-119`.

### 2.3 `Bataille.__init__` (`bataille/partie.py:112-192`)

Key constants (`partie.py:30-57`): `SCENE = carte_jeu.NOM` (default `'demo_4096'` because
`carte_jeu.PREMIERE='demo_4096'`, `DEFAUT=PREMIERE`, `carte_jeu.py:20-36`; override env `BT_CARTE`/`config.CARTE`),
`BATTLE_ID=1016`, `STAGE_PREPARE=1`, `STAGE_START=2`, `PLAYER_STATE_START=13`, `PLAYER_STATE_AIR=11`,
`PLAYER_STATE_PARACHUTE=12`, `AIR_STATE_SOL=0`, `AIR_STATE_FREE_DROP=1`, `AIR_STATE_ENDED=5`,
`AIR_STATE_IN_AIRCRAFT=6`, `ISLAND_POS=(13722.47,780.0,-9725.0)`, `PLANE_ID=1`, `PLANE_Y=8000.0`,
`PLANE_SPEED=600.0`, `PLANE_HALF=14500.0`, `PLANE_FORCE_JUMP=8`, `PLANE_BEFORE_JUMP=2`, `LOOT_CELL=900`,
`LOOT_RADIUS=2200`, `LOOT_REESSAI=2.0`, `LOOT_PER_CELL=3`, `CHEST_CHANCE=0.24`, `CHEST_HP=100`, `CHEST_HIT=50`.

Instance setup:
- `fight_id = Bataille.next_fight_id++` (class counter starts 1), `login_key='bataille-%d-%06d' % (fight_id, rand 0..999999)`
  (`partie.py:113-118`), `game_mode` default 16, `team_mode` default 1, `battle_id=1016`, `scene_name=carte_jeu.NOM`.
- `units = Units(1000)` (unit ids 1001, 1002 … `monde.py:296-304`), `fighters={}`, `items=ObjetsAuSol()` (500 u
  spatial hash `monde.py:165-224`), `chests={}`, `largages={}`, `structures={}`, `decor={}`, `decor_max`,
  `decor_detruit`, `tickets={}`, `loot_cells=set()`, `loot_buildings=set()`, `loot_busy=False`.
- Timers: `started=time.time()`, `_perf0=time.perf_counter()`, `elapsed=0.0` (elapsed recomputed each tick as
  `perf_counter()-_perf0`, `partie.py:1006`), `next_second=0.0`; `over=False`, `player_out=False`.
- `use_plane = bool(BATTLE_AIRPLANE)` (config True); `prepare = float(BATTLE_PREPARE_TIME or 20)` → **30.0 s**;
  `stage = STAGE_PREPARE if use_plane else STAGE_START`; `start_at = prepare`; `airline = make_airline()`
  (`partie.py:628-636`: map centre + uniform(-2500,+2500) in x/z, random angle, endpoints ±14500 u at y=8000);
  `plane=None`; `cercle = Cercle(self, map-centre)` if `BATTLE_CIRCLE` else None (`Cercle.__init__`
  `cercle.py:25-38`); `spawn = ISLAND_POS` if plane else random `ca_info_vehicle_points` position; `duel=None`,
  `salon=None`, `invites={}`, `invites_f={}`, `showdown=None`.
- `duel=True` block (`partie.py:179-187`): creates `duel.Duel(self)`, forces `use_plane=False`, `stage=STAGE_START`,
  `start_at=0`, `airline=None`, `cercle=None`, `spawn=duel.points_apparition(...)[0][:3]`.
- `suivi = missions.Suivi(self)` (if no duel), `pieges.init_partie(self)`, `ile = Ile(self, ISLAND_POS)` if
  `use_plane and duel is None and config.BATTLE_BOTS > 0` (`partie.py:190`), `vues = vues.Vues(self)`.
- **Registration**: `PENDING[self.login_key] = self` (`partie.py:192`; `PENDING={}` at `partie.py:29`). Online
  dedicated classes (`DuelEnLigne`, `ClassiqueEnLigne`, `ShowdownEnLigne`) pop this key and register the online
  server's ticket key(s) instead (`en_ligne.py:263-264, 271-273`, `classique_en_ligne.py:49-50, 66-68`).
- Quirk: `BATTLE_AIRPLANE=False` leaves stage already `START`, so `start_match()` (and `bots.land_without_plane`)
  is never called by `tick()` (condition `stage == STAGE_PREPARE`); bots created with `in_plane=True` and no jump
  plan would never drop. Default `True`; treat `False` as effectively untested.

Config values relevant to a match (`config.py`): `BATTLE_AIRPLANE=True` (:40), `BATTLE_PREPARE_TIME=30` (:41),
`BATTLE_CIRCLE=True` (:42), `BATTLE_CIRCLE_SPEED=1.0` (:43), `BATTLE_ZONE_DAMAGE=1.0` (:44),
`BATTLE_AIRDROPS=True` (:45), `BATTLE_SAFE_DEPTH=200` (:46), `BATTLE_BOTS=99` (:50), `BATTLE_BOT_ACCURACY=0.30`
(:51), `BATTLE_BOT_DAMAGE=1.0` (:52), `BATTLE_BOT_VIEW_DISTANCE=300` (:54), `BATTLE_ILE_BOTS=10` (:56),
`BATTLE_BOT_VIEW_MAX=24` (:57), `BATTLE_START_MATERIALS=0` (:26), `BATTLE_BUILD_COST=5` (:29),
`BATTLE_BUILD_START_HP=0.10` (:30), `BATTLE_BUILD_TIME=3.0` (:31), `BATTLE_INFINITE_AMMO=False` (:33),
`BATTLE_STARTER_KIT=False` (:34). Env overrides seen: `BT_CARTE` (scene), `BT_CLASSIQUE_LOCAL=1`,
`BT_ESSAI_BOTS` (`partie.py:300-308`), `BT_ESSAI_INVINCIBLE` (`monde.py:92`), `BT_VUES_SEUIL` (`vues.py:18`),
`BT_JOURNAL_DETAIL`, `BT_TRACE`/`BT_TRACE_UNITE` (`core.py:16-17`), `BT_JEU=0`/`BT_JEU_API*` (`jeu_en_ligne.py:63-78`).

### 2.4 Battle login handlers (`bataille/handlers.py:30-60`)

There is **no `C_FIGHT_LOGIN`** in this build; only:
- `C_FIGHT_REQ_RELOGIN` → sets `sess.relogin_client = True`, then same as login (`handlers.py:30-37`).
- `C_FIGHT_REQ_LOGIN` (`handlers.py:39-60`):
  - `key = data['login_key']` decoded utf-8; `battle = PENDING.get(key)`; unknown key → `refuser(sess)` =
    `sess.send('S_FIGHT_QUIT_FIGHT', {})` (`handlers.py:23-28`).
  - Dedicated online battle (`battle.dedie`): `battle.connexion(sess, key)`; if `sess.battle` still None →
    `refuser`.
  - Local battle: if `key in battle.invites` → `battle.join_invite(sess, key, invite)`; if `sess.public` refuse
    silently; else `battle.join(sess, relogin=battle.joined)`.
- `join(sess, relogin=False)` (`partie.py:343-368`): sets `battle.session=sess`, `sess.battle=self`;
  `first = not self.joined`; `self.joined=True`.
  - First join: `create_player()`; if duel and no salon → `duel.creer_adversaire()`; elif showdown →
    `bots.create_bots_showdown` + `call_later(10.0, showdown.annonce_debut)`; elif `nombre_bots()>0` →
    `bots.create_bots(self, n)` then `apres_bots()` (empty in local `Bataille`, `partie.py:310-311`).
  - `p = self.player`; `p.sess=sess`; `sess.fighter=p`; `accueillir(sess, p, relogin, first)`; showdown score
    push/hide. `create_player()` (`partie.py:506-524`): `Fighter(units.alloc(), nom_joueur(role), role['gender'],
    role['cid'], uid=role['uid'])`, `pos = spawn + 2.0 y` (so `(13722.47, 782.0, -9725.0)` on the island),
    `appearance = avatar.battle_appearance(role)`, tool slot 100 `Equip(hoe_weapon_item(role), bullet_num=100,
    appearance=valid hoe skin)`, `using_slot=100`, `bag[7020]=Stack(..., BATTLE_START_MATERIALS)` only if > 0,
    `starter_kit()` only if `BATTLE_STARTER_KIT`; inserts id into `self.fighters` and at index 0 of `_humains`.
  - `create_bots` (`bots.py:84-101`): profiles from `classement.adversaires(role, team_mode, n, points=...)`
    (fallback random names from `NAMES`), each bot `Fighter(... is_bot=True, uid=...)`, `f.in_plane=True`,
    tool `1011` bullet_num 100, `bag[7020]=randint(0,60)` unless sans_construction, `ai = cerveau.Mind()`, then
    `meilleur_niveau(f)` sets `skill`/`builder`/`aggression`/`caution`/`looter` (`bots.py:127-138`), creates
    `Directeur` (`battle.ia`).
- Invites (`join_invite` `partie.py:433-456`): ticket key → `invites_f[cle]`; creates fighter via `creer_invite`
  (`partie.py:458-479`, uses lobby card: name/genre/cid/skins/apparence/outil, tool slot 100, spawn+2 or duel
  position) appended to `_humains`; re-uses existing fighter for reconnect; closes previous session of same
  fighter; `sess.battle=self`, `sess.fighter=f`; `accueillir(..., relogin=not nouveau, invite=True)`; if new:
  broadcast `S_FIGHT_PLAYER_INIT` (`player_init(f)`) except to f, push counts to all humans, duel arrival hook.
- `C_FIGHT_QUIT` (`handlers.py:767-783`): `sess.quitte=True`; `multi_humains` battles or non-host invite →
  `depart_humain(sess)` + close session; host → `b.abandon(); b.over=True; PENDING.pop(login_key)`; close.
- `refuser()` sends `S_FIGHT_QUIT_FIGHT {}` directly (unframed) so the client returns to lobby instead of hanging.

### 2.5 `S_FIGHT_JOIN_FIGHT` payload (`partie.py:377`)

Sent **directly** (`sess.send`, bypassing `S_FIGHT_FRAME`) to the joining session only:

```
fight_id            int (class counter)
unit_id             joining fighter unit_id
frame_idx           sess.frame_idx (starts 1; next S_FIGHT_FRAME index)
battle_id           1016
scene_name          'demo_4096' by default (carte_jeu.NOM)
x, y, z             p.pos (island spawn 13722.47, 782.0, -9725.0; or duel spawn)
mode                game_mode (16)
is_relogin          1 only if relogin and sess.relogin_client (C_FIGHT_REQ_RELOGIN path), else 0
fight_type          2
training_id         0
total_fight_num     10
open_build_elf      1
quality             0
m_consume_rate      build_cost()*10 = 50 (BUILD_COST=5)
camp_id             0
team_mode           team_mode (1 solo)
fight_sn            'local-%d' % fight_id
game_mode_fight_num 0
is_freshman_fight   0
use_signal          0
use_poison_new      1
```

### 2.6 `accueillir()` — initial/resync message burst (`partie.py:370-431`)

Runs for host first join, host reconnect, and invite joins. All messages except the first are routed via
`push(...)`/`moi(...)` → queued into the next `S_FIGHT_FRAME` (50 ms). Order:

1. `S_FIGHT_JOIN_FIGHT` (direct, §2.5).
2. `S_FIGHT_STATE_INFO {'stage', 'start_stage_time'}`; `stage_time = unix(start_at)` if stage START else `started`
   (`unix(t)=started+t`, `partie.py:276-279`).
3. `S_FIGHT_PLAYER_INIT player_init(p, first_init=1, autres=False)` (self snapshot, §4.1).
4. `S_FIGHT_BAG_INFO {'avatar_bag': [dict(Stack.info(), durability=0, gain_amount=0, power=0)]}` (self).
5. `S_FIGHT_PLAYER_NUM {'alive_num', 'total_num': max(1,len(fighters)), 'kill_num', 'alive_team_num'}`
   (`push_counts`, `partie.py:593-604`).
6. `S_FIGHT_WIZ_CMD_RESP` with msgpack `{'bt_diamants': n}` (`envoyer_diamants`, `partie.py:876-880`).
7. `noel_partie.entree` → optional `S_FIGHT_WIZ_CMD_RESP` msgpack `{'bt_cadeaux': {...}}` (`noel_partie.py:31-35`).
8. `S_FIGHT_UPDATE_AOI_GRID_IDS` 17×17 grid set (`push_aoi`, §5.1).
9. If stage PREPARE: `S_FIGHT_WAIT_BEFORE_START {'start_time': int(unix(start_at))}`.
10. If plane & airline: `S_FIGHT_AIRLINE_PREPARE {'airlines':[{'airline_id':1,'start_jump_pos':a,'end_jump_pos':b}]}`.
11. If cercle: `cercle.send()` → `S_FIGHT_UPDATE_POISON_STATUS` (during PREPARE `wait_time = phase0.wait + (start_at - elapsed)`, `start_time=0`).
12. Existing fighters: for each non-self `f in fighters` where `f.en_jeu`:
    - bot with `ai.spawned`: `S_FIGHT_PLAYER_INIT player_init(f)` to entrant + add entrant id to `f.ai.vus`;
    - human where `vues.accueil(p, f)` true (or vues inactive): `S_FIGHT_PLAYER_INIT player_init(f)`.
13. `objets.announce_items(self, list(self.items.values()), a=p)` → `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST` chunks of 150.
14. `announce_chests(...)` → `S_FIGHT_AOI_ADD_TREASURE_LIST` chunks of 100 (hp>0 chests).
15. `pieges.a_la_connexion(self,p)` (`pieges.py:106-116`): trapbag info (`S_FIGHT_TRAPBAG_INFO`), static traps
    (`S_FIGHT_STATIC_INIT_TRAP`), each placed trap (`S_FIGHT_AOI_ADD_TRAP`), statues (`S_FIGHT_AOI_INIT_STATUE`).
16. `rappel.a_la_connexion(self,p)` (`rappel.py:622...`): `S_FIGHT_SMALLMAP_REBORN_POINT` (or emitter symbols).
17. Each unopened airdrop: `S_FIGHT_ADD_AIRDROP_TIP`, `S_FIGHT_AOI_UPDATE_TREASURE`, `S_FIGHT_SYNC_AIRDROP_POS`.
18. First local join only (not `dedie`): `gc.unfreeze(); gc.collect(); gc.freeze()`.
19. `decor.resend_destroyed(self,a=p)` → `S_FIGHT_INFORM_RELATED_DESTROY` for destroyed scene models.
20. If `relogin or invite`: `construction.resend_all(self,a=p)` → `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW` for every
    structure (`construction.py:376-392`).
21. `sess.start_frames()` (starts 20 Hz loop unless `battle.boucle_propre`).
22. If duel: send duel HUD unless waiting; elif stage START and not in_plane:
    `asyncio.ensure_future(spawn_loot_around(p.pos, first=True, p=p))`.
23. If relogin and not first: `reapparaitre_chez_les_autres(p)` and `lame.envoyer_charges(self,p)` if charges
    present.

---

## 3. Stage machine & exact messages

### 3.1 States

- Battle: `stage = 1` (`STAGE_PREPARE`, pre-lobby island + countdown) → `stage = 2` (`STAGE_START`, everything
  from airplane onward). Only `Bataille.tick` transitions (`partie.py:1012-1013`).
- Fighter: `live_state` 1 `LIVE_ALIVE`, 2 `LIVE_DYING` (knocked, only with teams), 3 `LIVE_DEAD`
  (`monde.py:9`); `player_state` 11 `AIR` (in plane), 12 `PARACHUTE` (in air), 13 `START` (on ground / normal);
  `parachute_state` 0 SOL, 1 FREE_DROP, 5 ENDED, 6 IN_AIRCRAFT.
- `damage_enabled()` = `stage == STAGE_START` for non-duel (`partie.py:322-325`), so island/plane have no damage.

### 3.2 PREPARE stage (template lobby island)

- Starts immediately at `Bataille` creation (`elapsed=0` from `_perf0`), duration `start_at = BATTLE_PREPARE_TIME
  = 30 s` (note: countdown starts when the battle object is created, not when the client connects; a late join
  gets `S_FIGHT_WAIT_BEFORE_START` and the first tick may flip to START right after).
- `S_FIGHT_STATE_INFO{stage:1, start_stage_time:int(started)}` and `S_FIGHT_WAIT_BEFORE_START{start_time:
  int(started+30)}` (plus `S_FIGHT_UPDATE_POISON_STATUS` not-started form, `wait_time = 60 + remaining prepare`)
  are sent in `accueillir`.
- `Ile` (`bataille/ile.py`): `RAYON=360.0` around `ISLAND_POS`, `APPARITION=(0.4,1.6)` s between spawns,
  `PAUSE=(1.0,6.0)` s, `ENVOI=0.1` s state resend, max `BATTLE_ILE_BOTS=10` (endgame 1000). `Ile.tick(dt)` called
  only in PREPARE (`partie.py:1010-1011`); it returns immediately unless `any(h.moved for h in humains)` and
  `pilote()` exists (`ile.py:42-44`) — i.e. no island bots until the player has moved at least once.
  `apparaitre` picks an alive unspawned in-plane bot, places at centre + random disc (sqrt-distributed) radius
  ≤360 at `centre.y+2`, calls `d.spawn(f)` → broadcast `S_FIGHT_PLAYER_INIT player_init(f)` (`ile.py:63-103`);
  `promener` walks/runs/sprints to random island goals with pauses/crouch (15% `pose=2`) and sends
  `S_FIGHT_PLAYER_UPDATE` every 0.1 s (`ile.py:105-121`).
- `Ile.fin()` at decollage (`ile.py:123-140`): marks `ai.sur_ile=False`, resets goal/vel/pose, and for each spawned
  island bot calls `d.hide(f)` → broadcast `S_FIGHT_UNIT_DESTROY{'unit_id'}` (they stay in `fighters` and remain
  `in_plane=True`, so they later jump with the rest via `plan_jumps`).
- No damage, no storm progression (`Cercle.started=False` until decollage), but per-second tick still calls
  `update_aoi`, `missions.seconde`, `largages.tick` (none), bot tick/spectator/vues are **only** in START
  (`partie.py:1032-1037`), so bots on the island are driven by `Ile` only.

### 3.3 Decollage: `start_match()` (`partie.py:638-669`)

Triggered in `tick()` when `stage == STAGE_PREPARE and elapsed >= start_at`:
1. `stage = STAGE_START`; `now = time.time()`.
2. `ile.fin()` (hide island bots).
3. Broadcast `S_FIGHT_STATE_INFO {'stage': 2, 'start_stage_time': int(now)}`.
4. `vues.activer()` (human visibility filter if ≥12 humans, §5.3).
5. `cercle.start()` (`cercle.py:75-80`) → broadcasts `S_FIGHT_UPDATE_POISON_STATUS` phase 1000 with
   `wait_time≈60`, `start_time=0`, `shrink_time=0`.
6. If `use_plane` False: `bots.land_without_plane(self)` and return (only reachable via direct call; see quirk).
7. Compute flight: `a,b = airline`, direction `dx,dz`, `length`, `vel = direction*600`, `dur = length/600`
   (always **29000/600 = 48.33 s** because endpoints are ±14500 along the line). `n = len(alive_fighters())`.
   `plane = {'t0': elapsed, 'dur': dur, 'vel': vel, 'start': a, 'n': n, 'next_update': 0.0}`.
8. For each alive human: `in_plane=True`, `pos=a`, `etat_en_vol(p, PLAYER_STATE_AIR=11, {'parachute_state': 6})`
   (the latter only sends if `len(humains) >= 2`).
9. `equipes_jeu.decollage()` if teams; `annoncer_montures()`: players whose appearance slot `parachute` has item
   type `907` (flying mount, max 5) → broadcast `S_FIGHT_SYNC_MOUNT_PARA_POSITION {'info':[{'unit_id','pos':1..5,
   'name','country_code':'FR','gender','appearance'}], 'is_robot':0, 'robot_parachute_time':0, 'player_num':len}`.
10. Broadcast **`S_FIGHT_AIRLINE_START`**:
    ```
    {'airline_id': 1,
     'airlines_info': [{'airline_id': 1, 'time_ts': int(now), 'time_ms': int(now%1*1000),
                        'flight_velo': vel, 'pos': a, 'player_state': 11,
                        'before_para': 2, 'open_door_time': int(now+2),
                        'force_jump_time': int(now+dur-8), 'left_player_num': n,
                        'is_spec_airline': 0, 'airstrike_time': 0, 'broken_time': 0,
                        'duration': 0}]}
    ```
11. `bots.plan_jumps(self)` (`bots.py:184-226`): per bot random jump time = `t0 + beta(1.6,2.2)*dur` (clamped
    2.5..dur-3); landing target along the line with Gaussian glide offset; `land_at = jump_at + fall_duration *
    U(0.85,1.15)` where fall = `(8000-1000-1000)/330 + 1000/75 ≈ 31.5 s`; bots with `ai.equipe_joueurs` wait for
    their human to jump (`attend_chef=True`, fallback `t0+max(2.5,dur-4)`); team bots jump/land together.
    Log `partie %d : decollage (vol de %.0f s)`.

### 3.4 Airplane flight (`tick_plane`, `partie.py:693-727`)

Called every tick (also in PREPARE where `plane is None` → returns):
- `t = elapsed - pl['t0']`.
- `t >= pl['dur']`: for humans still `in_plane` whose parachute item is flying mount: set `pos = plane_pos(dur)`
  and send `S_FIGHT_START_PARACHUTE {'player_unit_id', state:1, type:1, renter:0, action:0, pos_x/y/z,
  time_ts, time_ms}` to self. Then broadcast **`S_FIGHT_AIRLINE_LEAVE {'airline_id':1}`**, `plane=None`; for all
  humans still `in_plane`: `in_plane=False, in_air=True, saut_a=elapsed, vitesse_ref=None`, and `eq.saut(p)` if
  teams. (Forced ejection at the end of the line is implicit in `S_FIGHT_AIRLINE_LEAVE` / `force_jump_time`.)
- Otherwise: set `p.pos = plane_pos(t)` for in-plane humans; if `elapsed >= pl['next_update']` (every 2.0 s): push
  **`S_FIGHT_AIRLINE_UPDATE {'airlines_info': [{'airline_id':1, 'time_ts', 'time_ms', 'flight_velo': pl['vel'],
  'pos': pos, 'left_player_num': bots_in_plane(self) + humans_in_plane}]}`** (broadcast to all).
- `plane_pos(t) = start + vel*t`.

### 3.5 Jump, parachute, landing

**Jump** — `C_FIGHT_START_PARACHUTE` (`handlers.py:566-571`) → `Bataille.on_parachute_start(data, p)`
(`partie.py:757-777`):
- if `p.in_plane`: `in_plane=False`, `in_air=True`, `saut_a=elapsed`, `p.pos = extra.pos_*` (or current pos);
  direct `S_FIGHT_START_PARACHUTE {'player_unit_id': p.unit_id, 'state':1, 'type':1, 'renter':0, 'action':0,
  'pos_x','pos_y','pos_z','time_ts','time_ms'}` to self (`a=p`); to other humans (if ≥2):
  `S_FIGHT_PLAYER_UPDATE {'unit_id', 'move_info': {'pos_x','pos_y','pos_z','parachute_state':1,
  'parachute_type':1,'free_drop_state':1,'pos_ts_sec','pos_ts_ms'}, 'avatar_basic': {'player_state':12}}` via
  `etat_en_vol` (zone-filtered); `equipes_jeu.saut(p)` (team HUD jump state, bot teammates follow jump,
  `saut_avec=p.unit_id`, jump after 0.3-1.2 s, landing offset 60-160 m).
- if not in_plane: `type != 1` sets `saut_libre_a = elapsed` (free fall, speed checks off 20 s); `type in (2,3)` →
  `missions.tremplin`.

**Parachute update** — `C_FIGHT_UPDATE_PARACHUTE_STATE` (`handlers.py:573-577`) →
`on_parachute_update` (`partie.py:779-786`): if `pos_x` in data, `p.pos=[pos_x,pos_y?,pos_z?]`; team state via
`equipes_jeu.vol(p, data['state'])`; if `p.in_air` and `pos_x`: `etat_en_vol(p, PLAYER_STATE_PARACHUTE=12, {...})`
with `yaw/pitch/roll`, `parachute_state=data['state']`, `parachute_action`, `parachute_type:1`, `acc_x/y/z`,
`velo_x/y/z`, `pos_ts_sec=data['time_ts']`, `pos_ts_ms=data['time_ms']` → other humans receive
`S_FIGHT_PLAYER_UPDATE`. No position broadcast to self.

**Implicit landing** (`_atterri_sans_le_dire`, `handlers.py:206-220`): if server thinks `p.in_air` but receives a
ground position via `C_FIGHT_MOVE_BASIC`/`C_FIGHT_OP_MOVE` within 1.0 s of `saut_a` or >3000 u away, positions
are ignored for up to 6.0 s; afterwards `b.atterrissage_implicite(p,pos)` calls `on_parachute_end(..., butin=False)`
(reconnect during flight: client never sends `C_FIGHT_END_PARACHUTE`).

**Landing** — `C_FIGHT_END_PARACHUTE` (`handlers.py:579-583`) → `on_parachute_end(data, p)`
(`partie.py:797-812`):
- `in_air=False, in_plane=False`; apply pos from data; `moved=True`; `vitesse_ref=None`.
- to self: `S_FIGHT_PLAYER_UPDATE {'unit_id', 'avatar_basic': {'player_state': 13}}`.
- `reapparaitre_chez_les_autres(p)` (`partie.py:736-755`): if ≥2 humans: mount users get a relayed
  `S_FIGHT_PLAYER_UPDATE` (`parachute_state:5, player_state:12,...`) then 0.15 s later recreate; other players:
  if `vues.actif` → `vues.recreer(p)` (for each viewer who sees p: `S_FIGHT_UNIT_DESTROY` + `S_FIGHT_PLAYER_INIT`);
  else broadcast `S_FIGHT_UNIT_DESTROY {'unit_id'}` except to p + `S_FIGHT_PLAYER_INIT player_init(p)` except to p.
- `equipes_jeu.atterrissage(p)` (team HUD `parachute_state:0`), `missions.atterrissage`.
- if `butin=True` and not `loot_busy`: `asyncio.ensure_future(spawn_loot_around(p.pos, p=p))` (`partie.py:938-1003`):
  first=true path waits until `p.moved` (up to 10 s), sleeps 1 s, `furnish_buildings(pos)` (interior floors within
  2200 u), then cells `floor(x/900), floor(z/900)` within `2200//900 = 2` cells (5×5), 3 points/cell; asks host
  oracle heights for all points in one `ground_heights` call; per accepted point rolls loot; per cell
  `CHEST_CHANCE/3=0.08` chest (hp 100, `noel` flag) and `pieges.OURS_PAR_CASE/3` teddy; failed cells get a 2 s
  retry pause; new items broadcast via `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST` (150/chunk), new chests via
  `S_FIGHT_AOI_ADD_TREASURE_LIST` (100/chunk).

### 3.6 Landed / per-second / storm

`Bataille.tick(dt)` (`partie.py:1005-1072`; order verified in dis):
1. `elapsed = perf_counter() - _perf0`; return if `player is None or over`.
2. PREPARE: `ile.tick(dt)`; if `elapsed >= start_at` → `start_match()`.
3. `tick_plane()`.
4. If cercle: `cercle.tick()`; return if over.
5. If duel: `duel.tick()`; return if over.
6. For each human: if alive `soins.tick`; always `pieges.tick`, `danses.tick`; `mecanismes.tick`.
7. Return if over.
8. If START: `bots.tick(dt)` (→ `tick_air` + `Directeur.tick`), return if over; `spectateur.tic`; `vues.tic()`.
9. `_flush_oracle()` (async ground/LOS oracle requests).
10. If `elapsed >= next_second` (every 1.0 s): `next_second = elapsed+1.0`:
    - per human: if START and not in_plane and alive: if `last_road_pos is None` or moved >300 u from it, update
      `move_dist += dist(last_road_pos)` (only if previous exists) and append `[x,z]` to `road_map` (this is what
      `S_FIGHT_OVER.road_map[-200:]` shows); then if `not h.in_plane`: `update_aoi(h)`.
    - `missions.seconde(self)`.
    - if START and elapsed >= `_ruines_a`: every `RUINES_VERIF=3.0 s` `ruines()` (removes structures whose owner
      has been dead ≥45 s or bots far from them >1000 u after 60 s, only groups with no keeper within 700 u of a
      bot focal point; max 150 per pass; `partie.py:1286-1323, 1424-1515`).
    - `largages.tick(self)` (lands airdrops at `land_at`).
    - if `largages.enabled()` (BATTLE_AIRDROPS) and cercle started and not sans_butin: if current phase id in
      `largages.PHASES=(1002,1004,1006)` not yet launched and `any(h.alive and not h.in_plane for h in humains)`:
      launch one airdrop async (`largages.py:91-115`: 8 candidate spots 60-150 m from a random alive grounded
      human, 4 pulled inside next safe zone; oracle heights; create `Largage` item 9102 hp 100, `t0=time.time()`,
      `land_at=t0+30 s` (3000 u descent at 100 u/s); broadcast `S_FIGHT_AIRDROP_LAUNCH {'item_id':9102}`,
      `S_FIGHT_ADD_AIRDROP_TIP {...}`, `S_FIGHT_AOI_UPDATE_TREASURE ld.info()`, and `S_FIGHT_SYNC_AIRDROP_POS`);
      opening (`open_`) requires landed & distance ≤150 u: sets hp 0, broadcasts `S_FIGHT_AOI_UPDATE_TREASURE`,
      `S_FIGHT_BURST_ITEMS` (legendary + special weapon, ammo, shield/heal, 60 materials), `S_FIGHT_DEL_AIRDROP_TIP`,
      removes 15 s later with `S_FIGHT_UNIT_DESTROY`; opening also rolls chest diamonds (`diamants_coffre`).
    - if START and not `loot_busy` and no duel and `elapsed >= _loot_pause`: for first alive human not in_plane
      whose current 900 u cell is not in `loot_cells`: `ensure_future(spawn_loot_around(h.pos, p=h))`; break
      (one spawn job at a time).

**Loot / chest constants** (`partie.py:37-43, 99-108`): `CHEST_HP=100`, `CHEST_HIT=50` (two hits or
`C_FIGHT_OPEN_TREASURE` which forces hp≤50 then hits for 50); chest loot = rarity≥2 weapon + ammo×2 + one of
(4001×5,4002×1,4101×1,4103×3) + 30×7020 material. `hit_chest` updates `S_FIGHT_AOI_UPDATE_TREASURE`, on death
`S_FIGHT_BURST_ITEMS`, `missions.coffre`, `diamants_coffre` (chest diamond roll, see `partie.py:837-855`).

### 3.7 Storm (`bataille/cercle.py`, table `ca_info_drama.json`)

`Cercle.__init__`: phases built from `ca_info_drama` sorted 1000..1007:
`wait = max(1, round(wait_time/speed))`, `shrink = round(shrink_last_time/speed)`,
`next_radius = next_safe_radius`, `hurt`, `ratio`. Initial `r=safe_radius=34000`, centre = map bounds centre
(`map_bounds` over `ca_info_vehicle_points` + `ca_info_revive_points`, fallback ±12000, `partie.py:59-66,
1160-1166`). `CARTE_ENTIERE=True`, `BOTS_PROTEGES=True`.

At `BATTLE_CIRCLE_SPEED=1.0` (times relative to **decollage**, cumulative = table `start_time` column):

| idx | phase id | wait (s) | shrink (s) | starts at (s) | radius → next | hurt/s | ratio | pick reach * |
|---|---|---|---|---|---|---|---|---|
| 0 | 1000 | 60 | 0 | 0 | 34000 → 34000 | 0 | 0.0001 | n/a |
| 1 | 1001 | 200 | 180 | 60 | 34000 → 12288 | 1 | 0.8 | 17369.6 |
| 2 | 1002 | 150 | 90 | 440 | 12288 → 6144 | 2 | 1.0 | 6144 |
| 3 | 1003 | 120 | 90 | 680 | 6144 → 4096 | 3 | 1.0 | 2048 |
| 4 | 1004 | 120 | 90 | 890 | 4096 → 2048 | 5 | 1.0 | 2048 |
| 5 | 1005 | 120 | 60 | 1100 | 2048 → 1024 | 5 | 1.0 | 1024 |
| 6 | 1006 | 90 | 40 | 1280 | 1024 → 512 | 5 | 1.0 | 512 |
| 7 | 1007 | 90 | 30 | 1410 | 512 → 0 | 5 | 1.0 | 512 |

Total 1530 s (25 min 30 s). `_pick_next` picks the next centre at distance `reach=(r-next_r)*ratio` from current
centre, constrained to `|x|,|z| <= max(2500, 16500-next_r)` (50 tries, else clamp); called in `_begin_phase(idx)`.
`current()` interpolates during shrink `(elapsed - t_phase - wait)/shrink`.

`Cercle.send()` broadcasts **`S_FIGHT_UPDATE_POISON_STATUS`**:
```
{fight_id, show_center:0, safe_depth:int(BATTLE_SAFE_DEPTH)=200,
 cur_x,cur_z,cur_radius, next_x,next_z,next_radius,
 start_time, wait_time, in_time, shrink_time}
```
- not started: `start_time=0, wait_time=phase.wait + (start_at-elapsed), in_time=0, shrink_time=0`;
- started, phase 0, not finished: `start_time=0, wait_time=max(0.1, wait-t), in_time=0, shrink_time=0`;
- finished: `start_time=int(time.time()), wait=in_time=shrink=0`;
- shrinking: `start_time=int(now), wait=0, in_time=max(0.05, t-wait), shrink_time=shrink`;
- waiting: `start_time=int(now), wait=max(0.1, wait-t), in_time=0, shrink_time=shrink`.
Sent at `start()` and every `_begin_phase`, every shrink start, every `_end_phase` (final finished too).

Damage (`Cercle.damage`, `cercle.py:135-169`, called once per second after `missions.hors_zone`): `dmg =
max(1, round(hurt * BATTLE_ZONE_DAMAGE))` (last phase hurt once finished). Skips dead non-dying, in_plane, in_air;
`outside(pos)` against interpolated circle; bots: while not finished and not "coince" (>30 s continuously outside
without distance shrinking >100 u) damage capped to `hp-1` (never kills), a trapped unspawned bot is teleported
inside via `remettre_dedans`; if trapped and already spawned full damage applies. All damage via
`combat.zone_damage` → `apply_damage(..., ignore_shield=True, HIT_TYPE_POISON, HURT_ZONE, DEAD_POISON)`.

### 3.8 End of match, victory, defeat, rewards

- **`check_victory()`** (`partie.py:1073-1086`): called from `combat.kill` (human death when >1 humans; bot death
  always), `equipes` paths and online variants. If `len(alive_fighters)==1` and alive humans → `finish(True,
  f=humans[0])`. If no alive humans (spectating) and `len(alive_fighters)<=1` → `end_spectate(winner_or_None)`.
- **`finish(win, killer='', dead_reason=0, f=None)`** (`partie.py:1634-1662`): once per fighter (`p.sorti` guard);
  `p.sorti=True`; `player_out=True` if p is `self.player`; if win → `self.over=True`; stops heals; `total =
  max(1,len(fighters))`; `rank=1 if win else len(alive_fighters())+1`; `p.rank=rank`; road_map default
  `[x,z]`; rewards via `gains(p, win)` (`partie.py:1664-1673`): **gold = 50 + 20*kills + (200 if win)** ×2 if
  `or_double` card; `live_exp=0`; `kill_exp=20*kills`; `rank_exp=50+(100 if win else 10)`, then
  `rank_exp = round(rank_exp * (1 + min(1.0, bonus_exp)))`.
  Sends **`S_FIGHT_OVER`** (`partie.py:1654`) to p:
  `is_win, total(min 127), rank(min 127), timeout:15, killer, reward:gold, dead_reason, team_mode:1, team_remain:0,
  reconnect:0, road_map(last 200), kill_map:[], kill, human_damage, build_num, move_dist=int(move_dist/10),
  collect_material_num, building_damaged:0, first_fight:0, gender, live_exp, kill_exp, rank_exp, battle_gold_num:gold,
  level, exp, appearance, alive_team_num, death_time:int(time.time()) if not win else 0`.
  If win: **`S_FIGHT_END {'winner': p.name, 'timeout': 15, 'team_mode': 1}`**. Then `resultat_classe(rank,total,f=p)`
  (ranking hooks, `partie.py:1099-1116`), `missions.fin`, and if win `cloturer_classement()` (bot results,
  `partie.py:1118-1130`); `recompenser(p, gold, live+kill+rank exp, rank, win)` (`partie.py:1681-1698`): adds gold
  to local `role`, `progression.gagner_exp`, `accounts.save_account(lobby.account)`, `annoncer_niveau`
  (`S_GAME_UPDATE_AVATAR_INFO` on lobby TCP + `S_MSG_BANNER` text if diamonds), `gros_lot_solo()` (requires
  elapsed ≥ `gros_lot.DUREE_MIN`, not salon/dedie).
- **After death in solo** (`combat.kill` `combat.py:352-360`): non-bot victim → `finish(False,...)`;
  `victim.regarde = killer`; `killer_of_player = killer` if victim is player; if >1 humans: drop loot and
  `check_victory()`. The local battle remains alive (`over` stays False on loss) and the dead player may spectate
  (`C_FIGHT_FOLLOW_PLAYER`, `C_FIGHT_CHANGE_WATCH`) while bots keep fighting. When only ≤1 bot remains,
  **`end_spectate(winner)`** (`partie.py:1088-1097`) sets `over=True`, broadcasts
  **`S_FIGHT_END {'winner': winner.name, 'timeout': 15, 'team_mode': 1 or team_mode}`**, logs, and
  `cloturer_classement()`.
- **`abandon()`** (`partie.py:1132-1158`, called by `C_FIGHT_QUIT`): if showdown cancel; if duel `duel.abandon()`
  and save account; else if stage START and not already `player_out`: marks `player_out=True`, `p.rank =
  max(1,len(alive_fighters()))`, logs "quitte la partie en cours (place N)", calls `resultat_classe(rank,
  max(1,len(fighters)))`, `missions.fin`, saves account; then `cloturer_classement()`. On island (stage PREPARE)
  nothing is counted.
- **Team finish** (online Duo/Escouade, `equipes.py:527-640`): `mort(f)`/`depart` → `fin_equipe(n, gagne)` sets
  `rangs[n]`, `clore(m, rang, gagne)` per human (classement, missions, rewards), per-member `ecran_fin` →
  `S_FIGHT_OVER` with `team_remain` and `rescure_count`, and sends `S_FIGHT_TEAM_INFORM_RESULT` to each human
  with their own uid for their row and friends' uids for teammates. Winning team: one `S_FIGHT_END` per session
  with `winner=chef.name`, `team_mode=b.team_mode`, `over=True`, then `cloturer_classement`.
- **Spectator** (`bataille/spectateur.py`): `C_FIGHT_FOLLOW_PLAYER` (`handlers.py:379-385`) sets
  `h.spectateur=True`, chooses target (teammates first; current target's killer; else nearest living); sends
  `S_FIGHT_PREPARE_FOLLOW_PLAYER{'tar_unit_id'}`, `S_FIGHT_FOLLOW_PLAYER{'unit_id','player_name','rotate_y',
  'rotate_z','team_follow','zoomed','follower_num':-1,'in_air','shoot_mode','perspective','is_teammate'}`,
  `S_FIGHT_FOLLOW_PLAYER_INIT{'unit_id','item_list','equip_list'}`, then `S_FIGHT_PLAYER_NUM`. While following,
  `spectateur.tic` (each tick in START) pushes `S_FIGHT_SYNC_CAMERA{'unit_id','rotate_y','rotate_z','zoomed',
  'shoot_mode','perspective'}` every `CAMERA_S=0.1 s`; target's death → switch after `SUIVRE_TUEUR_S=2.5 s`.
  `C_FIGHT_CHANGE_WATCH` (-1 next, -2 prev, else unit_id) and `C_FIGHT_TEAM_CHANGE_FOLLOW_MEMBER` switch target.

---

## 4. Main tick loop, tick rate, inputs

### 4.1 Local battle (`BattleSession.frame_loop`, `bataille/session.py:124-148`)

- Fixed period `FRAME_DT = 0.05 s` (20 Hz), absolute deadline `nxt += FRAME_DT`; if behind >0.25 s resync
  (`nxt=clock(); delay=0`); `await asyncio.sleep(max(0, delay))`; `now=clock(); gap=now-last; last=now`.
- If `self.battle is not None and self.battle.session is self` (the host connection, `battle.session` is set in
  `Bataille.join`): `battle.tick(min(0.2, gap))` inside `try/except` logging `[id] erreur dans la logique de
  partie` (verified dis: tick is inside the `if`). So **only the host connection ticks the local battle**;
  other sessions' frame loops only flush frames. Disconnecting the host stops ticking until re-login (battle
  object stays in `PENDING`).
- Every iteration then `nbytes,nmsgs = self.flush_frame()` → `send('S_FIGHT_FRAME', {'frame_idx': ..., 'msg_list':
  [{'msg_buf': b}, ...]})` (one per ≤60000 byte batch; an empty frame is still emitted), `perf.frame(gap,
  calc, nbytes, nmsgs)`, `await writer.drain()`; exception in drain returns (ends loop).
- `PerfServeur` (`session.py:24-53`): logs every `PERF_EVERY=30 s`: tours/s, avg/max calc ms, max gap ms, late
  frames (`gap > 0.05*1.6 = 80 ms`), messages/s, KiB/s.
- `frame_idx` starts at 1 per `BattleSession` (`session.py:60`), passed in `S_FIGHT_JOIN_FIGHT`, incremented once
  per emitted `S_FIGHT_FRAME` batch (`flush_frame`, `session.py:105-122`).
- `start_frames()` (`session.py:150-154`) no-ops if `battle.boucle_propre` else creates `frame_loop` task once;
  called at end of `accueillir` (so every local connection, host or invite, gets its own frame loop).

### 4.2 `flush_frame` / framing (`session.py:83-122`)

- `push(name,data)` encodes immediately (`encoder = PROTO.encode + struct.pack('<H', len+2)`), appends
  `(name, buf)` to `self.queue`; `push_brut(name, buf, data)` appends a pre-encoded buffer (used when
  `Bataille.push_sessions` encodes once for N sessions).
- `flush_frame`: drain `self.queue`; pack consecutive messages into batches: start new batch when
  `size + len(buf) + 8 > 60000` (`MAX_FRAME_BYTES`); each batch → `S_FIGHT_FRAME` with incrementing `frame_idx`.
  Returns total payload bytes and number of messages.
- Direct (non-framed) server sends: `S_SYS_BATTLE_ENCRYPT_SEED` on connect, `S_FIGHT_JOIN_FIGHT`,
  `S_FIGHT_QUIT_FIGHT` (refusal), `S_SYS_BATTLE_ECHO` replies, and `S_FIGHT_QUERY_POINT_LIST_HEIGHT` oracle
  queries (`BattleSession.send` → raw frame).

### 4.3 Input handling (`bataille/handlers.py`)

All C_FIGHT messages are dispatched by `core.Session.dispatch` (`core.py:137-170`) as soon as the TCP frame is
read, on the event loop; handlers mutate authoritative state and push relays to the queue for the next frame.

**Movement**
- `C_FIGHT_MOVE_BASIC` (`handlers.py:222-241`): `info = data['info']`, `pos = info['pos']`; ignore if no player,
  no pos, `p.in_plane` or `p.eject`; `_atterri_sans_le_dire` implicit landing (§3.5); `_pas_refuse` (anti-cheat);
  else `p.pos=[x,y,z]`, append `(elapsed,x,y,z)` to `p.trace` (deque maxlen 48, `monde.py:109`), `p.moved=True`,
  `_noter_horloge(p, info['ts_sec'], info['ts_ms'])` (sets `p.horloge = time.time()-(sec+ms/1000)`,
  `p.ts_client=(sec,ms)`), `sn = _sn(p, info['sync_sn'])` if present (rebase on huge reorder: `SN_RECUL=100`,
  `sn_decalage`, `sn_relaye`, `sn_recu`; `handlers.py:179-191`); if `_relais(b,p)` (more than one open session),
  pushes **`S_FIGHT_UNRELIABLE_UPDATE {'unit_id', 'sync_sn': sn, 'pos': [x,y,z], 'pos_ts': ts_sec*1000+ts_ms,
  'move_state'}`** to viewers except p (`zone=True`). Not echoed to self.
- `C_FIGHT_OP_MOVE` (`handlers.py:243-299`): partial updates (direction/speed/pitch/state). Position handled like
  above if present and not in plane (ignored while `p.eject`). `move_dir` (fixed-point /100) → `p.dir`;
  `move_state`, `pose`, `action_state` → `p.etat_move`. Relay `S_FIGHT_PLAYER_UPDATE {'unit_id', 'move_info':
  {'move_dir': /100, 'move_v': /10, 'pitch_angle': /100, pos_x/y/z, pos_ts_sec/ms, sync_sn}, 'avatar_basic':
  {move_state, pose, action_state, move_sync_sn}}` to viewers except p (`zone=True`). If `pos_ts_ms` given without
  `pos_ts_sec`, reconstructs second from `p.ts_client`.
- `_pas_refuse`/`_trop_rapide` (`handlers.py:107-177`): skip if dead, in_plane or in chaise; `RECADRAGE_PRES=12.0`
  u, `RECADRAGE_ATTENTE=(0.25,1.0)` s, `VITESSE_MAX=200.0` u/s, `VITESSE_FENETRE=1.0` s, `VITESSE_MARGE=80.0`,
  `SAUT_MAX=150.0`, `VOL_LIBRE_S=20.0`. Skips speed checks while `in_air`, `eject`, `rush`, within 3 s after
  ejection, within 20 s free fall, or `lame.libre`. Rejects a step > `150 + 200*min(dt,5)` or sustained > 200 u/s
  over ≥1 s (+80 margin); wall crossing checked via `construction.mur_traverse(b, oldpos, newpos, sauf=p.unit_id)`.
  Rejection calls `b.teleport_player(p, oldpos)` → sets pos and sends **`S_FIGHT_GO {'unit_id','x','y','z',
  'move_dir':-1.0}`** directly/queued to p; sets `p.recadrage=(now+wait, oldpos)` so subsequent far moves inside
  the window are ignored; logs "va trop vite"/"traversait le mur".
- `C_FIGHT_SYNC_JUMP_STATE` → `S_FIGHT_PLAYER_UPDATE {'avatar_basic':{'jump_state'}}`; `C_FIGHT_SYNC_TOUCH_GROUND`
  → `S_FIGHT_SYNC_TOUCH_GROUND {'unit_id'}`; `C_FIGHT_SYNC_STATE` → `S_FIGHT_SYNC_STATE {'unit_id','key','value'}`;
  `C_FIGHT_ACTION` → `S_FIGHT_ACTION {'action','unit_id','params','cancel','force':0,'source'}`. All only when
  `_relais` (multiple sessions), sent `sauf=p, zone=True` (`handlers.py:301-326`).
- `C_FIGHT_START_PARACHUTE` / `UPDATE_PARACHUTE_STATE` / `END_PARACHUTE`: §3.5.
- `C_FIGHT_MSG_FIRE_START` (`handlers.py:702-714`): `vues.tir(p, start, tar)`, `combat.event(EVENT_FIRE_START,
  ...)` (relays `S_FIGHT_EVENT`), `objets.on_fire_start`, bot AI `on_player_fire`.
- Hit reports: `C_FIGHT_FIRE_HIT` / `_EX` (`handlers.py:796-814`) → `decor.on_hit` if `hit_model_id` and
  `hit_part==12` and `fight_stage!=1`, else `combat.on_player_hits` (validates lines/range, applies damage,
  structures, chests, traps, statues, flame/explode/close-combat/fall handlers at `handlers.py:816-841`).
- Echo/net: `C_SYS_BATTLE_ECHO` (`handlers.py:62-68`) replies immediately (direct) `S_SYS_BATTLE_ECHO {'timestamp',
  'svr_ts', 'svr_ms', 'echo_id'}`; `noter_reseau` (`handlers.py:70-95`) stores client-measured `net_srtt`/`net_drtt`
  (0<srtt<5000; 0<=drtt<5000) into `p.net` and broadcasts `S_FIGHT_PLAYER_UPDATE` with `avatar_basic = combat.net_info
  = {'net_srtt','net_drtt','net_flag':3}` to everyone + bots seen by p, only if changed by ≥`NET_ECART=5` ms.
- Oracle reply: `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (`handlers.py:97-100`) → `sess.on_oracle_reply(data)` resolves
  pending future (`session.py:194-200`).
- `C_FIGHT_CLIENT_LOG_INFO` (`handlers.py:469-525`): telemetry/sentinel channel via `fps`/`ping` arrays (signals
  for frost blade `lame`, BT weapons, revive, unit re-creation "renvoi", guard logs).
- `C_FIGHT_QUIT` (`handlers.py:767-783`): described in §2.4/§7.
- Inventory (`handlers.py:648-733`): `PICK_SCENE_ITEM`, `SWAP_EQUIP`, `DEL_BAG_ITEM`, `SET_USING_WEAPON(_SLOT)`,
  `START/FINISH/CANCEL_RELOAD`, `USE_ITEM`, `CANCEL_MEDICINE`; messages in §8.
- Build (`handlers.py:735-765`): `CREATE_STRUCT`, `BUILD_SKILL_LEVEL_UP`, `DESTROY_STRUCT`, `RESET_STRUCT`.
- Traps/mechanisms/dances/teams/garrison/revive: `handlers.py:328-646`.

### 4.4 Oracle (client-side raycast RPC, `bataille/session.py:156-192`)

Server never raycasts terrain itself for dynamic heights/LOS; it asks a player's game:
- `_oracle(kind, flat, timeout=3.0)`: seq++, ack `'bt_%s:%d' % (kind, seq)`, future in `sess.oracle_wait`, sends
  `S_FIGHT_QUERY_POINT_LIST_HEIGHT {'heights': flat, 'ack': ack}`; returns `data['points']` or None on timeout.
  Types: `'h'` = ground heights (x,z pairs), `'v'` = line of sight (two 3D points per segment).
- `ground_heights(points [(x,z)])`: chunks of 1500 points → `[(pos_x, int(pos_z))]` interpreted as `(y, ok)`;
  failure → `(0.0, 0)`.
- `lines_of_sight(segments)`: flat list, timeout 1.0 s → `[pos_x > 0.5]`.
- `Bataille.pilote()` = `self.session` (host) (`partie.py:255-258`); `jeu_pres_de(f)` uses f's own session if >1
  humans (`partie.py:266-274`). `_flush_oracle` batches `_ground_pending`/`_los_pending` unit ids and spawns
  `_do_ground`/`_do_los` tasks (`partie.py:1175-1229`): ground sets `f.pos[1]=y+0.5, ai.ground_ok=True`; LOS sets
  `f.ai.los`. Dynamic callers: loot, airdrops, bot landing (`ai/directeur.py` oracles, `bots.py` for visible
  falls), `rappel`, etc.

### 4.5 Server-authoritative state & `player_init`

`Fighter` (`bataille/monde.py:44-162`) is the authoritative entity: identity (`unit_id,name,uid,gender,cid,is_bot,
role,contexte`), kinematics (`pos,dir,vitesse,pos_prec,trace` deque 48,`etat_move{move_state,pose,action_state}`,
`in_plane,in_air,etat_parachute,saut_a,suit_saut,...`), vitals (`hp,max_hp,shield,max_shield,live_state`),
inventory (`equips{slot:Equip}`, `bag{item_id:Stack}`, `using_slot=100`, `trapbag`, `compose`, `buffs`,
`ghillie`), stats (`kills,damage,builds,build_skill_level,materials_gained,move_dist,tirs_touches,tirs_tete,
elims_tete,degats_constructions,kills...`), session (`sess,net,horloge,ts_client,sync_sn,sn_recu,sn_relaye,
sn_decalage,recadrage,vitesse_ref,aoi,consume,regen`), teams (`equipe,membre,compte,uid_jeu,repere,secouru_par,
secours_fin,secourt,releves,...`), bot `ai` (`cerveau.Mind`), quest/classement (`suivi`, `classe`, `rank`,
`gains_equipe`). `Equip(unit_id,item_id,slot,bullet_num,capacity,appearance,amount)`, `Stack(unit_id,item_id,
amount)` (`monde.py:11-34`); tool slot 100, 5 slots 101-105 (`objets.py:16-18`).

**`player_init(f, first_init=0, autres=True)`** (`partie.py:536-574`) returns:
```
{unit_id,
 move_info: {pos_x,pos_y,pos_z, pos_ts_sec/ms (now, or time.time()-f.horloge-0.5 for other humans),
             move_dir:f.dir%360, move_v:0, move_v_inc:1, pitch_angle:0,
             surface-only extras if autres:
               in_plane: parachute_state=6
               in_air:   parachute_state=f.etat_parachute or 1, parachute_type=1, free_drop_state=1
               else:     parachute_state=0
             bot: sync_sn=f.sync_sn+1},
 avatar_basic: {live_state, hp, max_hp, strength:0, move_state:1, jump_state:0, pose:1 (or f.pose if 1/2),
                is_prot:0, shield, max_shield, veh_unit_id:0, veh_seat_no:255, ghilliesuit, gender, cid,
                appearance, using_weapon_unit_id,
                show_pet (humans), player_state (13 on ground START; 11 in plane; 12 in air),
                build_skill_level, net_srtt, net_drtt, net_flag:3,
                bot extras: move_syn_src:2, move_sync_sn},
 avatar_equip_set: [Equip.info()...],
 is_robot: 0/1, first_init: 0/1}
```
`S_FIGHT_PLAYER_UPDATE` uses the same `move_info`/`avatar_basic` sub-dicts, usually partial (`move_info` with
position or air/parachute fields; `avatar_basic` with hp/shield/live_state via `update_vitals`, §`partie.py:327-341`,
or weapon/jump/buff fields). `update_vitals` sends `{hp,shield,max_hp,max_shield,live_state}+extra` to human p's
viewers (`push_joueur`) or to bot viewers (`ia.push_bot`), and always calls `equipes_jeu.vitals(f)` for team HUD.
`S_FIGHT_UNIT_DESTROY {'unit_id'}` removes an entity from clients (death despawn after `DESPAWN_DELAY=6 s` for bots
`combat.py:30,367-372`; visibility exit; landed recreate; pickups; traps).

---

## 5. AOI / streaming

There are **three distinct mechanisms**; only bot display + human `Vues` are distance-filtered per viewer.
Items/chests/structures/traps/decor/largages are broadcast globally (or sent to the joining/concerned player), with
no per-viewer distance cull. The `S_FIGHT_AOI_*` names refer to the client's "area of interest" entity add/update
messages, not a server-side spatial filter.

### 5.1 Construction region AOI (`S_FIGHT_UPDATE_AOI_GRID_IDS`, `partie.py:606-626`)

- Construction cell = `50 x 35 x 50 u` (`construction.GN_W=50, GN_H=35`, `construction.py:18`); one region = `7 x 7`
  construction cells = **350 x 350 u**. Region/grid id encoding (32-bit):
  `(ix // 7 + 10000) << 16 | (iz // 7 + 10000)` (`construction.py:30-31`, used by
  `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW` at `construction.py:388`, and for `S_FIGHT_INFORM_RELATED_DESTROY` at
  `partie.py:1278-1284`; decor region id identical at `decor.py:24-27`).
- Per human, `_grid_ids(f)` computes centre cell `rx=int(pos[0]//350)`, `rz=int(pos[2]//350)` and returns the
  **17x17 = 289** ids for `dx,dz in -8..8`: `(rx+dx+10000) << 16 | (rz+dz+10000)` (i.e. ±2800 u square around the
  player). Verified in dis (`partie.dis` lines 5070-5172).
- `push_aoi(f)` at join: `ids=sorted(...)`; `f.aoi=set(ids)`; pushes `S_FIGHT_UPDATE_AOI_GRID_IDS {'leave_grid_ids':
  [], 'enter_grid_ids': ids, 'need_update_count':[0]*len(ids)}` **to f only** (`a=f`).
- `update_aoi(f)` once per second (in the per-second tick, for every human not `in_plane`): `want =
  _grid_ids(f.regarde if not f.alive and f.regarde else f)`; `enter = sorted(want - f.aoi)`; if nonempty:
  `f.aoi |= want` and push `S_FIGHT_UPDATE_AOI_GRID_IDS {'leave_grid_ids': [], 'enter_grid_ids': enter,
  'need_update_count':[0]*len(enter)}` to f. **Add-only** (`leave_grid_ids` always empty; `f.aoi` grows monotonically
  for the session). Purpose: the client must know these regions to validate/apply structure hits and damage.
- `S_FIGHT_INFORM_RELATED_DESTROY` is broadcast: structures grouped by region id (`partie.py:1278-1284`):
  `{'struct_unit_infos': [{'grid_id', 'ids', 'view_grid_ids': []}...], 'scene_model_infos': [], 'appearance': 0}`;
  decor destroyed grouped by `region_id(x,z)` (`decor.py:65-78`):
  `{'struct_unit_infos': [], 'scene_model_infos': [{'grid_id', 'ids', 'view_grid_ids': ['']*len(ids)}], ...}` in
  batches of 50. `S_FIGHT_INFORM_DT_UNIT_DAMAGE` carries `grid_id` (350 u region) and `view_grid_id`
  (`'ix,iy,iz'` of 50x35x50 cell, `decor.py:29-32, 60`).

### 5.2 Human-to-human visibility `Vues` (`bataille/vues.py`)

- Disabled unless at least `SEUIL = 12` humans (`BT_VUES_SEUIL`, `vues.py:18`) in the battle; activated at
  decollage (`start_match` → `vues.activer()`, `partie.py:646`, `vues.py:41-50`). In local solo/duo and small
  online games, all relays go to all sessions.
- Radius `r = max(1, BATTLE_BOT_VIEW_DISTANCE=300) * 10 = 3000 u` (`vues.py:25-28`); hysteresis with existing
  viewer set `r * MARGE (1.15) = 3450 u`; `MAJ_S=0.25 s`; `COMBAT_S=10.0 s`; shot proximity `TIR_PORTEE=12000 u`,
  `TIR_COTE=250 u` perpendicular.
- State: `b.vues.chez[viewer_unit_id] = set(visible_human_unit_ids)`; `combats[(a,b)] = time_of_last_shot/contact`.
- `_voulu(h,o,r,now)` (does h see o?): returns `None` (no change) if o not `en_jeu` or o.in_plane/in_air or
  h.in_plane; else True if teammates (`coequipiers`), or `h.regarde is o` (spectator), or combat pair within
  10 s, or horizontal distance `< r*(1.15 if o already visible else 1)`. Pairs marked by `vues.tir` (shot line
  within 250 u of another human, < 12000 u) and `vues.contact` (caller: `combat.apply_damage`).
- `vues.tic()` every 0.25 s: for each human viewer, for each other human, transition false→true sends
  `S_FIGHT_PLAYER_INIT player_init(o)` to h (`a=h`); true→false sends `S_FIGHT_UNIT_DESTROY {'unit_id'}`
  (`vues.py:118-143`). Landing (`vues.recreer(p)`, `:160-179`): for each viewer, destroy old visual if visible,
  recompute `_voulu`, send player_init if visible.
- Routing tie-ins (`partie.py:194-218`):
  - `push(..., zone=True, sauf=p)`: relay of p's actions → only `vues.sessions(p, soi=False)` (viewers of p).
  - `push_joueur(name,data,f)`: message about human f (hp/equip/parachute) → `vues.sessions(f, soi=True)` (f +
    viewers).
  - `attack/damage` marks combat pair so the victim stays spawned for 10 s.
- In solo (`vues.actif=False`) `push_joueur` and `zone` paths fall back to broadcast to all sessions (minus `sauf`).

### 5.3 Bot display streaming (`bataille/ia/directeur.py`)

- `view_radius()` = `BATTLE_BOT_VIEW_DISTANCE * 10` = **3000 u** (300 m; fallback 500 in code if config missing);
  `view_max()` = `BATTLE_BOT_VIEW_MAX` = **24** per camera (0 = unlimited; fallback 24). Endgame mode overrides radius
  to 0 (show all) (`directeur.py:110-124, 775-776`).
- Focal points `foyers()` (`directeur.py:152-167`): every human's `pos` if alive, else `h.regarde.pos` (spectator
  target). `dist_to_player(f)` = min horizontal distance to a focal point, cached per tick.
- `update_visibility(now)` every `VIS_EVERY=0.2 s` (`directeur.py:765-819`). Candidates: alive bots with
  `en_jeu`, `ai.landed`, not (`y_uncertain` and already spawned). Forced priority `0` (always visible) if bot is
  in `engaged` (targeting a human), has `shot_player_at` < `SHOT_KEEP=6.0 s`, is in `spectateur.regardes`
  (being watched by a dead human), or is `ai.equipe_joueurs` (bot teammate of a human); else priority `1` sorted by
  distance to nearest camera. For each camera: existing visible bots are kept up to `r*HIDE_FACTOR (1.15)=3450 u`
  and cap `cap + 2`; new bots only within `r` and cap `cap`. After selection: spawned & not kept → `hide(f)`
  (`S_FIGHT_UNIT_DESTROY {'unit_id'}`); unspawned & kept → at most `SPAWN_PER_STEP=2` per pass → `spawn(f)`
  (sets `ai.spawned=True`, `vus`, `affiche_chez`, `affiche_a`, resets send state, sends `S_FIGHT_PLAYER_INIT
  player_init(f)` to all humans or just h). With ≥2 humans, `_visibilite_par_joueur` (`:821-853`) computes per
  viewer; `push_bot(f,name,data)` (`:741-758`) sends bot messages only to `ai.vus` viewers (broadcast if <2 humans).
- Bots keep simulating when not displayed; only client-visible state is streamed. `S_FIGHT_UNIT_DESTROY`
  therefore means "left view / removed", not necessarily dead.
- Update cadence (`directeur.py:27-50, 1082-1154`): `TIER_DIST=(3500, 9000)` u; `SEND=(0.1, 0.35, 1.5)` s per
  tier 0/1/2; `SEND_PROCHE=0.05 s` (20 Hz) if near camera (<600 u) or in combat with a human within 1500 u;
  `THINK=(0.25, 0.6, 1.5)` s; tier-2 bots move/update only every 10th tick (`tick_no % 10 == unit_id % 10`) with
  `step = dt*10`; `PAS_CACHES=2` halves tier-1 movement steps while hidden in air. `send_state` (`:855-874`)
  increments `f.sync_sn` and emits `S_FIGHT_PLAYER_UPDATE {'unit_id', 'move_info': {pos_x, pos_y(display-smoothed),
  pos_z, pos_ts_sec/ms (battle.started + now), move_dir, move_v, move_v_inc:1, pitch_angle:0, sync_sn},
  'avatar_basic': {move_state 1/2, move_sync_sn, pose, jump_state?}}`; suppresses sends while "immobile"
  (`IMMOBILE_GARDE=1.0 s`, thresholds `0.05 u/0.5°/3 u/s`).
- Airborne bots (`bots.py:274-462`): `tick_air` decides jumps at `ai.jump_at`; visible fall only if the plane
  position is within `AIR_VIEW=6000 u` of a human focal point and `_room_to_show` (spawned count < cap):
  `_start_air` sends `S_FIGHT_PLAYER_INIT` with `player_state:12`, air fields, `using_weapon_unit_id:0`;
  `_tick_visible_air` advances server-side fall physics (free-fall speed `330 u/s`, parachute `75 u/s`,
  open at ground+1000, dive `360 u/s`, horizontal 325/200 u/s), sends `S_FIGHT_PLAYER_UPDATE` every
  `AIR_SEND=0.2 s` (parachute_state 1 free fall, 2 chute, 4 near ground, 5 landed), then a final update with
  `player_state:13`, `parachute_state:0`, weapon id, after `ATTERRISSAGE_ARME=0.6 s`; invisible bots simply land at
  `land_at` via oracle height query and `land_now` → `spawn_if_near` asks visibility pass to consider it.
- Server-side bot spatial grid: `CELL=1000 u`, rebuilt every `Directeur.tick` (`directeur.py:42, 226-239`).

### 5.4 World entities (no distance AoI)

- Scene items: `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST {'item_list':[...150/call]}` broadcast on creation
  (`objets.announce_items`, `objets.py:251-258`), or to one entrant (`a=p`). `SceneItem.info(src, fly)`:
  `unit_id,item_id,amount,pos_x,pos_y,pos_z,lay_dir,bullet_num,appearance` (+`extra:{from_x/y/z,from_time:0.0 or
  5.0}` when thrown/burst) (`monde.py:238-245`). Ordered server-side in `ObjetsAuSol` 500 u cells (`monde.py:165-224`)
  for bot pickup queries. Removal on full pickup: `S_FIGHT_UNIT_DESTROY`; partial: `S_FIGHT_SCENE_ITEM_UPDATE
  {'unit_id','update':{'amount':-taken}}` (`objets.py:495-498`).
- Chests: `S_FIGHT_AOI_ADD_TREASURE_LIST {'treasure_list':[...100/call]}` (`partie.py:817-820`);
  `S_FIGHT_AOI_UPDATE_TREASURE` on hit/open/land/airdrop; `chest_info`: unit_id,item_id (4000 normal / 4001 noel),
  pos, lay_dir, hp,is_airdrop:0,landed:1, landed_pass:0, hit_appearance:0, disappear_time:0,
  start_countdown_time:0, force_destroy:0, use_state:0, create_time:0.0 (`partie.py:814-815`). Open by interaction
  (`C_FIGHT_START_OPEN_TREASURE` ignored as ack; `C_FIGHT_OPEN_TREASURE` does the hit) or 2 weapon hits.
- Traps/teddies/statues: `S_FIGHT_AOI_ADD_TRAP`/`S_FIGHT_UPDATE_TRAP`/`S_FIGHT_AOI_INIT_STATUE`/`...UPDATE_STATUE`
  broadcast (`pieges.py:103-116`, `mecanismes.py:236`), plus per-player trapbag messages.
- Structures: `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW` (has `grid_id`, full piece state, `start_hp`,
  `start_increase_time` ms, `max_hp`, etc.; broadcast `a=None` or `a=f`/`sauf=sauf`, ignored by clients that
  already know unit_id), `S_FIGHT_INFORM_STRUCT_DAMAGE`, `S_FIGHT_RESET_STRUCT`, `S_FIGHT_INFORM_RELATED_DESTROY`.
- Airdrops: `S_FIGHT_AIRDROP_LAUNCH`, `S_FIGHT_ADD_AIRDROP_TIP`, `S_FIGHT_AOI_UPDATE_TREASURE` (`is_airdrop:1`,
  `landed:0/1`), `S_FIGHT_SYNC_AIRDROP_POS`, `S_FIGHT_DEL_AIRDROP_TIP`, `S_FIGHT_BURST_ITEMS`, `S_FIGHT_UNIT_DESTROY`.
- Airdrop/trap/chest/teddy/world messages are broadcast by default (`battle.push(...)` with no `a`/`sauf`), so with
  100 online players the server relies on the client's own scene streaming and on Vues for player state; only
  bots and (≥12 humans) human state are culled per viewer.

---

## 6. Disconnects, reconnects, and per-fighter session mapping

### 6.1 Local `Bataille` (host + invited friends)

- `BattleSession.on_close` (`bataille/session.py:71-81`, verified): cancels `frame_task`, resolves every pending
  oracle future with None, then:
  - if `self.battle.session is self` (host): `battle.on_disconnect()`;
  - else: `battle.depart_humain(self)`.
- `Bataille.on_disconnect()` (`partie.py:492-504`): log; if showdown mode → `call_later(30.0,
  _showdown_sans_joueur)` which abandons and sets over=True + pops PENDING if still no open host session. For
  normal local battles: **nothing removed**, `PENDING[login_key]` stays, no tick runs while host session is gone
  (frame loop cancelled). The client can reconnect with `C_FIGHT_REQ_RELOGIN`/`C_FIGHT_REQ_LOGIN` + same
  `login_key`; `fight_login` → `PENDING.get(key)` → `battle.join(sess, relogin=True)`:
  `self.session=sess`, `joined` stays True, `create_player` not re-run, `p.sess=sess`, `sess.fighter=p`,
  `accueillir(relogin=True, first=False)`:
  - `S_FIGHT_JOIN_FIGHT.is_relogin = 1` (only when handler was `C_FIGHT_REQ_RELOGIN`, which sets
    `sess.relogin_client=True`; plain `C_FIGHT_REQ_LOGIN` keeps 0 though the same battle continues),
  - full state resync (`S_FIGHT_STATE_INFO`, `S_FIGHT_PLAYER_INIT` with `first_init=1`, bag, counts, AOI, all
    items/chests/traps/decor/structures via `relogin` branch, existing bots/humans),
  - `reapparaitre_chez_les_autres(p)` recreates p on other humans' clients (destroy+init, or `vues.recreer`),
  - `lame.envoyer_charges` if any,
  - `sess.start_frames()` restarts the 20 Hz loop (and hence `battle.tick`).
- `Bataille.depart_humain(sess)` (`partie.py:481-490`): for non-host fighter (`sess.fighter` is not host):
  `f.sess=None`; logs "quitte la partie"; if duel → `duel.forfait(f)`. For BR the fighter object stays in
  `fighters`/`_humains` (not removed, no death) and can come back via its invite ticket; `join_invite` reuses
  `invites_f[cle]` (`relogin=not nouveau`).
- Invite reconnect: `join_invite` closes any old open session of the same fighter (`f.sess.closed=True`) then
  attaches the new one, runs `accueillir(relogin=True, invite=True)` (resync + `reapparaitre_chez_les_autres` +
  structure resend); no `S_FIGHT_PLAYER_INIT` broadcast to others in that case (only when `nouveau`).
- `C_FIGHT_QUIT` host: `b.abandon()` (counts elimination if stage START; none on island) + `b.over=True` +
  `PENDING.pop(login_key)` + `sess.closed=True`. Invite quit: `depart_humain` + `sess.closed=True`. Invites'
  `main` session continues because host `battle.session` is the host's.
- `Bataille.sessions()` (`partie.py:237-247`) returns only open connections: host's `self.session` first, then
  each `f.sess` in `_humains` if not None/closed/not the host. `session_de(f)` returns the open session for f
  (`f.sess` or `self.session` if f is `player`), else None. `humains()` returns `_humains` (host at index 0,
  invites appended). If host quits/abandons in a local invitation battle, `over=True` stops ticks; no host
  migration in base `Bataille` (online `ClassiqueEnLigne._retirer` promotes another human, §7).

### 6.2 Online dedicated variants (`PartieDediee`, `ClassiqueEnLigne`, `ShowdownEnLigne`, `DuelEnLigne`)

`PartieDediee` (`bataille/en_ligne.py:74-253`) is a mixin for battles created by remote game-server processes:
`dedie=True`, `boucle_propre=True`; own loop `_boucle` (reconstructed from dis; see §1.1):
```
horloge=time.perf_counter; suivant=dernier=horloge(); pas=0
try:
  while not self.over:
    suivant += FRAME_DT / ENVOIS_PAR_TOUR          # 0.05/3 = 16.67 ms sub-step
    attente = suivant - horloge()
    if attente < -0.25: suivant, attente = horloge(), 0.0
    await asyncio.sleep(max(0.0, attente))
    pas = (pas+1) % ENVOIS_PAR_TOUR
    if pas:                                        # 2 of 3 sub-steps
      for s in self.sessions():
        if s.queue and not s.closed:
          try: s.flush_frame()
          except Exception: log...
          self._surveiller_envoi(s)
    maintenant = horloge(); ecart, dernier = maintenant - dernier, maintenant
    if not self.over:
      try:
        self.surveiller()                          # subclass hook (absences, countdown extension)
        self.tick(min(0.2, ecart))
      except Exception: log...
    for s in [s for s in self.sessions() if not s.closed]:
      try: s.perf.frame(ecart, horloge()-maintenant, *s.flush_frame())
      except Exception: log...
      self._surveiller_envoi(s)
    if self.over:
      if self.fini_a is None: self.fini_a = time.time()
      elif time.time()-self.fini_a > GARDER_FINIE_S: break      # 60 s
    elif self.hote_arrive is None and time.time()-self.cree_a > ATTENTE_PERSONNE:  # 90 s
      log...; self.personne_venu(); self.over = True
except asyncio.CancelledError:
  pass
self.oublier()
```
- Constants: `ATTENTE_ADVERSAIRE=25.0`, `ATTENTE_AMI=60.0`, `ATTENTE_PERSONNE=90.0`, `RETOUR_S=15.0` (duel),
`GARDER_FINIE_S=60.0`, `RESULTAT_S=3600.0`, `FRAME_DT=0.05`, `ENVOIS_PAR_TOUR=3`, `SATURE_OCTETS=1048576`,
`SATURE_S=10.0` (`en_ligne.py:24-39`).
- `_surveiller_envoi(s)`: if writer transport buffered >1 MiB for >10 s, logs and `s.closed=True;
  transport.abort()` — a stuck client is dropped.
- `oublier()` (`en_ligne.py:154-169`): pop each ticket from `PENDING` if it maps to self, `PARTIES.pop(fight_id)`,
  call `APRES_OUBLI(list(self.joueurs))` if set, mark all sessions closed & close writers.
- `pilote()` returns first non-closed session (`en_ligne.py:171-176`), so oracle works after host loss.
- `ClassiqueEnLigne` (`classique_en_ligne.py:39-430`): 100-player BR online (Solo/Duo/Escouade), `PLACES=100`,
  `TAILLE={1:1,2:2,3:4}`, `RETOUR_S=150.0`, `RETARDATAIRES_S=60.0`, `CLASSEMENT_ATTENTE_S=8.0`,
  `multi_humains=True`; `Equipes` created for team_mode>1 and `rappel.creer(self)`; `connexion` (`:129-165`):
  first ticket → host (sets `role`, `started=time.time()`, `_perf0=perf_counter()`), same ticket → reconnect
  (`join(sess, relogin=True)`), other → refused after decollage unless already in `invites_f`
  (`_annuler(cle,'decolle')`); `depart_humain` (`:234-246`): `quitte` → `_quitter(f)` (island: cancel ticket +
  remove from battle, `_retirer` promotes another human to host or `over=True`; after decollage: eliminated at
  current rank, loot drop, `S_FIGHT_UNIT_DESTROY`, counts, results); otherwise records `_absents[uid]=time.time()`,
  teams notified `DECONNECTE`; `surveiller` (`:308-337`): extends `start_at` by +5 s up to 60 s while `elapsed >
  start_at-3` and at least one arrived non-cancelled ticket (rebroadcasts `S_FIGHT_WAIT_BEFORE_START`); absent >150 s
  → `_quitter(f)`; at decollage any ticket never connected → `_annuler(cle,'decolle')`; if all humans `sorti` and no
  open sessions → `over=True`. `ajouter(j)` (`:179-196`) lets a late friend join an incomplete team on the island,
  replacing the fill bot. Results per ticket stored in `RESULTATS[cle]` (`en_ligne.py:423-447`) for the local
  lobby to fetch via HTTP (`jeu_en_ligne.py:536-568`).
- `SansConstructionEnLigne` (`sans_construction.py:64-98`) extends ClassiqueEnLigne, sends msgpack signal
  `S_FIGHT_WIZ_CMD_RESP {'bt_sans_construction':{'actif':1}}` on join.
- `ShowdownEnLigne` (`showdown_en_ligne.py:28-...`) similar with 99 tournament adversaries and score messages.
- `DuelEnLigne` (`en_ligne.py:256-460`): 1v1 without lobby/plane (`duel=True`); two ticket keys in `PENDING`;
  first connecting ticket becomes host (`hote_arrive`, `_perf0`), second invite; `RETOUR_S=15 s` absent → forfait,
  private friend absent 60 s → cancel duel, public opponent absent 25 s → `duel.creer_adversaire()` bot; results
  `RESULTATS[cle]` with gold/exp/rank fields (`noter`, `:409-432`); end screen `_ecran_de_fin` (`:448-460` verified
  in dis) sends `S_FIGHT_OVER` and, on win, `S_FIGHT_END`.
- `EndGameEnLigne`/`ShowdownEndGame` (`endgame.py:504, 609`) extend ClassiqueEnLigne/ShowdownEnLigne (3 lives
  recharge, initial free-fall drop without plane via overridden `start_match`, custom `CercleEndGame`), not detailed
  here.

---

## 7. Routing and message inventory

### 7.1 Dispatch

- `core.HANDLERS` (`core.py:12`) is a **single global dict `name -> function`**. `@core.handler(*names)` registers
  every alias (`core.py:28-34`). Modules are imported for side effects: `handlers/__init__.py:1-14` (lobby, match,
  chat, …), `bataille/handlers.py` imported at `serveur_local.py:38`.
- `core.Session.run` reads TCP frames, then `dispatch(body)` (`core.py:137-170`):
  `name, cmd, sub, data = PROTO.decode(body, 'C')`; unknown/undecodable frames dropped (after 20 undecodable
  frames the connection is closed); `fn = HANDLERS.get(name)`; `res = fn(self, data)`; await if coroutine; errors
  logged as `erreur dans le handler`; slow handlers (>20 ms) logged at INFO. High-frequency names are listed in
  `core.QUIET` (`bataille/handlers.py:12`) to suppress DEBUG logging. `C_FIGHT*` names can be traced to `BT_TRACE`.
- Because the table is global, the battle TCP connection technically accepts any registered `C_*` name; in practice
  the battle client only sends the `C_FIGHT_*`/`C_SYS_BATTLE_ECHO`/`C_BATTLE_CHAT_MSG` names handled in
  `bataille/handlers.py` (80 names across 65 decorators, including 16 ignored no-ops at `:401-403`).
- Outgoing routing (`Bataille.push`, `partie.py:194-235`):
  - `a=<Fighter>`: only that fighter's open session (`f.sess`, or host session if f is `player`); nothing if bot
    without session. Used for private messages (bag, HUD, results, tips, private marks).
  - `zone=True, sauf=p`: if `vues.actif` and p is human → only sessions of humans that see p (`vues.sessions(p,
    soi=False)`); otherwise all open sessions except p's.
  - `sauf=p` (no zone): all open sessions except p's session.
  - default (`a=None,sauf=None`): all open sessions (`sessions()`, host first).
  - `push_joueur(name,data,f)`: if `vues.actif` and f human → `vues.sessions(f, soi=True)` (f + viewers); else
    broadcast. Used for `update_vitals`, equip/buff/jump relays tied to a human.
  - `push_sessions` encodes once with `encoder` and calls `push_brut` when the session supports it (all
    `BattleSession`s do), else `push`.

### 7.2 C_ messages handled in `bataille/handlers.py`

Grouped (line refs are handler definitions):
- **Login/exit/diag**: `C_FIGHT_REQ_RELOGIN` (30), `C_FIGHT_REQ_LOGIN` (39), `C_SYS_BATTLE_ECHO` (62),
  `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (97), `C_FIGHT_CLIENT_LOG_INFO` (469), `C_FIGHT_WIZ_CMD` (850),
  `C_FIGHT_QUIT` (767).
- **Movement/state**: `C_FIGHT_MOVE_BASIC` (222), `C_FIGHT_OP_MOVE` (243), `C_FIGHT_SYNC_JUMP_STATE` (301),
  `C_FIGHT_SYNC_TOUCH_GROUND` (307), `C_FIGHT_SYNC_STATE` (313), `C_FIGHT_ACTION` (319), `C_FIGHT_SYNC_CAMERA`
  (371), `C_FIGHT_FOLLOW_PLAYER` (379), `C_FIGHT_CHANGE_WATCH` (387), `C_FIGHT_TEAM_CHANGE_FOLLOW_MEMBER` (395).
- **Parachute**: `C_FIGHT_START_PARACHUTE` (566), `C_FIGHT_UPDATE_PARACHUTE_STATE` (573),
  `C_FIGHT_END_PARACHUTE` (579), `C_FIGHT_AUTO_PARACHUTE` (544, team follow jump → `S_FIGHT_AUTO_PARACHUTE`).
- **Dances**: `C_START_CUSTOM_DANCE` (328), `C_STOP_CUSTOM_DANCE` (335).
- **Combat**: `C_FIGHT_MSG_FIRE_TRY` (343), `C_FIGHT_MSG_FIRE_END` (350), `C_FIGHT_MSG_FIRE_START` (702),
  `C_FIGHT_FIRE_HIT` (796), `C_FIGHT_FIRE_HIT_EX` (804), `C_FIGHT_CLOSE_COMBAT_START` (364),
  `C_FIGHT_CLOSE_COMBAT_HIT` (816), `C_FIGHT_EXPLODE_HIT` (822), `C_FIGHT_FLAME_HIT` (828), `C_FIGHT_FALL_DAMAGE`
  (834), `C_FIGHT_CANCEL_RELOAD` (356), `C_FIGHT_START_RELOAD` (687), `C_FIGHT_FINISH_RELOAD` (695),
  `C_FIGHT_USE_ITEM` (716), `C_FIGHT_CANCEL_MEDICINE` (723).
- **Inventory**: `C_FIGHT_PICK_SCENE_ITEM` (648), `C_FIGHT_SWAP_EQUIP` (654), `C_FIGHT_DEL_BAG_ITEM` (662),
  `C_FIGHT_SET_USING_WEAPON` (668), `C_FIGHT_SET_USING_WEAPON_SLOT` (679), `C_FIGHT_OPEN_TREASURE` (585).
- **Building**: `C_FIGHT_CREATE_STRUCT` (735), `C_FIGHT_BUILD_SKILL_LEVEL_UP` (744), `C_FIGHT_DESTROY_STRUCT`
  (750), `C_FIGHT_RESET_STRUCT` (758).
- **Traps/mechanisms**: `C_FIGHT_BUILD_ELF_DO_COMPOSE` (591), `C_FIGHT_BUILD_ELF_CANCEL_COMPOSE` (597),
  `C_FIGHT_USE_TRAP` (603), `C_FIGHT_COLA_HIT` (609), `C_FIGHT_BREAK_RUSH` (615), `C_FIGHT_SET_TRAP` (621),
  `C_FIGHT_BOMB_SET_POS` (627), `C_FIGHT_CHAIR_ACTION` (635), `C_FIGHT_OPEN_STATUE` (642).
- **Revive/rappel**: `C_FIGHT_PICK_DEAD_BALLOON` (405), `C_FIGHT_START_REBORN_POINT` (412),
  `C_FIGHT_CANCEL_REBORN_POINT` (424).
- **Teams/chat**: `C_FIGHT_TEAM_DO_RESCURE` (532), `C_FIGHT_TEAM_CANCEL_RESCURE` (538), `C_FIGHT_MARK_SPOT` (552),
  `C_BATTLE_CHAT_MSG` (560).
- **Ignored (no-op)** (`handlers.py:401-403`, 16 names): `C_FIGHT_CSDDCK`, `C_FIGHT_SYNC_SFX_STATE`,
  `C_FIGHT_GET_RTA`, `C_FIGHT_SYNC_BUILD_STATE`, `C_FIGHT_NOTIFY_CUSTOM_BUILD_INFO`, `C_FIGHT_SWITCH_USING_TRAP_ITEM`,
  `C_FIGHT_OP_IN_SERVER_SIMULATE`, `C_FIGHT_REAL_FIRE`, `C_FIGHT_START_OPEN_TREASURE`, `C_FIGHT_CANCEL_OPEN_TREASURE`,
  `C_FIGHT_START_OPEN_STATUE`, `C_FIGHT_TEAM_RTA_INFO`, `C_FIGHT_RTA_MIC_OPEN`, `C_FIGHT_FOLLOW_ALIVE_PLAYER`,
  `C_FIGHT_INVITE_FOLLOW_PARACHUTE`, `C_FIGHT_PARACHUTE_INVITING_RES`.

### 7.3 S_ messages used during a match

**Connection/envelope/lifecycle**
- `S_SYS_BATTLE_ENCRYPT_SEED` (connect, direct), `S_FIGHT_FRAME` (every 20 Hz per session; `frame_idx`,
  `msg_list:[{msg_buf}]`), `S_SYS_BATTLE_ECHO` (direct reply), `S_FIGHT_JOIN_FIGHT` (direct), `S_FIGHT_QUIT_FIGHT`
  (direct, refused join), `S_FIGHT_STATE_INFO`, `S_FIGHT_WAIT_BEFORE_START`, `S_FIGHT_UPDATE_POISON_STATUS`,
  `S_FIGHT_UPDATE_AOI_GRID_IDS`, `S_FIGHT_QUERY_POINT_LIST_HEIGHT` (server→client oracle query),
  `S_FIGHT_GO`, `S_FIGHT_WIZ_CMD_RESP` (msgpack GM/diamond/noel/sans-construction/signals).
- **Airline/parachute**: `S_FIGHT_AIRLINE_PREPARE`, `S_FIGHT_AIRLINE_START`, `S_FIGHT_AIRLINE_UPDATE`,
  `S_FIGHT_AIRLINE_LEAVE`, `S_FIGHT_START_PARACHUTE`, `S_FIGHT_SYNC_MOUNT_PARA_POSITION`,
  `S_FIGHT_AUTO_PARACHUTE` (reply to follow-jump request, `en_ligne`? no: `equipes.py` sends it).
- **Fighter/world state**: `S_FIGHT_PLAYER_INIT`, `S_FIGHT_PLAYER_UPDATE`, `S_FIGHT_UNRELIABLE_UPDATE`,
  `S_FIGHT_UNIT_DESTROY`, `S_FIGHT_PLAYER_NUM`, `S_FIGHT_SYNC_TOUCH_GROUND`, `S_FIGHT_SYNC_STATE`, `S_FIGHT_ACTION`,
  `S_FIGHT_EVENT` (combat events/bot events), `S_FIGHT_BAG_INFO`, `S_FIGHT_ADD_BAG_ITEM`, `S_FIGHT_UPDATE_BAG_ITEM`,
  `S_FIGHT_DEL_BAG_ITEM`, `S_FIGHT_ADD_EQUIP`, `S_FIGHT_UPDATE_EQUIP`, `S_FIGHT_DEL_EQUIP`, `S_FIGHT_SWAP_EQUIP`,
  `S_FIGHT_START_RELOAD`, `S_FIGHT_CANCEL_RELOAD`, `S_USE_CONSUME`, `S_FIGHT_PICK_ITEM_RESULT`,
  `S_FIGHT_SCENE_ITEM_UPDATE`, `S_FIGHT_BURST_ITEMS`, `S_FIGHT_PLAYER_REVIVE_STATE` (rappel).
- **AOI/world entities**: `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST`, `S_FIGHT_AOI_ADD_TREASURE_LIST`,
  `S_FIGHT_AOI_UPDATE_TREASURE`, `S_FIGHT_AOI_DEL...` (not used here; pick removal uses `S_FIGHT_UNIT_DESTROY`),
  `S_FIGHT_AOI_ADD_TRAP`, `S_FIGHT_UPDATE_TRAP`, `S_FIGHT_AOI_INIT_STATUE`, `S_FIGHT_AOI_UPDATE_STATUE`,
  `S_FIGHT_AOI_DEAD_BALLOON`, `S_FIGHT_AOI_REBORN_POINT`, `S_FIGHT_STATIC_INIT_TRAP`, `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW`,
  `S_FIGHT_CREATE_STRUCT_RESULT`, `S_FIGHT_RESET_STRUCT`, `S_FIGHT_INFORM_STRUCT_DAMAGE`,
  `S_FIGHT_INFORM_RELATED_DESTROY`, `S_FIGHT_INFORM_DT_UNIT_DAMAGE`.
- **Airdrops**: `S_FIGHT_AIRDROP_LAUNCH`, `S_FIGHT_ADD_AIRDROP_TIP`, `S_FIGHT_SYNC_AIRDROP_POS`,
  `S_FIGHT_DEL_AIRDROP_TIP`.
- **Traps/elf**: `S_FIGHT_TRAPBAG_INFO`, `S_FIGHT_ADD_TRAPBAG_ITEM`, `S_FIGHT_UPDATE_TRAPBAG_ITEM`,
  `S_FIGHT_DEL_TRAPBAG_ITEM`, `S_FIGHT_CONFIRM_TRAP_USE`, `S_FIGHT_BUILD_ELF_DO_COMPOSE`/`_SUCC`/`_FAIL`,
  `S_FIGHT_UPDATE_TRAPBAG_ITEM`, `S_FIGHT_EJECT_END`, `S_FIGHT_CHANGE_SPEED_INC`.
- **Combat/elimination**: `S_MSG_SYS_DEAD` (killer/victim/dying/gun), `S_FIGHT_KILL_NOTICE` (killer-side tip),
  `S_FIGHT_HINT`, `S_FIGHT_OP_REBORN_POINT_RESULT`, `S_FIGHT_OP_REBORN_SUCC`, `S_FIGHT_PLAYER_REVIVE_STATE`,
  `S_FIGHT_SMALLMAP_REBORN_POINT`.
- **Spectator**: `S_FIGHT_PREPARE_FOLLOW_PLAYER`, `S_FIGHT_FOLLOW_PLAYER`, `S_FIGHT_FOLLOW_PLAYER_INIT`,
  `S_FIGHT_SYNC_CAMERA`.
- **Teams (online Duo/Escouade)**: `S_FIGHT_TEAM_INIT`, `S_FIGHT_TEAM_MEMBER_JOIN`, `S_FIGHT_TEAM_MEMBER_UPDATE`,
  `S_FIGHT_TEAM_QUICK_MESSAGE`, `S_FIGHT_TEAM_DO_RESCURE`, `S_FIGHT_TEAM_BEING_RESCURED`,
  `S_FIGHT_TEAM_CANCEL_RESCURE`, `S_FIGHT_TEAM_INFORM_RESULT`, `S_FIGHT_MARK_SPOT`, `S_BATTLE_CHAT_MSG`.
- **End**: `S_FIGHT_OVER`, `S_FIGHT_END`; lobby-side follow-ups from `finish`: `S_GAME_UPDATE_AVATAR_INFO` (on
  lobby session), `S_MSG_BANNER` (banner to lobby).
- **Framing rule**: everything except `S_SYS_BATTLE_ENCRYPT_SEED`, `S_FIGHT_JOIN_FIGHT`, `S_FIGHT_QUIT_FIGHT`,
  `S_SYS_BATTLE_ECHO`, `S_FIGHT_QUERY_POINT_LIST_HEIGHT` is delivered **inside** `S_FIGHT_FRAME` batches.

---

## 8. Match configuration cheat-sheet (defaults)

- `BATTLE_PREPARE_TIME=30 s` → decollage; `ISLAND_POS=(13722.47,780,-9725)`; island bot radius 360 u, up to 10,
  spawn every 0.4-1.6 s.
- Plane: y=8000, speed 600 u/s, half-line 14500 u → 48.33 s flight; updates every 2 s; `before_para=2`,
  `force_jump_time = now + dur - 8`; jump followed by free fall ~31.5 s (free-fall 330 u/s down to +1000 u,
  chute 75 u/s).
- Storm: 25.5 min total (8 phases table §3.7); damage 1/2/3/5 HP/s; shield ignored; airdrops at 1002/1004/1006.
- Loot: cells 900 u, radius 2200 u (5x5 cells), 3 items/cell, chest chance per point 0.08 (0.24/cell), chest hp
  100 (2 melee/bullet hits of 50 or one open), airdrop item 9102, 3 000 u drop at 100 u/s (30 s), open range 150 u,
  remove after 15 s.
- Bots: 99 (`BATTLE_BOTS`), view distance 300 m, max 24 displayed per camera, visibility pass 5 Hz, think
  0.25/0.6/1.5 s by distance tier 3500/9000 u, updates 10/2.86/0.67 Hz (20 Hz when close or fighting), 2 spawns
  per visibility pass, despawn unchanged bots every 0.2 s; bot view radius also reused by human `Vues` (3000 u)
  when ≥12 humans.
- Rewards (`gains`): gold = 50 + 20×kills + (win ? 200 : 0) (×2 with Or x2 card); kill_exp = 20×kills;
  rank_exp = 50 + (win ? 100 : 10), all multiplied by `(1 + min(1, bonus_exp))`; `live_exp=0` in local BR.
- Spectator: camera sync 10 Hz; switch after target death 2.5 s.

---

## 9. Open points / uncertainties

1. `Bataille.create_structures` body is missing from decompiled source (§1.1); only its result message survives.
   Construction pricing/validation details in this report come from `build_cost`/`structure_hp` and call sites, not
   from that method body.
2. `BATTLE_AIRPLANE=False` path appears non-functional as written (stage skips `start_match`/`land_without_plane`;
   bots stay in-plane without `jump_at`). Default is True; do not rely on the False mode.
3. `PartieDediee._boucle` loops at `FRAME_DT/ENVOIS_PAR_TOUR = 16.7 ms` (~60 Hz) despite its docstring saying
   "20 tours par seconde"; the disassembly is unambiguous. Frame flush happens after every sub-step plus an
   optional pre-tick flush on `pas in {1,2}` when queue non-empty.
4. Local multi-human invitation battles (`Bataille` + invites, e.g. #rejoindre / salon) do not create `equipes_jeu`
   or set `multi_humains`; `C_FIGHT_QUIT` for an invite is handled via the `sess.fighter is not b.player` branch.
   Full Duo/Escouade/teams only exist in `ClassiqueEnLigne` / `SansConstructionEnLigne` online.
5. `S_FIGHT_END` sent by `end_spectate` uses `team_mode if equipes_jeu else 1`; all other end paths hardcode
   `team_mode: 1` (team finish uses `b.team_mode`).
6. The local Classic mode requires `BT_CLASSIQUE_LOCAL=1` to bypass online matchmaking; otherwise
   `C_GAME_START_MATCH2` cancels when `jeu_en_ligne.disponible()` is false.
