# 09 — Data & Configuration Catalogue (BT Revival server)

Sources analysed:
- `C:\BT Revival\serveur\config.py` (readable source, 65 lines)
- `C:\BT Revival\serveur\data\*.json|*.bin` and `C:\BT Revival\serveur\data\tables\*.json` (33 tables, original client export; not modified)
- `C:\BT Revival\serveur\saves\*.json` (shape only)
- decompiled server tree `C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur` (pycdc 0.8.4 from the `.pyc`)

Method: every JSON file was parsed and statistically summarised; table names were grepped across all decompiled modules to build the reader map; merge behaviour and derived counts were **verified at runtime** by importing the real `gamedata` module with the bundled Python 3.11 (`C:\BT Revival\python\python.exe -B`, no files written). Helper scripts and raw outputs are in `work/btrevival-analysis/tools/` (`dump_tables.py`, `analyse_data.py`, `analyse_tables.py`, `analyse_big.py`, `analyse_game_item.py`, `analyse_rest.py`, `analyse_data2.py`, `gen_gun_table.py`, and the `out_*.txt`/`out_*.md` dumps).

Conventions: IDs are integers after loading (`gamedata.table()` re-keys numeric strings to `int`). Distances in battle tables are decimetres (1 u = 1 dm) unless noted. Chinese names are kept as-is with an English gloss. Rarity is a 1..5 integer; the label is recoverable from the Chinese suffix on gun names: `1 普通` Common, `2 精良` Fine, `3 稀有` Rare, `4 史诗` Epic, `5 传说` Legendary. The server itself never names rarities; the client displays them (fr/en translation lives in the client `ca/lang/*.json`).

---

## 1. `config.py` — every setting

Comment above the file: *"Local server configuration (everything stays on this machine: 127.0.0.1)."* All values are module-level Python literals; `config.py` is also the only `.py` source shipped in the live server folder (plus `main.py`).

### 1.1 Identity / network

| Setting | Value | Comment (FR → EN) |
|---|---|---|
| `HOST` | `'127.0.0.1'` | Bind address; loopback only. Used by `serveur_local`, `salons`, `chat`, `lobby`, `login`, `match`. |
| `HTTP_PORT` | `47080` | HTTP server (launcher/account/photos/`/bt/boutique_jour`, `/bt/langue`). Used by `photos.py` (`http://127.0.0.1:47080/bt/photo`), `serveur_local.py`. |
| `GAME_PORT` | `47100` | *"login server (C_LOGIN_AUTH)"*. `serveur_local.py`, `login.py`. |
| `GATE_PORT` | `47101` | *"game gateway (queue, entry, lobby)"*. `serveur_local.py`, `login.py`. |
| `BATTLE_PORT` | `47200` | *"KCP/UDP battle (unused: client forced to TCP)"*. Referenced by `chat.py`, `match.py` (advertised value). |
| `BATTLE_TCP_PORT` | `47201` | *"battle TCP"*. `serveur_local.py`, `chat.py`, `match.py`. |
| `LOCAL_SDK_UID` | `'local_player'` | *"Local player identity (no NetEase account: everything local)"*. `accounts.py`. |
| `LOCAL_SESSION` | `'session_locale'` | Same block. `login.py`. |
| `DEFAULT_PLAYER_NAME` | `'Joueur'` | Same block. `login.py`. |
| `DATA_DIR` | `'saves'` | *"Account saves (JSON), relative to the server folder"*. `accounts.py`, `classement.py` (`saves/classement.json`). |

### 1.2 Progression / account content

| Setting | Value | Comment (FR → EN) |
|---|---|---|
| `UNLOCK_ALL` | `False` | *"True: all outfits, skins, characters, frames, dances unlocked (account reset to zero on 16/10/2026 at the player's request)"*. Read 19× via `config.UNLOCK_ALL` + `gamedata.config_unlock_all()` (lobby, avatar, classement, passe, salons, combat, clan_jeu, gamedata). |
| `PLAYER_ROLES` | `[]` | Fallback title/role list for `avatar.py` (`accounts.TITRES` takes precedence); also read in `lobby.py`. |
| `START_LEVEL` | `1` | Starting account level (`avatar.py`). |
| `START_GOLD` | `0` | Starting gold (`avatar.py`). |
| `START_STAR` | `0` | Starting star coins (`avatar.py`). |
| `START_DIAMOND` | `0` | Starting diamonds (`avatar.py`). |

### 1.3 Battle rules (header: *"Game flow (battle royale)"*)

| Setting | Value | Comment (FR → EN) / reader |
|---|---|---|
| `BATTLE_START_MATERIALS` | `0` | *"Building materials at the start of battle royale (999 before 19/10/2026, user request; 1v1 keeps 999: `bataille/duel.py` MATERIAUX)"*. `partie.py`. |
| `BATTLE_INFINITE_MATERIALS` | `False` | No comment. **Unused** anywhere in decompiled code. |
| `BATTLE_BUILD_COST` | `5` | *"Materials per build (original game: 10)"*. `partie.py::build_cost()`. |
| `BATTLE_BUILD_START_HP` | `0.10` | *"HP of a piece when placed (fraction of max); then rises to full"*. `partie.py::structure_hp()` (applies to level-1 pieces whose table row has `start_hp == max_hp` and `increase_hp == 0`). |
| `BATTLE_BUILD_TIME` | `3.0` | *"Seconds for a basic piece to fill (same value: STRUCT_BUILD_TIME of `mods/client/btpatch.py`); upgraded pieces keep original values"*. `partie.py::structure_hp()`. |
| `BATTLE_INFINITE_AMMO` | `False` | No comment. `partie.py` (`self.infinite_ammo`), used in `objets.py::finish_reload`. |
| `BATTLE_STARTER_KIT` | `False` | *"True: SCAR rifle + shotgun + ammo and heals from the start"*. `partie.py` line 523. |
| `COMMANDES_TRICHE` | `False` | *"False in the players' package (`tools/paquet.py`), progression being tied to the account"*. Gates chat/debug commands: `chat.py` (8×), `triche.py` (2×), `calendrier.py` (1×). |
| `JOURNAL_DETAIL` | `False` | No comment. `serveur_local.py` (verbose journal; env `BT_JOURNAL_DETAIL=0` also disables). |

### 1.4 Battle royale flow

| Setting | Value | Comment (FR → EN) / reader |
|---|---|---|
| `BATTLE_AIRPLANE` | `True` | *"Starting island then jump from the plane; False: direct spawn on the ground"*. `partie.py`, `bots.py`. |
| `BATTLE_PREPARE_TIME` | `30` | *"Seconds of waiting on the starting island before take-off"*. `partie.py`. |
| `BATTLE_CIRCLE` | `True` | *"Shrinking zone (original game schedule, table info_drama)"*. `partie.py`, `cercle.py`. |
| `BATTLE_CIRCLE_SPEED` | `1.0` | *"1.0 = original durations (25 min); 1.7 = ~15 min game"*. `cercle.py` divides `wait_time`/`shrink_last_time` by it. |
| `BATTLE_ZONE_DAMAGE` | `1.0` | *"Multiplier on out-of-zone damage (1 to 5 HP per second depending on phase)"*. `cercle.py` (`round(hurt * mult)`, min 1). |
| `BATTLE_AIRDROPS` | `True` | *"Parachuted supply crates (phases 2, 4 and 6 of the zone)"*. `largages.py`. |
| `BATTLE_SAFE_DEPTH` | `200` | *"Depth (dm) under the ground from which the game warns 'weakened signal underground' (destructible terrain in classic mode)"*. `cercle.py` (sent in zone message). |

### 1.5 Bots

| Setting | Value | Comment (FR → EN) / reader |
|---|---|---|
| `BATTLE_BOTS` | `99` | *"Opponents (99 = 100 players total); 0 = no bots"*. `partie.py`, `classement.py` (min ranking size = BATTLE_BOTS + 30). |
| `BATTLE_BOT_ACCURACY` | `0.30` | *"Bot accuracy (0.30 = reference; higher = aims better, lower = worse)"*. `bataille/ia/tir.py`. |
| `BATTLE_BOT_DAMAGE` | `1.0` | *"Bot damage multiplier (0.5 before 15/10/2026)"*. `bataille/ia/tir.py`. |
| `BATTLE_BOT_ATTRITION` | `True` | *"No longer used: all bots are on the map and really fight"*. **Unused**. |
| `BATTLE_BOT_VIEW_DISTANCE` | `300` | *"m: bots farther away keep playing but are not displayed (original game: 230 m; big FPS gain); 0 = all displayed"*. `vues.py` (×10 → dm), `directeur.py`. |
| `BATTLE_ILE_BOTS` | `10` | *"Bots visible on the starting island before take-off (0 = none)"*. `ile.py`. |
| `BATTLE_BOT_VIEW_MAX` | `24` | *"Max bots displayed (closest; original game: 20); 0 = unlimited. A bot attacking you is always displayed, even beyond"*. `directeur.py`, `bots.py`. |

### 1.6 Ranking (mode classé)

Header comment: *"Ranking (ranked mode: `server/classement.py`, `saves/classement.json`). Game ranks (Bronze Novice → Dawn Supreme). Points for a game = placement + 10 per elimination − entry cost of the rank (0 in Bronze, then increasingly expensive). Bots are the ranking's players."*

| Setting | Value | Comment (FR → EN) / reader |
|---|---|---|
| `CLASSEMENT_JOUEURS` | `300` | *"Players in the ranking (bots with fixed name, outfit and rank)"*. `classement.py::_taille_voulue()`. |
| `CLASSEMENT_ADVERSAIRES_A_TON_NIVEAU` | `True` | *"True: the bots in a game are those whose points are close to yours (stronger as you climb); False: random"*. `classement.py` line 518. |

### 1.7 Settings read by code but **absent** from `config.py`

These use `getattr(config, name, default)` so they can be added by the user without editing code:
- `CARTE` (`carte_jeu.py`, default `''` → fallback `demo_4096`; env `BT_CARTE` overrides; valid: `upgrade_4096`, `demo_4096`).
- `BATTLE_RAPPEL` (`rappel.py`, default `True` — revive/callback points system).
- Env vars used instead of config: `BT_CARTE`, `BT_LANGUE` (`fr|en`), `BT_JOURNAL_DETAIL`, `BT_NOEL` (`oui/non`), `BT_ENDGAME_ZONE`, `BT_SANS_FORMES`.

---

## 2. `gamedata.py` — loading pipeline, constants, derived data

`gamedata.py` is the single access layer for tables. Docstring: *"Game tables (exported from the client) and derived data for the server."*

### 2.1 Merge pipeline (`table(name)`)

1. Read `data/tables/<name>.json` (raw, keys remain strings initially).
2. `raw.update(objets_cd.get(name))` — revival additions/overrides (`objets_cd.json`, 7 sections).
3. `raw.update(armes_bt.get(name))` — revival BT weapons (`armes_bt.json`: `ca_info_gun` 1542/1543, `ca_info_item` 1005/1542/1543, `ca_info_close_combat` 1005, block `lame_givre`).
4. `raw.update(objets_noel.get(name))` — Christmas event items (`objets_noel.json`: 3 game items, 1 exchange).
5. If `name == 'ca_info_shop'`: for each line of `boutique_jour.lignes_boutique()`, **if the key is absent or its `valid` is falsy**, replace/add the rotation line (`valid=1`, `bt_jour=1`, `no_display=1`, `buy_type=[3]`, `diamond_cost = prix`). *pycdc shows only `if str(k) in raw:` but runtime verification proves missing keys are added too (see §9).*
6. `EQUILIBRAGE`: only `ca_info_gun` ids 1441–1444 (AK47): `shoot_anim_time = 0.18` (was 0.13), `tips_shoot_speed = 0.556` (`round(0.1/0.18, 3)`).
7. If `name == 'ca_info_game_item'`: apply `objets_cd['corrections']` (21 ids; patch `icon` / `gender` into the row — notably 12061/12062 from `objets_noel['corrections']` are *not* applied by this code path; only `cd.get('corrections')` is read).
8. Numeric string keys → `int`; cache in `_cache`.

`share_game_item()` reads `tables/share_game_item.json` raw (no merge, no int keys). `missing_models()` reads `data/ressources_manquantes.json` into three sets (`item`, `game_item`, `gun`), ignoring `gun_effets`.

(pycdc artefacts in `gamedata.py`: `{}.get('slot')` / `{}.get('gender', 0)` inside `_tenues_incompletes()` and `genre_objet()` stand for `items.get(p, {}).get(...)`; runtime confirms 38 incomplete outfits for the `clothes_all` sets whose parts are missing.)

### 2.2 Constants in `gamedata.py`

| Constant | Value | Meaning |
|---|---|---|
| `CADENCE_AK47` | `0.18` | Rebalanced AK47 shot interval (s). |
| `EQUILIBRAGE` | `{'ca_info_gun': {'1441','1442','1443','1444': {'shoot_anim_time': 0.18, 'tips_shoot_speed': 0.556}}}` | Balance patch applied at load. |
| `COSMETIC_TYPES` | `{907, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 16, 20, 29, 30, 33, 34, 37, 40, 202, 203, 204}` | `ca_info_game_item.type` values considered cosmetic (for gifts / random outfits / daily shop). |
| `CIDS` / `CID_GENDER` | `[(16,1),(17,2),(11000,1),(11001,2),(11002,1),(11003,2),(11004,1),(11005,2)]` | Character model ids → gender (1 male, 2 female): Asia 16/17, Europe 11000/11001, Latin 11002/11003, Africa 11004/11005. |
| `DEFAULT_PET` | `557` | Default `jxw` (pet/sprite) item. |
| `DANSE`, `DANSE_ENTIERE` | `8`, `3` | `ca_info_game_item.type == 8` (music/dance) and `dance_type == 3` (full dance; others are creator gestures 1 s). |
| `CORPS` | `('clothes_upper', 'clothes_leg')` | Body slots for outfit gender inference. |
| `SKIN_DE_BASE` | 29 entries `{'pistol':500, 'revolver':501, 'ts':502, 'pump':503, 'tsg':504, 'sg':505, 'm16':506, 'scar':507, 'vhs':508, 'xm8':509, 'awp':510, 'sasr':511, 'rocket':512, 'gl':513, 'flame':514, 'ag':515, 'sp':525, 'ak47':526, 'vss':527, 'arch':528, 'gatling':529, 'dcp':530, 'konghe':531, 'bowling':532, 'photon':542, 'trpg':543, 'plasma':544, 'pricker':545, 'storm':546}` | Default weapon skin `ca_info_game_item` id per weapon slot. Note gaps 516–524, 533–541. |
| `DOODLE_DE_BASE` | `7000` | Default wall doodle. |
| `TYPE_SKIN_ARME` | `1` | `game_item.type` for weapon skins. |

