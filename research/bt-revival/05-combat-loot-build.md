# BT Revival server — in-match gameplay: combat, weapons, damage, loot, inventory, building, traps, healing

Scope: `C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur` (pycdc 0.8.4 output of `C:\BT Revival\serveur\*.pyc`), config
`C:\BT Revival\serveur\config.py`, data `C:\BT Revival\serveur\data\*.json` + `data\tables\*.json`.
Paths below are relative to `serveur/` unless absolute. **Units: 1 u = 1 dm = 0.1 m.** HP/shield are plain ints; default fighter is
`hp=max_hp=100`, `shield=0, max_shield=100` (`bataille/monde.py:56-59`).

**Decompiler caveat.** pycdc lost the body of `Bataille.create_structures` (it printed only prologue + final `push`, `bataille/partie.py:1543-1551`).
The real body was reconstructed from the original bytecode (`pycdas` on `C:\BT Revival\serveur\bataille\partie.pyc`, source lines 1669-1756) — see §6.3.
`bataille/ia/construction.py` also has pycdc control-flow artifacts in `mur_traverse`/`_premiere`/`editer` (docstrings are intact and were used).
Everything else cited was read directly.

**Table loading order** (`gamedata.py:41-70`): `data/tables/<name>.json` ← `objets_cd.json[<name>]` ← `armes_bt.json[<name>]` ← `objets_noel.json[<name>]`
← `EQUILIBRAGE` (AK47 1441-1444 `shoot_anim_time=0.18`, `gamedata.py:12,55-57`); keys become `int` when possible.
`objets_cd.json` does not override any battle table; `armes_bt.json` adds `ca_info_gun` 1542/1543 (carabine), `ca_info_item` 1005 +
`ca_info_close_combat` 1005 (Lame de givre) and a private `lame_givre` tuning block. `gd.battle_item_ok(id)` excludes guns/items listed in
`data/ressources_manquantes.json` (guns: 0 missing; items: 23, incl. 1401-1403 and 2007).

---

## 1. Weapon fire pipeline (client-declared hits, server-authoritative damage)

All hit detection is done by the **client**; the server validates rate/LOS/geometry and computes damage. Bots use a separate simulated
fire path (§1.9). Handlers: `bataille/handlers.py`; damage: `bataille/combat.py`.

### 1.1 Messages

| Client → server | Handler | Server behaviour |
|---|---|---|
| `C_FIGHT_MSG_FIRE_TRY` | `handlers.py:343-348` | Interrupts dance; relays `S_FIGHT_EVENT` event_type 12 (`{unit_id}`) to others (zone). No validation. |
| `C_FIGHT_MSG_FIRE_START` | `handlers.py:702-714` | Relay event 9 (`EVENT_FIRE_START`) with raw `data`+`unit_id` to others; `vues.tir` for spectator; `objets.on_fire_start` (§1.3); `ia.on_player_fire` for bots. |
| `C_FIGHT_MSG_FIRE_END` | `handlers.py:350-354` | Relay event 10 (`{unit_id}`). |
| `C_FIGHT_REAL_FIRE` | `handlers.py:401-403` | **Ignored** (in `@handler(... ) def ignore`). |
| `C_FIGHT_FIRE_HIT` | `handlers.py:796-802` | If `hit_model_id` and `hit_part==12` → decor hit (`decor.on_hit`); else `combat.on_player_hits(b,p,[hit])`. |
| `C_FIGHT_FIRE_HIT_EX` | `handlers.py:804-814` | `data['fire_list']` (one entry per shotgun pellet): each gets `fight_stage` default from `data.get('fight_stage', 2)`; scene hits go to decor; the rest go together to `on_player_hits`. |
| `C_FIGHT_EXPLODE_HIT` | `handlers.py:822-826` | `combat.on_explode_hit` (§1.6). |
| `C_FIGHT_FLAME_HIT` | `handlers.py:828-832` | `combat.on_flame_hit` (§1.7). |
| `C_FIGHT_CLOSE_COMBAT_START` | `handlers.py:364-369` | Relay event 4 (`EVENT_CLOSE_COMBAT`, `{unit_id}`). |
| `C_FIGHT_CLOSE_COMBAT_HIT` | `handlers.py:816-820` | `combat.on_close_combat_hit` (§1.8). |
| `C_FIGHT_FALL_DAMAGE` | `handlers.py:834-841` | `combat.fall_damage(height_m)` (ignored during ejection or <2 s after; `fight_stage==1` ignored). |
| `C_FIGHT_START_RELOAD` / `C_FIGHT_FINISH_RELOAD` / `C_FIGHT_CANCEL_RELOAD` | `handlers.py:687-700, 356-362` | See §1.4. |
| `C_FIGHT_MSG_FIRE_START` is also emitted by bots as events (in `ia/tir.py`). | | |

`fight_stage == 1` hits (replay/spectating) are discarded everywhere (`on_player_hits:493,498`, `on_explode_hit:569`, `on_flame_hit:627`, `on_close_combat_hit:639`, `_hit_scene:789`).

### 1.2 Hit processing — `combat.on_player_hits(battle, p, hits)` (`combat.py:485-559`)

1. `tirs = [h for h in hits if h.get('fight_stage') != 1]`. If any, **fire-rate check** `tir_permis(battle, p, _weapon(p, tirs[0].get('equip'))[1])`; on failure the **whole message is dropped** (§1.5).
2. `_weapon(p, equip_uid)` = `equip_by_uid(p, equip_uid) or p.using_weapon()` → the item used for damage is whatever equip the client names (no check that it is a gun; see gaps §1.10).
3. For each hit (all hits of one message are validated against the structure state *before* any structure damage is applied; `lignes` caches `premiere_piece` rays, `combat.py:90-103`):
   * `uid = hit.hit_unit_id`; `target = battle.fighters.get(uid)`:
     * target is a fighter ≠ shooter: if `not target.is_bot` → `valider_touche(...)` (§1.5). Refused: increments `arretes[uid]`; if a structure blocked, queues structure damage. **Bots are never LOS-checked for player hits** (`ok, st = ... if not target.is_bot else (True, None)`, `combat.py:506`). Then magnetic shields: if `battle.boucliers` and `any(start)`, `mecanismes.bouclier_entre(start, tar)` → damages shield trap (`structure_damage(item_id)`) and stops. Then accumulate `dmg += bullet_damage(item_id, part, dist)`, `n += 1`, head part wins; `dist = dist3(start, tar)` if start else 2D `p.dist(target.pos)` (unused by damage formula).
     * `uid` in `battle.structures` → queue structure hit.
     * chest → `battle.hit_chest(p, uid, item_id)` (50 dmg).
     * `uid in battle.statues` (blue bears) → `pieges.frapper_ours` with direction `tar-start`.
     * `uid in battle.traps` → `mecanismes.frapper(... structure_damage(item_id) ...)`.
4. Queued structure hits: `battle.damage_structure(p, st, structure_damage(item_id), item_id, hit)` for direct hits; for pieces that blocked a bullet, `_piece_prend` (`combat.py:132-139`) computes intersection point `construction.point_vise(st, depart, impact)` and deals `structure_damage(item_id)`.
5. Per accumulated target: `apply_damage(b, p, target, dmg, part, item_id, hit=hit, equip_uid=eq.unit_id, skin=eq.appearance)` (§1.3). Human→human hits are logged (`journal_touche:561-566`).

### 1.3 Applying damage — `combat.apply_damage` (`combat.py:259-311`)

Guards: `battle.over` or `not battle.damage_enabled()` → 0 (`damage_enabled` = `stage == STAGE_START` (after plane jump), or `duel.combat_ouvert()`, `partie.py:322-325`); target dead (not `LIVE_DYING`) → 0; `target.invincible` (env `BT_ESSAI_INVINCIBLE`) → 0; `coequipiers(attacker, target)` (same non-zero `equipe`, `monde.py:39-42`) → 0; `int(round(dmg)) <= 0` → 0.

```
to_shield = 0 if ignore_shield else min(target.shield, dmg)
target.shield -= to_shield
to_hp     = min(target.hp, dmg - to_shield)
target.hp -= to_hp
```
* Attacker stats: `attacker.damage += total`; `target.last_attacker = attacker`; `missions.degats`; if `hit_type == SHOOT (1)`: `attacker.tirs_touches += 1`, and on head `attacker.tirs_tete += 1`.
* Feedback: `S_FIGHT_PLAYER_UPDATE` via `update_vitals`; if `hit` and `equip_uid`: `S_FIGHT_EVENT` event 2 (`EVENT_SHOOT_HIT`) with start/tar/`bullet_key`/`equip`/`hit_part` — to attacker only (`a=attacker`). For human attackers: `S_FIGHT_EVENT` event 8 (`EVENT_SHOW_HIT_INFO`) with `damage_type` 1=shield then 0=hp, to attacker only.
* Bots hit → `bots.on_hit` (AI reaction).
* `target.hp <= 0`: `equipes_jeu.mettre_a_terre(...)` (Duo/Squad knockdown, `equipes.py:361-402`) or `kill(...)`.