### 2.3 Derived helpers & runtime counts (Python 3.11, merged tables)

- `game_items()` = `table('ca_info_game_item')` → **17 118** rows merged (16 218 base + 897 `objets_cd` + 3 `objets_noel`).
- `base_items()` = rows without `group` field → **4 268** (the other 12 850 rows are timed variants `"name（1天/3天/7天/30天）"` sharing `group = base id`).
- `all_cosmetic_ids()` → **3 817** items; `head_frame_ids()` (type 202) → **170**.
- `danses_offertes()` → `[9900, 9950]` (Classique male/female); `dance_ids(gender)` → 1 each with current `valides` filter (12 max).
- `missing_models()` → `item: 23`, `game_item: 346`, `gun: 0`; `_tenues_incompletes()` → 38 outfits (full `clothes_all` suits with missing body part models), used by `tenue_entiere()`, `genre_objet()`, `item_fits_gender()`.
- `battle_template(gender, variant=1)` reads `share_game_item.MALE/FEMALE_BATTLE_APPEARANCE_TEMPLATE` (4 variants each); `battle_template_base()` strips weapon skins to `SKIN_DE_BASE` and doodle to 7000.
- `battle_item_ok(id)` = id not in missing `item`/`gun`; `item_ok`, `item(id)`, `item_slot`, `item_type`, `objet_de_base` (variant→base), `duree_danse`.
- `_armes_bt()` exposed for `lame.py` (`lame_givre` tuning block).

---

## 3. `data\tables\` — all 33 tables

### 3.1 Master catalogue

Counts: **raw** = JSON entries in `data/tables`; **runtime** = merged entries seen by the server (`gamedata.table`). "Readers" lists decompiled modules that reference the table name or go through `gamedata.table`.

| Table | Raw | Runtime | Shape / key | Key fields | Readers |
|---|---|---|---|---|---|
| `ca_info_battle_battle` | 6 | 6 | dict id→obj | customized_num, desc, id, player_num, release, scene_id, valid_range, battle_load_conf | none (client export only; server hardcodes `BATTLE_ID = 1016` in `partie.py`) |
| `ca_info_buff` | 40 | 40 | dict id→obj | name, effect_time, params, circle_effect, exclusive_buff, hit_buffs | `bataille/soins.py` (drink buff 7: hp/shield regen), `bataille/pieges.py` (buff list), comments in `mecanismes.py` |
| `ca_info_build_elf` | 13 | 13 | dict id→obj | name, desc, item_id, cost, item_cost, build_time, type, order, weapon_order, exclude_mode | `bataille/pieges.py` (companion crafting recipes) |
| `ca_info_build_skill` | 5 | 5 | dict level 1..5→obj | build_cost, carry_capacity, level_up_cost, rapid_build_charge_time, rapid_build_charges_max, structure_level | `bataille/partie.py` (line 1528) |
| `ca_info_china_rand_rule` | 1170 | 1808 | dict id→obj | random_id, item_id, weight, can_repeat, gender_limit, lower/upper_limit, is_special_reward, rerandom_id | `handlers/lobby.py` (gacha pools) |
| `ca_info_china_shop` | 94 | 128 | dict id→obj | random_id, buy_type1/2, single/ten_cost1/2, guarantee, open_buy_type2, rate_show, banner_res | `handlers/lobby.py` (9 refs: gacha boxes) |
| `ca_info_close_combat` | 3 | 4 | dict id→obj | weapon_id, name, attack_lengh, radius, action_time, attack_interval, switch_time, shape_delay, shape_time, is_reboundable, attach_socket | none by name (base 1001–1003; 1005 added by `armes_bt.json`, tuning read from `armes_bt.lame_givre` in `lame.py`) |
| `ca_info_conquer_zone` | 5 | 5 | dict zone_id→obj | name, world_pos, radius_xz, lower, higher, buff_content, icons/sfx | none |
| `ca_info_consume` | 24 | 24 | dict item_id→obj | effect_type, effect_param, consume_cd, can_move, max_move_level, cancel_range, require_type/param, anim, game_mode_consume_cd | `bataille/soins.py` |
| `ca_info_death_mode_zone` | 18 | 18 | dict id→obj | zone_name, category (1..4), center [x,z], radius, img_path | none |
| `ca_info_drama` | 8 | 8 | dict phase 1000..1007→obj | wait_time, shrink_last_time, safe_radius, next_safe_radius, hurt, ratio, start_time, poision_weather | `bataille/cercle.py` (storm/zone phases) |
| `ca_info_fightteam_box` | 10 | 10 | dict level→obj | need_act, reward1..3 | `handlers/clan_jeu.py` (clan activity chest) |
| `ca_info_fightteam_shop` | 20 | 20 | dict id→obj | item_id, item_num, ft_medal_cost, buy_type, week_cnt_limit_cn | `handlers/clan_jeu.py` |
| `ca_info_game_item` | 16218 | 17118 | dict id→obj | id, name, type, rarity, slot, content, desc, icon, group, item_list, model paths, gender, score, expired, dance_*, reward_id_ls, use_method/use_args, vehicle_appearance | `gamedata.py` (everything), `lobby.py` |
| `ca_info_game_item_exchange` | 23 | 24 | dict id→obj | item_id, item_cnt, exchange_item_id, exchange_item_cnt, on_time, off_time | `handlers/lobby.py` (Christmas shop exchange; key 24 = 5000 gifts → 1 coupon) |
| `ca_info_game_mode` | 29 | 29 | dict mode id→obj | game_mode, title, content, alt_battle_ids, has_robot, is_show_in_handbook, room_default/max_player_num, show_order | none (mode 16 hardcoded in `lobby.py`, `classement.py`, `partie.py`) |
| `ca_info_grading` | 25 | 25 | dict id→obj | grading1 (tier 1..8), grading1_name, grading2 (sub-tier), score, show_grading | `classement.py` |
| `ca_info_gun` | 86 | 88 | dict item_id→obj | 181 fields: gun_name, gun_type, name, gun_des, max_damage, capacity, capacity_ex, bullet_num_per_shot, bullet_type, reload_time, shoot_anim_time, bullet_speed, boom_range, fire_range, weapon_id, recoil/deviation/aim fields, anims, sounds, `special_field` | `gamedata.py`, `bataille/objets.py`, `partie.py`, `bataille/ia/armes.py`, `triche.py` |
| `ca_info_item` | 2473 | 2476 | dict item_id→obj | item_id, name, desc, item_class, type, sub_type, rarity, max_stack, can_drop, equip_slot_list, elt_slot_list, gameitem_id, trap_id, model_path, icon, priority, use_button, bound_elt | `gamedata.py`, `bataille/objets.py` |
| `ca_info_revive_points` | 13 | 13 | dict id→obj | position [x,y,z], direction | `bataille/partie.py`, `bataille/rappel.py` |
| `ca_info_reward` | 615 | 615 | dict reward_id→obj | daily_limit, normal_reward_items [{item_id,item_cnt,probability}], rand_reward_items_ls | `handlers/lobby.py`, `handlers/clan_jeu.py` |
| `ca_info_scene` | 5 | 5 | dict scene_id→obj | scene_name | none (scene chosen by `carte_jeu.py`, sent as `SCENE` in `partie.py`) |
| `ca_info_season_exp` | 99 | 99 | dict level 1..99→obj | exp | none (pass logic in `passe.py`/`lobby.py` has own tables) |
| `ca_info_shop` | 554 | **1905** | dict goods_id→obj | item_id, buy_type[], valid, diamond/star/gold_cost, diamond_prime_cost, limit, on/off_time, no_display, bt_jour, can_give, desc, order | `gamedata.py`, `boutique_jour.py`, `handlers/lobby.py`, `handlers/cadeaux.py` |
| `ca_info_shop_bundle` | 4 | 4 | dict bundle_id→obj | item_id, desc, icon, item_ls, show_list, recommend_type | `handlers/lobby.py` (bundle price = sum of item prices) |
| `ca_info_show_kill_dist` | 39 | 39 | dict weapon_key→obj | show_dist (0/1) | none |
| `ca_info_small_img_for_gun` | 39 | 39 | dict weapon_key→obj | id, name, show_name, kill_effects, url | none |
| `ca_info_structure_level` | 15 | 15 | dict `"[type, level]"`→obj (string keys survive!) | name, max_hp, start_hp, increase_hp, create_duration, creating_sfx_path, pbr_model_path | `bataille/partie.py` (`structure_hp`) |
| `ca_info_temperature_const` | 27 | 27 | dict const_name→value/list | see §3.2.9 | none |
| `ca_info_trap` | 29 | 29 | dict trap_id→obj | name, item_id, material_id, max_hp, func_type, cd, effect_time, detect_radius, params, trigger_type, set_type, client_class, models, voices, suitable | `bataille/pieges.py` (comment in `mecanismes.py`) |
| `ca_info_trap_fix_pos` | 31 | 31 | dict id→obj | trap_id (all 20), pos [x,y,z] | `bataille/pieges.py` (31 fixed ejector seats) |
| `ca_info_vehicle_points` | 66 | 66 | dict id→obj | position [x,y,z] | `bataille/partie.py` (spawn points / endgame) |
| `share_game_item` | 193 | 193 (raw) | dict const_name→value | shared client/server constants (types, slots, templates, buy types) | `gamedata.py` (4 refs) |

### 3.2 Full contents — small critical tables

#### 3.2.1 `ca_info_drama` (8 storm phases)

Semantics (`cercle.py`): 8 phases 1000–1007; each phase waits `wait_time` s then shrinks for `shrink_last_time` s from `safe_radius` to `next_safe_radius`; outside the current circle deals `hurt` HP/s (scaled by `BATTLE_ZONE_DAMAGE`, min 1); `ratio` is the damage/visual ratio (0.0001 in phase 0, 0.8 in 1001, 1.0 afterwards); `start_time` matches the cumulative timeline; weather particles (`poision_weather`: wind → rain+wind → snow+wind+rain → lightning+snow+wind+rain). Units dm: 34000 → 12288 → 6144 → 4096 → 2048 → 1024 → 512 → 0 (3400 m → 1228.8 → 614.4 → 409.6 → 204.8 → 102.4 → 51.2 → 0). Total duration = 60 + 380 + 240 + 210 + 210 + 180 + 130 + 120 = **1530 s (25.5 min)**; `start_time` values are 0, 60, 440, 680, 890, 1100, 1280, 1410.

```json
{{FULL:ca_info_drama}}
```

#### 3.2.2 `ca_info_battle_battle` (6 battle maps / modes)

`valid_range` = [minX, maxX, maxZ, minZ] playable bounds (dm). `1016` is the battle id hardcoded by the server; `ca_info_scene` maps `scene_id` → scene folder name (client loads `scene/<scene_name>/<scene_name>.scn`).

```json
{{FULL:ca_info_battle_battle}}
```

#### 3.2.3 `ca_info_scene` (5 maps)

```json
{{FULL:ca_info_scene}}
```

Map names: `bc` = 2018 `bc` scene used by battle 1013 (靶场, shooting range, scene 111); `upgrade_4096` = 2020 "new Star Valley" map (scenes 113/114/115, battles 1015/1016/1018); `cxd` = 初心岛 "Beginner's Island" (scene 116, battle 1019). The revival (`carte_jeu.py`) uses `upgrade_4096` (ACTUELLE, files `navigation.bin` / `points_interieurs.json`) for the same 2020 map and `demo_4096` (PREMIERE, default since 20/11/2026, files `navigation_demo_4096.bin` / `points_interieurs_demo_4096.json`) for the 2018 PC map.

#### 3.2.4 `ca_info_buff` (40 buffs)

Used by `soins.py` (shield drink buff 7: `params {hp:1, interval:1, shield:1}`, `effect_time` 25 s) and `pieges.py` (`liste_buffs`); temperature buffs 28/29/30 and campfire burn 31 are referenced by name in tables/consts. Full contents:

```json
{{FULL:ca_info_buff}}
```

#### 3.2.5 `ca_info_structure_level` (15 rows = 3 piece types × 5 levels)

Keys are literal strings `"[8001, 1]"…"[8003, 5]"` (they stay strings after `gamedata.table` since they are not numeric). Types: 8001 = 竖墙 vertical wall, 8002 = 水平板 floor, 8003 = 斜坡 ramp/stairs. `create_duration` 4/6/8/10/12 s; `increase_hp` 0/10/15/20/20 HP/s during creation (from `start_hp` to `max_hp`); models `wall_pbr_lv{1..5}.gim`, `floor_pbr_lv*`, `upstair_pbr_lv*`.

| type | level | max_hp | start_hp | increase_hp | create_duration |
|---|---|---|---|---|---|
| 8001 wall | 1 | 100 | 100 | 0 | 4 |
| 8001 wall | 2 | 180 | 120 | 10 | 6 |
| 8001 wall | 3 | 280 | 160 | 15 | 8 |
| 8001 wall | 4 | 380 | 180 | 20 | 10 |
| 8001 wall | 5 | 440 | 200 | 20 | 12 |
| 8002 floor | 1 | 80 | 80 | 0 | 4 |
| 8002 floor | 2 | 150 | 90 | 10 | 6 |
| 8002 floor | 3 | 250 | 130 | 15 | 8 |
| 8002 floor | 4 | 350 | 150 | 20 | 10 |
| 8002 floor | 5 | 400 | 160 | 20 | 12 |
| 8003 ramp | 1 | 80 | 80 | 0 | 4 |
| 8003 ramp | 2 | 150 | 90 | 10 | 6 |
| 8003 ramp | 3 | 250 | 130 | 15 | 8 |
| 8003 ramp | 4 | 350 | 150 | 20 | 10 |
| 8003 ramp | 5 | 400 | 160 | 20 | 12 |

Server override (`partie.py::structure_hp`): for rows with `increase_hp <= 0` or `start_hp >= max_hp` (i.e. all level-1 rows), `start_hp = round(max_hp * BATTLE_BUILD_START_HP=0.10)` and fill rate = `(max_hp - start_hp) / BATTLE_BUILD_TIME=3.0` HP/s. `plein=True` (EndGame) returns full HP immediately.

Full content:

```json
{{FULL:ca_info_structure_level}}
```

#### 3.2.6 `ca_info_close_combat` (3 base entries; 4 merged with frost blade 1005)

Melee swing definitions (`attack_lengh` = reach in dm, `radius` = hit cylinder, timing: `shape_delay` 0.1 s, `shape_time` 0.2 s, `action_time` 1.2 s, `attack_interval` 0.5 s, `switch_time` 0.5 s; all `weapon_id: 11`, `can_hit_terrain: 1`). The 4th entry (1005 `Lame de givre`, `attack_lengh` 30, `radius` 7, `is_reboundable` false) comes from `armes_bt.json`.

```json
{{FULL:ca_info_close_combat}}
```

#### 3.2.7 `ca_info_show_kill_dist` (39 weapon keys)

Flag `show_dist` (1 = client shows kill distance in the kill feed, 0 = hidden). Value 1 (26 keys): ag, ak47, arch, awp, bowling, dcp, gatling, gl, konghe, m16, pistol, plasma, pricker, pump, revolver, rocket, sasr, scar, sg, sp, storm, ts, tsg, vhs, vss, xm8. Value 0 (13 keys): as, chariot, d_blade, flame, flame_ag, hoe, ice_ag, photon, sword, trap, trpg, uav, we. (No entries for laser, carabine, football, sensor, disturb_audio.)

```json
{{FULL:ca_info_show_kill_dist}}
```

#### 3.2.8 `ca_info_small_img_for_gun` (39 weapon slots)

Per-weapon-slot display metadata: `id` (1..39), `name` (slot key), `show_name` (zh), `kill_effects` (1 = has kill effect, 0 only for `as`), `url` (UI thumbnail `ui1/textures/tips_gun*_pic.png`). Index map: 1 pistol, 2 revolver, 3 sp, 4 ts, 5 pump, 6 tsg, 7 sg, 8 m16, 9 scar, 10 vhs, 11 xm8, 12 ak47, 13 awp, 14 sasr, 15 vss, 16 rocket, 17 gl, 18 flame, 19 arch, 20 gatling, 21 ag, 22 konghe, 23 bowling, 24 we, 25 hoe, 26 chariot, 27 trap, 28 plasma, 29 dcp, 30 pricker, 31 storm, 32 photon, 33 trpg, 34 sword, 35 flame_ag, 36 uav, 37 as, 38 ice_ag, 39 d_blade.

```json
{{FULL:ca_info_small_img_for_gun}}
```

#### 3.2.9 `ca_info_temperature_const` (27 keys, snow map battle ids 1015/1016)

Scalar constants: `PLAYER_NORMAL_TEMPERATURE 37`, `PLAYER_TEMPERATURE_LOW 35`, `PLAYER_TEMPERATURE_LOWER 33`, `PLAYER_TEMPERATURE_LOWEST 32`, `LOWER_TEMPERATURE_DAMAGE_ITRL 18` (interval ID), `LOWER_TEMPERATURE_HURT 1`, `LOWER_TEMPERATURE_SHIVER_ITRL 21`, `LOW_TEMPERATURE_SHIVER_ITRL 27`, `SHIVER_DELAY 0.2`, `SHIVER_DURATION 2`, `THERMOMETER_HIDE_DELAY 5`, `TEMPERATURE_COOL_BUFF_ID 28`, `TEMPERATURE_RECOVER_BUFF_ID 29`, `BONFIRE_WARM_BUFF_ID 30`, `BONFIRE_FLAME_BUFF_ID 31`, `BONFIRE_WARM_RADIUS 75`, `BONFIRE_FLAME_RADIUS 3`, `BONFIRE_FLAME_HEIGHT 5`, `BONFIRE_FLAME_RELATIVE_POS [0,6,0]`, `BONFIRE_FLAME_PLAYER_DAMAGE 10`, `BONFIRE_FLAME_CHARIOT_DAMAGE 20`, `BONFIRE_FLAME_STRUCT_DAMAGE 20`, `PLAYER_IN_FLAME_TICK 0.2`, `GAME_MODE_EXCLUDE [2,19,22,16,25,26,28,29,30]`, `BATTLE_ID [1015,1016]`, `BONFIRE_POINT` (70 world positions of campfires), `SNOW_AREA` (4 polygons defining cold zones; 3 axis-aligned rectangles + 1 triangle).

```json
{{FULL:ca_info_temperature_const}}
```

### 3.3 Big tables

#### 3.3.1 `ca_info_gun` — 86 raw / 88 merged, 181 fields

181 distinct field names across the 86 rows; 143 fields are present in all 86 rows (min 145 keys per row; optional ones: reload/handup anims 77–78, zoom_scale/unaim_time/before_aim 58–62, bullet_type 61, special_field 27, gunsight 15, bullet_effect 5, post-reload anims 3, attack anims 2…). Core fields for a reference server: `gun_name` (family key = lobby slot), `gun_type` (class), `weapon_id` (anim/behaviour family), `name`/`gun_des` (zh), `max_damage`, `capacity` (magazine), `capacity_ex` (reserve ammo), `bullet_num_per_shot` (pellets), `bullet_type` (ammo item id, absent for energy weapons), `reload_time`, `single_reload_time`, `shoot_anim_time` (shot interval), `bullet_speed`, `boom_range` (AoE radius, 0 = none), `fire_range` (8000 = 800 m), `max_boom_time`, `delayed_boom_time`, `start_distance` / `strong_distance` (falloff), `instant_hit`, `hit_boom`, `bullet_gravity`, `deviation_*`/`recoil_*`/`recover_*`/`aim_*` (spread & recoil model), `destruct_use`, `special_field` (semicolon `k:v` string: e.g. `debuff_time:3`, `total_fire_time:15;...`, `max_acc_time:5;...`, `shooting_area_radius:7;...`, `rid_dis:150;rid_angle:175`, `max_charging_time:1;acc_bow_velocity:2800;bow_gravity_correction:75`), `zeroing_distance`, `tips_*` (client stat bars 0..1).

`gun_type` mapping (from `bataille/ia/armes.py CLASS_BY_TYPE` + data): 1 pistol (pistol, revolver, sp), 2 shotgun (ts, pump), 3 SMG (tsg, sg, plasma), 4 assault rifle (m16, scar, vhs, xm8, ak47), 5 sniper (awp, sasr, vss), 6 launcher (rocket, gl), 7 flamethrower (flame), 8 throwable/gadget (ag, konghe, bowling, ice_ag, flame_ag, football, sensor, disturb_audio), 9 bow (arch), 10 heavy MG (gatling, uav), 11 deconstructor tool (we), 12 railgun (dcp), 13 photon (photon), 14 tracking rocket (trpg), 15 pricker gun (pricker), 16 storm rifle (storm), 18 laser (laser). AI classes: pistolet {1}, pompe {2}, mitraillette {3,15}, fusil {4,10,13,16,18}, precision {5,9,12}, explosif {6,14}, flammes {7}, outil (item ids 1011, 1001, 1002, 1003).

Loot families (`objets.py`): GROUND_FAMILIES = {gl, sg, sp, ts, awp, m16, tsg, vhs, vss, xm8, ak47, pump, sasr, scar, pistol, rocket, carabine, revolver}; SPECIAL_FAMILIES = {trpg, storm, plasma, pricker}; EXOTIC_FAMILIES = {dcp, arch, flame, laser, photon, gatling}; HORS_BUTIN = {1401, 1402, 1403}; RARITY_WEIGHT = {1:35, 2:30, 3:22, 4:10, 5:3}; AMMO_PACK = {2001:45, 2002:45, 2003:30, 2005:15, 2006:4}; MUNITIONS_FIXES = {'carabine': 16}. Runtime `loot_tables()`: 51 common weapons (rarity 1:4, 2:10, 3:15, 4:14, 5:8), 9 special (1321,1322,1331,1332,1451,1452,1453,1671,1672), 15 exotic (flame 1621-1623, arch 1631-1632, gatling 1641-1642, dcp 1651-1652, photon 1661-1663, laser 1681-1683), ammo [2001,2002,2003,2005,2006].

Rarity naming (weapon tiers): `普通` Common (r1), `精良` Fine (r2), `稀有` Rare (r3), `史诗` Epic (r4), `传说` Legendary (r5). Rarity for a gun id is stored in the matching `ca_info_item` row, not in `ca_info_gun`.

Merged-only rows (from `armes_bt.json`): `1542` `carabine` "Carabine de chasse (Epique)" gun_type 5, max_damage 90, capacity 1, bullet_type 2003, rarity 4; `1543` "Carabine de chasse (Legendaire)" max_damage 100, rarity 5. Old clients get 1502/1503 instead (`objets.ARMES_BT = {1542: 1502, 1543: 1503}`).

Full joined table (id, family, zh name, gun_type, rarity from `ca_info_item`, max damage per pellet, pellets, magazine, reload s, shot interval s, ammo item, AoE radius dm):

{{GUN_TABLE}}

Remarks: the rarity column is joined from `ca_info_item`; for `13001` (uav) and `920019` (disturb_audio) that row is type 13 / type 20 (trap 901) rather than type 1, so they are not lootable guns (`objets.is_gun`). `we` 1011 — tool, 999 ammo, 10 dmg, reload 3.0, cadence 0.6; `ak47` 1441–1444 balanced to cadence 0.18 s by `EQUILIBRAGE` (base table says 0.13); snipers: AWP 100/107/115 dmg, 5/8/10 rounds; `plasma` 1321/1322 hold 10/12 with `reload_time` 3.5/3.4 and `special_field recovery_time:0.2`; energy weapons (flame, arch, gatling, dcp, photon, trpg, laser, uav, throwables) have no `bullet_type` (infinite reserve) and mostly `capacity_ex` 1–40.

#### 3.3.2 `ca_info_item` — 2473 raw / 2476 merged, 34 fields

Combat/pickup item table (distinct from the lobby cosmetic table `ca_info_game_item`; the two share numeric ids for guns, which is why `partie.py` warns they are different namespaces). Fields: `item_id, name, desc, icon, item_class (2445 rows), type, sub_type, rarity, max_stack, can_drop (425: 1 normal, 2 drop-restricted/trap), equip_slot_list (350: [101,102] weapons 312, [105] throwables 32, [103] melee 4), elt_slot_list (314: accepted ammo types, e.g. [1,2,3] for rifles, [2,3], [1,3]), gameitem_id (2268 → lobby item id for type 10), model_path/model_path_lod1, drop_scale/drop_roll_angle/drop_sound_effect, pickup_height/pickup_mod/pickup_sound_effect, priority, picklist_desc, property_desc (28), trap_id (28), need_capacity, durability_max (4), bound_elt (17), use_button, use_sound_effect, map_icon/opened_map_icon, fashion_path (3), item_type (196), item_class`.

Distributions:
- `item_class`: 4 = **2005** (lobby cosmetics mirrored from game items, `type=10`), 2 = **370** (equipables: weapons, consumables, throwables, placeables), 3 = **31** (bag: ammo/materials), 5 = **27** (trap items), 6 = **5** (essences: 4601, 4602, 4901, 7031, 140000), 8 = **4** (blessings 7039–7042), 1 = **2** (1001 hammer, 1011 WE), 7 = **1** (7038 revive balloon). In code: `CLASS_EQUIP=2, CLASS_BAG=3, CLASS_TRAP=5, CLASS_ESSENCE=6`.
- `type`: 10 = 2268 (cosmetic reference), 1 = **87** (equipable weapons: 84 base gun ids — 77 real guns plus 7 throwables 1801–1806/12001 — plus melee 1001/1002/1003 which have no `ca_info_gun` row), 7 = 37 (materials), 4 = 25 (consumables/skills), 20 = 22 (trap items incl. 920019 disturb_audio), 9 = 17 (crates/airdrops 9001–9115), 2 = 6 (ammo 2001,2002,2003,2005,2006,2007), 13 = 4 (uav 13001 + vehicle skills 150000–150002), 6 = 4 (vehicle seats 6001–6004), 12 = 2 (turret 12002, wrecker 12003), 11 = 1 (140000 costume box). Note: `ca_info_gun` rows 13001 (uav) and 920019 (disturb_audio) exist in `ca_info_item` as **type 13** / **type 20 (trap 901)**; `objets.is_gun()` requires `ca_info_item.type == 1`, so the server never treats them as lootable guns; `loot_tables()` counts 51+9+15 = 75 gun items (plus 1005 frost blade via `lame.py` roll).
- `rarity`: 1:81, 2:198, 3:535, 4:1514, 5:145.
- `max_stack`: 1 (2397), 5 (23), 999 (16), 10 (8), 9999 (8), 3 (7), 15 (5), 2 (3), 240 (2), 6 (2), 300 (1: ammo 2001), 60 (1: ammo 2005). `elt_slot_list` value counts etc.
- `sub_type`: 130 (1544, cosmetic), 120 (358 cosmetic), 100 (263 cosmetic), 110 (105 cosmetic), 70 (34 materials), 16 (24 launchers/energy/special guns), 200 (23 traps), 14 (21 rifles), 90 (17 crates), 13 (10 SMGs incl. plasma/pricker), 11 (9 pistols), 7 (7 throwables), 15 (7 snipers), 12 (6 shotguns), 20 (6 ammo), 40 (6 heals: 4001–4005, 7204, 7205), 41 (4 shields), 60 (4 vehicle seats), 71 (4 currency/material: 7100–7103), 10 (3 melee: 1001–1003; 1005 frost blade = 10), 210 (3 vehicle skills), 42 (2 ghillie/7024), 46 (2 essence), 47 (2 4701/4801), 49 (2 energy), 122 (1 wrecker), 140 (1 gift box), 43 (1), 44 (1), 45 (1).