**kill** (`combat.py:313-365`): stops heals, `LIVE_DEAD`, hp/shield 0, `regen=None`, records `killer`, `dead_reason`, `death_time`, `rank` = alive count+1 (if not respawning).
`annoncer_elimination` (`374-397`) broadcasts `S_MSG_SYS_DEAD {hurt_reason, gun_name, rebound:0, hit_part, killer, victim, dying:0, killer_uid, victim_uid, kill_distance, gun_appearance, trap_id}` (kill_distance = 2D `dist/10` m; `gun_appearance` = lobby skin only if it is killer's chosen skin for that gun and `gd.item(skin).kill_bottom` set, `combat.py:153-161`).
Killer: `kills += 1`, **sangsue**, `noel_partie.elimination`, headshot counter, missions, `series` (`S_FIGHT_HINT`: combo/kill-streak/"stopped" hints, 10 s window, not in duel, `combat.py:141-190`), `S_FIGHT_KILL_NOTICE` (reason = `gname` or `'trap'`/`'we'`, `kill_count`). Human death → `battle.finish(False)` (lose) and spectate; bot death → `drop_bot_loot` (§3.5) and body despawn after `DESPAWN_DELAY = 6 s`.

**Sangsue / lifesteal on every elimination** (`combat.py:399-428`, not in duel): `+50 HP` up to `max_hp`, overflow into `shield` up to `max_shield`; `+150` × `COMMON_MATERIAL` (7020) — or `+2` × `COMPOSE_MATERIAL` (7021) in Sans construction; and for **each distinct `bullet_type`** among the killer's equipped guns one ammo pack `AMMO_PACK[bt]` (2001:45, 2002:45, 2003:30, 2005:15, 2006:4, default 30).

### 1.4 Ammo / magazine / reload (bookkeeping only)

* `objets.on_fire_start` (`objets.py:550-560`): takes equip by `equip_unit_id` or the weapon in hand. Slot 100 (tool) → nothing. Grenade (`type==1 and sub_type==7`) → `consume_one` (amount-1 or delete equip). Any other equip: `if eq.bullet_num > 0: eq.bullet_num -= 1` — **never refuses a shot with an empty magazine**.
* `finish_reload` (`objets.py:562-582`): equip from `C_FIGHT_FINISH_RELOAD.equip_unit_id` or hand; must be a gun with `bullet_type`; `need = capacity - bullet_num`; if `single_reload_time > 0` (pump shotgun 1211-1213: 0.47 s) `need = min(need, 1)` → one shell per reload event; `have = need` if `battle.infinite_ammo` (`config.BATTLE_INFINITE_AMMO`, default False) else `bag[bullet_type].amount`; `eq.bullet_num += n`, bag decremented via `set_stack`, `S_FIGHT_UPDATE_EQUIP`. No server-side reload duration check; `C_FIGHT_START_RELOAD` only records `p.recharge_depuis = elapsed` and relays `S_FIGHT_START_RELOAD` to others.
* New guns start with a full magazine (`new_equip`, `objets.py:338-351`); picked-up ground guns keep the `bullet_num` stored on the `SceneItem` (magazine contents travel with the gun, `objets.py:482,529`).
* **Damage never checks `bullet_num` or `capacity`**: hits are applied even with 0 rounds; magazine is client-display state. `C_FIGHT_MSG_FIRE_START` decrements but nothing gates on it.

### 1.5 Validation: fire rate and hit geometry

**Fire rate token bucket — `tir_permis` (`combat.py:456-483`).** Per shooter and per `item_id`: `intervalle = shoot_anim_time * CADENCE_TOLERANCE(0.7)`; for `gun_name == 'carabine'` `intervalle = max(shoot_anim_time, reload_time) * 0.7`; `reserve = capacity + CADENCE_MARGE(3)` tokens; tokens refill `(now - t)/intervalle` capped at reserve, each accepted message spends 1. Only applies `if objets.is_gun(item_id)` (type 1, sub_type≠7, has `ca_info_gun` row). Failure → message dropped, logged at most every 10 s. Implied min intervals: m16/scar/ak47/storm/vhs 0.091 s (ak47 table forced to 0.18 → 0.126 s), tsg/sg 0.052/0.041 s, xm8 0.168 s, pump 0.84 s, ts 0.35 s, awp 1.26 s, sasr 0.35 s, carabine 1.68 s, pistol 0.1645 s, revolver 0.35 s, rocket/gl 0.35/0.56 s. No check on `C_FIGHT_CLOSE_COMBAT_HIT` except the frost blade.

**Hit validation — `valider_touche(battle, tireur, cible, depart, impact, lignes)` (`combat.py:105-130`).**

* `yeux = (pos.x, pos.y + 15, pos.z)`.
* Muzzle `depart`: if absent/zero or `dist3(depart, yeux) > TOUCHE_DEPART_MAX(40)` → replaced by `yeux`. Otherwise, if any structures: `construction.premiere_piece(yeux, depart, garde=0.5)` — a piece between eyes and declared muzzle rejects the hit (and takes damage).
* **Lag compensation** for human targets: `vue = position_vue(cible, elapsed - retard_vue(tireur, cible))` — the victim's recorded `trace` (deque, 48 samples) rewound by `retard_vue` ∈ [0, 0.5] s computed from both clients' `net_srtt/net_drtt` (`NET_DEFAUT=(20,5)`, `combat.py:41-88`). Bots use current `pos`. `corps = vue + (0, 11, 0)`.
* If `impact` present: must be within `TOUCHE_IMPACT_MAX(80)` of the lagged chest **or** the current chest, else reject; then `premiere_piece(depart, impact)` must be free (otherwise reject + damage piece).
* No structures → accept. Else `st = premiere_piece(depart, corps)`; if blocked to the chest but **not** blocked to the lagged head (`vue.y + 16`), the hit is accepted (head peeking over cover); otherwise rejected (piece takes damage).
* `premiere_piece(..., pour_bot=False)` (`ia/construction.py:960-1040`): 3D ray vs. grid pieces. For modified walls/floors/ramps the opening is tested (`marge_piece`/`marge_ouverture`/`marge_sol`/`marge_rampe`, styles 11-16, 21-28, 290-293, 31/32/41/42), `MARGE_TIR_JOUEUR=-1.0` (player-declared hits: only clearly full material blocks, unknown forms are trusted); a piece within `GARDE_CIBLE(1.5)` of the impact point is ignored (target hugging cover); `garde` = 4.0 default (1.5 vs bots), walls use `min(garde,1.0)`. Structures only — **no map terrain/decor/vehicles occlusion**.
* No weapon range check (table `fire_range` unused), no check that impact lies along the crosshair, no ammo check; the only bounds are: muzzle ≤40 u from eyes, impact ≤80 u from victim chest, rate limit, structures LOS, no friendly fire, target alive/dying, `stage == STAGE_START`.

### 1.6 Damage formulas (`combat.py:19-21, 211-231`)

* `HIT_HEAD=1, HIT_BODY=2`; `PART_MULT = {1: 2.0, 2: 1.0, 3: 0.8, 4: 0.8, 5: 0.8, 6: 0.8}` (limbs 0.8).
* **Bullet:** `dmg = (gun.max_damage or 20) * PART_MULT.get(hit_part, 1.0)`, rounded to int in `apply_damage`. **No distance falloff, no rarity/class multiplier, no shield-specific multiplier**; `dist` argument is ignored. Each shotgun pellet is a separate hit in `_EX` and is summed at full value: `ca_info_gun.bullet_num_per_shot` is 9 for `ts` (1201-1203) and 8 for `pump` (1211-1213), 1 for all other guns; for players the pellet count is whatever number of entries the client puts in `fire_list`, bots use `bullet_num_per_shot` (`ia/armes.py:32`).
* **Structure / decor hit:** `structure_damage(item_id)` = `50` for item 1011, melee 1001/1002/1003 and the frost blade (`lame.objet()`); else `int((gun.max_damage or 20) * (2 if gun.boom_range >= 40 else 1))`. No pellet multiplier (each pellet entry is handled independently).
* **Explosion:** `explode_damage(item_id, dist) = (max_damage or 100) * (1 - (1 - boom_min_damage or 0.3) * min(1, dist / (boom_range or 50)))` → linear falloff from 100 % at centre to `boom_min_damage` at `boom_range`. `on_explode_hit` forces `item_id = 1601` when missing or when the gun has no `boom_range` (so an unrecognised/grenade item with no `boom_range` uses RPG-7 stats: 110 max, range 60, min 0.3). In practice: `ag` 1801 150/60, `konghe` 50/70, `bowling` 100/50, `ice_ag` 1804 125/60 (+ freeze), `flame_ag` 50/50, `football` 150/60, `sensor` 150/70, `rocket` 110/121/134 range 60, `gl` 70/77/85 range 45, `trpg` 118/130 range 45; all `boom_min_damage = 0.3`.
* **`on_explode_hit` (`combat.py:568-624`):** centre = `explode_pos[:3]` or shooter pos; `eclats` = centre + normal*2 or 2 u toward shooter's eyes. For each `hit_unit_ids`: human target (not bot) skipped if `premiere_piece(eclats, target.pos + (0,9,0), garde=0.5, pour_bot=False)`; skipped if inside a magnetic shield sphere while blast is outside (`a_l_abri`); `dmg = explode_damage(item_id, dist3(centre, body))`; **self-damage ×0.5** (`if target is p: dmg *= 0.5`); `apply_damage(..., HIT_TYPE_EXPLODE=2, HURT_EXPLODE=11)`. `item_id == 1804` (frost grenade) and damaged target alive ≠ self → `mecanismes.geler(target, 3.0 s)` (buff 8 Frozen + `etourdi` for bots). Structures: full `structure_damage(item_id)` to every listed structure (no falloff); chests → `hit_chest`; bears → `frapper_ours`; traps → `frapper` with `hit_type=EXPLODE`; `hit_model_ids` → `decor.damage(..., structure_damage(item_id), centre, item_id)` (no materials).
* **`on_flame_hit` (`combat.py:626-636`):** `dmg = gun.max_damage or 6`; `hit_units[].unit_id` targets only (human LOS check with `valider_touche(None,None)`); `HIT_TYPE_FIRE=3`, `HURT_FIRE=13`. **No structures/chests/decor/traps handled.**
* **Fall:** `fall_damage(height_m)` = `int((height_m - 10.5) * 5)` for height > 10.5 m; `HIT_TYPE_FALL=7, HURT_FALL=7, DEAD_FALL=2`; `attacker=None`.
* **Zone:** `zone_damage(f, dmg)` → `apply_damage(None, f, dmg, ignore_shield=True, HIT_TYPE_POISON=6, HURT_ZONE=3, DEAD_POISON=1)`. Damage in `cercle.py:139` = `max(1, round(phase.hurt * config.BATTLE_ZONE_DAMAGE))`.
* **Downed (Duo/Squad) (`equipes.py:50-54,349-354,361-402,482-504`):** at 0 HP with a standing teammate → `LIVE_DYING`, hp=100, shield 0, bleed-out `SAIGNEMENT_S = (45, 30, 20)` s for 1st/2nd/3rd knockdown (`-100/bleed_s` HP/s); rescuer must stay within `SECOURS_DIST=35` for `SECOURS_S=9.5` s → revived with `SECOURS_PV=30` HP, 0 shield. Damage still applies to `LIVE_DYING` targets; kill credit falls back to `mis_a_terre_par` if no direct killer.

### 1.7 Close combat and the frost blade (`combat.py:28, 638-696`, `bataille/lame.py`)

* `MELEE = {1001: ('hoe', 35), 1002: ('sword', 30), 1003: ('d_blade', 25)}`; any other item → 20. Damage uses the `using_weapon()` (not the client-supplied uid). `HIT_TYPE_CLOSE=4`.
* `on_close_combat_hit`: human target → `valider_touche(p, target, None, None)` (LOS eyes→chest/head from current position); `dmg = MELEE[item_id]`, or for item 1005 `lame.coup(...)`; `apply_damage`; then `extra_hit_info` (msgpack `(pos, direction)`) relayed as `S_FIGHT_EVENT` event 5 (`EVENT_CLOSE_COMBAT_HIT`). Structures → `damage_structure(structure_damage(item_id))` (melee = 50); chest → `hit_chest`; bear → `frapper_ours`; trap → `frapper`; `hit_model_id` → `decor.damage(..., MELEE_DAMAGE=60, pos, item_id)` and if damaged → `decor.harvest(battle, p)` (materials, §5).
* **Lame de givre (item 1005, rarity 5, legendary-only; `armes_bt.json.lame_givre`, `lame.py`):** actual merged tuning: `degats 25`, `dash_degats 60`, `cadence 0.5 s` (× `CADENCE_TOLERANCE 0.6` = 0.3 s min between strikes), `portee 30` + `elan_portee 75` + `MARGE_COUP 45` = **150 u horizontal reach**, `rays` irrelevant; `charges 3`, `recharge 8 s` each; `dash_charge 0.35 s` required before A_DASH (`CHARGE_VALABLE 1.6 s`), dash travel window `dash_duree 0.28 + DASH_APRES 0.8 s`, hit reach `dash_distance 150 + MARGE_DASH 70 = 220 u`, each victim hit once per dash (`lame_touches` set), 60 dmg body. Signals arrive via `C_FIGHT_CLIENT_LOG_INFO` fps `[-780, action]` (`handlers.py:469-479`): A_CHARGE(4) consumes a charge (with 1.5 s grace early refill), A_DASH(1) allows free speed for `LIBRE_S 1.0 s` (speed check bypass in `handlers._trop_rapide:118`), A_ELAN(2) likewise (cadence `cadence*0.6`), A_TOUCHE(3) = dash pass-through hit. Replies `S_FIGHT_WIZ_CMD_RESP` `bt_lame` (charges/dans, charge/dash relays). Weapon replacement for old clients: 1005→1415 (`lame.REMPLACEE_PAR`).

### 1.8 Bots as shooters (`ia/tir.py`, `ia/armes.py`, `ia/construction.py`)

Bots do **not** send hit messages: `tir.fire` (`ia/tir.py:319-367`) rolls per pellet hit probability from Gaussian aim error (skill, weapon class spread, movement, spray, range), assigns headshots with probability `(0.03 + 0.12*skill)` (×0.6 beyond 900 u; ×0.5 for snipers), computes the same `bullet_damage` values (head 2.0 / body 1.0) and multiplies total by `config.BATTLE_BOT_DAMAGE` (1.0). Human targets get `d.impact_differe(...)` (damage applied after `combat.retard_affichage`); bot targets get `apply_damage` immediately. `dmg = max(1, ...)`. Bots respect weapon max ranges (`armes.RANGES`: shotgun 0-140-260, SMG 40-320-520, rifle 150-900-1400, sniper 450-2200-2800, launcher 220-750-1000, flame 0-60-90, pistol 40-300-480, tool 0-15-25), check LOS and shoot blocking structures (`fire_structure`: 90 % per pellet, `structure_damage * hits`). `BATTLE_BOT_ACCURACY 0.30` scales error (`accuracy_scale = (acc/0.3)^0.8`). Bot weapon profiles for bot-only logic: `CLASS_BY_TYPE` (`1 pistolet, 2 pompe, 3/15 mitraillette, 4/16/10/13/18 fusil, 5/9/12 precision, 6/14 explosif, 7 flammes`).

### 1.9 Validation gaps / oddities worth knowing

* **Bots are exempt from `valider_touche`** in `on_player_hits` and `on_explode_hit` → no structure cover protects bots from player-declared hits.
* **Non-gun equips bypass the fire-rate limiter** (`tir_permis` returns True if `not is_gun(item_id)`), and `bullet_damage` falls back to **20 base** when the item has no `ca_info_gun` row (e.g. holding a bandage and declaring hits: 20 body / 40 head per hit, unlimited rate).
* **No ammo/magazine/reload validation** on hits; no distance cap; no terrain/decor LOS; muzzle only needs to be within 40 u of the eyes.
* **`C_FIGHT_DESTROY_STRUCT` has no ownership/distance check** (§6.6).
* `C_FIGHT_START_OPEN_TREASURE`, `C_FIGHT_CANCEL_OPEN_TREASURE`, `C_FIGHT_START_OPEN_STATUE`, `C_FIGHT_SYNC_BUILD_STATE`, `C_FIGHT_NOTIFY_CUSTOM_BUILD_INFO`, `C_FIGHT_SWITCH_USING_TRAP_ITEM`, `C_FIGHT_OP_IN_SERVER_SIMULATE` are ignored handlers (`handlers.py:401-403`).

---

## 2. Weapon and item tables (`ca_info_gun`, `ca_info_item`)

`ca_info_gun`: 86 rows (incl. `1011` tool, `12001` sensor, `13001` uav, `920019` disturb_audio, `1801-1806` throwables, `1542/1543` carabine from `armes_bt.json`). `gun_type` → class (from `ia/armes.py:10-16` and item sub_type): 1 pistol, 2 shotgun, 3 SMG, 4 assault rifle, 5 sniper, 6 launcher, 7 flamethrower, 8 throwable/device, 9 arch, 10 gatling/uav, 11 tool, 12 dcp, 13 photon, 14 trpg, 15 pricker, 16 storm, 18 laser.

**Ammo types** (`ca_info_item` class 3, type 2/20): `2001` 9 mm (stack 300), `2002` 5.56 (240), `2003` 7.62 (240), `2005` 12-gauge (60), `2006` rockets (15); `AMMO_PACK = {2001:45, 2002:45, 2003:30, 2005:15, 2006:4}`, `MUNITIONS_FIXES = {'carabine': 16}` (`objets.py:60-61`). Ammo given with a weapon: `ammo_for(w, lots)` = `lots × randint(pack, 2*pack)` (carabine fixed 16; no `bullet_type` → nothing).

**Ground-lootable weapons** (`objets.loot_tables`, `objets.py:55-58, 111-140`; `HORS_BUTIN = {1401,1402,1403}` m16 excluded):

| Family (`gun_name`) | Class | Rarity rows: item = max_dmg / capacity (bullet type) | Notes |
|---|---|---|---|
| pistol | 1 | r2 1101=29/15, r3 1102=32/15, r4 1103=36/15 (2001) | 0.235 s |
| revolver | 1 | r1 1111=45/6, r2 1112=50/6, r3 1113=55/6 (2001) | 0.5 s |
| sp | 1 | r2 1121=29/10, r3 1122=32/10, r4 1123=36/13 (2001) | 0.35 s |
| ts (DTR shotgun) | 2 | r2 1201=10/6, r3 1202=11/6, r4 1203=13/8 (2005) | 0.5 s |
| pump (S1897) | 2 | r1 1211=16/5, r2 1212=18/5, r3 1213=20/5 (2005) | 1.2 s, single-reload 0.47 s |
| tsg (UMP9) | 3 | r2 1301=15/30, r3 1302=17/30, r4 1303=19/35 (2001) | 0.075 s |
| sg (UZI) | 3 | r1 1311=13/35, r2 1312=15/35, r3 1313=17/40 (2001) | 0.059 s |
| plasma | 3 | r3 1321=24/10, r4 1322=27/12 (2001) | SPECIAL |
| pricker (C111) | 15 | r4 1331=18/25, r5 1332=20/30 (2001) | SPECIAL |
| m16 | 4 | r1-3 1401-1403=22/25/28, cap 30 (2002) | excluded from loot (missing model) |
| scar | 4 | r1 1411=22/30, r2 1412=25/30, r3 1413=28/30, r4 1414=31/35, r5 1415=35/40 (2002) | 0.13 s |
| vhs | 4 | r2 1421=31/30, r3 1422=35/30, r4 1423=39/35 (2002) | 0.07 s |
| xm8 | 4 | r3 1431=25/20, r4 1432=28/25, r5 1433=31/30 (2002) | 0.24 s |
| ak47 | 4 | r2 1441=27/30, r3 1442=30/30, r4 1443=33/35, r5 1444=37/40 (2003) | cadence forced 0.18 s (`gamedata.EQUILIBRAGE`) |
| storm (ST40) | 16 | r3 1451=26/30, r4 1452=29/35, r5 1453=32/40 (2002) | SPECIAL |
| awp | 5 | r3 1501=100/5, r4 1502=107/8, r5 1503=115/10 (2003) | 1.8 s |
| sasr (PSG-1) | 5 | r3 1511=65/15, r4 1512=72/15 (2003) | 0.5 s |
| vss | 5 | r4 1521=42/15, r5 1522=47/20 (2001) | 0.4 s |
| **carabine** (BT) | 5 | r4 1542=90/1, r5 1543=100/1 (2003) | `armes_bt.json`: 0.6 s, reload 2.4 s; replaced 1502/1503 for pre-BT clients (`objets.ARMES_BT`) |
| rocket (RPG-7) | 6 | r3 1601=110/1, r4 1602=121/1, r5 1603=134/1 (2006) | boom 60, ×2 structure dmg |
| gl (MGL) | 6 | r3 1611=70/6, r4 1612=77/7, r5 1613=85/8 (2006) | boom 45, ×2 structure |
| trpg (F-1) | 14 | r4 1671=118/1, r5 1672=130/1 (2006) | SPECIAL, boom 45 |
| flame (M5) | 7 | r3 1621=6/120, r4 1622=7/150, r5 1623=8/180 | EXOTIC, no `bullet_type` → no reload, flame hit flow; bots never get (`TYPES_RAYON={7,12,13,18}`) |
| arch (X-1) | 9 | r4 1631=150/100, r5 1632=165/120 | EXOTIC |
| gatling (M134) | 10 | r4 1641=31/300, r5 1642=35/300 | EXOTIC |
| dcp (RG) | 12 | r4 1651=30/50, r5 1652=33/50 | EXOTIC |
| photon (P95) | 13 | r2 1661=7/300, r3 1662=8/300, r4 1663=9/300 | EXOTIC |
| laser (S-8) | 18 | r3 1681=24/300, r4 1682=27/300, r5 1683=30/300 | EXOTIC |
| ag (throwables) | 8 (type 1/7) | 1801=150/60, 1802=50/70, 1803=100/50, 1804=125/60, 1805=50/50, 1806=150/60 (max_stack 10, 1806=1) | not in weapon families; delivered by loot "grenade" and crafting |
| sensor / uav / disturb_audio | 8 / 10 / 8 | 12001=150/70 (stack 5), 13001=10/100, 920019=150/70 | not in loot families; not handled server-side |
| we (tool) 1011 | 11 | 10 dmg, capacity 999 | default pickaxe/tool item (slot 100); 1001 hoe 35, 1002 sword 30, 1003 d_blade 25 (melee), 1005 frost blade |

Loot pools built by `loot_tables()` (after `battle_item_ok` and `HORS_BUTIN`), counts: **rarity 1: 4, r2: 10, r3: 15, r4: 14, r5: 8; special 9; exotic 15**. `RARITY_WEIGHT = {1:35, 2:30, 3:22, 4:10, 5:3}`. `random_weapon(min_rarity=1)` (`objets.py:165-175`): `r=random()`; `r<0.04` → uniform special (9); `0.04≤r<0.05` → uniform exotic (15); `0.05≤r<0.05+lame.CHANCE(0.015)` → frost blade 1005 (if `lame.existe()`); else rarity drawn weighted among present rarities ≥ `min_rarity`, then uniform item in that rarity. `random_weapon_bot` retries up to 20× to avoid ray weapons.

**Other battle items** (`ca_info_item`, `item_class`): class 2 = equips (slots 101-105), class 3 = bag (material/ammo), class 5 = trap items (`item_class 5`, `type=20/200` for 20000-20020 with `trap_id` 1..22, `max_stack 5` except 20016/20020 = 1 and 20019 = 10; `7025/7035/7036/7037` trap items 23-26), class 6 = essence/cosmetics.

---

## 3. Loot, chests, ground items

### 3.1 Inventory layout (`objets.py:16-24, 334-454`)

* `SLOT_HOE = 100` (tool/pickaxe; always present, `using_slot` defaults to 100); `EQUIP_SLOTS = (101, 102, 103, 104, 105)` — **five** item slots (original slot 106 dropped). `f.equips: slot → Equip(unit_id,item_id,slot,bullet_num,capacity,appearance,amount)`; `f.bag: item_id → Stack(unit_id,item_id,amount)` for `item_class 3` (ammo, materials); `f.trapbag: item_id → Stack` for `item_class 5`; `f.compose` for crafting.
* `max_stack` from the table (`or 1`); materials 7020/7021/7023 stack 9999 (7020 shown as 9999), ammo 2001=300, 2002/2003=240, 2005=60, 2006=15, heals 4001/4003=15, 4002/4004=3, shields 4101=2, 4102=3, 4103=10, 4201=2, 4301=3, 4501=1, essence 4601=6, grenades 1801-1805=10.
* `give_stack` (`292-309`): caps at `max_stack`; refuses `COMMON_MATERIAL` (7020) when `battle.sans_construction`; sends `S_FIGHT_ADD_BAG_ITEM {unit_id, item_id, amount, durability:0, gain_amount, power:0}`. `set_stack` (`311-327`) emits `S_FIGHT_UPDATE_BAG_ITEM`/`S_FIGHT_DEL_BAG_ITEM`; `S_FIGHT_BAG_INFO` pushed on join (`partie.py:576-577`).
* `give_equip(item_id, amount, slot, bullet_num, replace, seq, appearance)` (`398-444`): stackables merge into existing same-item equips up to `max_stack`, then fill `slot` if free else `free_slot(f, seq)` (101→105, reversed if `seq==2`); if full and `replace`: `slot_a_remplacer` = requested slot → hand slot → first slot of same kind (gun vs non-gun) → 101; the replaced equip is dropped on the ground (`drop_on_ground` 8-22 u away, with its `bullet_num` and `appearance`). Weapons: full `capacity` and full `bullet_num` in `new_equip` (`338-351`), appearance = lobby skin for the gun family if valid (`partie.py:281-295`). Responses `S_FIGHT_ADD_EQUIP {player_unit_id, info, replaced_unit_id}`, `S_FIGHT_DEL_EQUIP`, `S_FIGHT_UPDATE_EQUIP`.
* `consume_one` (`368-375`): amount-1 or delete; if deleted from hand → `using_slot = 100`.
* `give_any` routes by class: bag → `give_stack`, class 5 → `pieges.donner_piege` (trapbag, capped by `max_stack`), else `give_equip`.

### 3.2 Picking up, dropping, swapping

* `C_FIGHT_PICK_SCENE_ITEM {unit_id, slot?, auto_pick?, slot_sequence?}` → `objets.pick` (`459-498`): requires item exists, `f.alive`, horizontal distance ≤ `PICK_RANGE = 1000` (100 m). Behaviour by `item_class`:
  * `4601` essence: only if `shield < max_shield`; `shield = min(max_shield, shield + 25 * amount)` (`SHIELD_PER_ESSENCE=25`), `missions.soin`, `update_vitals`, takes whole stack.
  * class 3 (bag): `give_stack`; for `COMMON_MATERIAL` → `missions.materiaux`.
  * class 2 (equip): `replace = bool(data.slot) or not data.auto_pick`; `give_equip(..., slot=data.slot or None, bullet_num=it.bullet_num if gun, replace, seq=slot_sequence or 1, appearance=it.appearance)`; `missions.ramassage`.
  * class 5: `pieges.donner_piege`.
  * Result: `S_FIGHT_PICK_ITEM_RESULT {unit_id, succ, amount, item_id, effect:0}`; partial take → `S_FIGHT_SCENE_ITEM_UPDATE {unit_id, update:{amount:-taken}}`; empty → removed, broadcast `S_FIGHT_UNIT_DESTROY {unit_id}`.
* `C_FIGHT_DEL_BAG_ITEM {unit_id, amount}` → `objets.drop` (`500-530`): `unit_id` may be a bag stack, trap stack, or equip (not slot 100). `amount<=0` = whole stack. Dropped at `around(f.pos, 8..22 u, y+1)` via `drop_on_ground` → `SceneItem` + `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST` with `extra.from_*` fly origin. Reply `S_FIGHT_DEL_BAG_ITEM_RES {result, unit_id}`.
* `C_FIGHT_SWAP_EQUIP {from_slot, to_slot}` → `objets.swap` (`532-548`): swaps slots (both in 101-105), updates `using_slot` if it pointed to either; replies `S_FIGHT_SWAP_EQUIP {from_slot, to_slot, unit_id}` (client already swapped locally; server confirms).
* `C_FIGHT_SET_USING_WEAPON {equip_unit_id}` / `C_FIGHT_SET_USING_WEAPON_SLOT {slot}` → sets `using_slot` if the equip exists; relays `S_FIGHT_PLAYER_UPDATE{avatar_basic.using_weapon_unit_id}` to others.
* Ground items: `SceneItem(unit_id, item_id, amount, pos, bullet_num, appearance, lay_dir 0..6)` (`monde.py:227-245`); `battle.items` is `ObjetsAuSol` (dict + 500 u cell grid, `monde.py:165-224`). `make_scene_items` places items around a point at radius `6+6k`, `y+1`; `burst_items` scatters at 10-30 u around source and sends `S_FIGHT_BURST_ITEMS {unit_id, items}` (or plain `AOI_ADD_SCENE_ITEM_LIST` without fly when source unknown/AOI invisible). Ground guns carry their loaded magazine (`bullet_num = capacity` when spawned).

### 3.3 Random loot rolls (`objets.py:190-228`)

`roll_lot()` weighted kinds (sum 138): **arme 38** (random_weapon + ammo_for(w) full random n..2n), **munitions 32** (uniform among 5 ammo packs × pack size), **soin 20** (70 % `(4001,5)`, 30 % `(4002,1)`), **bouclier 12** (`(4103,3)` 50 / `(4101,1)` 25 / `(4102,1)` 10 / `(4601,1)` 15), **grenade 8** (`(1801,3)` 70 / `(1804,2)` 20 / `(1805,2)` 10), **materiaux 5** (`(7020,30)`), **fabrication 9** (`(7021, randint(2,3))` 75 / `(7023,2)` 25), **piege 4** (`(20010,1)` cola 55 / `(20015,1)` chair 45). `roll_loot()` = `roll_lot()` + 50 % a second `roll_lot()`, filtered by `battle_item_ok`. `sans_materiaux()` strips 7020 from all loot lists in Sans construction.

### 3.4 World generation, buildings, chests, airdrops

* **Open-world cells** (`partie.spawn_loot_around`, `partie.py:938-1003`): triggered when a human lands / moves into an unfilled 900 u cell (`LOOT_CELL 900`, radius `LOOT_RADIUS 2200` → 5×5 cells, `LOOT_PER_CELL 3` points/cell). Ground height comes from the client oracle (`ground_heights`). Each point: if its cell has no bear yet and `rand < 0.35/3` → blue bear statue (`pieges.placer_ours`, 200 HP, 7021 drops, §5); elif no chest yet and `rand < 0.24/3` (= 0.08/point, `CHEST_CHANCE 0.24`/cell) → chest (`hp=100`, `noel` flag, `lay_dir` 0/180); else `make_scene_items(point, roll_loot())`. Failed height queries discard the cell and retry after 2 s. Skipped in duel / `sans_butin` (EndGame).
* **Buildings** (`partie.furnish_buildings 909-936`, `bataille/butin_carte.py`): for every building (from `data/points_interieurs.json`, 3 912 interior floor points, grouped by building) within 2 200 u, once per match (`loot_buildings`): `furnish(points)` picks `k = min(n, max(1, round(0.6*n)) + choice(0,1), 16)` interior floors for ground loot, `1` chest (or `2` if building has ≥10 points with 50 %, or `1` with 35 % when n<2; else 0 — chests on floors `étage ≤ 1`, offset ±14 u if on a loot spot). Loot spots get `roll_loot()`, **plus a guarantee**: each building ends with at least `2` weapons if it has ≥4 lots, else `1` (`objets.weapon_lot()` = weapon + its ammo, retried ≤10×).
* **Chest contents** (`partie.chest_loot 99-108`): 1 weapon with `min_rarity=2` (full mag) + `ammo_for(w, 2)` (two lots) + one of `(4001,5)/(4002,1)/(4101,1)/(4103,3)` + `(7020,30)`.
* **Chest opening** (`partie.py:814-855, 899-907`): every hit (`hit_chest`) removes `CHEST_HIT=50` from `CHEST_HP=100` regardless of weapon, broadcasts `S_FIGHT_AOI_UPDATE_TREASURE`; at 0: removed, `burst_items(chest_loot())` from chest position, `missions.coffre`, `diamants_coffre` (HUD counter `bt_diamants`; local PC: no big-prize draw, `gros_lot.COFFRE_CHANCE` roll for `COFFRE_DIAMANTS` credited to profile; online defers to account server), `noel_partie.coffre`. `C_FIGHT_OPEN_TREASURE {unit_id}` → for a chest: `hp = min(hp, 50)` then `hit_chest` (so one interaction removes 50 → opens a full 100 HP chest in one go? `min(100,50)=50`, then `-50` → 0 → **one interaction opens any fresh chest**); for airdrop → `largages.open_`.
* **Airdrops** (`bataille/largages.py`): `BATTLE_AIRDROPS`; at circle phases `1002/1004/1006` (if a human is dead and not `sans_butin`), crate `9102` at 600-1500 u from a random alive ground human, clamped to 80 % of next safe radius; falls 3000 u at 100 u/s (30 s) using oracle height; `S_FIGHT_AIRDROP_LAUNCH`, `S_FIGHT_ADD_AIRDROP_TIP`, `S_FIGHT_AOI_UPDATE_TREASURE(is_airdrop=1)`, `S_FIGHT_SYNC_AIRDROP_POS`. Loot: 1 rarity-5 weapon (full mag + 2 ammo lots) + 1 special-or-exotic (full mag + ammo_for(s)) + `(4101,1)`, `(4002,1)`, `(7020,60)`. Open with `C_FIGHT_OPEN_TREASURE` (landed, within `OPEN_RANGE=150`): burst loot, `S_FIGHT_DEL_AIRDROP_TIP`, removal after 15 s.

### 3.5 Bot death loot (`combat.drop_bot_loot`, `combat.py:430-450`)

Every equipped item except slot 100 (`amount`, `bullet_num` for guns), every bag stack (COMMON_MATERIAL capped at 60), fallback `(7020,20)` if empty; then equips (except tool) and bag are cleared. Up to **12** entries are burst with fly from the body (`loot[:12]`) if `battle.butin_des_elimines` (True except EndGame/Showdown-EndGame); in Sans construction 7020 is filtered out. No loot drops from human players (`drop_bot_loot` only for bots).

---

## 4. Healing, shields, consumables (`soins.py`, `ca_info_consume`)

`C_FIGHT_USE_ITEM {unit_id}` → `soins.start`. Usability (`soins.py:28-38`): `effect_type 'hp'` → `hp < max_hp * require_param[0]`; `'ac'` → `shield < max_shield * require_param[0]`; `'juice'` → always; `'ghillie'` → not already ghillie; anything else unusable. Refusal → `S_USE_CONSUME {unit_id, item_id:0, slot, who}` to f only.

On start: cancels any current consume; broadcasts `S_USE_CONSUME {unit_id: eq.unit_id, item_id, slot, who: f.unit_id}` (client runs the progress bar, no end message from client); schedules `finish` after `consume_cd` (overridable by `game_mode_consume_cd[str(game_mode)]`) + `MARGIN 0.2 s`.

`finish` (`81-116`; requires match running, f alive, equip still present): `p = effect_param`, `cap_mult = require_param[0]`.
* **hp**: `cap = int(max_hp * require_param[0])`; `hp = max(hp, min(cap, hp + int(round(p[0] * max_hp))))`.
  * `4001` bandage: `+15 %` (=15 HP), cap 100 %, cd 3.0 s (1.5 s in mode 22).
  * `4002` medkit: `+100 %` (full heal), cd 6.0 s (3 s mode 22).
  * 4003/4004/7204/7205: same params as 4001/4002 but not in any loot table.
* **ac**: `cap = int(max_shield * require_param[0])`; `shield = max(shield, min(cap, shield + int(round(p[0] * max_shield))))`.
  * `4101` shield potion: `+50` shield, cap 100 %, cd 5.0 s (2.5 s mode 22).
  * `4103` mini-shield: `+25`, cap 50 % (only usable below 50 shield), cd 2.0 s (1.0 s mode 22).
* **juice** (`4102`, `effect_param [7]`): buff 7 from `ca_info_buff` (`effect_time 25 s`, `params {hp:1, interval:1, shield:1}`): `f.regen = {until: +25 s, next: +1 s, interval 1, hp 1, shield 1}` — **+1 HP and +1 shield per second for 25 s** (`soins.tick 118-133`, ticked per human in `partie.tick`), capped at max; buff list sent to client. cd 3.0 s (1.5 s mode 22).
* **ghillie** (`4201`): `f.ghillie = 1` (`ghilliesuit` flag in vitals; cosmetic/stealth flag only), cd 5.0 s; not in loot tables.
* Other consume rows (`4301 df`, `4501/4601 container`, `920022 juice→902`, `920026 mixed_medicine`, `7024 warm_time`) are **not implemented**.
* After effect: `objets.consume_one`, `missions.soin`, `update_vitals(f, buffs/ghilliesuit)`.
* `C_FIGHT_CANCEL_MEDICINE {unit_id}` (`handlers.py:723-733`): `soins.stop` (cancels timer) + `liberer_client` → `S_USE_CONSUME item_id 0` so the client unlocks its use button. `stop` is also called by `kill`/`mettre_a_terre`; damage/movement do not cancel server-side (client-driven).
* **Essence** `4601` is a bag item, not a consume: picking it up gives **+25 shield per unit** (`objets.py:468-475`).
* Shield generator trap (18) adds +2 shield/s to allies (§7); sangsue adds up to 50 shield overflow.
* Bots' own healing is AI-driven (`ia/directeur.py` adjusts `f.shield` etc. via `S_FIGHT_ACTION` 25/26/27 mirroring consume start/cancel/finish).

---

## 5. Materials gain and destructible map decor (`decor.py`, `pieges.py` bears)

Materials: `COMMON_MATERIAL = 7020` (build material), `COMPOSE_MATERIAL = 7021` (trap-crafting material), `ICE_MATERIAL = 7023`, bear item `7022` (drop currency of statues: `BEAR_ITEM`).

* **Pickaxe/scenery flow** (`handlers._hit_scene 785-794` → `decor.on_hit 86-102`): a `C_FIGHT_FIRE_HIT`/`_EX` entry with `hit_part == 12` (`HIT_SCENE_MODEL`) and `hit_model_id != 0` is routed to decor. The client patch (`scene_model_hp`) supplies `tar_loc_x = model max_hp`, `tar_loc_y = material sound id (7001 wood / 7002 stone)`, `tar_loc_z = 777.0` marker (`known_max_hp`, `decor.py:34-38`). Without the marker, max HP = `DEFAULT_HP 250` and material = 0. Damage per hit: tool in slot 100 → `TOOL_DAMAGE 50`; else `structure_damage(item_id)`. `max_hp <= 0` = indestructible. State `battle.decor[gid] = [hp, max_hp]`; `S_FIGHT_INFORM_DT_UNIT_DAMAGE {grid_id (= (x//350+10000)<<16 | (z//350+10000)), model_id, view_grid_id: "floor(x/50),floor(y/35),floor(z/50)", max_hp (≤65535), hp, hit_info{hit_x/y/z, shock_x/y/z (unit vector start→hit), from_player_unit_id, from_equip_item_id, appearance:0}}` broadcast. At 0 HP: `S_FIGHT_INFORM_RELATED_DESTROY {struct_unit_infos: [], scene_model_infos: [{grid_id, ids, view_grid_ids}], appearance: 0}` (batches of 50); `decor_detruit[gid]=(x,z)` kept and re-sent on reconnect; AI memory/forms cleared (`construction.formes`).
  * **Materials**: only when the hit is made with the **tool in slot 100** (`on_hit` → `ok and tool`): `decor.harvest(battle, f, matiere)` → `COMMON_MATERIAL` `randint(12, 24)` (wood/default) or `randint(15, 28)` when `matiere == 7002` (stone) (`RECOLTE=(12,24)`, `RECOLTE_PIERRE=(15,28)`, `decor.py:104-112`); `give_stack` (no-op in Sans construction); `f.materials_gained += n`; `missions.materiaux(..., demontage=True, matiere)`. Shooting decor with a gun deals damage but yields nothing; a melee hit (`C_FIGHT_CLOSE_COMBAT_HIT` with `hit_model_id`) deals `MELEE_DAMAGE 60` and calls `harvest()` **without** material id → 12-24 always (`combat.py:687-696`); explosions damage decor (`structure_damage(item_id)`) without materials.
* **Blue bear statues** (`pieges.py:49, 580-635`, `mecanismes`): placed by `placer_ours` (200 HP, `lay_dir` random); weapon/tool/explosion damage `combat.structure_damage(item_id)` (or explicit dmg); every 50 HP lost → 1 `COMPOSE_MATERIAL` (7021) plus 50 % chance of a second, max 4 total (`(200-hp)//50`, =4 at death); `lacher` tracks already-dropped to avoid duplicates; drop via `burst_items`; `S_FIGHT_AOI_UPDATE_STATUE` with hit info; dead → `S_FIGHT_UNIT_DESTROY`. `C_FIGHT_OPEN_STATUE` (`ouvrir_ours`, 3 s hold, within `PORTEE 450`): drops the remaining up to 4 minus already dropped and removes the bear. Loot roll `roll_lot` never spawns bears themselves; they come from world cells (`OURS_PAR_CASE = 0.35` per 900 u cell) and `#piege` GM command.
* **Other gains**: sangsue (+150 7020 or +2 7021, §1.3); trap crafting uses 7021 (and 7023/1801 for frost grenade); `roll_lot` fabrication gives 7021×2-3 / 7023×2; chests/airdrops give 7020×30 / ×60.

---

## 6. Building, editing and destruction

### 6.1 Grid and piece types (`ia/construction.py:18-22, 30-98`)

Grid cell `50 × 35 × 50 u` (`GN_W=50, GN_H=35`); cell index `ix=int(x)//50, iy=int(y)//35, iz=int(z)//50`. Piece types (`dt_type_id`): **8001 wall** (`VW`, `dt_sub_type_id` 0 = plane z=iz·50 facing ±z spanning cell x; 1 = plane x=ix·50), **8002 floor** (`HW`, horizontal at y=iy·35), **8003 ramp** (`SL`, `sub` 0..3 = rises toward +z/+x/−z/−x). Index key = `(type, ix, iy, iz, None for floors else sub)`; region id for broadcasts = `(ix//7 + 10000)<<16 | (iz//7 + 10000)`.

**HP table `ca_info_structure_level`** (`[type, level]` → max_hp / start_hp / increase_hp per s / create_duration):

| type | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| 8001 wall | 100 / 100 / 0 (4 s) | 180 / 120 / +10 (6 s) | 280 / 160 / +15 (8 s) | 380 / 180 / +20 (10 s) | 440 / 200 / +20 (12 s) |
| 8002 floor | 80 / 80 / 0 | 150 / 90 / +10 | 250 / 130 / +15 | 350 / 150 / +20 | 400 / 160 / +20 |
| 8003 ramp | 80 / 80 / 0 | 150 / 90 / +10 | 250 / 130 / +15 | 350 / 150 / +20 | 400 / 160 / +20 |

`partie.structure_hp(type, level, plein)` (`partie.py:76-97`): lookup default `max_hp=100`. If `increase_hp <= 0 or start_hp >= max_hp` (i.e. all **level-1** pieces) the config ramp replaces the table: `start_hp = max(1, round(max_hp * BATTLE_BUILD_START_HP=0.10))`, `inc = (max_hp - start_hp) / BATTLE_BUILD_TIME(3.0)` → wall L1 10→100 at +30/s, floor/ramp L1 8→80 at +24/s, full in **3.0 s**. Levels 2-5 use the table's start_hp and +10/+15/+20/s (full in 6/8/10/12 s). `plein` (`battle.pv_pleins`, EndGame/Showdown-EndGame) → `(max_hp, max_hp, 0)`.

Runtime `Structure` (`monde.py:248-293`): `hp = min(plafond, _pv + inc*(time.time()-_t0))`; on damage the setter computes `perte = hp - valeur`, reduces **both** `_pv` and `plafond` by the loss (damage during ramp-up permanently lowers the cap), `inc=0, plafond=0` at 0. `en_construction()` = `inc>0 and hp<plafond`.

### 6.2 Cost, level

* Cost per accepted non-`is_free` piece = `partie.build_cost()` = `config.BATTLE_BUILD_COST` (default **5**; original game 10), zero if `config.BATTLE_INFINITE_MATERIALS` (False). `S_FIGHT_JOIN_FIGHT.m_consume_rate = build_cost() * 10` (50). Cost is summed over the message and deducted at the end: `set_stack(COMMON_MATERIAL, max(0, stock - cost))` — **no affordability check**: building with fewer materials than the cost simply zeroes the stack (client normally prevents it).
* Level: `niveau_construction()` = 3 in 1v1 (`duel.NIVEAU_CONSTRUCTION`) and EndGame (`niveau_impose=3`), else `max(1, min(5, f.build_skill_level))`.
* **Build skill upgrade** `C_FIGHT_BUILD_SKILL_LEVEL_UP` → `partie.ameliorer_construction` (`1517-1541`): costs from `ca_info_build_skill.level_up_cost` in `COMMON_MATERIAL`: L1→2 **100**, L2→3 **300**, L3→4 **600**, L4→5 **1800**; refused when a level is imposed (duel/EndGame) or in Sans construction (always answers `S_FIGHT_PLAYER_UPDATE{avatar_basic.build_skill_level}` so the client unblocks); on success sends `S_FIGHT_BUILD_SKILL_LEVEL_UP` + `update_vitals`. The table also lists `carry_capacity` 2000..4000, `build_cost 10`, `rapid_build_charges_max` 1/2/2/3/3, `rapid_build_charge_time 20` — **unused** by the server (capacity and rapid-build are client-side).
* Bot builders pay `construction.COST = 5` (hardcoded) and build at level `niveau_construction() or 1` (`construction.place 319-354`).

### 6.3 Creation — `Bataille.create_structures(f, data)` reconstructed from bytecode (source lines 1669-1756; pycdc stub at `partie.py:1543-1551`)

`data = {'create_infos': [info...], 'trap_item_unit_id'?, ...}`, `info = {dt_type_id, dt_sub_type_id, id_x, id_y, id_z, ticket, level?, angle, structure_style?, painting_id?, is_adjacent_to_scene?, adjacent_unit_ids?, adjacent_tickets?, is_free?}`.

```python
result = []; cost = 0
infos = data.get('create_infos', [])
sol_de_piege = bool(infos) and all(i.get('is_free') for i in infos) \
              and pieges._piege_du_sac(f, data.get('trap_item_unit_id')) is not None
if (self.sans_construction and not sol_de_piege) or (self.duel is not None and not self.duel.construction_ouverte()):
    push S_FIGHT_CREATE_STRUCT_RESULT {'result': [{'ans': 0, 'ticket': i.get('ticket')} ...]} (a=f); return
uids, garder = [], []
for info in infos:
    t, ix, iy, iz, sub = info.dt_type_id, id_x, id_y, id_z, dt_sub_type_id
    if construction.case_prise(self, t, ix, iy, iz, sub) is not None:  refus = 'case deja prise'
    else:
        autre = construction.coupe_un_corps(self, t, ix, iy, iz, sub, f, True)   # sans_coequipiers
        if autre is not None: refus = 'dans le corps de %s' % autre.name
    if refus:  (log once per (t,ix,iy,iz) per f)  result.append({'ans':0,'ticket':info['ticket']}); continue
    uid = self.units.alloc() + 16777216          # 0x1000000
    self.tickets[info['ticket']] = uid; uids.append(uid); garder.append(info)
for info, uid in zip(garder, uids):
    lvl = self.niveau_construction() or max(1, min(5, f.build_skill_level))
    if info.level != lvl: info = dict(info, level=lvl)
    max_hp, start_hp, inc = structure_hp(info['dt_type_id'], lvl, plein=self.pv_pleins)
    linked = [self.tickets[t] for t in info.get('adjacent_tickets') or [] if self.tickets.get(t) != uid]
    if linked: info = dict(info, adjacent_unit_ids=list(info.get('adjacent_unit_ids') or []) + linked)
    st = Structure(uid, info, max_hp, f.unit_id, start_hp, inc); structures[uid]=st; _dead[uid]=st
    construction.register(self, st)
    if not f.is_bot and self.ia is not None: construction.reculer_bots(self, st, combat.retard_affichage(f))
    if not info.get('is_free'): cost += build_cost()
    f.builds += 1; f.poses.append(self.elapsed)
    result.append({'ans': 1, 'ticket': ticket, 'create_info': {
        'dt_type_id', 'dt_sub_type_id', 'level': lvl, 'unit_id': uid, 'max_hp': max_hp, 'hp': max_hp,
        'id_x','id_y','id_z', 'angle', 'painting_id': info.get('painting_id',0), 'build_finish': 0,
        'start_increase_time': int(st._t0*1000), 'start_hp': int(st.hp),
        'structure_style': info.get('structure_style',0), 'player_unit_id': f.unit_id}})
push S_FIGHT_CREATE_STRUCT_RESULT {'result': result} (a=f)
poses = [r for r in result if r['ans']]
if len(self.sessions()) > 1:
    for r in poses: construction.envoyer(self, structures[r.create_info.unit_id], f)   # others get S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW
missions.constructions(self, f, len(poses))
if cost and not config.BATTLE_INFINITE_MATERIALS:
    set_stack(f, COMMON_MATERIAL, max(0, stock - cost))
```

* **Placement checks are only**: (a) grid cell not already occupied by a living structure of anyone (`case_prise` via `struct_index` key; duplicates per key tracked in `_doublons`); (b) piece volume does not intersect another living fighter's body (`coupe_corps`: radius 3.0 u, height feet+1..feet+18; walls half-thickness 1.5 u, floors/ramps 18 u high; excludes shooter and (with `sans_coequipiers=True`) teammates; skips fighters in plane/air and unspawned bots). **No distance limit to the builder, no terrain/map collision check, no support/ground validation, no height/world-bounds check, no build-time gating** (piece is solid immediately at start HP). Support (`is_adjacent_to_scene` → `on_ground`, `adjacent_unit_ids`/`adjacent_tickets`) is **taken from the client**; the server only builds its own adjacency graph for collapse checks (`register`: `struct_index`, `struct_colonnes[(ix,iz)]`, `struct_inverses`, `suspectes` if not on_ground and no grounded neighbour). `reculer_bots` shoves nearby bots out (latency-compensated, `retard_affichage`).
* Messages: `S_FIGHT_CREATE_STRUCT_RESULT` (to builder: `ans` 0/1, `ticket`, `create_info` with `hp=max_hp` and `start_hp` + `start_increase_time` so the client animates the same 10 %→100 % ramp); other sessions (and every bot piece via `construction.place`→`_send`→`envoyer`) get `S_FIGHT_CREATE_GRID_STRUCT_RIGHT_NOW {grid_id, dt_type_id, dt_sub_type_id, level, unit_id, max_hp, hp: ceil(plafond), id_x/y/z, angle, build_mode:0, painting_id, src_teammate_unit_id:0, build_finish:0, start_increase_time, start_hp, structure_style, player_unit_id}` (`construction.py:376-392`; clients ignore uids they already know). On (re)join the client gets `S_FIGHT_UPDATE_AOI_GRID_IDS` (17×17 regions of 350 u, `partie.py:606-617`); structures are not re-sent on join (only via `construction.resend_all` if called).
* Free trap-base pieces: when `sans_construction`, all pieces accepted only if every info has `is_free` and `data.trap_item_unit_id` matches a stack in the player's trapbag (stack is not consumed; cost 0).

### 6.4 Editing (`C_FIGHT_RESET_STRUCT` → `partie.edit_structure`, `partie.py:1553-1611`)

* Owner-only (`st.owner == f.unit_id`, else `S_FIGHT_RESET_STRUCT` refusal with current state to f); allowed `structure_style` per type (`EDIT_STYLES`, `partie.py:50`): wall 8001 → `{0 (full), 13, 14, 15, 16}` (diagonal half walls/triangles); floor 8002 → `{0, 21..28, 290..293}` (full, half-floors/hatches, diagonal triangles 290-293) and optional `dt_sub_type_id` 0..3 rotates (angle 0/90/180/−90); ramp 8003 → `{0, 31, 32, 41, 42}` (full or half-ramp). Invalid → refusal to f. No material cost, **HP preserved**, `st.edite_a = elapsed`, `construction.noter_modification`; broadcast `S_FIGHT_RESET_STRUCT {unit_id, structure_style, dt_sub_type_id}`.
* For floors edited to a non-triangle style (8002, `EDIT_SOL_APPUIS`): server re-reads client-declared supports: `adjacent_unit_ids` (+ `adjacent_tickets` mapped through `tickets`) plus its own wall adjacencies; updates inverse links; `on_ground = bool(data.is_adjacent_to_scene)`; removes its support from other non-wall pieces that cited it; schedules `_effondrement_apres_modif` after `EDIT_EFFONDREMENT_DELAI 0.5 s` → `destroy_structures([])` (collapse only). For other pieces (`EDIT_SUPPORT`): `st.adjacent |= client adjacent_unit_ids`, `on_ground |= client is_adjacent_to_scene`. (No support check against the map other than the client's boolean; an edited piece can be made to float only if the client lies, and collapse will drop unreferenced pieces.)

### 6.5 Damage and destruction

* `damage_structure(attacker, st, dmg, item_id, data)` (`partie.py:1242-1252`): arena pieces in duel are immune; `missions.degats_construction`; `attacker.degats_constructions += min(dmg, st.hp)`; `st.hp = max(0, st.hp - dmg)`; broadcast `S_FIGHT_INFORM_STRUCT_DAMAGE {unit_id, max_hp, hp: int(ceil(st.hp)), hit_info {hit_x/y/z = data.tar_*, shock_x/y/z: 0.0, from_player_unit_id, from_equip_item_id, appearance: 0}}`; `hp <= 0` → `destroy_structures([uid])`.
* `destroy_structures(ids)` (`1265-1284`): pops uids, runs `collapse(retirees)` (any structure with no graph path to a grounded piece, over undirected `adjacent` + `struct_inverses`, is also destroyed; local BFS for performance, global fallback; `_dead` keeps the `Structure` objects), `mecanismes.supports_detruits(gone)` (traps attached to destroyed pieces are destroyed), unregisters each from the index, triggers `reaction_casse` (bot owner schedules rebuild in 0.45-0.9 s), broadcasts `S_FIGHT_INFORM_RELATED_DESTROY {struct_unit_infos: [{grid_id: (ix//7+10000)<<16 | iz//7+10000, ids, view_grid_ids: []}], scene_model_infos: [], appearance: 0}`.
* **`C_FIGHT_DESTROY_STRUCT {unit_id}`** (`handlers.py:750-756`): calls `destroy_structures([unit_id])` directly — **no owner check, no distance, no tool/build requirement** (client "demolish" key). Duel-arena pieces only are guarded. **No materials are refunded** from destroyed or edited structures; materials only come from decor, bears, sangsue and loot.
* Cleanup `partie.ruines()` (called every `RUINES_VERIF = 3 s`, `1286-1323`): structures whose owner is dead for ≥ `RUINES_DELAI 45 s`, or bot-owned older than 60 s and > `RUINES_BOT_LOIN 1000 u` from every bot "foyer" (and not within `RUINES_LOIN 700 u` of any foyer), are removed group by group by `groupes_a_retirer` (limit `RUINES_MAX 150` per pass). EndGame additionally removes groups outside the storm (`pieces_dans_la_tempete`, `endgame.py:101-116`, margin 600 u, keep if near any living fighter within 300 u, max 300).

### 6.6 Collision / geometry: real map or client-reported?

* **Map terrain/objects: no server-side collision.** No physics/navmesh of the world is used for bullets, players or placement. The server only asks the client's oracle for ground heights (`@ground`/`C_FIGHT_QUERY_POINT_LIST_HEIGHT` from the autorun mod, `bots.directeur(...).oracle`) to place loot/chests/airdrops and bot vision floors.
* **Player-declared structures are modeled server-side** on the 50×35×50 grid (`ia/construction.py`): ray blocking (`premiere_piece` with style-dependent openings: doors style 11, windows 12, triangles 13-16, floor holes 21-26, diagonals 290-293, half-ramps 31/32/41/42), wall clipping when a human moves (`handlers._pas_refuse:167-177` → `construction.mur_traverse(p.pos, pos, sauf=p.unit_id)` only if `p.moved`; uses ~3 heights 6/11/15 u, `TRAVERSEE_BORD 0.5`; if a wall blocks, the previous position is restored, `teleport_player`, and a `recadrage` window rejects or snaps further moves), and bot movement/occupancy (all in `construction.py:430-796`).
* **Client-reported geometry that is trusted**: piece support (`is_adjacent_to_scene`, `adjacent_unit_ids`, `adjacent_tickets`), style forms of edited pieces (server does model the style openings for rays/passage), hit impacts/parts, target `hit_unit_id`, decor max HP/material (patched client fields), and all other players/chest positions (from movement/oracle).

---

## 7. Traps, throwables, mechanisms, vehicles

`mecanismes.py` implements the placed traps of `ca_info_trap`; `pieges.py` trapbag/craft/statues/cola/ejectable chairs/bears. Trap runtime record: `unit_id, trap_id, pos, up, forward, state (0 idle, 1 trigger, 2 cooldown, 3 recover), seat, hp, max_hp, builder, set_time, fixe, cd_fin, grid_id, arme_a, equipe, attach_unit_id, attach_model_id` (`pieges._creer_trap`, `mecanismes._creer`). Detection runs every `DETECTION = 0.1 s`; `A_ARMER = {1,3,4,5,9}` arm `ARMEMENT = 2.0 s` after placement. "Adversaire" = alive, not in plane, not ejecting, not builder nor same `equipe`. State changes → `S_FIGHT_UPDATE_TRAP {info}`; creations → `S_FIGHT_AOI_ADD_TRAP`; destruction → `S_FIGHT_UNIT_DESTROY`. `S_FIGHT_TRAP_DAMAGE {unit_id, hp, max_hp, hit_info}` when a placed trap takes damage; traps destroyed at hp ≤ 0 (hit by bullets via `frapper` with `structure_damage(item_id)`, by explosions, by cola charge).

| trap_id | item | name / effect (server constants) |
|---|---|---|
| 1 | 20000 | Rabbit box: ground; on enemy within radius 30 u / 25 u high (armed 2 s): triggers, 3 hits × 50 dmg every 0.5 s (first at 0.3 s) to all enemies in zone, state TRIGGER 1.6 s → CD 19 s → 1 s recover. 100 HP. |
| 2 | 20001 | (table: alternative/developer rabbit-like trap, 500 HP, 19.5 s) **not in POSABLES**, not implemented. |
| 3 | 20002 | Trampoline (floor): any player (not bot) within r=24 u, −8..18 u: launches straight up `TREMPLIN_HAUTEUR 600 u` via piloted flight (`VOLS.tremplin`: g=400, control 2, jump 11) → parachute at apex; CD 1.5 s. |
| 4 | 20003 | Bee hive (wall/ceiling): enemies inside a 5 m cube in front along `up` (depth 55 u, half-width 28 u) get chaos control (server_control 4, immobile, 3 s) + 6 hits × 10 dmg every 0.5 s (first 0.25 s); CD 19 s. |
| 5 | 20004 | Air pump (floor): enemies in square half-width 25 u, −8..25 u high: 20 dmg + launched up `POMPE_HAUTEUR 150 u` (control 3, jump 11, après 2 s); CD 19 s. |
| 6, 7 | 20005/20006 | Chariot/vehicle traps in table only (5000 HP) — **not implemented** (`POSABLES` excludes). |
| 8 | 20007 | table only — not implemented. |
| 9 | 20008 | Electric mine (ground): enemies within 30 u / 25 u: 75 dmg + stun `MINE_ETOURDI 2 s`; consumed after 1 s (not reused). |
| 10 | 20009 | Decoy doll: 1 HP, mirrors builder's gender/appearance/gun; when shot/damaged by an enemy → reveal attacker's position to builder's team every 1 s for 15 s (`S_FIGHT_TRAP_EXPOSE_POS {state, trap_unit_id, pos_x, pos_z}`; state 0 at end). |
| 11 | 20010 | Cola rocket (virtual trap item, used via `C_FIGHT_USE_TRAP`): consumes 1 from trapbag, `f.rush = {dist 1200, degats 50}` (from `ca_info_trap[11].extra`), buff 11 rocket for `RUSH_MAX 9 s`, speed inc 3.5 (`S_FIGHT_CHANGE_SPEED_INC {move_v_inc: 3.5}`); ends after 1200 u, 9 s, or 0.45 s without ≥12 u progress every tick; `C_FIGHT_COLA_HIT {hit_unit_id}` → ends rush, 50 dmg (`HIT_TYPE_COLA 12`, item 20010, trap_id 11) to a fighter + `etourdir 2.1 s` if not teammate, or damages a trap. No wall collision server-side (client ends rush). Reply `S_FIGHT_CONFIRM_TRAP_USE {player_unit_id, unit_id, trap_unit_id, res}`. |
| 12 | 20011 | Air bomb (placed in air): enemy body within 30 u: 50 dmg, knockback 50 u over 0.3 s (`_repousser`, control 7 buff 12, g=400, vy 100, bots stunned 0.6 s); one-shot. |
| 13 | 20012 | Magnetic shield (placed at builder pos; 1500 HP, 15 s): blocks every bullet incoming from outside along `a→b` (entry into sphere r=30 u at pos; shot must start outside), intercept point hit → `frapper`; from inside shots pass; explosions outside the sphere do not hurt entities inside (`a_l_abri`); `battle.boucliers` list ticked for expiry. |
| 14 | 20013 | Time bomb (ground): explodes 15 s after placement (`time` extra): 500 dmg to 100 u (`damping_radis`/`max_dis` = 100), linearly down to 150 at 200 u (`max_dis`, `min_dam`), same for structures/traps; one-shot. |
| 15 | 20014 | Bombing beacon (floor; 500 HP): on placement scans enemies within `scan_dis 1000 u` and sends `S_FIGHT_NEARBY_PLAYER {enemy_info:[{unit_id,name,pos}≤60], unit_id, name, pos, trap_unit_id}` to builder (repeated every 1 s until target chosen); builder picks via `C_FIGHT_BOMB_SET_POS {unit_id, pos}` (clamped to `scan_dis+200`), or auto-random at `BALISE_CHOIX_MAX 20 s`? (no auto-random in server: expires); after choice: `cible` set, 10 s countdown (`BALISE_DELAI`), then `S_FIGHT_EVENT` event 25 (`EVENT_GUIDE_BOMB {unit_id, tar_*}`), explosion radius `max_dis 100`, player dmg `160 * (1 - 0.5*d/r)`, structures/traps `500 * (1 - 0.5*d/r)`; beacon destroyed. |
| 16 | 20015 | Ejectable chair (floor; recipe 30 in code, cost 5 7021, 3 s): `C_FIGHT_CHAIR_ACTION {chair_id, action, eject_info}`: 1 sit (state idle, seat=-1 or self, within 450 u → `chair_id` set), 0 stand, 2 eject along `eject_info.dir` at `speed 700` from `pos+12` with g=98, control 9, jump 12, ballistic flight sampled every `PAS_RAYON 0.1 s` (max 20 s, stop below y=300, first obstacle from oracle raycast → land; inside 4..400 u above ground → 900 u/s descent), 3 parachute if above `parachute_height 1500` (`S_FIGHT_EJECT_END`, `S_FIGHT_START_PARACHUTE`). Chair goes on 1.5 s cooldown (`cd`). |
| 17 | 20016 | table only — not implemented. |
| 18 | 20017 | Shield generator (in air; 150 HP, 20 s): every `tick_period 1 s` adds `shield_inc +2` shield (up to max) to allies within `effect_radius 35 u`, sends `S_FIGHT_SHIELD_GENERATOR_EFFECT {unit_ids}`. |
| 19 | 20018 | table only — not implemented. |
| 20 | 20015 | Fixed ejection chairs: 31 positions from `ca_info_trap_fix_pos` (all trap_id 20), created at battle init with `fixe=True` (invulnerable, not in duel), listed via `S_FIGHT_STATIC_INIT_TRAP`; same chair actions; 999999 HP. |
| 21..27 | 20019/20020/7025/7035-7037 | table only — not implemented (skateboards, 1200 HP buggy etc.). |
| 901 | 920019 | table only — not implemented. |

* **Placement** `C_FIGHT_SET_TRAP {unit_id, pos, up, forward, grid_id, attach_unit_id, attach_model_id, ticket}` → `mecanismes.poser` (`198-223`): item must resolve to a trap in `POSABLES = {1,3,4,5,9,10,12,13,14,15,16,18}`, fighter alive and not in plane; `pos` is taken as sent (clamped only by `PORTEE_POSE = 2000 u` horizontal from player; **no ground/vertical or overlap validation**); rate-limited: one placement per 0.5 s and not within 30 u of the previous `derniere_pose`; duplicate `grid_id` refused; trap 13 (magnetic shield) is forced to the player's position; consumes 1 from the trapbag (`retirer_piege`), broadcasts `S_FIGHT_AOI_ADD_TRAP`. `attach_unit_id` defaults to `tickets[ticket]` (structure the trap sits on) — destroyed structures destroy attached traps. Fields: `up/forward` from client (`grid_id` client string).
* **Trapbag & crafting** (`pieges.py:140-253`): `donner_piege` adds to `f.trapbag` capped at `max_stack` (5, or per item); messages `S_FIGHT_TRAPBAG_INFO`, `S_FIGHT_ADD_TRAPBAG_ITEM`, `S_FIGHT_UPDATE_TRAPBAG_ITEM`, `S_FIGHT_DEL_TRAPBAG_ITEM`. Crafting `C_FIGHT_BUILD_ELF_DO_COMPOSE {compose_id}` → `fabriquer`: recipe from `ca_info_build_elf` (fallback `RECETTES_BT[30]` = item 20015 chair, cost 5, 3 s), allowed ids `{1..12, 15, 30}`; refused in 1v1 (all), or when `team_mode` in recipe `exclude_mode` (recipe 2 cola excludes mode 11, recipe 3 trampoline excludes 26); max trap-stack pre-check (`COMPOSE_EXCEED -2`), missing ingredients (`COMPOSE_COST -1`); pays `cost` × `COMPOSE_MATERIAL 7021` plus `item_cost` (from bag and/or equipped stacks, `_payer`); after `build_time` (3 s, recipe 1: 2 s) grants the item (to trapbag if `trap_id` else `give_any`) and sends `S_FIGHT_BUILD_ELF_DO_COMPOSE_SUCC {compose_id}`; progress `S_FIGHT_BUILD_ELF_DO_COMPOSE {compose_id}`, refusal `..._FAIL {compose_id, errno}`. Cancel `C_FIGHT_BUILD_ELF_CANCEL_COMPOSE`: timer cancelled, ingredients refunded. Recipes: 1→1804 (7023×1+1801×1, 2 s); 2→20010 (6); 3→20002 (8); 4→20009 (2); 5→20003 (3); 6→20004 (3); 7→20000 (3); 8→20013 (4); 9→20011 (3); 10→20017 (8); 11→20012 (4); 12→20008 (2); 15→20014 (8); 30→20015 (5). No crafting in duel; bots cannot craft.
* **Throwables** are items `type=1, sub_type=7` (`is_grenade`) in equip slots: throwing consumes one on `C_FIGHT_MSG_FIRE_START`; the explosion is reported by the thrower's client via `C_FIGHT_EXPLODE_HIT` (§1.6). Items: 1801/1802/1803/1806 (r1), 1804 frost grenade (r3, 125 dmg + 3 s freeze), 1805 (r3), sensor 12001.
* **Vehicles**: **not implemented server-side** (no vehicle movement/seat logic; `ca_info_vehicle_points` is only used for non-plane spawn selection, `partie.py:59-66,167-168`). Only vehicle-related content is the ejectable chairs (traps 16/20) and table rows 6/7/22/23-27 without code.

---

## 8. Special modes and modifiers

* **Sans construction** (`bataille/sans_construction.py`, modes 21/22/23 = Solo/Duo/Squad, ranking `sansconstruction`): `battle.sans_construction=True`; client signal via `S_FIGHT_WIZ_CMD_RESP {'bt_sans_construction': {'actif': 1}}`; no constructor materials anywhere (`give_stack` refuses 7020; no start materials; loot/bursts/chests/airdrops/bot loot stripped of 7020; bots stripped of 7020 and `builder=0`); sangsue gives +2 `7021` instead of +150 `7020`; `create_structures` refuses unless all infos are `is_free` and the player holds the matching trap item (`sol_de_piege`, no consume); `ameliorer_construction` refused (level stays 1); traps/crafting/loot otherwise identical. Build skill still sent as 1.
* **Noel** (`bataille/noel_partie.py`, `noel.py`): active during `noel.fete()` (Dec 1 05:00 → Jan 7 05:00 Paris time; env `BT_NOEL` override), outside friend rooms/private; each human elimination (bots included) → `gagner(randint(10,25))` gifts; each opened Christmas chest (12.5 % `PART_COFFRES_NOEL` of generated chests, displayed as item id `9114` instead of `9100`, `chest_info`) → `gagner(randint(30,60))` gifts in addition to loot; HUD `S_FIGHT_WIZ_CMD_RESP {'bt_cadeaux': {total, gain, quoi}}`; local PC credits profile `extra_items['12090']` immediately and sends `S_GAME_UPDATE_AVATAR_INFO`; dedicated servers put `cadeaux` in the match result. Gift exchange (5000 gifts → coupon 12091) is lobby-side.
* **EndGame / Showdown EndGame** (`bataille/endgame.py:66-99, 505-627`): mode 14, 10 players (`PLACES=10`; tournament variant 15), fixed loadout (AWP 1502, etc.), `MATERIAUX 2500` start, `NIVEAU_CONSTRUCTION 3` imposed, `pv_pleins=True` (structures full HP immediately), `sans_butin=True` (no world/building loot, no airdrops), `butin_des_elimines=False` (dead bots drop nothing, inventories still cleared), 3 lives with 5 s respawn (`VIES=3`), fixed EndGame circle phases (`ca_info`/hard-coded `PHASES` 1005-1010, hurt 2..10/s), storm deletes structures far behind the circle (`pieces_dans_la_tempete`), `TEMPETE_*` 600/300/300.
* **Duel 1v1** (`bataille/duel.py:30-48, 165-187`): 3 rounds, 240 s max, pre-built grid arena (`CAGE_UID 117440512`, 3 levels, arena pieces in `duel.arene` are immune to damage/destroy/handlers), `MATERIAUX 999`, level 3, fixed weapons (1213, 1413, 1313) and heals; no loot/crafting; building only while `duel.etat == 'combat'` (`construction_ouverte`), `damage_enabled` only when `duel.combat_ouvert()`; cycle of combat/countdown/black-screen; bots use `buildfight`.
* **Starting island** (`bataille/ile.py`): cosmetic bots (`BATTLE_ILE_BOTS 10`) during `STAGE_PREPARE` (20-30 s); no damage before `STAGE_START`.
* **Airdrops**: §3.4. **Circle**: `cercle.py` using `ca_info_drama` phases, `BATTLE_ZONE_DAMAGE` multiplier.

---

## 9. Config knobs affecting this scope (`config.py`)

`BATTLE_START_MATERIALS = 0` (26), `BATTLE_INFINITE_MATERIALS = False` (28), `BATTLE_BUILD_COST = 5` (29), `BATTLE_BUILD_START_HP = 0.10` (30), `BATTLE_BUILD_TIME = 3.0` (31), `BATTLE_INFINITE_AMMO = False` (33), `BATTLE_STARTER_KIT = False` (34; True gives `2002×120, 2005×30` + `1411, 1211, 4001×5, 4103×3` in slots 101-104, `partie.py:526-534`), `BATTLE_ZONE_DAMAGE = 1.0` (44), `BATTLE_BOT_ACCURACY = 0.30` (51), `BATTLE_BOT_DAMAGE = 1.0` (52), `BATTLE_AIRDROPS = True` (45), `BATTLE_PREPARE_TIME = 30` (41). Hard-coded constants of note: `PICK_RANGE 1000`, `CHEST_HP 100/CHEST_HIT 50`, `CHEST_CHANCE 0.24`, `OURS_PAR_CASE 0.35`, `LOOT_CELL 900`, `LOOT_RADIUS 2200`, `LOOT_PER_CELL 3`, `DESPAWN_DELAY 6.0`, `CADENCE_TOLERANCE 0.7`, `CADENCE_MARGE 3`, `PART_MULT`, `MELEE`, `AMMO_PACK`, `RARITY_WEIGHT`.