Categories in practice:
- **Weapons** (type 1, 87 base rows): 77 guns with `sub_type != 7` (all 86 base `ca_info_gun` rows minus uav 13001 / disturb_audio 920019 which are type 13/20 here, minus 7 throwables) + 7 throwables 1801–1806, 12001 (sub_type 7, slot 105, max_stack 10/5) + melee 1001 大锤 / 1002 大刀 / 1003 双刀 (sub_type 10, slot 103, `ca_info_close_combat` 1001–1003, no `ca_info_gun` row); merged table adds 1005 (frost blade, sub_type 10, slot 101/102, `ca_info_gun` 1542/1543 carabine 90/100 dmg).
- **Ammo** (type 2, class 3): 2001 9 mm (stack 300, used by pistols/SMG/VSS), 2002 5.56 mm (stack 240), 2003 7.62 mm (stack 240), 2005 12-gauge (stack 60), 2006 rocket (stack 15), 2007 arrow (stack 999, unused by guns).
- **Consumables** (type 4): heals 4001 bandage (+15 hp, +30 signal; consume 3.0 s), 4002 medkit (full hp/signal; 6.0 s), 4003/4004 vehicle versions; shields 4101 shield mix (+50 shield, consume 5.0), 4102 shield drink (juice buff 7, 3.0 s), 4103 small shield mix (+25, 2.0 s); 4201 ghillie bush; 4301 skin potion; 4401 airstrike remote; 4501 mohe box; 4601/4602 essence shards (+25 shield each, class 6); 4701 life crystal (revive 10 s after death); 4801 hearthstone (underground return); 4901/4902 energy; 5001 wings fragment; 7024 cold core; 7204/7205 event food; 920022 drink; 920026 anniversary cake; 20019 signal booster (trap 21).
- **Materials** (type 7): wood 7001, stone 7002, iron 7003, ice crystal 7004, lava 7005, elements 7011–7015, rare gold 7020, composite plate 7021, ice 7023, vehicle mat 7026, energy crystals 7030–7031, blessing items 7032–7034 / 7039–7042, skateboards 7025/7035–7037, revive balloon 7038, medals/currency 7100–7103, food props 7200–7203.
- **Traps** (type 20, class 5, `trap_id`): 22 items 20000–20020, 920019, 920025 (see `ca_info_trap`).
- **Crates** (type 9): 9001 box, 9100 chest, 9101 star chest, 9102 airdrop, 9103–9108 special chests, 9109 medal receiver, 9110–9112 altar airdrops, 9113–9115 event airdrops.

#### 3.3.3 `ca_info_game_item` — 16218 raw / 17118 merged, 93 fields

Lobby/cosmetic item table. Numeric-keyed id → object. Fields: `id, name, rarity (1..5), type, content (zh category label), desc, icon, big_icon, slot, gender (1 M, 2 F, 0 both), group (base id for timed variants, 12850 rows), item_list (2052 rows: parts of an outfit), item_id (12791: link to ca_info_item for mirrored combat items / reverse link), model_path/lod_model_path/default_mtg/default_mtg_show/default_skin_path/lobby1_mtg_show, camera/camera_fov/fit_type/ui_scale/rotation/rotation_type, dance_action/dance_during_time/dance_type (948 dance rows), score, expired (12858 rows), display_on, is_gen_tmp, reward_id_ls (62), gifts (45), use_method/use_args (10/15), vehicle_appearance (21), show_action, pair_item, socket, doodle_* (719–734), skin_sfx, glider_control, handbook_display_on, source_tips, music_path, etc.`

Counts: 16218 base → **17118** merged (+897 `objets_cd` ids ≥ 20007 etc., +3 `objets_noel`: 12090/12091/12092). 4268 rows have no `group` (base items); the rest are duration variants. Rarity distribution: r1 252, r2 1801, r3 4559, r4 8858, r5 748.

Type map (label from `share_game_item.ITEM_TYPE_*` and Chinese `content`):

| type | constant | n | content / slot | sample names |
|---|---|---|---|---|
| 1 | GUN_SKIN | 1607 | 枪械皮肤 gun skin (1411), 投掷物涂装 throwable skin (126), slot = weapon key (ak47 100, pump 91, ts 91, scar 86, vss 79, xm8 74…) | 黄金 (golden pistol skin) |
| 2 | HOE_APPEARANCE | 639 | 近战武器 melee/tool (457), 析构机皮肤 WE skins (180), slot `hoe` | 大黄蜂机器人, 消防栓锤 |
| 3 | CLOTHES_SUIT | 1944 | 时装套装 outfit set, slot `clothes_all`, `item_list` parts | 灰度迷彩 |
| 4 | CLOTHES_PART | 6328 | 帽子 hair/hat 2204 (clothes_hair 2182), 裤子 leg 1942, 上衣 upper 1936, 脸部 face 179, etc. | 红色头发 |
| 5 | PARACHUTE | 490 | 降落伞/滑翔伞, slot `parachute` | 红色滑翔伞 |
| 6 | STRUCTURE_DOODLE | 734 | 建筑涂鸦, slot `doodle` | 鬼脸 |
| 8 | MUSIC_DANCE | 948 | 动作 dances, `dance_type` 3 full / 1 creator gesture, `dance_during_time` | 害羞 |
| 9 | HALL_SCENE | 3 | 大厅, slot `hall_scene` | 默认大厅, 金色殿堂, 风车小镇 |
| 10 | VIRTUAL | 21 | currencies/currencies: 金币 12000, 经验 12001, 勋章 12002, 星币 12003, 钻石 12004, 碎片 12006/12007, 星章 12008, pass exp 12012–12018, 徽记 | 金币 |
| 11 | CLOTHES_BASE | 8 | 角色外观, slot `clothes_base` (16/17/11000–11005) | 欧美男外观 |
| 12 | CLOTHES_WIDGET | 2251 | 挂件 accessories (2228): clothes_back 1199, glasses 366, mask 274, head 220, tail 144, arm 12 | 口罩 |
| 14 | REWARD_BOX | 17 | 礼包 chests | 木质宝箱, 金质宝箱 |
| 15 | RATING_TICKET | 1 | 打分券 12005 | 打分券 |
| 16 | FOOTMARK | 55 | 足迹, slot `footmark` | 星星 |
| 17 | CONSUMABLE_BOX | 41 | 礼包/物品 | 回归礼盒 |
| 18 | EXCHANGE_TICKET | 56 | 道具 (discount coupons, event tokens, 大黄蜂车钥匙 12040, 破晓者碎片 12056) + Christmas 12090 | S5豪华折扣券 |
| 19 | GIFT_BAG | 24 | 礼包 | 夏日主题特惠礼盒 |
| 20 | NOTICE | 42 | 播报 broadcasts, slot `broadcast` | 流光闪 |
| 22 | ANIM_BG_MUSIC | 13 | 音乐 music00.. | music00 |
| 23 | DANCE_ICON | 9 | 图标 | icon00 |
| 24 | GIFT_BAG_V2 | 13 | 礼包 r5 | 银臂博士礼包 |
| 25 | TASK | 1 | 先锋密令 12021 | 先锋密令 |
| 26 | BUFF | 9 | 双倍金币/经验卡 | 双倍金币卡（1天） |
| 27 | DISCOUNT | 6 | 折扣卡 4–7折 12024… + Christmas coupons 12091/12092 | 折扣卡（4折） |
| 28 | CONSUMABLE_GIFT_BAG | 2 | 夏日主题礼盒 | 夏日主题礼盒 |
| 29 | DAWN_BREAKER | 94 | 破晓者/时装套装 r5, slot `clothes_all` | 灰烬使徒尼斯 |
| 30 | SKATEBOARD | 13 | 滑板, slot `skateboard` | 滑板, 喷射滑板 |
| 31 | CHINA_SHOP_GIFTBAG | 82 | 礼包 | 近卫战警礼包（男） |
| 32 | CHINA_SHOP_BOX | 3 | 前线补给箱, 精英时装补给箱, 枪械皮肤补给箱 | 前线补给箱 |
| 33 | STREAK | 10 | 飞行轨迹, slot `streak` | 烟雨流光 |
| 34 | VEHICLE_SKIN | 58 | 载具, slot `vehicle_skin` | 经典山地车, 警车 |
| 35 | SPECIAL_CAN_USE_ITEM | 1 | 改名卡 12050 | 改名卡 |
| 36 | PROP | 1 | 易容卡 12051 | 易容卡 |
| 37 | CAR_SKIN | 23 | 载具, slot `car_skin` | 蓝色轿车, 大黄蜂 |
| 38 | REWARD_PREVIEW_BOX | 2 | 大黄蜂初级/高级时装宝箱 | — |
| 39 | DAILY_SALE | 4 | 稀有外观碎片礼包 etc. | 稀有外观碎片礼包 |
| 40 | SPRITE_SKIN | 5 | 精灵, slot `jxw` | 光影记录 |
| 200 | COLLECT_ITEM | 14 | 双倍金币卡, 火箭筒, AWP狙击枪 | — |
| 201 | ACTIVITY_SPECIAL | 22 | 大锤, 魔盒, 稀金元素, SCAR步枪 | — |
| 202 | HEAD_FRAME | 523 | 头像框 (170 base, 6 rarities) | S2初心青铜头像框 |
| 203 | SHOW | 2 | 巅峰赛皇冠 (perm / 7 days) | 巅峰赛皇冠（永久） |
| 204 | LOADING | 64 | 过场图 loading screens r3 | 过场图 |
| 903 | SUPREME_SUPPLY | 4 | 太空旅行者礼包 r5 | 太空旅行者礼包 |
| 907 | FLYING_MOUNT | 30 | 降落伞 r5 (冰霜雏龙) | 冰霜雏龙 |
| 910 | GIFT_BAG_COUPON | 1 | 礼包券 912000 r5 | 礼包券 |

(Types 7 FLIGHT_EFFECT, 13 BOX, 21 DANCE_CREATOR, 905 ORANGE_OUTFIT are defined in `share_game_item` but have 0 rows.)

Timed variants: `name（1天）`, `（3天）`, `（7天）`, `（30天）` share `group = base id`, have `expired` seconds (e.g. 604800 = 7 days, 172800 = 2 days) and no `display_on`. `objets_cd` adds 897 rows (ids 20007+, icons under `ui1/icon/item168/9…`, French/Chinese mixed names like "水の轨迹"), `objets_noel` adds 3 (see §4.3).

#### 3.3.4 `share_game_item` — 193 constants (client/server shared enum)

Categories and notable values:
- **Type sets & slot maps**: `ITEM_TYPE_ID_TO_SLOT` (2 hoe, 3 clothes_all, 5 parachute, 6 doodle, 7 flight_effect, 8 music_dance, 9 hall_scene, 11 clothes_base, 12 clothes_mask, 16 footmark, 20 broadcast, 30 skateboard, 33 streak, 34 vehicle_skin, 37 car_skin, 40 jxw, 907 parachute), `APPEARANCE_ITEM_TYPE_SET` {1,2,5,7,9,30,34,37,907}, `CHARACTER_ITEM_TYPE_SET` {2,5,6,7,20,30,907}, `CLOTHES_ITEM_TYPE_SET` {3,4,11,12,29}, `SUIT_ITEM_TYPE_SET` {3,29}, `VEHICLE_TYPE_SET` {34,37}, `DANCE_ITEM_TYPE_SET` {8}, `FLY_ITEM_TYPE_SET` {5,907}, `GIFT_BAG_TYPE_SET` {31,903}, `CONSUMABLE_BAG` {17,28}, `DAILY_SALE_TYPE_SET` {39}, `UNIQUE_ITEM_TYPE_SET` [910], `CLOTHES_SLOT_SET` (17 slots), `FIXED_SLOT_SET` [hair_type, face_type, hair_color, skin_color], `CLOTHES_ALL_PART` {face,hair,leg,upper}, `CHARACTER_SCORE_SLOT_SET` {doodle,hoe,parachute,skateboard}, `HOE_APP_SUBTYPE_TO_ITEM_ID` {1:1001, 2:1011, 3:1002, 4:1003}.
- **Every game-item type constant**: `ITEM_TYPE_GUN_SKIN 1`, `HOE_APPEARANCE 2`, `CLOTHES_SUIT 3`, `CLOTHES_PART 4`, `PARACHUTE 5`, `STRUCTURE_DOODLE 6`, `FLIGHT_EFFECT 7`, `MUSIC_DANCE 8`, `HALL_SCENE 9`, `VIRTUAL 10`, `CLOTHES_BASE 11`, `CLOTHES_WIDGET 12`, `BOX 13`, `REWARD_BOX 14`, `RATING_TICKET 15`, `FOOTMARK 16`, `CONSUMABLE_BOX 17`, `EXCHANGE_TICKET 18`, `GIFT_BAG 19`, `NOTICE 20`, `DANCE_CREATOR 21`, `ANIM_BG_MUSIC 22`, `DANCE_ICON 23`, `GIFT_BAG_V2 24`, `TASK 25`, `BUFF 26`, `DISCOUNT 27`, `CONSUMABLE_GIFT_BAG 28`, `DAWN_BREAKER 29`, `SKATEBOARD 30`, `CHINA_SHOP_GIFTBAG 31`, `CHINA_SHOP_BOX 32`, `STREAK 33`, `VEHICLE_SKIN 34`, `SPECIAL_CAN_USE_ITEM 35`, `PROP 36`, `CAR_SKIN 37`, `REWARD_PREVIEW_BOX 38`, `DAILY_SALE 39`, `SPRITE_SKIN 40`, `HEAD_FRAME 202`, `SHOW 203`, `LOADING 204`, `SUPREME_SUPPLY 903`, `ORANGE_OUTFIT 905`, `FLYING_MOUNT 907`, `GIFT_BAG_COUPON 910`.
- **Virtual currency subtypes** (type 10): `VIRTUAL_TYPE_GOLD 1, STAR 2, FREE_DIAMOND 3, EXP 4, MEDAL 5, FRAGMENT 6, RARE_FRAGMENT 7, PASS_EXP 8, PASS_EXP_50 9, PASS_LEVEL 10, EXP_BONUS 11, PASS_EXP_100 12, PASS_EXP_1000 13, TASK_PIECE 14, RARE_SMEDAL 15, BREAKER_FRAGMENT 16, FIGHTTEAM_MEDAL 17, FIGHTTEAM_ACTIVITY 18, PASS_LUXURY 19, WEEKEND_POINT 20, WISH_ENERGY 21`.
- **Currency / buy types**: `ITEM_BUY_TYPE_GOLD 1, STAR 2, DIAMOND 3, MEDAL 4, FRAGMENT 5, RARE_FRAGMENT 6, TEMPLATE 7, CASH 8, RARE_SMEDAL 9, FT_MEDAL 10, GIFT_BAG_COUPON 11`; `BUY_TYPE_KEY` maps 1..6,11 → cost field pairs (`gold_cost`, `star_cost`, `diamond_cost`, `medal_cost`, `fragment_cost`, `rare_fragment_cost`, `gift_bag_coupon_cost`); `ITEM_SOLD_TYPE_GOLD 1, STAR 2`.
- **Characters**: `DEFAULT_CHARACTER_ASIA_MALE 16 / FEMALE 17`, `EUROPE_MALE 11000 / FEMALE 11001`, `LATIN_MALE 11002 / FEMALE 11003`, `AFRICA_MALE 11004 / FEMALE 11005`; `CID_TO_PORTRAIT` (8 ids → `res/ui1/icon/portrait/*.png`: as_m_1, as_f_1, eu_m, eu_f, la_m, la_f, af_m, af_f); `MALE/FEMALE_FACE_ITEM_LIST` [76,78,80,82] / [77,79,81,83]; `MALE/FEMALE_HAIR_ITEM_LIST` [68,70,72,74,84,85] / [69,71,73,75,86,87]; `HAIR_COLOR_LIST` [113,111,112]; `FACE_COLOR_LIST` [100,101].
- **Templates**: `MALE_BATTLE_APPEARANCE_TEMPLATE` / `FEMALE_BATTLE_APPEARANCE_TEMPLATE` — 4 variants each mapping slot→game_item id: common slots `ag 1015, awp 1017, burst 1039, flame 1013, gl 1020, m16 1022, pistol 1000, pump 1024, revolver 1027, rocket 1042, scar 1007, scoped 1010, sg 1032, ts 1035, tsg 1004, clothes_mask 4004 (M)/4005 (F)`; per-variant `clothes_all` 3000–3003 (M) / 3004–3007 (F), `doodle` 7001–7004, `hoe` 2000–2003, `parachute` 13000–13003.
- **Defaults**: `DEFAULT_SLOT_MODEL` {car_skin 21005, footmark 8000, hall_scene 10000, hammer 43, hoe 533, jxw 557, parachute 15, skateboard 18, streak 20000, vehicle_skin 21000}, `DEFAULT_PORTRAIT`, `DEFAULT_DISCOUNT_CONFIG {10: 90}`, `DISCOUNT_BASE_NUM 100`, `DISCOUNT_BASE_RATE 1`, `GAME_USE_OR_CANCEL_ITEM_TIME 1`, `GAME_USE_OR_CANCEL_ITEM_UPPER_LIMIT 1000`, `USER_USE_OR_CANCEL_ITEM_UPPER_LIMIT 2`, `ITEM_DEFAULT_CREATE_TIME 1545883200`, `ITEM_BREAK_TYPE_FRAGMENT 1 / RARE_FRAGMENT 2`, `BREAK_TYPE_KEY`, `FRAGMENT_GAME_ITEM_ID 12006`, `RERE_FRAGMENT_GAME_ITEM_ID 12007`, `RECALL_GAME_ITEM_ID 12021`, `SMEDAL_ITEM_ID_AND_GOODS_ID 12008`, `SHOP_RARE_SMEDAL_GIVE_ITEM_ID 15048`, `DAILY_SALE_CHINA_BOX 2`, `DAILY_SALE_REWARD_BOX 1`, `IEM_TYPE_REWARD_PREVIEW_BOX 38`, `GOODS_TYPE_NORMAL 1 / TIME_LIMIT 2`, `SHOP_BUY_SINGLE 1`, `GMCMD_CANCEL_FASHION_WHITE_LIST` (33 ids), `ROTATION_TYPE_*`, `ITEM_SUB_TYPE_EXCHANGE 1`.

### 3.4 Other tables in detail (summaries + samples)

- **`ca_info_grading`** (25 ids, 8 tiers, thresholds by `score`): tier1 初心青铜 (Novice Bronze): id1 (1,2) no score, id2 (1,1) 1200; tier2 勇气白银 (Courage Silver) 1400/1650/1900 (sub 3/2/1); tier3 无畏黄金 (Fearless Gold) 2150/2450/2750/3050 (sub 4..1); tier4 坚毅铂金 (Resolute Platinum) 3350/3700/4050/4400 (sub 4..1); tier5 不灭钻石 (Immortal Diamond) 4750/5150/5550/5950/6350 (sub 5..1); tier6 星辉枪王 (Starlight Gun King) 6750/7200/7650/8100/8550 (sub 5..1); tier7 暗月枪神 (Dark Moon Gun God) 9000 (sub 1); tier8 破晓至尊 (Dawn Supreme) 9000 (sub 1). `classement.py` uses ids 1–6 for point thresholds (0..8550), and derives 7/8 at ≥9000 (`SOMMET`), 8 reserved for top-5 (`SUPREMES`). French names in `classement.py`: Bronze (1), Argent (2), Or (3), Platine (4), Diamant (5), Maître d'armes (6), Invincible artilleur (7), Artilleur suprême (8).
- **`ca_info_season_exp`** (99 levels): `exp` needed per season-pass level: L1 50, L2 100 … L10 500, L20 1500, L30 2500, L40 4000, L50 5500, L60 7500, L70 10500, L80 14500, L90 19500, L91 20000, L95 24000, L99 28000. (Server `passe.py`/`lobby.py` do not read it; pass level cap `PASS_MAX_LEVEL = 100`.)
- **`ca_info_build_skill`** (5 levels): `build_cost` 10 all; `carry_capacity` 2000/2500/3000/3500/4000; `level_up_cost` 100/300/600/1800/-1; `rapid_build_charge_time` 20.0; `rapid_build_charges_max` 1/2/2/3/3; `structure_level` 1..5.
- **`ca_info_build_elf`** (13 recipes for the companion crafting wheel; `pieges.py`): columns build_time (2–3 s), cost (2–8), item_cost [[7023,1],[1801,1]] only for recipe 1, item_id output, name, order, weapon_order, type (1 weapon/utility, 2 trap, 3 throwable), exclude_mode. Entries: 1 冰冻手雷 (ice grenade 1804, from 7023×1+1801×1, cost 0), 2 可乐推进器 (cola rocket 20010, cost 6, exclude mode 11), 3 弹跳板 (bounce pad 20002, cost 8, exclude 26), 4 替身娃娃 (decoy 20009, cost 2), 5 蜂巢 (beehive 20003, cost 3), 6 充气泵 (inflator 20004, cost 3), 7 兔子箱 (rabbit box 20000, cost 3), 8 定时炸弹 (timed bomb 20013, cost 4), 9 气爆炸弹 (blast bomb 20011, cost 3), 10 护盾生成器 (shield gen 20017, cost 8), 11 磁能护盾 (magnetic shield 20012, cost 4), 12 电击地雷 (shock mine 20008, cost 2), 15 轰炸制导仪 (bomb guidance 20014, cost 8).
- **`ca_info_consume`** (24 item ids): use-time `consume_cd` + effect mapping (`soins.py`): 4001/4003/7204/7205 hp [0.15,0.3] caps 3.0 s cd (can move, max_move_level 2, cancel_range 10) except 4003 cd 3.0 no move; 4002/4004 hp [1.0] cd 6.0 no move (4004 cd 6.0 no move); 4005 cd 1.5 empty; 4101 ac (shield) [0.5] cd 5.0 no move; 4102 juice [7.0] (buff 7 = +1 hp +1 shield/s for 25 s) cd 3.0; 4103 ac [0.25] cd 2.0; 4201 ghillie cd 5.0; 4301 df [0.25] cd 5.0; 4501 container cd 3.0; 4601/4602 ac [0.25] cd 0; 4801 hearthstone cd 0; 4901 cd 0; 4902 exp [150] cd 0; 7024 warm_time [180] cd 2.0; 7201 cd 0; 13001 cd 3 empty; 20019 signal [0.3] cd 3.0; 920022 juice [902] cd 3.0; 920026 mixed_medicine [1.0] cd 10.0 (can_move 2). `game_mode_consume_cd`: e.g. 4001 `{"22": 1.5}`. `require_type`/`require_param` caps (e.g. 4001 requires hp cap 1.0, signal cap 1.0). All rows include `anim`, `start_anim`/`end_anim`, `attach_socket`/`socket`, `sfx`, `fail_tip`.
- **`ca_info_trap`** (29 traps; `pieges.py` builds mechanisms from it): columns `name, item_id, material_id (7001 wood / 7002 stone / 7003 iron), max_hp, func_type (1 = trigger/damage trap, 2 = utility/vehicle/movement), cd, effect_time, detect_radius (55 default), params, introduce, detailed_introduction, rarity, prepare, prepare_model/idle_model, client_class, trigger_type, set_type, scale, suitable, vehicle_collision, wall_ex, set_bg, trigger_sfx, voices`. Key rows: 1 兔子箱 rabbit box (item 20000, hp 100, func 1, cd 19 s, radius 55, params interval 0.5 ×3 ×50 dmg), 2 跳舞毯 dance floor (20001, hp 500, cd 19.5, effect 5 s), 3 弹跳板 bounce pad (20002, hp 500, func 2, cd 1.5, effect 0.4), 4 蜂巢 beehive (20003), 5 充气泵 inflator (20004, 20 dmg×1), 6 液氮喷射器 liquid nitrogen (20005, 12×10), 7 太阳战车 sun chariot (20006, hp 5000, func 2), 8 高塔战车 tower chariot (20007, hp 5000), 9 电击地雷 shock mine (20008, 75 dmg, cd 0), 10 替身娃娃 decoy (20009, hp 1, client_class `entity.mechanism.SubstitudeTrap`), 11 可乐推进器 cola rocket (20010, hp 500, `entity.mechanism.ColaRocket`, extra hit_dam 50 / rush_dis 1200), 12 气爆炸弹 blast bomb (20011, dis 50, 50 dmg), 13 磁能护盾 magnetic shield (20012, hp 1500), 14 定时炸弹 timed bomb (20013, hp 750, max_dam 500/min 150/radius 200), 15 轰炸制导仪 bombing guide (20014, max_dam 500/min 160/scan 1000), 16 弹射座椅 ejector seat (20015, func 2, cd 1.5), 17 聚能装置 energy device (20016), 18 护盾生成器 shield generator (20017, radius 30), 19 健康护盾 health shield (20018, effect 30 s, blocks 150), 20 固定弹射座椅 fixed ejector seat (20015, hp 999999, placed at the 31 fixed map positions in `ca_info_trap_fix_pos`), 21 信号增强器 signal booster (20019, +30 signal), 22 山地车 mountain bike (20020, hp 1200), 23–26 skateboards (7025, 7035 fire, 7036 ice, 7037 wind), 27 风之祝福旋风 wind blessing whirlwind (20002, hp 9999, radius 50, friendly), 901 干扰音响 audio jammer (920019, radius 50), 906 派对烟花 party fireworks (920025, cd 200, effect 18, interval 200, calls an airdrop).
- **`ca_info_trap_fix_pos`** (31 entries): all `trap_id: 20` (fixed ejector seats), `pos` triplets around the map (e.g. 1 `[-14888.947266, 1749.998901, 14620.390625]`, 10 `[502.78, 982.50, 10373.00]`, 11 `[7317.88, 1574.25, 8612.51]`).
- **`ca_info_revive_points`** (13): `{id: {direction: 0.0, position:[x,y,z]}}` — 1 `[-11251.46, 1527.87, 11430.05]`, 2 `[-8446,1120,10284]`, … 13 `[5210,1213,-11116]`. Used by `rappel.py` (Duo/Squad revive points) and `partie.py` fallback spawns.
- **`ca_info_vehicle_points`** (66): `{id: {position:[x,y,z]}}` — e.g. 1 `[-11390, 1328.76, 10505.89]`, 10 `[10831.4, 1192.66, 5282.04]`, 11 `[2706.05, 945.0, 6517.63]`. Used for map vehicle spawns and endgame spawn candidates.
- **`ca_info_conquer_zone`** (5 control points, 纷争领域 Conquest): radius_xz 86, lower/higher altitude band, world_pos, buff_content: 1 风据点 wind `[-11724,1588,-10616]` (every 2 s +1 of every ammo type), 2 土据点 earth `[-10388,840,-15541]` (every 10 s +1 composite plate), 3 水据点 water `[-8632,897,-8801]` (every 1 s +1 HP), 4 火据点 fire `[-6552,1225,-13367]` (every 3 s +2 shield), 5 雷据点 thunder `[-9201,1090,-12644]` (+25 % move speed).
- **`ca_info_death_mode_zone`** (18 named zones in 4 categories; 18 rows): category 1: 天堂酒庄 "Paradise Vineyard" [4359,-2987] r3000, 天空眼 "Sky Eye" [-13547,488] r3500, 顽皮兔之家 "Naughty Rabbit House" [-383,10760] r3000, 月色棕榈 "Moonlit Palm" [3093,4611] r3500; cat 2: 密泉 "Secret Spring" [-7684,-8295] r3000, 风车谷 "Windmill Valley" [-11129,-13717] r3500, 静夜灯塔 "Quiet Night Lighthouse" [3100,-11650] r3000, 日照庄园 "Sunny Manor" [13364,-1480] r2500, 西溪湖 "West Creek Lake" [-6704,4794] r3000, 海岸村 "Coastal Village" [13054,11717] r3000; cat 3: 呼啸山庄·西 "Wuthering Heights West" [-15500,10932] r3000, 狮心遗迹·北 "Lionheart Ruins North" [-3413,1620] r2500, 日照庄园·西北 "Sunny Manor NW" [8939,1024] r2500, 密泉·东 "Secret Spring East" [-2922,-10099] r2000; cat 4: 密泉·西北 [-13169,-11458] r2000, 狮心遗迹 [-4263,-2163] r2500, 出生岛 "Spawn Island" [13717,-9741] r1800, 顽皮兔之家·东 [5516,10793] r2000. (Coordinates match `bataille/bots.py VILLES` French names.)
- **`ca_info_game_mode`** (29 modes; ids 1–26, 28, 29, 30; id 27 absent). Key fields game_mode, title, content/content2/mode_desc/rule_desc (zh descriptions), alt_battle_ids, has_robot, is_show_in_handbook, room_default_player_num/room_max_player_num, show_order, icon/pic paths, vehicle_cfg. Titles: 1 百人经典 "100-player Classic" (battle 1008, robot 1, 100/200), 2 勋章大乱斗 "Medal Brawl" (1016, robot 1, 60/60, handbook), 3 新手模式 "Novice Mode" (1011,1017; 20/20), 4 躲藏模式 "Hide Mode" (50/50), 5 爆破模式 "Demolition" (robot 1, 100/200), 6 靶场 "Shooting Range" (1008, 20/20), 7 守护队长v2 "Guardian Captain v2" (100/100), 8 快速模式 "Quick Mode" (20/20), 9 靶场 Range (1008), 10 决胜足球 "Decisive Football" (22/22), 11 战车模式 "Chariot Mode" (robot 1, 100/200), 12 地图测试模式 "Map Test" (battle 1014, 100/200), 13 周末巅峰赛 "Weekend Peak" (100/100), 14 三军对垒 "Three-army Battle" (30/30), 15 地底冒险 "Underground Adventure" (robot 1, 100/200), **16 百人经典 "100-player Classic"** (battle 1016, robot 1, handbook, 100/200, the only mode the server launches), 17 决胜足球v2 (22/22), 18 纷争领域 "Conquest" (40/40), 19 大黄蜂战场（旧） "Bumblebee Battlefield (old)" (48/48), 20 绝境突围 "Desperate Breakout" (20/20), 21 决胜足球 (22/22), 22 红蓝激斗 "Red vs Blue" (handbook, 30/30), 23 百人经典（原勋章版） (robot 1, 30/30), 24 百人经典（信标版） "Beacon version" (robot 1, 30/30), 25 筑梦乐园 "Dream Park" (1016,1019, 100/100), 26 大黄蜂战场 "Bumblebee Battlefield" (robot 1, 60/60), 28 周末巅峰赛 (100/200), 29 狙击精英 "Sniper Elite" (robot 1, 10/10), 30 跳跳乐 "Jump Jump" (10/10).
- **`ca_info_china_shop`** (94 raw / 128 merged) + **`ca_info_china_rand_rule`** (1170 raw / 1808 merged): gacha banners (`buy_type1` 1/2/5/9 = currency, `single_cost1`/`ten_cost1`, `random_id` → pool of `ca_info_china_rand_rule` rows with `item_id`, `weight`, `can_repeat`, `gender_limit`, `lower_limit`/`upper_limit`, `is_special_reward`, `rerandom_id`; `guarantee` = pity count). Sample rule 101000001: `{can_repeat 1, gender_limit 0, item_id 1001, lower_limit 1, random_id 1010000, rerandom_id 0, upper_limit 1, weight 10}`; sample banner 14000 `{buy_type1 1, random_id 1010009, single_cost1 1888}`. `objets_cd` adds 34 banners (e.g. 914033: buy_type1 9, guarantee 41, random_id 9500000, rate_show [1,4,14,81,0], single_cost1 1, ten_cost1 9) and 638 rules (random_id 9500000+; e.g. 950000001: item 93006, is_special_reward 1, weight 600).
- **`ca_info_fightteam_box`** (10 clan chest levels): `{need_act, reward1, reward2, reward3}` — 1 `{300: [100730,100760,100780]}`, 2 `{660: [100731,100761,100781]}`, 10 `{7500: [100739,100769,100789]}`.
- **`ca_info_fightteam_shop`** (20): `{buy_type:[10], ft_medal_cost, item_id, item_num, week_cnt_limit_cn}` — 1 `{400, 700902, 1, 5}`, 10 `{2500, 1128, 1, 1}`, 11 `{3000, 3022, 1, 1}`. `clan_jeu.py` filters `BOUTIQUE_RETIREE`.
- **`ca_info_game_item_exchange`** (23 raw / 24 merged): `{item_id, item_cnt, exchange_item_id, exchange_item_cnt, on_time, off_time}` — 1..23 mostly 30× item 12056 (破晓者碎片) → suit 3083/3084/…; 3/4 event boxes; 5–13 特典纪念币 12060 → cosmetics; merged adds id 24 = 5000 × 12090 (Christmas gift) → 1 × 12091 (coupon).
- **`ca_info_reward`** (615): `{reward_id, daily_limit, normal_reward_items:[{item_id,item_cnt,probability}], rand_reward_items_ls}` — e.g. 10000 `[{12000,163,10000},{12000,163,5000}]`; 100001 `[{12003,50,10000}]`; used by lobby missions/clan.
- **`ca_info_shop`** (554 raw / 1177 base+CD / **1905 runtime**): goods lines `{item_id, buy_type[], valid, diamond_cost, diamond_prime_cost, star_cost, gold_cost, limit{}, on_time, off_time, order, type (all 1), can_give, desc, no_display, bt_jour}`. Base buy_type distribution: [0] 168 (not for sale), [3] diamond 136, [2] star 86, null 74, [11] gift-bag coupon 50, [1] gold 35, [2,3] 4, [3,6] 1; valid: 474 valid / 80 missing (invalid). `objets_cd` adds 623 new and overrides 56 (diamond prices, valid 1, can_give 1, desc, order 3). `boutique_jour` adds 728 new + replaces invalid 58 (all 786 with `bt_jour=1`, `no_display=1`, `diamond_cost = daily price`). Runtime: 1905 entries, 1883 valid, 786 `bt_jour`. Sample rotation row 1000: `{id 1000, item_id 1000, valid 1, buy_type [3], diamond_cost 960, diamond_prime_cost 960, no_display 1, bt_jour 1, can_give 0, limit {}, type 1}`.
- **`ca_info_shop_bundle`** (4): 1 大黄蜂外观包（男） item_id 18001, item_ls [3168,13045,4782,9972], show_list [3168,4782]; 2 female (18002); 3 大黄蜂武器包 (18003, [1184,1185,2059]); 4 大黄蜂时尚包 (18004, [36,37,38,35,39], show_list [7108]); `recommend_type [2]`.
- **`ca_info_temperature_const`**: full content in §3.2.9.

---

## 4. `data\*.json` (non-table data files)

### 4.1 `armes_bt.json` (12 800 B) — BT Revival custom weapons

Top-level keys (4): `ca_info_close_combat` (1), `ca_info_gun` (2), `ca_info_item` (3), `lame_givre` (16 tuning fields). Merged into tables by `gamedata.table()`; `lame_givre` read directly by `bataille/lame.py::reglages()`.

- **`lame_givre`** (frost blade, item 1005): `{objet: 1005, degats: 25, cadence: 0.5, portee: 30.0, rayon: 7.0, charges: 3, recharge: 8.0, dash_degats: 60, dash_distance: 150.0, dash_duree: 0.28, dash_rayon: 13.0, dash_charge: 0.35, elan_angle: 38.0, elan_duree: 0.13, elan_portee: 75.0, elan_arret: 15.0}`. (Note: `lame.py` docstring says "20 secondes" recharge, data says 8.0; `lame.py` CHANCE = 0.015 drop chance, only legendary; falls back to SCAR legendary `1415` for old clients; game version 2.)
- **`ca_info_item` 1005**: `{name "Lame de givre", desc "Frappe, fonce, recommence", rarity 5, type 1, sub_type 10, item_class 2, max_stack 1, can_drop 1, equip_slot_list [101,102], icon 1005, priority 1494, model_path structure_res/bt_armes/lame_givre/lame_givre.gim, model_path_lod1 ..._lod01.gim, picklist_desc "Arme de corps a corps", pickup_height 4.0}`.
- **`ca_info_close_combat` 1005**: `{weapon_id 11, name "Lame de givre", attach_socket "blade", action_time 1.2, attack_interval 0.5, attack_lengh 30.0, radius 7.0, attack_height_offset 13.0, shape_delay 0.1, shape_time 0.2, switch_time 0.5, is_reboundable false, can_hit_terrain 1, hit_effect "effect/demo/scene_jz_shouji_01.sfx", hit_effect_size 1.0, rebound_interval [0.1,0.3]}`.
- **`ca_info_gun` 1542 / 1543** ("Carabine de chasse" hunting rifle, French names in table, gun_name `carabine`, gun_type 5 sniper, weapon_id 1, sub_type 15, bullet_type 2003, capacity 1, capacity_ex 1, reload_time 2.4, max_boom_time 3.0, shoot_anim_time 0.6, bullet_speed 3000, bullet_gravity 0.0, pc_bullet_gravity 73.5, fire_range 8000, max_damage **90** (1542) / **100** (1543), instant_hit 0, `be_rebound_pct 0.4`, `auto_shoot_distance_sight 3620`, `yaw_hit_distance 3620.0`, `zeroing_distance "500"`, `start_distance 2500`, `strong_distance 750`, `tips_*`, `gun_des "Carabine a un coup : une balle, puis il faut recharger."`, `special_field` absent, `switch_time 0.5`, `unaim_time 0.2`, `zoom_scale 1.0`, full recoil/anim/sound fields like other guns).
- **`ca_info_item` 1542 / 1543**: rarity **4** / **5**, type 1, sub_type 15, item_class 2, equip_slot_list [101,102], elt_slot_list [1,3], icon 1541, priority 1496 / 1495, model `structure_res/bt_armes/carabine/carabine.gim`, `picklist_desc "使用7.62毫米子弹"`, desc "Une balle, un tir". `objets.py`: `ARMES_BT = {1542: 1502, 1543: 1503}`, `ARMES_BT_VERSION = 2`, `ARMES_BT_DEPUIS = {1542: 1, 1543: 1}`.

### 4.2 `objets_cd.json` (875 453 B) — revival content/override patch over client tables

Top-level keys (7):

| Section | Entries | Shape | Purpose |
|---|---|---|---|
| `ca_info_china_rand_rule` | 638 | same as table | extra gacha pools (random_id 9500000+, ids 950000001+), weights, special rewards |
| `ca_info_china_shop` | 34 | same as table | extra gacha banners (ids 914033…, buy_type1 9, costs 1/9, guarantee e.g. 41/32, rate_show) |
| `ca_info_game_item` | 897 | same as table | added lobby cosmetics (ids 20007… with French/Chinese names, icons `ui1/icon/item168/9…`), merged into `ca_info_game_item` |
| `ca_info_shop` | 679 | goods line | shop rows for items the original shop lacked: `{id, item_id, desc, buy_type [3], diamond_cost, diamond_prime_cost, can_give 1, valid 1, limit {}, on_time "", off_time "", order 3, type 1}`; 56 override base rows |
| `ca_info_streak` | 21 | `{item_id, effect1..4, socket1..4}` | flight-trail effects; no base table in `data/tables`, never read by server code |
| `corrections` | 21 | `{id: {icon and/or gender}}` | post-merge patches for `ca_info_game_item`: 13059 icon, 4633/4701/4702/5025… icons, 17575–17580 gender 1/2 |
| `danses` | 3 | `{offertes: [9900,9950], valides: {"1": 81 ids, "2": 76 ids}, vendues: 94 ids}` | dance gating for `gamedata.dance_ids()` / `danse_valide()`: offered classics 9900 (male) & 9950 (female); valid full dances per gender (ids 9900–915018); sold set |

Sample entries: game_item 20007 `{content 飞行轨迹, desc 将水片洒满天空与大地, display_on 1, icon ui1/icon/item168/91920007.png, id 20007, is_gen_tmp 0, item_id 200007, name 水の轨迹, rarity 4, score 7, slot streak, type 33}`; shop 10000 `{buy_type [3], can_give 1, desc 害羞, diamond_cost 120, diamond_prime_cost 120, item_id 10000, limit {}, valid 1, order 3, type 1}`; correction 17575 `{gender: 1}`.

### 4.3 `objets_noel.json` (1 668 B) — Christmas event patch, full content

```json
{{FILE:objets_noel.json}}
```

`noel.py` constants: `CADEAU 12090`, `COUPON 12091`, `COUPON_ENTAME 12092`, `ECHANGE_COUPON 24`, `CADEAUX_PAR_COUPON 5000`, `CADEAUX_ELIMINATION (10, 25)`, `CADEAUX_COFFRE (30, 60)`, `PART_COFFRES_NOEL 0.125`, festival 28 Nov → 7 Jan 05:00 Paris, shop until 14 Jan; env `BT_NOEL`.

### 4.4 `boutique_jour.json` (42 555 B) — daily shop rotation

Shape: `{version: 1, graine: "bt-boutique-du-jour-1", depart: "2026-11-15", heure: 5, ordre: [13 categories], quotas: {cat: n}, articles: {"<item_id>": {"categorie": str, "prix": int}}}`.

- 786 articles, 13 categories: arme 103, danse_h 21, danse_f 20, vol (parachutes) 35, cadre (frames) 79, effet 5, ecran (loading screens) 62, outil (melee/tools) 61, tenue_h (outfits M) 80, tenue_f 68, accessoire_f 109, accessoire_h 88, graffiti 55.
- Price ranges (diamonds = 2× original tier price): accessoire 160–560; arme 360–1776; cadre 360–960; danse 336–400; ecran 360; effet 560–960; graffiti 30–560; outil 360–960; tenue_f 360–960; tenue_h 360–2576; vol 560–13760.
- `ordre` / `quotas`: tenue_f 3, tenue_h 3, arme 5, outil 2, accessoire_f 4, accessoire_h 3, danse_f 1, danse_h 1, vol 1, effet 1, cadre 3, graffiti 3, ecran 2 → **32 items per day**.
- Selection (`boutique_jour.py`): per category ids sorted then shuffled with `random.Random(f"{graine}:{cat}")`; day index `n = (date - depart).days`; for k in range(quota): `ids[(n*q + k) % len(ids)]` (Paris day boundary 05:00, DST-aware). Exposed via `/bt/boutique_jour` HTTP JSON `{jour, fin, maintenant, articles:[{id, prix, categorie}]}`; sold only the day shown, once, via `lobby._prix` (`bt_jour` rows).
- Samples: `1000 {categorie arme, prix 960}`, `10046 {danse_h, 336}`, `10047 {danse_f, 336}`.

### 4.5 `points_interieurs.json` (138 351 B) and `points_interieurs_demo_4096.json` (81 853 B)

Shape: `{source: str, champs: ["x","y_dessus_plancher","z","etage","batiment","escalier","interieur"], points: [[x,y,z,etage,batiment,escalier(0|1),interieur(0|1)], …]}`.
- `points_interieurs.json` = **3912** floor points (2020 `upgrade_4096` map; "3 912 interior floors or shelters in ~800 buildings"; source notes/data/points_butin.json extracted from scene grids). Sample `[-17375.0, 806.25, -15875.0, 0, 0, 1, 1]`.
- `points_interieurs_demo_4096.json` = **2340** points for the 2018 `demo_4096` map (source: PC Aug-2018 `data/destruct/demo_4096/*.mp`). Sample `[-17125.0, 1471.25, 13375.0, 0, 0, 0, 1]`.
- Read by `bataille/butin_carte.py` via `carte_jeu.donnee('points_interieurs', '.json')` (interior loot/chest placement for bots).

### 4.6 `navigation.bin` (4 997 196 B) and `navigation_demo_4096.bin` (3 576 692 B)

Proprietary `BTNAV\x01` format built by `tools/navigation` (ray-cast grid lifted in game):
- 6-byte magic `BTNAV\x01`, 4-byte little-endian header length (`482`), JSON header, then raw typed arrays.
- Header (`navigation.bin` / `navigation_demo_4096.bin`): `version 1, cell 25.0 (2.5 m), origine -20500.0, n 1640` (1640×1640 cells = 4100 m square), `echelle_y 2.0, macro 8, couches 2747012 / 2535704, tableaux [...]`.
- `tableaux`: 10 arrays `[name, dtype, count, byte offset]`: `nb` (|u1, 2 689 600 = 1640²), `y` (<i2, couches), `liens` (<u4, couches), `drap` (|u1, couches), `libre` (|u1, couches), `haut` (<i2, 2 689 600), `relief` (<i2, 2 689 600), `macro_rep` (<i4, 42 025 = 205²) + 2 more.
- Read by `bataille/ia/navigation.py` (lazy background load, `carte_jeu.donnee('navigation', '.bin')`); `formes_<carte>.bin` would be read by `ia/formes.py` but is absent from `data/`.
- Map choice: `carte_jeu.py` — `BT_CARTE` env > `config.CARTE` > `demo_4096` (PREMIERE, default since 20/11/2026); `upgrade_4096` = 2020 map (`navigation.bin`), `demo_4096` = 2018 map (`navigation_demo_4096.bin`).

### 4.7 `ressources_manquantes.json` (51 980 B)

Shape: `{game_item: {id: {name, paths:[…]}}, gun: {}, gun_effets: {id: {name, paths}}, item: {id: {name, paths}}}` with counts **game_item 346**, gun 0, **gun_effets 3** (1671, 1672, 1802 — trailing space in sfx path; not consumed by `gamedata`), **item 23**. Read by `gamedata.missing_models()` (tool res_check.py output); items listed are never given (loot, bots, wardrobe) and never equipped in battle (`battle_item_ok`, `game_item_ok`, `tenue_entiere`, `all_cosmetic_ids`). Sample: `1022 {name 玩具, paths ["weapon/weapon/m16/m16.gim"]}`.

### 4.8 `protos.json` (926 124 B) — protocol dictionary

Shape: `{proto_ver: {PROTO_VER: 276659}, modules: {32 modules: {CMD, DESC}}, messages: [1536 entries: {name, cmd, subcmd, dir 'C'|'S', module, mod, func, desc, body:[…]}]}`. Modules: activity_pto, avatar_pto, breakout_pto, chat_pto, conquer_pto, death_pto, dt_pto, dt_terrain_pto, fight2_pto, fight_pto, fight_tool_pto, game2_pto, game3_pto, game4_pto, game_pto, login_pto, mail_pto, medal_pto, misc_pto, msg_pto, oa_island_pto, playground_pto, present_pto, rank_pto, room_pto, rpc_pto, skill_pto, social_pto, sys_pto, team_pto, vehicle_pto, worldcup_pto. Directions: S 796, C 740; cmd 1..65534. Sample: `{name "C_GAME_ABANDON_WISH_SUIT", cmd 103, subcmd 36, dir "C", module "activity_pto", mod "service.game.activity_msg_handler", func "handle_C_GAME_ABANDON_WISH_SUIT", desc "", body []}`. Read by `nex.py` (message-name ↔ cmd/subcmd mapping for the gateway).

### 4.9 `cacert.pem` (283 932 B)

Mozilla CA bundle for outbound HTTPS (account/cloud/amisfriends sync); not application data.

---

## 5. `saves\*.json` — shapes (no personal data reproduced)

- **`classement.json`** (839 183 B): `{version: 1, saison: 5, bots: [300 objects]}`. Bot fields: `uid` (800001..800300), `nom` (string ≤14 chars, French), `genre` (1: 159, 2: 141), `cid` (8 character ids: 11004×47, 11005×44, 16×43, 11000×37, 11001×36, 11002×32, 11003×31, 17×30), `tenue` (game_item id of a full outfit), `niveau` (6..100), `habilete` (0.25..0.989), `style` (int), `popularite` (int), `pop_semaine` (int), `modes` (dict with keys `"1","2","3","4","duel","endgame","sansconstruction"`, each holding 23 fields (CHAMPS + points): parties, victoires, top10, top25, elims, morts, degats, somme_places, max_elims, temps_total, temps_max, dist_totale, dist_max, constructions, constructions_max, materiaux, degats_constructions, tirs_touches, tirs_tete, elims_tete, gain_place, gain_elim, points), `recentes` (list, 20 max), `record` `[tier, sub_tier, points]`, `percees` (list). Points ranges: mode 1 1000–10660 (avg 3629), mode 2 1000–10905, mode 3 1000–11409, mode 4 all 1000 (not played), duel 1000–10769 (avg 2586), endgame/sansconstruction all 1000. It is generated deterministically by `classement.py` (seed `GRAINE = 20261016`, `UID_BOTS = 800001`), then mutated by virtual games.
- **`compte_compte_709.json`** (12 280 B): account file `{aid, roles:[1 role], sdkuid, created, next_uid}`.
- **`compte_compte_709.nuage.json`** (64 B): cloud-sync flag `{version, sale, classement_sale}`.
- **`parties_en_ligne.json`** (2 B): `[]` (online friends' parties registry).

---

## 6. Reusable reference pack for the CD server

### 6.1 Weapons (`ca_info_gun` + `ca_info_item` + `armes_bt`)

- 88 guns (86 original + 2 revival), 37 families/slots, 5 rarities, 5 ammo types (+ unused arrow 2007). Full per-id stats table in §3.3.1; full raw rows in `data/tables/ca_info_gun.json` (181 fields each).
- Original gun families/ids: pistol 1101-1103, revolver 1111-1113, sp 1121-1123, ts 1201-1203, pump 1211-1213, tsg 1301-1303, sg 1311-1313, plasma 1321-1322, pricker 1331-1332, m16 1401-1403, scar 1411-1415, vhs 1421-1423, xm8 1431-1433, ak47 1441-1444, storm 1451-1453, awp 1501-1503, sasr 1511-1512, vss 1521-1522, rocket 1601-1603, gl 1611-1613, flame 1621-1623, arch 1631-1632, gatling 1641-1642, dcp 1651-1652, photon 1661-1663, trpg 1671-1672, laser 1681-1683, throwables 1801-1806, sensor 12001, uav 13001, disturb_audio 920019, tool WE 1011, melee 1001/1002/1003 (hammer/broadsword/dual blades). Revival adds carabine 1542/1543 (90/100 dmg, 1 round) and frost blade 1005 (25 dmg, 0.5 s, 30 dm reach, 3 charges / 8 s, dash 60 dmg / 150 dm, dash charge 0.35 s, energy 75 dm).
- Damage/ballistics fields per gun: `max_damage`, `bullet_num_per_shot`, `capacity`, `capacity_ex`, `reload_time`, `single_reload_time`, `shoot_anim_time`, `bullet_speed`, `boom_range`, `boom_min_damage` (0.35), `max_boom_time`, `delayed_boom_time`, `fire_range` (8000), `start_distance`, `strong_distance` (falloff bands), `bullet_gravity`, `bullet_time`, `scattering_angle`, `cone_angle`, `instant_hit`, `hit_boom`, `destruct_use`, `special_field`, plus full recoil/spread coefficients and animations. AI ranges/dps reference in `bataille/ia/armes.py` (RANGES, SPREAD, BURSTS, HEARING, SEMI_AUTO_DELAY in dm/s).
- Loot/drop logic reference: `objets.loot_tables()`, `RARITY_WEIGHT {1:35,2:30,3:22,4:10,5:3}`, ammo packs {2001:45, 2002:45, 2003:30, 2005:15, 2006:4}, `roll_lot()` weights (arme 38, munitions 32, soin 20, bouclier 12, grenade 8, materiaux 5, fabrication 9, piege 4), `chest_loot()` (min rarity 2, 2 ammo lots, heal/shield, 30 materials), airdrop picks rarity-5 weapon.

### 6.2 Structures / building

- `ca_info_structure_level` (full in §3.2.5): 3 types (wall 8001, floor 8002, ramp 8003) × 5 levels; max HP up to 440 (wall) / 400 (floor, ramp); build times 4–12 s; HP ramp; revival level-1 override 10 % start + 3 s fill; cost 5 materials/build (original 10); `ca_info_build_skill` carry capacity 2000–4000, rapid-build charges 1/2/2/3/3 every 20 s, level-up costs 100/300/600/1800.

### 6.3 Storm / zone (drama) phases

Full table in §3.2.1; timeline:

| Phase | start s | wait s | shrink s | radius dm → next dm | m | dmg/s | ratio | weather |
|---|---|---|---|---|---|---|---|---|
| 1000 | 0 | 60 | 0 | 34000 → 34000 | 3400 m | 0 | 0.0001 | wind |
| 1001 | 60 | 200 | 180 | 34000 → 12288 | 1228.8 m | 1 | 0.8 | rain, wind |
| 1002 | 440 | 150 | 90 | 12288 → 6144 | 614.4 m | 2 | 1.0 | snow, wind, rain |
| 1003 | 680 | 120 | 90 | 6144 → 4096 | 409.6 m | 3 | 1.0 | lightning, snow, wind, rain |
| 1004 | 890 | 120 | 90 | 4096 → 2048 | 204.8 m | 5 | 1.0 | +lightning |
| 1005 | 1100 | 120 | 60 | 2048 → 1024 | 102.4 m | 5 | 1.0 | +lightning |
| 1006 | 1280 | 90 | 40 | 1024 → 512 | 51.2 m | 5 | 1.0 | +lightning |
| 1007 | 1410 | 90 | 30 | 512 → 0 | 0 | 5 | 1.0 | +lightning |

Airdrops on phases 2, 4, 6 (config); `cercle.py` divides times by `BATTLE_CIRCLE_SPEED`; damage = max(1, round(hurt × BATTLE_ZONE_DAMAGE)); `safe_depth` 200 dm warning.

### 6.4 Maps / scenes / zones

- Maps: battle 1013/1018 range, 1015/1016 "new Star Valley" (`upgrade_4096` scene, bounds ±20000 dm, 100 players, customized 200), 1017 tutorial (scene 115, 1 player, bounds ±17500), 1019 "Beginner's Island" (`cxd`, 100 players). Revival maps: `upgrade_4096` (2020) & `demo_4096` (2018, default), 4100 m square grid, 2.5 m cells, origin −2050 m.
- Spawn/POI data: `ca_info_vehicle_points` (66), `ca_info_revive_points` (13), `ca_info_trap_fix_pos` (31 fixed ejector seats), `ca_info_conquer_zone` (5 control points), `ca_info_death_mode_zone` (18 regions), `points_interieurs*.json` (3912 / 2340 interior floors), `ca_info_temperature_const` (70 campfire points, 4 snow polygons).
- French place names from `bataille/bots.py VILLES` (name, x, z, 3 major): Vignoble du Paradis (4372, −3156, major), Ruines Cœur-de-Lion (−5202, −1616, major), Palmeraie Clair-de-Lune (3805, 6070, major), Domaine Ensoleillé (12775, −1577), Cabane du Chasseur (10155, 5330), Village Côtier (12512, 11675), Maison des Lapins (−730, 10290), Hauts de Hurlevent (−11000, 9500), Île du Lac (−7106, 6013), Œil du Ciel (−13532, 621), Source secrète (−7597, −7216), Vallée des Moulins (−10511, −15189), Phare de la Nuit paisible (3749, −11448). Also `ISLAND_POS = (13722.47, 780.0, -9725.0)` (starting island), `PLANE_Y 8000, PLANE_SPEED 600, PLANE_HALF 14500`, `LOOT_CELL 900, LOOT_RADIUS 2200, LOOT_PER_CELL 3, CHEST_CHANCE 0.24, CHEST_HP 100, CHEST_HIT 50`.

### 6.5 Bots & ranking seeds

- `bataille/bots.py NAMES`: 100 unique French names (Mistral, Brindille, Castor, Zéphyr, Pixel, Galopin, Tornade, Sable, Comète, Baroud, Furet, Lynx, Vortex, Grêlon, Cactus, Moustique, Rafale, Biscotte, Volcan, Ricochet, Hibou, Saphir, Corsaire, Bourrasque, Ouragan, Pépite, Gribouille, Nimbus, Patate, Bricoleur, Marmotte, Truffe, Éclair, Fennec, Bolide, Tonnerre, Caramel, Gargouille, Ninja, Fripouille, Calamar, Cobra, Brioche, Rocaille, Sardine, Dynamo, Mangouste, Barbouille, Toupie, Grizzly, Pistache, Orage, Scorpion, Cerise, Bandit, Moucheron, Zigzag, Chamois, Tempête, Gecko, Caillou, Fantôme, Bison, Myrtille, Renard, Cyclone, Pingouin, Écureuil, Torpille, Blizzard, Croquette, Faucon, Lutin, Pirate, Sirocco, Mustang, Grillon, Noisette, Comète2, Rhubarbe, Panache, Titan, Banjo, Coyote, Frimousse, Kayak, Bourdon, Tapioca, Yéti, Clafoutis, Requin, Macaron, Toundra, Polochon, Vagabond, Bretzel, Chipie, Zébulon, Paprika, Galet). Ranking expands them to 300 unique ≤14-char names with components `SUFFIXES` (Rapide, Sauvage, Rouge, Jaune, Rose, Agile, Féroce, Habile, Magique, Mystique, Tranquille, Solide, Tenace, Lunaire, Solaire, Cosmique, Atomique, Sonique, Turbo, Express), `PREFIXES` (Capitaine, Agent, Docteur, Sergent, Maître, Baron, Super, Mega, Ultra, Mini), `ETIQUETTES` (FR, Pro, Off, Zen, GG, Max, Neo), digits 2–99, `_X_` / `x…x` styles, seeded `random.Random(20261016)`.
- Ranking constants (`classement.py`): `GRAINE 20261016`, `GAME_MODE 16`, `GAME_MODES_PROFIL (2,16,22)`, `MODES (1,2,3,4)` (per-team-size ladders, mapped to `team_mode` 1..4; `MODES_JOUES (1,2,3)` are the ones bots play), `SAISON 5 / 'S05'`, `POINTS_DEPART 1000`, `SOMMET 9000`, `SUPREMES 5`, `NON_CLASSE 999999`, `PAGE 20 / PAGES 5`, `SCORE_GENERAL 1, SCORE_PLACEMENT 2, SCORE_ELIM 3, SCORE_KD 6`, `PAYS 'FR'`, `UID_BOTS 800001`, `RECENTES 20`, `LISTE_DECOR 100`, `DUEL 'duel'`, `DUEL_GAME_MODE 116`, `DUEL_TEAM_MODE 11`, `DUEL_VICTOIRE 50`, `DUEL_MANCHE 10`, `DUEL_VIRTUELS 24`, `ENDGAME 'endgame'`, `SANS_CONSTRUCTION 'sansconstruction'`.
- Scoring: victory 100; placement by ratio `PLACEMENT = ((0.05,60),(0.1,45),(0.25,25),(0.5,10))`; +10 per elimination capped 12; entry cost `COUT = {1:0,2:10,3:20,4:30,5:40,6:50,7:60,8:60}` + 1 per 50 pts above 9000; floors: victory ≥ +20, top 10 % (min 3) ≥ 0; monthly soft reset `DESCENTE = 3` sub-tiers; breakthrough rewards `PERCEES = {2:[(12003,200)], 3:[(12003,400)], 4:[(912000,2)], 5:[(912000,4)], 6:[(912000,6)], 7:[(912000,10)], 8:[(912000,10)]}`. Bot generation: skill gaussian(0.58, 0.17) clamped 0.25–1.0; level 8 + 80·s + gauss(0,15) clamped 1–100; stats formulas `_stats_depart`, points `1000 + 8500·((s−0.25)/0.75)^1.6 · U(0.8,1.2)` capped 8999; duel stats separate seed `GRAINE*7 + uid`, duel points `1000 + 6500·((s−0.25)/0.75)^1.7·U(0.75,1.25)`; summit bots seeded `GRAINE+7` / `GRAINE+11`.
- Showdown: `UID_SHOWDOWN 700000`, 99 opponents per tournament seeded from server `graine` (`random.Random(graine*1000 + n)`).

### 6.6 Other constants worth reusing

- **Buffs** (`ca_info_buff`, full §3.2.4): 1 confusion, 2 dance, 3 burning, 4 hive damage (max 6 ticks), 5 slow (dec 0.05), 6 hive confusion, 7 shield drink (hp 1/shield 1 per s, 25 s), 8 ice grenade freeze, 9 shock stun, 10 stun, 11 sprint (3600 s), 12 knockback, 13 blast-off, 14/15 pricker buffs, 16 damage immunity, 17/18 incendiary burn player/structure, 19 dance creator, 20 conquest burn, 21–23 guardian captain buffs (eagle eye 90 s, toughness 120 s, first aid 45 s), 24 superpower (inc 2, jump +2/+2.2, 20 s), 25–27 vehicle bandage/shield/bumblebee initial shield (heal hp/shield 20, 50.2/5.2 s), 28–30 temperature (cool −0.05/3 s, recover +1/1 s, campfire +1/0.5 s), 31 campfire burn, 32–35 ice/flame jet damage/slow/DoT, 36–39 fire/ice blessing (20 s, hit buffs 38: 7 % dmg/s 4 s, 39: 50 % slow 3 s), 902 essence potion (shield 3.5/s).
- **Consumables** effective values (`ca_info_consume`): bandage +15 % hp cap 100 % (3 s), medkit 100 % (6 s), shield mix +50 % (5 s), shield drink buff 7 (3 s), small shield +25 % (2 s), cake full hp+shield (10 s), energy ball +150 exp, warm core 180 s warmth, signal booster +30 signal.
- **Traps/mechanisms** (`ca_info_trap`, §3.4) and recipes (`ca_info_build_elf`).
- **Ids**: currencies game_item 12000 gold, 12001 exp, 12002 medal, 12003 star, 12004 diamond, 12006/12007 fragments, 12008 merit star, 12012 pass exp, 12016 luxury pass, 12017 exp bonus, 12021 recall card, 12050 rename card, 12051 face card; combat items 4001 bandage, 4002 medkit, 4101/4102/4103 shield, 4601 essence, 7001 wood, 7002 stone, 7003 iron, 7021 composite plate, 7023 ice brick, 20010 cola can, 20015 chair/ejector seat, 1801 grenade, 1804 ice grenade, 1805 incendiary, 2001–2007 ammo; lobby defaults 3000/3004 base outfits, 4004/4005 default masks, 557 pet, 7000 default doodle, 8000 default footmark, 10000 default hall, 13000 default glider, 20000 default streak, 21000/21005 default vehicles, 43 hammer. Note lobby game_item ids and combat item ids collide for guns (e.g. 1000 = golden pistol skin in game_item; 1001 = hammer in ca_info_item).

---

## 7. BuildTopia-specific vs engine-generic

**BuildTopia-specific (game content / design, tied to the original client):**
- Battle royale loop specifics: 100 players, starting island + plane, airdrops, shrinking storm (`ca_info_drama` radii/timings/damage 1-2-3-5), construction pieces and levels (wall/floor/ramp 5 tiers, materials wood/stone/iron, build HP ramp), traps & companion crafting (ca_info_trap/build_elf), loot rarities 1–5, ammo types 9 mm / 5.56 / 7.62 / 12-gauge / rocket, weapon roster & balance, 99 bots with rank-based skill.
- Mode catalogue `ca_info_game_mode` (29 modes: Classic, Medal Brawl, football, conquest, bumblebee, underground, etc.), map ids/scenes (`bc`, `upgrade_4096`, `cxd`, old `demo_4096`), `ca_info_battle_battle`, POI tables (vehicle/revive points, conquer zones, death-mode zones, trap fixed positions, temperature/snow/bonfires), `ca_info_grading` tiers (Bronze → Dawn Supreme), `ca_info_season_exp`, pass economy, clan/fightteam tables, the gacha (`china_shop`/`china_rand_rule`), exchange/reward tables, shop tables and cosmetic catalogue (`ca_info_game_item` types, slots, outfits, dances, vehicle skins, emotes), `share_game_item` enums/templates.
- Revival-authored BuildTopia content: `armes_bt.json` (Carabine de chasse, Lame de givre), `objets_cd.json` (shop/gacha/cosmetic patches, dance gating), `objets_noel.json` (Christmas gift/coupons), `boutique_jour.json` (daily shop rotation built from game items), `points_interieurs*.json`, `navigation*.bin` (bot nav grids extracted from the maps), `ressources_manquantes.json`, `protos.json` (client protocol schema), config balance flags (build cost/HP/time, circle speed/damage, bot accuracy/damage/view, rankings).
- French place/bot naming and the French/English server messages (`langue.py`).

**Engine-generic / server-infrastructure (reusable pattern independently of BuildTopia):**
- `gamedata.py` table-loading pattern: JSON client tables → layered patch files (`objets_cd`, `armes_bt`, `objets_noel`, daily rotation) → int-keying → cache → derived helpers (missing-model filtering, outfits completeness/gender inference, base-vs-timed variant resolution, appearance templates).
- `share_game_item` as a cross-language constants dump; client-table-as-truth with server-side balance patch (`EQUILIBRAGE`), fallback ids (`ARMES_BT`) and "don't give/equip items whose 3D model is missing" guard.
- Protocol dictionary `protos.json` (cmd/subcmd/module/handler names, ver 276659) used by the gateway (`nex.py`).
- Pathfinding/nav-grid reader (`BTNAV` binary grid), interior-floor POI JSON (`points_interieurs`), separate content patches for events/daily rotation with deterministic seeded selection (seed + category list shuffle) and seeded ranking bot generation.
- Config layout with localhost-only ports (HTTP 47080, login 47100, gate 47101, battle TCP 47201), local SDK identity, JSON saves (`saves/`) with classement state, account JSON, and dead/legacy switches (`BATTLE_INFINITE_MATERIALS`, `BATTLE_BOT_ATTRITION`).
- Many values are *not* engine-generic: the client's numeric ids, Chinese labels, file paths (`ui1/…`, `effects/fx/…`, `model_regular/…`), and the 4100 m map coordinate system are hard BuildTopia/NeoX conventions. For a CD server only the structure (id → field schema, rarity 1–5, type/slot enums, phase-table design, feel values) transfers; actual ids/names must be remapped.

---

## 8. Caveats & findings worth flagging

1. **pycdc mis-decompilations in `gamedata.py`**: (a) the `ca_info_shop` merge shows `if str(k) in raw:` but runtime has 1905 rows (all 786 daily-shop lines, including 728 keys absent from base+CD), so the real condition is "absent or invalid"; (b) `_tenues_incompletes()` and `genre_objet()` show `{}.get(...)` where the real code uses `items.get(p, {}).get(...)` (runtime: 38 incomplete outfits). Similar `{}.get` artefacts exist elsewhere in the decompiled tree.
2. **Table-level discrepancies**: `ca_info_gun` has 86/88 guns but `ca_info_item` type 1 has 87 rows (extra melee 1001–1003, no `ca_info_gun` rows; 1011 WE is a tool with `weapon_id 9`); `ca_info_item` `type` and `item_type` both exist (e.g. type 1 weapons have `item_type` 1/2/6); item `sub_type 16` lumps launchers, flame, arch, gatling, railgun, photon, laser and trpg together.
3. **Hardcoded values that shadow tables**: server always launches `game_mode = 16`, `BATTLE_ID = 1016`, scene `carte_jeu.NOM` (`demo_4096` default), ignoring `ca_info_game_mode`/`ca_info_battle_battle`/`ca_info_scene`; `lame.py` doc says 20 s recharge vs JSON `recharge: 8.0`; `armes_bt` 1542/1543 carry French names while base tables are zh-CN; `objets_cd.corrections` are applied only to `ca_info_game_item` (not to `ca_info_item`/`ca_info_gun`); `objets_noel.corrections` (12061/12062 icons) are never applied by `gamedata.table`.
4. **Unused data**: tables with no server reader (`ca_info_battle_battle`, `ca_info_conquer_zone`, `ca_info_death_mode_zone`, `ca_info_game_mode`, `ca_info_scene`, `ca_info_season_exp`, `ca_info_show_kill_dist`, `ca_info_small_img_for_gun`, `ca_info_temperature_const`, `ca_info_close_combat`, most of `ca_info_buff`) and config keys with no reader (`BATTLE_INFINITE_MATERIALS`, `BATTLE_BOT_ATTRITION`). They remain useful as design reference.
5. **Naming traps**: `ca_info_drama` is referenced as "info_drama" in comments; `poision_weather` typo is in the data; `ca_info_structure_level` keys stay strings `"[8001, 1]"`; `ca_info_scene` "upgrade_4096" is the 2020 map while the revival calls the 2018 map `demo_4096` (files `navigation_demo_4096.bin`, `points_interieurs_demo_4096.json`); `data/formes_<carte>.bin` referenced by `ia/formes.py` is not present in `data/`.
6. **Volume**: `data/` totals **24.76 MB** on disk: `data/tables` = 14.28 MB in 33 JSON (`ca_info_game_item` 12.7 MB, `ca_info_item` 1.2 MB, `ca_info_gun` 413 KB, rest < 220 KB each); `data/` top level = 10.48 MB in 11 files (`navigation.bin` 5.0 MB, `navigation_demo_4096.bin` 3.6 MB, `protos.json` 926 KB, `objets_cd.json` 875 KB, `cacert.pem` 284 KB, `points_interieurs.json` 138 KB, `points_interieurs_demo_4096.json` 82 KB, `ressources_manquantes.json` 52 KB, `boutique_jour.json` 42.5 KB, `armes_bt.json` 12.8 KB, `objets_noel.json` 1.7 KB). `saves/` = 0.81 MB (mostly `classement.json` 839 KB).
