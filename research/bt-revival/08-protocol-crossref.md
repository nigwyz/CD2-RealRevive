# 08 - Protocol cross-reference: BT Revival table vs Creative Destruction client tables, and what the BT server implements

Scope of this report (three deliverables):

1. **Table cross-reference** - BT Revival `data/protos.json` vs the live CD 3.0.271.0 client table
   (`protocol_client.json`) and the older CD 3.0.210 table (`protocol_v3210.json`): message counts, shared names,
   identical ids, identical/differing body layouts, collisions, wire-type changes, focus on battle and login/game
   messages.
2. **What the BT server code actually uses** - every `C_*` / `S_*` message name referenced in the decompiled tree
   (`C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur\**\*.py`, pycdc output, 93 files), classified as
   registered handler / stub / sent / mentioned, cross-checked against `protos.json`.
3. **End-to-end Battle Royale match message flow** derived from the BT server code (login -> gate -> lobby -> start
   match -> battle login -> pre-lobby/countdown -> show -> bus -> jump/parachute -> landed -> loot/fire/hit -> circle
   phases -> death/victory -> results -> back to lobby), every step citing `file:line`.
4. **Gap notes** - BT-implemented messages our CD server (`work/game/reborn/server/offline_server.py`) lacks and
   that likely matter for a CD match.

Sources (read-only):

| what | path |
|---|---|
| BT protocol table (1536 rows, `proto_ver` `{'PROTO_VER': 276659}`, 32 modules) | `C:\BT Revival\serveur\data\protos.json` |
| CD 3.0.271.0 client table (live dump, 1631 names) | `C:\Users\HP\Desktop\cd-revive\work\game\reborn\server\data\protocol_client.json` |
| CD 3.0.210 table (Reborn v1.2, 1532 names) | `C:\Users\HP\Desktop\cd-revive\work\game\reborn\server\data\protocol_v3210.json` |
| BT server source (pycdc output of `C:\BT Revival\serveur\*.pyc`) | `C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur\` (all `file:line` below are relative to this folder) |
| our CD server (context only) | `C:\Users\HP\Desktop\cd-revive\work\game\reborn\server\offline_server.py`, `bots.py` |

All numbers below are produced by three scripts added under `work/btrevival-analysis/tools/`:
`proto_crossref.py` (task 1), `scan_referenced.py` (task 2), `flow_refs.py` (task 3 - line-checks every reference used
in section 4). Transport and wire-format details (NEX tag encoding, RC4, 20 Hz `S_FIGHT_FRAME`, decompilation caveats)
are covered in `01-transport-protocol.md`; this report only repeats what the comparison needs.

---

## 1. The two protocol tables

### 1.1 Shape

BT `protos.json`: `{"messages": [...], "modules": {name: {"CMD": int, "DESC": str}}, "proto_ver": {"PROTO_VER": 276659}}`.
Each message row: `{name, dir ("C"|"S"), cmd, subcmd, module, body, desc, func, mod}`.
`body` is a field list `[idx, type, field_name]`; composite `ARRAY` and `OPTIONAL` carry a 4th element (nested field list);
scalar `ARRAY` carries the element type name as 4th element (e.g. `[21, "ARRAY", "arrow_info", "FLOAT"]`).
`func` / `mod` only exist in BT and name the original client handler (`handle_C_...`) / module.

CD tables: flat dict `name -> {"CMD", "SUBCMD", "BODY"}` with exactly the same `BODY` field-list shape (no `dir`/`module`
keys - direction is the `C_`/`S_` name prefix; module is inferred from `CMD` via BT's `modules` table). Both loaders and
the normaliser live in `tools/proto_crossref.py`.

Codec (from `nex.py`, `core.py`, `bataille/session.py`): a message is `u16 cmd | u8 subcmd | tagged fields`; a tag byte
is `(wire << 5) | idx` (wire = 8B/16B/32B/VARINT/VARLEN/FVEC3); the **wire class is part of the tag**, so a field whose
type changes wire class in another table is silently skipped by the other side and its value falls back to the default.
Inside a battle connection every pushed message is wrapped in `S_FIGHT_FRAME` (cmd 23, sub 101) at 20 Hz
(`bataille/session.py:105-121`, `FRAME_DT = 0.05` at `session.py:10`); direct `sess.send()` calls (handshake, join,
`S_FIGHT_QUIT_FIGHT`) bypass the frame queue.

### 1.2 Counts by direction

| table | messages | C | S | unique names | notes |
|---|---|---|---|---|---|
| BT `protos.json` | 1536 | 740 | 796 | 1534 | 32 modules; two duplicate names: `C_GAME_REALNAME_AUTH` (24,59 + 1,11) and `S_GAME_REALNAME_AUTH` (24,181 + 1,114) |
| CD 3.0.271.0 (`protocol_client.json`) | 1631 | 795 | 836 | 1631 | 99 names new vs 3.0.210, 65 bodies changed, 0 ids changed |
| CD 3.0.210 (`protocol_v3210.json`) | 1532 | 747 | 785 | 1532 | = Reborn v1.2 table |

CD 3.0.271.0 also uses six top-level CMDs that do not exist in BT's `modules` table: 201 (165 messages), 202 (2),
203 (16), 204 (60), 205 (1), 252 (19) - 263 names. The other 55 CD-only names sit in CMDs BT knows.

---

## 2. Task 1 - cross-reference results

### 2.1 Summary stats

| metric | BT vs CD 3.0.271.0 | BT vs CD 3.0.210 |
|---|---|---|
| shared names | **1313** (85.6 % of BT's 1534, 80.5 % of CD's 1631) | 1313 |
| same `(cmd, subcmd)` | **1286** | 1286 |
| same name, different `(cmd, subcmd)` | **27** | 27 |
| identical body layout (strict, names included) | **1124** | 1145 |
| identical layout ignoring field names | 1124 (0 names-only diffs) | 1150 (5 names-only diffs) |
| body layout differs | **189** | 163 |
| only in BT | **221** (C 106, S 115) | 221 |
| only in CD | **318** (C 162, S 156) | 219 |

CD 3.0.271.0 vs 3.0.210 sanity check: 1532 shared, 99 new in 3.0.271.0, 0 removed, 0 changed ids, 65 changed bodies.
None of the 99 new names exists in BT; 58 of the 65 changed bodies also exist in BT, and of those BT matches the old
3.0.210 layout for 21 and the 3.0.271.0 layout for 0.

**Conclusion:** BT's table is a sibling of the CD 3.0.210-era table (same 1313-name shared core, 1286 identical ids),
but it is *not* identical to either CD table: it has its own drift from 3.0.210 (168 differing shared bodies) and
none of the 3.0.271.0 revisions. 221 BT names never existed in CD (all 221 absent from 3.0.210 too) and 219 CD names
that Reborn's 3.0.210 table has never existed in BT (plus the 99 new 3.0.271.0 names). Do **not** encode CD traffic
with BT's `protos.json`; keep the 3.0.271.0 table for the wire and use BT's table only as documentation of what the BT
server means to say.

Body-diff classes for the 1313 shared names (BT vs 3.0.271.0):

| class | count | meaning |
|---|---|---|
| identical | 1124 | byte-for-byte same field list |
| fields_removed_in_cd | 73 | BT emits extra fields the CD table does not define (unknown tags -> skipped by the CD client) |
| type_changed | 61 | at least one field changed type / nested shape / array element type; **60 messages, 135 fields change wire class** |
| fields_added_in_cd | 50 | CD table defines extra fields BT never sends (CD client gets defaults; harmless for decode, relevant when *our* server must fill them) |
| mixed | 3 | `S_AVATAR_GAME_PLAYER`, `S_FIGHT_SYNC_MOUNT_PARA_POSITION`, `C_SOCIAL_RECOMMEND_FRIEND_LIST` |
| fields_added_removed | 2 | `C_SOCIAL_RECOMMEND_FRIEND_LIST`, `S_FIGHT_TRAPBAG_INFO` |

By direction: C identical 575, differs 58 (13 type_changed, 27 removed_in_cd, 17 added_in_cd, 1 added_removed);
S identical 549, differs 131 (48 type_changed, 46 removed_in_cd, 33 added_in_cd, 1 added_removed, 3 mixed).
The 60 wire-mismatch messages: 22 in game/login modules, 24 in battle modules, the rest scattered (vehicle, social,
room, chat, breakout, avatar).

### 2.2 Id mismatches and collisions

* **27 names share the name but not the id** (`tools/proto_id_mismatches.md`). The fight2 cluster is the notable one:
  throwable-trap messages moved to CMD 204 (`S_FIGHT_USE_THROWABLE_TRAP` 27,243 -> 204,107; `..._INFO_UPDATE`
  27,244 -> 204,108; `..._DELETE` 27,245 -> 204,109; `S_FIGHT_SYNC_MOUNT_PARA_POSITION` 27,234 -> 204,104;
  `S_FIGHT_ENTER/QUIT_DISTURB_AUDIO_AREA` 27,246/247 -> 204,110/111), while BT reuses 27,59..27,63 and 27,86..88 for
  reborn/altar/upgrade messages CD keeps at other ids. Reborn/smallmap ids are swapped
  (`S_FIGHT_SMALLMAP_REBORN_POINT` BT 27,239 vs CD 27,242; `S_FIGHT_UPDATE_UPGRADE_PROGRESS` BT 27,242 vs CD 27,241).
  A few lobby names moved to CMD 201 (activity/game4).
* **39 collisions: same `(dir,cmd,subcmd)` but a different message name** - the dangerous direction when mixing tables.
  A BT-only name sent with BT's id can hit a *different* CD message on the 3.0.271.0 client. Examples:
  `C/F 27,54` BT `C_FIGHT_ALTAR_DELIVERY` vs CD `C_FIGHT_VEHICLE_CREATE`; `27,62` BT `C_FIGHT_REBORN` vs CD
  `C_FIGHT_CHANGE_UPGRADE_APPEARANCE`; `S 27,237..247` BT altar/skate/throwable names vs CD slotbag/throwable/anniversary
  messages; `C 1,9` BT `C_LOGIN_ENTER_CREATE_ROLE` vs CD `C_LOGIN_INNER_GET_GATE_CONF`; `S 28,155/156` BT
  `S_GAME_SET_BUTTON_HIGHLIGHT` / `S_GAME_SHOP_BUY_RARE_SMEDAL` vs CD `S_GAME_ANNIV_TASK_REWARD_NOTICE` /
  `S_GAME_PASS_SECRET_INFO`; `C 103,33/34`, `S 103,121`, `C 81,6/7`, `C 61,44`. Full list in
  `tools/proto_id_mismatches.md`.

Practical rule: send a BT-only message only if its name exists in the CD 3.0.271.0 table; if it does not, the id is
meaningless (or worse, belongs to another message) for the CD client.

### 2.3 Per-module matrix (BT vs CD 3.0.271.0)

`BT C+S` = rows in BT; `shared` = names also in CD; `ident` = identical body; `diff` = differing body; `wire` =
messages with a wire-class change; `onlyBT` / `onlyCD` = names unique to one side (BT module grouping; CD-only grouped
by CMD mapped through BT's module table).

| module | CMD | BT C+S | shared | ident | diff | id diff | wire | onlyBT | onlyCD |
|---|---|---|---|---|---|---|---|---|---|
| login_pto | 1 | 12+14=26 | 22 | 16 | 6 | 0 | 2 | 4 | 2 |
| msg_pto | 21 | 2+8=10 | 7 | 6 | 1 | 0 | 0 | 3 | 0 |
| avatar_pto | 22 | 0+1=1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| fight_pto | 23 | 98+146=244 | 244 | 191 | 53 | 0 | 20 | 0 | 2 |
| game_pto | 24 | 91+80=171 | 171 | 144 | 27 | 0 | 10 | 0 | 0 |
| misc_pto | 25 | 4+4=8 | 6 | 6 | 0 | 0 | 0 | 2 | 0 |
| game2_pto | 26 | 98+87=185 | 183 | 167 | 16 | 0 | 6 | 2 | 0 |
| fight2_pto | 27 | 85+140=225 | 165 | 150 | 15 | 14 | 4 | 60 | 14 |
| game3_pto | 28 | 95+73=168 | 138 | 126 | 12 | 0 | 4 | 30 | 3 |
| game4_pto | 29 | 27+8=35 | 3 | 2 | 1 | 3 | 0 | 32 | 0 |
| vehicle_pto | 41 | 23+17=40 | 34 | 26 | 8 | 0 | 4 | 6 | 2 |
| social_pto | 61 | 48+42=90 | 82 | 70 | 12 | 2 | 5 | 8 | 0 |
| team_pto | 62 | 22+21=43 | 43 | 38 | 5 | 0 | 2 | 0 | 0 |
| rank_pto | 81 | 9+8=17 | 10 | 5 | 5 | 0 | 0 | 7 | 4 |
| chat_pto | 82 | 2+3=5 | 5 | 1 | 4 | 0 | 1 | 0 | 0 |
| dt_pto | 83 | 3+11=14 | 14 | 11 | 3 | 0 | 0 | 0 | 1 |
| dt_terrain_pto | 84 | 3+8=11 | 11 | 11 | 0 | 0 | 0 | 0 | 0 |
| fight_tool_pto | 85 | 12+21=33 | 33 | 31 | 2 | 0 | 0 | 0 | 0 |
| mail_pto | 101 | 6+6=12 | 12 | 12 | 0 | 0 | 0 | 0 | 0 |
| present_pto | 102 | 4+4=8 | 0 | 0 | 0 | 0 | 0 | 8 | 0 |
| activity_pto | 103 | 40+25=65 | 24 | 22 | 2 | 6 | 0 | 41 | 3 |
| room_pto | 121 | 23+16=39 | 39 | 35 | 4 | 2 | 1 | 0 | 2 |
| worldcup_pto | 122 | 2+8=10 | 10 | 10 | 0 | 0 | 0 | 0 | 0 |
| conquer_pto | 123 | 0+2=2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| breakout_pto | 124 | 2+6=8 | 8 | 7 | 1 | 0 | 1 | 0 | 0 |
| medal_pto | 125 | 0+5=5 | 0 | 0 | 0 | 0 | 0 | 5 | 0 |
| death_pto | 126 | 0+8=8 | 0 | 0 | 0 | 0 | 0 | 8 | 0 |
| playground_pto | 127 | 9+7=16 | 15 | 12 | 3 | 0 | 0 | 1 | 28 |
| oa_island_pto | 128 | 8+4=12 | 12 | 7 | 5 | 0 | 0 | 0 | 9 |
| skill_pto | 129 | 2+6=8 | 8 | 5 | 3 | 0 | 0 | 0 | 2 |
| rpc_pto | 60000 | 5+2=7 | 5 | 5 | 0 | 0 | 0 | 2 | 0 |
| sys_pto | 65534 | 5+5=10 | 8 | 8 | 0 | 0 | 0 | 2 | 0 |

(CD-only names in CMDs absent from BT, 263 total: 201=165, 202=2, 203=16, 204=60, 205=1, 252=19.)

### 2.4 Battle messages (fight_pto / fight2_pto / fight_tool_pto)

442 shared names (244 + 165 + 33): 372 identical bodies, 70 differ, 14 id mismatches (all in `fight2_pto`), 24
messages with wire-class changes, 60 BT-only names, 16 CD-only names. 428 of 442 keep the same id.

**Identical hot-path messages (safe as-is against 3.0.271.0):** `S_FIGHT_FRAME` (23,101), `S_FIGHT_JOIN_FIGHT`'s
neighbours `S_FIGHT_STATE_INFO` (23,225), `S_FIGHT_WAIT_BEFORE_START` (23,169), `S_FIGHT_AIRLINE_PREPARE` (27,138),
`S_FIGHT_AIRLINE_START` (23,138), `S_FIGHT_AIRLINE_UPDATE` (23,139), `S_FIGHT_AIRLINE_LEAVE` (23,140),
`S_FIGHT_START_PARACHUTE` (23,134), `S_FIGHT_UPDATE_POISON_STATUS` (23,122, the storm!), `S_FIGHT_END` (23,173),
`S_FIGHT_UNIT_DESTROY` (23,104), `S_FIGHT_PICK_ITEM_RESULT` (23,156), `S_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,218),
`C_FIGHT_REQ_LOGIN` (23,47), `C_FIGHT_START_PARACHUTE` (23,25), `C_FIGHT_END_PARACHUTE` (23,26),
`C_FIGHT_PICK_SCENE_ITEM` (23,6), `C_FIGHT_OPEN_TREASURE` (23,41), `C_FIGHT_USE_ITEM` (23,5), `C_FIGHT_QUIT` (23,2),
`C_FIGHT_CREATE_STRUCT` (83,1), `C_FIGHT_MOVE_BASIC` (27,38), `C_FIGHT_START_RELOAD` (23,29), `C_FIGHT_MSG_FIRE_TRY`
(23,82), `C_FIGHT_MSG_FIRE_END` (23,53), `C_FIGHT_CANCEL_RELOAD`, `C_FIGHT_CANCEL_MEDICINE` (23,27), `C_FIGHT_SWAP_EQUIP`
(23,7), `C_FIGHT_DEL_BAG_ITEM` (23,18), `C_FIGHT_DESTROY_STRUCT` (83,3), `C_FIGHT_RESET_STRUCT` (83,2),
`C_FIGHT_BUILD_SKILL_LEVEL_UP` (23,96), `C_FIGHT_SYNC_JUMP_STATE` (23,4), `C_FIGHT_FALL_DAMAGE` (23,45),
`C_FIGHT_CLOSE_COMBAT_START` (23,33), `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,80).

**Battle messages whose body differs (70) - full list and per-field diffs in `tools/proto_battle_diffs.md` and
`tools/proto_body_differences.md`.** The ones that matter when porting BT behaviour onto CD's table:

| message | id | class / wire | what differs (BT -> CD 3.0.271.0) |
|---|---|---|---|
| `S_FIGHT_JOIN_FIGHT` | 23,102 | type_changed, 1 wire | `mode` #9 **UINT8 -> VARINT [WIRE]**; BT has 4 extra trailing fields #21-24 (`game_mode_fight_num`, `is_freshman_fight`, `use_signal`, `use_poison_new`). BT-encoded frames carry `mode` with a tag the CD client does not match -> `mode` reads 0 |
| `S_FIGHT_BAG_INFO`, `S_FIGHT_ADD_BAG_ITEM`, `S_FIGHT_UPDATE_BAG_ITEM`, `S_FIGHT_ADD_TMPBAG_ITEM`, `S_FIGHT_UPDATE_TMPBAG_ITEM`, `S_FIGHT_ADD_TRAPBAG_ITEM`, `S_FIGHT_UPDATE_TRAPBAG_ITEM`, `S_FIGHT_FOLLOW_PLAYER_INIT` | 23,145 / 23,111 / 23,109 / ... | type_changed, 1-2 wire | bag entry reshuffled: BT `#3 amount, #4 durability(VARINT), #5 gain_amount, #6 power` vs CD `#3 custom_id(INT32), #4 amount(INT32), #5 gain_amount, #6 left_cd, #7 max_cd`; `durability` VARINT -> INT32 [WIRE]. This is exactly the `S_FIGHT_ADD_BAG_ITEM` breakage already diagnosed in `work/NOTES.md` |
| `S_FIGHT_UPDATE_EQUIP` | 23,114 | type_changed, 1 wire | `info #13` BT `UINT8 level` -> CD `INT32 custom_id` [WIRE] |
| `S_FIGHT_ADD_EQUIP` (27,208), `S_FIGHT_DEL_EQUIP` (27,207) | 27,207/208 | BT-only names | absent from both CD tables; BT sends them when equipping/removing gear (`objets.py:355`, `366`). The CD client cannot decode them; CD uses `S_FIGHT_UPDATE_EQUIP` / bag updates instead |
| `S_FIGHT_PLAYER_INIT` | 23,105 | type_changed, 12 wire | top-level `#8 waiting_reborn`, `#9 is_robot`, `#10 first_init` are INT8 in BT but **OPTIONAL** in CD; `#6 avatar_trap_bag` ARRAY -> OPTIONAL; CD adds `avatar_basic.using_weapon_slot #32` (BT never sends the slot!) and `move_info.pet_pos_x/y/z #27-29`; BT adds `avatar_basic` `#67-70, #80-83` and `#11 live_state_ts`; `#72 summer_camp INT8->INT32`, `#73 best_vehicle_skin_id INT32->UINT8`, `#76/#78 VARINT->UINT8/INT32`, `#77 UINT8->INT32`; equip `level #13` UINT8->INT32; `appearance` OPTIONAL extra removed |
| `S_FIGHT_PLAYER_UPDATE` | 23,106 | type_changed, 5 wire | same `avatar_basic` / `move_info` drift (`#27-29` pet pos, `#32 using_weapon_slot`, `#67-70/80-83`, `#72/73/76/77/78` type changes) |
| `S_FIGHT_UNRELIABLE_UPDATE` | 23,110 | type_changed, 1 wire | BT `#2 sync_sn VARINT, #3 pos_ts VARINT, #4 pos FVEC3, #5 move_state INT8` vs CD `#2 sync_sn OPTIONAL` (the rounded positions are gone; CD carries only the seq) |
| `S_FIGHT_OVER` | 23,135 | type_changed, 3 wire | BT `#61 medal_commit INT32, #62 flag_medal_commit INT8, #63 medal_commit_info ARRAY, #64 kill_pos ARRAY, #65 medal_count INT32, #68 has_best_show` vs CD `#61 medal_commit OPTIONAL, #62 flag_medal_commit INT32, #63 medal_commit_info INT32`; `appearance` extra removed |
| `S_FIGHT_AOI_UPDATE_TREASURE`, `S_FIGHT_AOI_ADD_TREASURE_LIST` | 23,157 / 23,158 | type_changed, 4 wire | chest entry: BT `#7 hp INT16, #12 disappear_time INT32, #13 start_countdown_time INT32, #14 force_destroy INT8, #15 use_state INT8, #16 create_time FLOAT` vs CD `#7 hp INT32, #12 disappear_time FLOAT, #13 start_countdown_time VARSTR, #14 force_destroy UINT8, #15 use_state INT32, #16 create_time UINT8, #17 style2` |
| `S_FIGHT_GO` | 23,151 | fields_removed_in_cd | BT extra `#5 move_dir FLOAT` |
| `S_FIGHT_PLAYER_NUM` | 23,137 | fields_removed_in_cd | BT extra `#4 alive_team_num UINT8` |
| `S_FIGHT_AOI_ADD_SCENE_ITEM`, `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST`, `S_FIGHT_SCENE_ITEM_UPDATE`, `S_FIGHT_BURST_ITEMS`, `S_FIGHT_AOI_UPDATE_BOX` | 23,107 / 23,108 / 23,241 / 23,233 / 23,219 | fields_added_in_cd | CD adds `#15 kill_count_unit_id, #16 kill_count_camp_id, #17 OPTIONAL ugc_option, #18 custom_id` and `extra #6 oa_temp` - additive only, no wire change |
| `S_FIGHT_ACTION` / `C_FIGHT_ACTION` | 23,159 / 23,39 | fields_removed_in_cd | BT extra `#4/#6 source UINT8` |
| `C_FIGHT_MSG_FIRE_START` | 23,52 | fields_removed_in_cd | BT extra `#9 equip_unit_id INT32` |
| `C_FIGHT_FIRE_HIT` / `C_FIGHT_FIRE_HIT_EX` | 23,54 / 23,55 | fields_added_in_cd | CD adds `time_stamp` (`#26` / `#3`, VARINT) - additive |
| `C_FIGHT_OP_MOVE` | 23,3 | fields_added_in_cd | CD adds `info #13 basic_dir UINT8`, `#14 pet_pos FVEC3` |
| `C_FIGHT_AUTO_PARACHUTE` | 23,77 | type_changed, 1 wire | `#6 op_type` INT8 -> VARSTR [WIRE], order changed, BT extra `#7 ack VARSTR` |
| `C_FIGHT_MUTI_HIT_UNITS` | 27,39 | type_changed, 1 wire | BT `#1 units ARRAY, #2 bullet_key INT32, #3 equip INT32` vs CD `#1 units FLOAT, #2 bullet_key FLOAT, #3 equip FLOAT, #4 ARRAY units, #5-7 ...`; unused by BT code (not in handlers) - table drift |
| `C_FIGHT_START_SKATING` | 27,51 | type_changed, 1 wire | `#2 type` VARINT -> INT32 [WIRE], BT extra `#3 unit_id`; unused by BT code |
| `S_FIGHT_TEAM_INIT` (23,177), `S_FIGHT_TEAM_MEMBER_JOIN` (23,181), `S_FIGHT_TEAM_MEMBER_UPDATE` (23,178), `S_FIGHT_TEAM_INFORM_RESULT` (23,185) | 23,177-185 | type_changed, 3-5 wire | team member entry: BT `#20 auto_para_type INT8, #21 pair_para_info OPTIONAL, #22 signal UINT16, #23 gender INT8, #24 has_mount_para INT8` vs CD `#20 auto_para_type OPTIONAL, #21 pair_para_info INT8, #22 signal INT32, #23 gender INT32, #24 has_mount_para VARSTR`; BT extra `#25 kill_count` |
| `S_FIGHT_SYNC_MOUNT_PARA_POSITION` | 27,234 vs 204,104 | mixed, id diff | CD completely redesigned the info entry (16 extra fields); optional feature |
| `C_FIGHT_THROWABLE_TRAP_HIT`, `C_FIGHT_USE_THROWABLE_TRAP`, `S_FIGHT_USE_THROWABLE_TRAP`, `S_FIGHT_THROWABLE_TRAP_*`, `S_FIGHT_ENTER/QUIT_DISTURB_AUDIO_AREA` | 27,2xx vs 204,x | - | moved to CMD 204 in CD; 14 fight2 id mismatches in total |
| `S_FIGHT_AOI_ADD_TRAP` (23,209), `S_FIGHT_UPDATE_TRAP` (23,210), `S_FIGHT_NOTIFY_SHOW_EXTERIOR` (23,223), `S_FIGHT_UPDATE_RELICS_CHEST` (27,105), `S_FIGHT_AOI_INIT_FLAME` (27,158) | 23/27 | removed_in_cd / added_in_cd / type_changed | trap mirrors: BT keeps `appearance[2] #4 OPTIONAL extra` that CD dropped; `S_FIGHT_NOTIFY_SHOW_EXTERIOR` has 2 wire changes (`is_jinli INT8->INT32`, `dance_id INT32->VARSTR`) and CD adds `multi_mount_info`; `S_FIGHT_UPDATE_RELICS_CHEST` and `S_FIGHT_AOI_INIT_FLAME` are additive only. (`S_FIGHT_SYNC_AIRDROP_POS` 27,197 is identical.) |

**BT-only battle names (60):** all in `fight2_pto` (0 in fight_pto, 0 in fight_tool_pto): altar/reborn/replay/skate/
climb/CSDDCK/S4_ALTAR/summer/Dawn-Star/TDM-ish seasonal messages (`S_FIGHT_ADD_EQUIP`, `S_FIGHT_DEL_EQUIP`,
`S_FIGHT_ALTAR_UPDATE`, `S_FIGHT_REBORN_GRID_INFO`, ...). None is used by the CD 3.0.271.0 table.

**CD-only battle names (16, all already in 3.0.210, none new in 3.0.271.0):** `C_FIGHT_JUMP_RESTART`,
`C_FIGHT_SLOTBAG_SWAP_ITEM`, `C_FIGHT_SWITCH_USING_SENIOR_ITEM`, `C_FIGHT_SWITCH_USING_THROW_ITEM`,
`C_FIGHT_USE_THROW_WEAPON`, `S_FIGHT_ADD_SLOTBAG_ITEM`, `S_FIGHT_DEL_SLOTBAG_ITEM`,
`S_FIGHT_UPDATE_SLOTBAG_ITEM`, `S_FIGHT_SLOTBAG_INFO`, `S_FIGHT_SLOTBAG_SWAP_ITEM`, `S_FIGHT_AIRDROP_POS`,
`S_FIGHT_MEDAL_DIE`, `S_FIGHT_TERRAIN_FORTUNAIRE`, `S_FIGHT_ANNIVERSARY_TASK_INFO`, `S_FIGHT_LIGHT_CAKE_AIRDROP`,
`S_FIGHT_CAKE_AIRDROP_OPEN_TIP`.

**fight_tool_pto (UAV, etc.):** 33 shared, 31 identical; only additive differences (`S_FIGHT_INIT_UAV` +`#10
item_unit_id`; `C_FIGHT_UAV_FIRE_HIT` +`#15 time_stamp`). No BT handler exists in this module (see section 3).

### 2.5 Login / game messages (login_pto, game_pto, game2_pto, game3_pto, game4_pto)

515 shared names, 453 identical bodies, 62 differ, 3 id mismatches, 22 messages with wire-class changes, 68 BT-only,
5 CD-only. Module view: `login_pto` 22 shared / 6 diff / 2 wire / 4 BT-only / 2 CD-only; `game_pto` 171 / 27 / 10 / 0 / 0;
`game2_pto` 183 / 16 / 6 / 2 / 0; `game3_pto` 138 / 12 / 4 / 30 / 3; `game4_pto` 3 shared of 35, 3 id diffs, 32 BT-only.

Notable:

* Aside from the battle-message drift above, the biggest login change is **`S_LOGIN_AUTH` (1,102)**: BT `zone_list` is
  `[zone_id #1, gate_hostid #2, gate_ip #3 VARSTR, gate_port #4 UINT16, role_list #5 ARRAY of {role_uid, name, auth_platform}]`
  and BT adds `#11-17 used_name / realname / is_ntes_pc_auth / create_need_realname`; CD 3.0.271.0 `zone_list` is
  `[zone_id #1, gate_hostid #3, gate_ip #4 INT32, gate_port #5 VARSTR, role_uid #6 INT32, role_info #7 OPTIONAL{name, level}]`
  (3 wire changes inside `zone_list`, `#2 gate_hostid` dropped). A BT-shaped `S_LOGIN_AUTH` loses the whole role list on
  the CD 3.0.271.0 client (`gate_hostid`, `gate_ip`, `gate_port`, `role_list` are read from tags BT never emits in that
  position); the top-level fields before and after the length-delimited `zone_list` still line up.
* `C_LOGIN_AUTH` has BT extra `#12 auth_platform` (additive). `C_LOGIN_CREATE` (1,2) changes wire: BT
  `#8-11 face_type/skin_color/hair_type/hair_color VARINT`, `#12-15 use_random_name/platform/auth_platform/select_mobile_pf`
  plus more - CD keeps only the first 7 fields and uses a different `#8`-region. `C_LOGIN_ENTER` (1,3) BT extras
  `#6-9 platform/auth_platform/force_login/select_mobile_pf`; `C_LOGIN_JUMP_QUEUE` BT extra `#2 origin_account`.
  `S_LOGIN_RES` (1,103) BT extra `#6 OPTIONAL aas`.
* Match/queue messages: **`C_GAME_START_MATCH2` (24,22)** `match_queues[1].game_mode` UINT8 -> VARINT [WIRE];
  **`S_GAME_MATCH_SUCCESS` (24,171)** `game_mode` UINT8 -> VARINT [WIRE]; `S_GAME_MATCHING_INFO` (24,156) and
  `S_GAME_SWITCH_TO_BATTLE` (24,163) are identical. Same `game_mode` wire change in
  `C_GAME_USER_CHANGE_MATCH_QUEUES`, `S_GAME_MODE_MATCH_STATES`, `S_GAME_TEAM_MODE_MATCH_STATES`,
  `S_GAME_HALL_TEAM_LIST`, `S_GAME_TEAM_SYNC_PROP_INFO`, `S_GAME_GET_USER_MATCH_DETAIL_INFO`,
  `S_GAME_USER_RECENTLY_MATCH_INFO`, `S_GAME_GET_RECENT_MATCH_INFO_DETAIL`, `S_GAME_SUGGEST_OB_LIST` (all `game_mode`).
* Profile: `S_GAME_GET_AVATAR_INFO` (24,191) and `S_GAME_UPDATE_AVATAR_INFO` (24,192) - the single most divergent
  game message (8 wire changes each): BT adds top-level `#80-84 ft_medal / hall_show_pet / battle_show_pet /
  weekend_point / weekend_reward`; `mode_infos[7]` BT extra `#9 die_num`; `head_own_frames[35]` CD adds `#3 is_new`;
  `selected_match_queues[70]` `game_mode` UINT8 -> VARINT; plus further nested changes. `C_GAME_UPDATE_AVATAR_INFO`
  mirrors most of them. `S_GAME_SYNC_TEAM_INFO` / `S_GAME_UPDATE_TEAM_MEMBER_INFO`: `hall_show_pet` INT8 -> ARRAY,
  CD adds `verify_type / equipped_pet / equipped_pet_skin / pet_name`. `S_GAME_GET_PZ_MAIN_PAGE` CD adds
  `#21 equipped_pet_skin, #22 pet_name`; `S_GAME_GET_USER_CLOTHES_INFO` CD adds `#7 ARRAY share_character`.
* Reconnect: `S_GAME_INFORM_RECONNECT_STATE` (24,109) BT extras `#10 platform_conflict, #11 confirm`.
* Lobby/game id mismatches (3): `C_GAME_ACTIVITY_SUM_GET_REWARD` BT 29,27 vs CD 201,50;
  `C_GAME_GET_BREAKTHROUGH_REWARD` BT 29,26 vs CD 201,63; `S_GAME_ACTIVITY_SUM_REWARD_STATUS` BT 29,108 vs CD 201,140.
* BT-only login/game names (68): mostly `game4_pto` (32: bargain/vote/CC/live/China shop), `game3_pto` (30:
  ally/FriendTeam/AAS/CC/douyin), plus `C_LOGIN_ENTER_CREATE_ROLE` 1,9, `C_LOGIN_REALNAME_AUTH`, `C_LOGIN_SIMPLE_AUTH`,
  `S_LOGIN_SIMPLE_AUTH`, ... CD-only login/game names (5): `C_LOGIN_INNER_GET_GATE_CONF` (1,9), `S_LOGIN_INNER_GATE_CONF`
  (1,113), `C_GAME_GET_PASS_SECRET_REWARD` (28,94, new), `S_GAME_PASS_SECRET_INFO` (28,156, new),
  `S_GAME_ANNIV_TASK_REWARD_NOTICE` (28,155).

### 2.6 Generated files (task 1)

| file | content |
|---|---|
| `tools/proto_crossref.py` | the generator (re-runnable, no arguments) |
| `tools/proto_crossref.json` | full machine-readable result: `stats`, per-module matrix, `id_mismatches`, `collisions_same_id_other_name`, `focus`, `only_bt_by_module`, `only_cd_by_module`, `records` (per shared name: BT/CD bodies, kind, wire count, field-level diffs), `diff_lists` |
| `tools/proto_body_differences.md` | all 189 shared names with differing bodies: class, wire count, compact change list, plus the names-only section (0) |
| `tools/proto_battle_diffs.md` | battle + login/game modules in detail: differing bodies, id mismatches, BT-only and CD-only names |
| `tools/proto_id_mismatches.md` | 27 same-name/different-id rows (with who sits at each id) + 39 same-id/different-name collisions |
| `tools/proto_only_bt.md` | 221 BT-only names grouped by module (with `in CD 3.0.210` flag, field count, client handler name) |
| `tools/proto_only_cd.md` | 318 CD-only names grouped by CMD/module (with `was in CD 3.0.210` flag) |

---

## 3. Task 2 - what the BT server code actually uses

Generated by `tools/scan_referenced.py`: regex `\b[CS]_[A-Z][A-Z0-9_]+\b` over all 93 `.py` files (all parse with
`ast.parse`), occurrences classified with the AST (handler decorators `@handler` / `@core.handler` / `@lobby_handler`
with argument introspection; send-like calls for `S_*`). Four regex artefacts were filtered: `C_FIGHT`
(`core.py:153 name.startswith('C_FIGHT')`, a trace prefix check) and the line-wrapped docstring fragments
`C_FIGHT_SYNC_`, `C_GAME_GET_`, `S_FIGHTTEAM_` (these end with `_`; every real message name has at least two
underscores).

### 3.1 Summary

| metric | count |
|---|---|
| files scanned / parse errors | 93 / 0 |
| distinct message names referenced in code | **555** (C 308, S 247) |
| regex occurrences | 1095 |
| `C_*` registered as handlers (names) | **308** (309 registrations: `C_GAME_CHECK_GIVE_PRESENT` is declared in both `handlers/cadeaux.py:81` and `handlers/lobby.py:2391`) |
| ... with a non-stub handler body | **240** |
| ... stub-only (body is `pass` / `accept_silently` / `ignore`) | **68** |
| `C_*` referenced but never registered | 0 |
| `S_*` passed to a send-like call ("sent") | **243** |
| `S_*` referenced only outside sends (comments) | 4 |
| referenced names missing from BT `protos.json` | **0** (all 555 exist in the table) |

Note on "handled": `C_handled = 240` only means the registered function body is not literally `pass` /
`accept_silently` / `ignore`; many non-stub handlers are one-line acks or relays. The 68 stubs are the `ignore(sess,
data): pass` multi-handler in `bataille/handlers.py:401` (16 names), `accept_silently` in `handlers/lobby.py:2684`
(27 names), `handlers/sysmsg.py` acks, etc.

Against `protos.json` (1534 unique names; 739 unique C / 795 unique S):

| | C | S |
|---|---|---|
| unique names in `protos.json` | 739 | 795 |
| with non-stub handler / passed to a send call | 240 | 243 |
| stub handler only / referenced but not sent | 68 | 4 |
| no handler at all / never referenced in code | 431 | 548 (552 never sent) |

Total protos names never referenced anywhere in the decompiled tree: **979 of 1534 (64 %)**. The BT server is a
small, hand-picked subset of the client protocol (all of lobby/activity/mail/shop meta + a curated battle subset).

**Referenced names missing from `protos.json`: none.** Every handler decorator argument and every `S_*` send name is a
literal present in the table; there is no dynamic message-name construction anywhere in the tree (checked for
`'S_' +`, `%`/f-string patterns, `HANDLERS[...]` writes). The only dynamic sends are variable message names chosen
between literals (`'S_GAME_USE_ITEM_SUCC' if fait else 'S_GAME_USE_ITEM_FAIL'`), which the scan catches.

### 3.2 Handlers by file (registered C_ names, non-stub in parentheses)

| file | registered | non-stub | notes |
|---|---|---|---|
| `handlers/lobby.py` | 125 | 92 | `@lobby_handler` = `core.handler` that never overrides another module's handler |
| `bataille/handlers.py` | 80 | 64 | battle connection (`C_FIGHT_*`, `C_BATTLE_CHAT_MSG`, custom dances); 16 stubs in `ignore` (line 401) |
| `handlers/avatar.py` | 24 | 20 | profile, appearance, clothing indices, dances |
| `handlers/clan_jeu.py` | 23 | 21 | `C_FIGHTTEAM_*` clan ("team") |
| `handlers/amis_jeu.py` | 19 | 19 | `C_SOCIAL_*` friends |
| `handlers/equipe_jeu.py` | 14 | 12 | lobby squad (`C_GAME_TEAM_*` / `C_GAME_LEAVE_TEAM` ...) |
| `handlers/sysmsg.py` | 9 | 1 | 8 stubs (`C_GAME_P2_LOG`, `C_FIGHT_CLIENT_LOG_INFO`, ...) |
| `handlers/match.py` | 8 | 5 | `C_GAME_START_MATCH2`, cancel, back-to-lobby, reconnect confirm, 3 acks |
| `handlers/login.py` | 4 | 4 | `C_LOGIN_AUTH`, `C_LOGIN_CREATE`, `C_LOGIN_ENTER`, `C_LOGIN_RELOGIN` |
| `handlers/cadeaux.py` | 2 | 2 | gifting |
| `handlers/chat.py` | 1 | 1 | `C_CHAT_NEW_MSG` |

Battle handler coverage by module (registered names): fight_pto 51, fight2_pto 25, sys_pto 2 (`C_SYS_BATTLE_ECHO`
in `bataille/handlers.py:62`, `C_SYS_GAME_ECHO` in `handlers/sysmsg.py:8`), dt_pto 3 (`C_FIGHT_CREATE_STRUCT`,
`C_FIGHT_DESTROY_STRUCT`, `C_FIGHT_RESET_STRUCT`), **fight_tool_pto 0** (no UAV/tool handler at all). Full
per-message list with line numbers and stub markers: `tools/referenced_messages.md` section "C_ messages registered
as handlers".

### 3.3 S_ messages sent, by module and by file

By module (names sent; `protos.json` module of the name): fight_pto 68, game_pto 38, game2_pto 26, fight2_pto 23,
social_pto 23, game3_pto 12, team_pto 11, rank_pto 8, dt_pto 7, room_pto 7, sys_pto 4, mail_pto 4, login_pto 4,
msg_pto 3, present_pto 2, avatar_pto 1, chat_pto 1, game4_pto 1.

Top files by distinct S_ names sent: `handlers/lobby.py` 88, `bataille/partie.py` 29, `bataille/pieges.py` 18,
`handlers/clan_jeu.py` 17, `bataille/handlers.py` 17, `bataille/equipes.py` 16, `handlers/amis_jeu.py` 15,
`bataille/objets.py` 13, `handlers/avatar.py` 12, `bataille/rappel.py` 10, `jeu_en_ligne.py` 8,
`bataille/ia/directeur.py` 7, `bataille/largages.py` 6, `bataille/mecanismes.py` 6, `bataille/en_ligne.py` 2,
`bataille/cercle.py` 1 (`S_FIGHT_UPDATE_POISON_STATUS`). Complete per-file grouping with line numbers:
`tools/referenced_messages.md` section "S_ messages sent, grouped by file".

The 4 `S_*` names referenced only outside a send call (comments): `S_GAME_GET_LOCATION_INFO`
(`handlers/lobby.py:1640`), `S_GAME_OPEN_GM_PANEL` (`handlers/lobby.py:8`), `S_ROOM_USER_QUIT`
(`handlers/lobby.py:2641`), `S_SOCIAL_ADD_FRIEND` (`handlers/amis_jeu.py:11`). No BT server code sends them.

### 3.4 Generated files (task 2)

| file | content |
|---|---|
| `tools/scan_referenced.py` | the scanner (re-runnable) |
| `tools/referenced_messages.json` | `summary`, `handlers` (name -> registrations with file/line/function/stub kind), `c_messages`, `s_messages` (sent_in, callees, mentioned_in, protos module/cmd), `missing_from_protos`, `protos_c_without_handler`, `protos_c_stub_only`, `protos_s_referenced_not_sent`, `protos_never_referenced` |
| `tools/referenced_messages.md` | short tables: summary, handlers by module/file, S_ sent by file, missing-from-protos (none), referenced-only S_, the 431 unhandled C_ names and 552 never-sent S_ names |

---

## 4. Task 3 - end-to-end Battle Royale match flow in the BT server

The full machine-checked table (154 rows: step, direction, message, `(cmd,subcmd)`, `file:line`, note; every line
asserted by `tools/flow_refs.py` against the source) is `tools/match_flow_refs.md` / `.json`. What follows is the
narrative with the key messages only.

Staging constants (`bataille/partie.py:30-31`): `STAGE_PREPARE = 1` (pre-lobby island, countdown), `STAGE_START = 2`
(plane + battle). Player states: `PLAYER_STATE_START = 13`, `PLAYER_STATE_AIR = 11`, `PLAYER_STATE_PARACHUTE = 12`
(`partie.py:32-33`); air states `AIR_STATE_FREE_DROP = 1`, `AIR_STATE_ENDED = 5`, `AIR_STATE_IN_AIRCRAFT = 6`,
`AIR_STATE_SOL = 0` (`partie.py:34-35`). `BATTLE_PREPARE_TIME = 30 s`, `BATTLE_AIRPLANE = True`, `BATTLE_CIRCLE = True`,
`BATTLE_BOTS = 99`, `BATTLE_ILE_BOTS = 10` (`config.py`).

Two ways to run the same flow:

* **local `Bataille`** (`bataille/partie.py`, used for dev / local modes): `C_GAME_START_MATCH2` creates `Bataille`
  directly in the lobby process; `S_GAME_SWITCH_TO_BATTLE` carries `login_key = bataille-<id>-<rand>` and
  `tcp_port = 47201` (`handlers/match.py:93-98`). Its `frame_loop` is started by `sess.start_frames()` from
  `accueillir` (`partie.py:421`).
* **online `ClassiqueEnLigne`** (Solo/Duo/Squad, `bataille/classique_en_ligne.py`, on the dedicated game server):
  matchmaking via `jeu_en_ligne.rechercher` (`S_GAME_MATCHING_INFO`, `jeu_en_ligne.py:297`), ticket in
  `PENDING[cle]` (`classique_en_ligne.py:67`), `C_FIGHT_REQ_LOGIN` -> `connexion()` first player = host
  (`classique_en_ligne.py:129-166`), other players via `join_invite`; the `PartieDediee._boucle` thread flushes
  `S_FIGHT_FRAME` for every session (`bataille/en_ligne.py:80-110`). Everything from `join`/`accueillir` onward is the
  same `Bataille` code; results are kept per ticket in `RESULTATS` and applied in the lobby after return.

### 4.1 Login (TCP 47100, `login_conn`, session kind `login`)

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| S | `S_SYS_GAME_ENCRYPT_SEED` (65534,101) | `core.py:123` | sent by `Session.on_connect` for every game/login/gate connection; seeds 0, no handshake |
| C | `C_LOGIN_AUTH` (1,1) | `handlers/login.py:33` | `login_auth`: loads/creates the local account from `sdkuid` |
| S | `S_LOGIN_AUTH` (1,102) | `handlers/login.py:40` | `err_code 0`, `zone_list = [{zone_id 1, gate_hostid 1, gate_ip 127.0.0.1, gate_port 47101, role_list [...]}]`, `auth_sn`, `origin_account`, `aid`, `sdk_username`, ... |
| C | `C_LOGIN_CREATE` (1,2) | `handlers/login.py:64` | optional character creation, calls `login_ok` (line 76) |
| C | `C_LOGIN_ENTER` (1,3) | `handlers/login.py:78` | enter with `uid`, calls `login_ok` (line 87) |
| S | `S_LOGIN_RES` (1,103) | `handlers/login.py:56` | `err_code 0`, `login_key = cle-locale-<uid>`, `is_relogin 0`, `server_region CN` |
| S | `S_AVATAR_GAME_PLAYER` (22,101) | `handlers/avatar.py:393` | via `avatar.send_initial` (`login.py:58`); uid, aid, name, gender, `in_battle 0` |
| C | `C_LOGIN_RELOGIN` (1,4) | `handlers/login.py:91` | auto-reconnect: `S_LOGIN_RES` with `is_relogin 1` (line 103), no avatar push |

If the launcher account is online, `login_ok` also schedules `jeu_en_ligne.reprendre(sess)` (`login.py:60-62`), which
may push `S_GAME_INFORM_RECONNECT_STATE` (24,109) 4 s later (`REPRISE_DELAI = 4.0`, `jeu_en_ligne.py:59`, send at
`jeu_en_ligne.py:486`) if a previous online match is still running.

### 4.2 Gate (TCP 47101, `gate_conn`, session kind `passerelle`)

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| E | `gate_connected` (`@on_connect('passerelle')`) | `handlers/login.py:42` | no queue: direct entry |
| S | `S_LOGIN_GATE_PREPARE` (1,111) | `handlers/login.py:31` | `is_test_branch 0, timestamp, timezone` |
| S | `S_LOGIN_JOIN_QUEUE` (1,108) | `handlers/login.py:47` | `queue_pos -1, line_time 0.0` -> client sends `C_LOGIN_ENTER` here (the gate session becomes the lobby session) |

### 4.3 Lobby (same gate TCP connection)

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_GAME_GET_AVATAR_INFO` (24,70) | `handlers/avatar.py:402` | first lobby request |
| S | `S_GAME_GET_AVATAR_INFO` (24,191) | `handlers/avatar.py:407` | full profile; bag chunks > 2500 entries go as `S_GAME_UPDATE_AVATAR_INFO` (24,192) via `send_update` (`avatar.py:384`) |
| S | `S_GAME_GET_DANCE_SLOT_LIST_SIMPLE` (28,132) | `handlers/avatar.py:398` | `send_dances` (`avatar.py:413`) |
| S | `S_GAME_SEASON_BADGE_INIT` (24,187) | `handlers/avatar.py:411` | |
| E | `lobby.after_avatar_info` | `handlers/lobby.py:2688` | unsolicited push burst after avatar info |
| S | `S_GAME_SEASON_ACCOUNT_INFO` (28,118) | `handlers/lobby.py:2698` | |
| S | `S_GAME_TASK_STATE` (24,200) | `handlers/lobby.py:547` | via `send_task_state` (called at 2699) |
| S | `S_FIGHTTEAM_MY_TEAM_INFO` (62,111) | `handlers/clan_jeu.py:235` | `clan_jeu.connexion` (lobby.py:2700); `{'team_id': 0}` at line 294 if no clan |
| S | `S_MAIL_LIST` (101,101) | `handlers/lobby.py:1328` | via `send_mail_list` (lobby.py:2701) |
| S | `S_GAME_RENAME_CNT_INFO` (24,188) | `handlers/lobby.py:2703` | |
| S | `S_GAME_OPENED_ACTIVITY` (24,194) | `handlers/lobby.py:2704` | |
| S | `S_GAME_SEVEN_DAY_SIGN_IN_INFO` (24,216) | `handlers/lobby.py:2705` | |
| S | `S_GAME_UPDATE_AVATAR_INFO` (24,192) | `handlers/lobby.py:160` | `send_update(sess, pass_reward_update(st))` at lobby.py:2706 |

The lobby then answers whatever the client UI requests (`handlers/lobby.py`, `avatar.py`, `clan_jeu.py`, `amis_jeu.py`,
`equipe_jeu.py`, `cadeaux.py`: 125 + 24 + 23 + 19 + 14 + 2 handlers; see `06-lobby-matchmaking.md`).

### 4.4 Start match

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_GAME_START_MATCH2` (24,22) | `handlers/match.py:27` | `match_queues = [{game_mode: 16, team_modes: [1|2|3]}]`; `fill_member` for Duo/Squad |
| S | `S_GAME_MATCHING_INFO` (24,156) | `jeu_en_ligne.py:297` | **online only** (Classique/Duo/Squad online, EndGame, 1v1, Showdown); UI queue state |
| S | `S_GAME_MATCH_SUCCESS` (24,171) | `handlers/match.py:97` | local `Bataille` path |
| S | `S_GAME_SWITCH_TO_BATTLE` (24,163) | `handlers/match.py:98` | local: `ip 127.0.0.1, port 47200 (KCP, unused), login_key bataille-..., tcp_port 47201` |
| S | `S_GAME_MATCH_SUCCESS` (24,171) | `jeu_en_ligne.py:398` | online match found (same pair at 352-353 for the private/room path) |
| S | `S_GAME_SWITCH_TO_BATTLE` (24,163) | `jeu_en_ligne.py:399` | online: game-server ip/port + ticket `cle` |
| E | `PENDING[login_key] = battle` | `bataille/partie.py:192` | ticket registry; `ClassiqueEnLigne` also registers every queue ticket at `classique_en_ligne.py:67` |

Failure/refusal variants: `S_GAME_CANCEL_MATCH` (24,157) + `S_MSG_TELL` (21,101) (`handlers/match.py:40-41, 46-47,
53-54, 60-61, 70-71, 86-87`; `jeu_en_ligne.py:271`). `C_GAME_CANCEL_MATCH` (`match.py:100`) -> `S_GAME_CANCEL_MATCH`
(`match.py:103`). `amis_jeu.debut_partie(sess)` flips the social/clan presence to "in game" before the switch.

### 4.5 Battle login (TCP 47201, `battle_conn`, `BattleSession`)

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| E | `battle_conn` -> `BattleSession(reader, writer)` | `serveur_local.py:272`, `bataille/session.py:56` | TCP; `frame_idx` starts at 1 (`session.py:60`) |
| S | `S_SYS_BATTLE_ENCRYPT_SEED` (65534,102) | `bataille/session.py:69` | on connect, seeds 0 |
| C | `C_FIGHT_REQ_LOGIN` (23,47) | `bataille/handlers.py:39` | `login_key`; `C_FIGHT_REQ_RELOGIN` (23,48) shares `fight_login` with `relogin_client = True` (`handlers.py:30`) |
| E | `PENDING.get(key)` | `bataille/handlers.py:42` | unknown/expired ticket -> `refuser` -> `S_FIGHT_QUIT_FIGHT` (23,103) (`handlers.py:28`) -> client returns to lobby |
| E | `battle.connexion(sess, key)` | `bataille/handlers.py:48` | online dedicated game (`ClassiqueEnLigne.connexion`, `classique_en_ligne.py:129`: first player = host, others `join_invite`) |
| E | `battle.join(sess, relogin=battle.joined)` / `join_invite` | `bataille/handlers.py:60` / `55`; `bataille/partie.py:343` / `433` | local host: `create_player` + `create_bots(nombre_bots())` (99 by default) + `accueillir` |
| E | `accueillir(sess, p, ...)` | `bataille/partie.py:370-431` | everything the joining human receives (below) |

### 4.6 Pre-lobby (starting island) and countdown

`accueillir` (`partie.py:370-431`) is both the battle-login reply and the pre-lobby setup; every message goes to the
joining player only (`moi()` = `self.push(name, data, a=p)`), except the world messages. Order on the wire (direct
`sess.send` first, the rest queued into the first `S_FIGHT_FRAME`):

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| S | `S_FIGHT_JOIN_FIGHT` (23,102) | `bataille/partie.py:377` | direct send (not framed): `fight_id, unit_id, frame_idx, battle_id 1016, scene_name, x/y/z, mode, is_relogin, fight_type 2, total_fight_num 10, open_build_elf 1, m_consume_rate = build_cost*10, team_mode, fight_sn local-<id>, use_poison_new 1` |
| S | `S_FIGHT_STATE_INFO` (23,225) | `bataille/partie.py:379` | `stage 1 (PREPARE)`, `start_stage_time` = unix(start_at) |
| S | `S_FIGHT_PLAYER_INIT` (23,105) | `bataille/partie.py:380` | own fighter, `first_init 1`, `autres=False`: pos at island spawn `ISLAND_POS (13722.47, 780, -9725) + 2`, hoe in `SLOT_HOE` (100), appearance, `avatar_equip_set` |
| S | `S_FIGHT_BAG_INFO` (23,145) | `bataille/partie.py:577` | `push_bag(p)` called at line 381 (empty bag unless `BATTLE_START_MATERIALS`) |
| S | `S_FIGHT_PLAYER_NUM` (23,137) | `bataille/partie.py:604` | `push_counts(p)` line 382: `alive_num, total_num, kill_num, alive_team_num` |
| S | `S_FIGHT_WIZ_CMD_RESP` (23,115) | `bataille/partie.py:880` | `envoyer_diamants(p)` line 383: msgpack `{"bt_diamants": 0}` (BT custom HUD counter) |
| S | `S_FIGHT_UPDATE_AOI_GRID_IDS` (83,101) | `bataille/partie.py:617` | `push_aoi(p)` line 385: 17x17 construction grid ids around the player |
| S | `S_FIGHT_WAIT_BEFORE_START` (23,169) | `bataille/partie.py:387` | countdown: `start_time = unix(started + 30)` |
| S | `S_FIGHT_AIRLINE_PREPARE` (27,138) | `bataille/partie.py:390` | plane route preview `{airline_id 1, start_jump_pos, end_jump_pos}` (route chosen in `__init__`, `make_airline` 628) |
| S | `S_FIGHT_UPDATE_POISON_STATUS` (23,122) | `bataille/cercle.py:213` | `cercle.send()` at line 392, `started=False`: phase 1000, `start_time 0, wait_time 60 + delay, in_time 0, shrink_time 0`, `cur_radius 34000`, `safe_depth 200` |
| S | `S_FIGHT_PLAYER_INIT` (23,105) | `bataille/ia/directeur.py:708` | island bots: `ile.tick` (41) -> `apparaitre` (63) -> `d.spawn(f)` (94), at most `BATTLE_ILE_BOTS = 10`, one by one every 0.4-1.6 s once the player has moved |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/ia/directeur.py:874` | island bots walking (`ile.promener` 105 -> `d.send_state` 121, every 0.1 s) |
| S | `S_FIGHT_UNIT_DESTROY` (23,104) | `bataille/ia/directeur.py:720` | at takeoff `ile.fin()` (123) hides the island bots; they are "in the plane" again |

Additional pushes during the wait: items/chests already known (`objets.announce_items` -> `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST`
23,108; `announce_chests` -> `S_FIGHT_AOI_ADD_TREASURE_LIST` 23,158), unopened airdrops (`S_FIGHT_ADD_AIRDROP_TIP`
23,187, `S_FIGHT_AOI_UPDATE_TREASURE` 23,157), trap/deco resend (`pieges.a_la_connexion`, `rappel.a_la_connexion`,
`decor.resend_destroyed`), `S_FIGHT_WIZ_CMD_RESP` again if a jackpot happened earlier. `sess.start_frames()` at line
421 starts the 20 Hz loop (`frame_loop` `session.py:124`, `FRAME_DT 0.05`).

Online only: while players are loading, `ClassiqueEnLigne.surveiller` pushes a new `S_FIGHT_WAIT_BEFORE_START`
(+5 s, capped at `RETARDATAIRES_S = 60`) every time `elapsed > start_at - 3` (`classique_en_ligne.py:312-316`).
Takeoff happens in `Bataille.tick` when `stage == STAGE_PREPARE and elapsed >= start_at` -> `self.start_match()`
(`partie.py:1012-1013`).

### 4.7 Show (no message in BT)

BT has **no** exterior-show stage: `S_FIGHT_NOTIFY_SHOW_EXTERIOR` (23,223) and `S_FIGHT_START_SHOW_EXTERIOR` (23,224)
exist in `protos.json` and in the CD 3.0.271.0 table (the second is identical, the first differs), but neither name
appears anywhere in the decompiled BT server tree (0 occurrences; see `tools/referenced_messages.json`). The time
between countdown expiry and plane takeoff is zero: `tick()` calls `start_match()` directly. The CD server
(`offline_server.py:605-609`) *does* send `S_FIGHT_NOTIFY_SHOW_EXTERIOR` + `S_FIGHT_START_SHOW_EXTERIOR` for
`MATCH_SETTINGS["show"] = 15 s` between countdown and bus. This is the first structural difference in the flow.

### 4.8 Bus (airplane)

`start_match` (`bataille/partie.py:638-669`) + `tick_plane` (`partie.py:693-727`):

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| S | `S_FIGHT_STATE_INFO` (23,225) | `bataille/partie.py:645` | `stage 2 (START)`, `start_stage_time = int(now)` -> client switches from island to plane |
| E | `cercle.start()` | `bataille/cercle.py:75` | zone clock starts at takeoff; `send()` at line 80 -> `S_FIGHT_UPDATE_POISON_STATUS` with `start_time = now`, phase 1000 wait 60 s |
| S | `S_FIGHT_AIRLINE_START` (23,138) | `bataille/partie.py:667` | `airline_id 1`, `time_ts/time_ms`, `flight_velo` (600 u/s, `PLANE_SPEED` `partie.py:46`), `pos` (start, y = `PLANE_Y` 8000, half-length 14500 -> flight about 48 s), `player_state 11`, `before_para 2`, `open_door_time = now+2`, `force_jump_time = now+dur-8`, `left_player_num = alive`, `duration 0` |
| S | `S_FIGHT_SYNC_MOUNT_PARA_POSITION` (27,234) | `bataille/partie.py:686` | only if a human's parachute item is a flying mount (item type 907, up to 5) |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/partie.py:734` | via `etat_en_vol` line 663, only when >= 2 humans: `player_state 11, parachute_state 6 (in aircraft)` to the others |
| S | `S_FIGHT_AIRLINE_UPDATE` (23,139) | `bataille/partie.py:727` | every 2.0 s (line 723-724): `time_ts/time_ms, flight_velo, pos, left_player_num = bots_in_plane + humans in plane` |
| S | `S_FIGHT_START_PARACHUTE` (23,134) | `bataille/partie.py:706` | end of flight (`t >= dur`), forced jump only for mount riders (sent to self) |
| S | `S_FIGHT_AIRLINE_LEAVE` (23,140) | `bataille/partie.py:707` | plane removed; every human still in plane becomes `in_air`; bots keep jumping at their planned times |
| E | `bots.plan_jumps(self)` | `bataille/partie.py:668` -> `bataille/bots.py:184` | each bot picks `jump_at` (beta-distributed over the flight) and a landing target near the line (teams jump together; bot teammates wait for their human) |

### 4.9 Jump / parachute

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_FIGHT_START_PARACHUTE` (23,25) | `bataille/handlers.py:566` | `type`, `extra.pos_x/y/z` |
| E | `on_parachute_start` | `bataille/partie.py:757-777` | sets `in_plane False, in_air True, pos = extra` |
| S | `S_FIGHT_START_PARACHUTE` (23,134) | `bataille/partie.py:773` | to self only (`a=p`): `player_unit_id, state 1, type 1, pos, time_ts, time_ms` |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/partie.py:734` (via 774) | to other humans only: `player_state 12, parachute_state 1 (free drop), pos, yaw/pitch/roll, velo...` |
| C | `C_FIGHT_UPDATE_PARACHUTE_STATE` (23,24) | `bataille/handlers.py:573` | client's fall/parachute state |
| E | `on_parachute_update` | `bataille/partie.py:779-786` | updates `p.pos`; relays only |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/partie.py:786` -> 734 | relay to other humans (never echoed to self); BT never sends `S_FIGHT_UPDATE_PARACHUTE_STATE` (23,133) even though the table has it |
| S | `S_FIGHT_PLAYER_INIT` (23,105) | `bataille/bots.py:401` | a bot jumps: `_start_air` spawns it in free fall (`player_state 12, using_weapon_unit_id 0`, `parachute_state 1`) |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/bots.py:409` | bot fall/parachute samples (`_send_air`), then landing (`_tick_visible_air` 411 -> line 422) |
| S | `S_FIGHT_FRAME` (23,101) | `bataille/session.py:120` | outer envelope for all of the above; `{frame_idx, msg_list: [{msg_buf}]}`, batches split at 60 000 bytes (`MAX_FRAME_BYTES`) |
| S | `S_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,218) | `bataille/session.py:161` | oracle: server asks *the game* for ground heights (`heights` flat x,z list, `ack`); used for bot landing ground / loot heights / airdrops |
| C | `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,80) | `bataille/handlers.py:97` | client reply -> `on_oracle_reply` (`session.py:194`) |

### 4.10 Landed

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_FIGHT_END_PARACHUTE` (23,26) | `bataille/handlers.py:579` | `pos_x/y/z` |
| E | `on_parachute_end` | `bataille/partie.py:797-812` | also reached by `atterrissage_implicite` (`partie.py:788`) when a `C_FIGHT_MOVE_BASIC` ground position arrives while the server still thinks the player is in the air (client skipped `END_PARACHUTE`) |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/partie.py:805` | to self (`a=p`): `avatar_basic.player_state 13 (START)` |
| S | `S_FIGHT_UNIT_DESTROY` + `S_FIGHT_PLAYER_INIT` | `bataille/partie.py:754-755` | to other humans (`_recreer_chez_les_autres`, only when `vues` inactive): old airborne avatar removed, fresh ground avatar created |
| S | `S_FIGHT_AOI_ADD_SCENE_ITEM_LIST` (23,108) | `bataille/objets.py:258` | loot around the landing point (`spawn_loot_around`, `partie.py:812` -> `938`, oracle heights, cells of `LOOT_CELL 900`) |
| S | `S_FIGHT_AOI_ADD_TREASURE_LIST` (23,158) | `bataille/partie.py:820` | chests (chunks of 100) |
| C | `C_FIGHT_SYNC_TOUCH_GROUND` (27,3) | `bataille/handlers.py:307` | the newer client sends it on landing, but BT treats it as a pure relay |
| S | `S_FIGHT_SYNC_TOUCH_GROUND` (27,104) | `bataille/handlers.py:311` | relay to other humans only (`_relais`); **no** landing/equip logic on it (contrast: CD `offline_server.py:663-686` finishes the parachute on this message) |

### 4.11 Loot, chests, airdrops, building

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_FIGHT_PICK_SCENE_ITEM` (23,6) | `bataille/handlers.py:648` | `unit_id` |
| E | `objets.pick` | `bataille/objets.py:459-498` | proximity/stack checks |
| S | `S_FIGHT_PICK_ITEM_RESULT` (23,156) | `bataille/objets.py:463` | `unit_id, succ 0/1, amount, item_id` to self |
| S | `S_FIGHT_SCENE_ITEM_UPDATE` (23,241) | `bataille/objets.py:495` | remaining `amount` on the ground item |
| S | `S_FIGHT_UNIT_DESTROY` (23,104) | `bataille/objets.py:498` | item depleted (BT's way of removing a ground item; CD server uses `S_FIGHT_AOI_DEL_SCENE_ITEM` instead) |
| S | `S_FIGHT_ADD_BAG_ITEM` (23,111) | `bataille/objets.py:308` | new bag stack (`give_stack`), or `S_FIGHT_UPDATE_BAG_ITEM` (23,109) at `objets.py:327` for an existing one |
| S | `S_FIGHT_ADD_EQUIP` (27,208) | `bataille/objets.py:355` | new equip in an empty slot - **BT-only name, absent from both CD tables** |
| S | `S_FIGHT_UPDATE_EQUIP` (23,114) | `bataille/objets.py:359` | existing equip upgraded / bullets changed |
| S | `S_FIGHT_DEL_EQUIP` (27,207) | `bataille/objets.py:366` | equip removed - **BT-only name** |
| C | `C_FIGHT_OPEN_TREASURE` (23,41) | `bataille/handlers.py:585` | after `C_FIGHT_START_OPEN_TREASURE` (23,42, a `pass` stub in BT, `handlers.py:401`) |
| E | `open_treasure` -> `hit_chest` | `bataille/partie.py:899`, `822-836` | chest hp 100 -> 50 -> 0 (2 hits), airdrop -> `largages.open_` (`largages.py:131`) |
| S | `S_FIGHT_AOI_UPDATE_TREASURE` (23,157) | `bataille/partie.py:827` | updated chest (or airdrop) state |
| S | `S_FIGHT_BURST_ITEMS` (23,233) | `bataille/objets.py:287` | loot burst at the chest/airdrop position |
| C | `C_FIGHT_CREATE_STRUCT` (83,1) | `bataille/handlers.py:735` | `dt_pto`; build cost 5 (`BATTLE_BUILD_COST`) |
| S | `S_FIGHT_CREATE_STRUCT_RESULT` (83,104) | `bataille/partie.py:1551` | per-structure `ans/ticket` to self |
| S | `S_FIGHT_INFORM_STRUCT_DAMAGE` (83,105) | `bataille/partie.py:1250` | `damage_structure` |
| S | `S_FIGHT_INFORM_RELATED_DESTROY` (83,108) | `bataille/partie.py:1284` | destroyed pieces (collapsed groups); same message for scene models from `decor.py:78` |
| S | `S_FIGHT_INFORM_DT_UNIT_DAMAGE` (83,106) | `bataille/decor.py:60` | `C_FIGHT_FIRE_HIT` with `hit_part 12` (`HIT_SCENE_MODEL`) on destructible decor; materials with the hoe |
| C | `C_FIGHT_DESTROY_STRUCT` (83,3), `C_FIGHT_RESET_STRUCT` (83,2) | `bataille/handlers.py:750`, `758` | player demolish / edit door-window style -> `S_FIGHT_RESET_STRUCT` (83,112) (`partie.py:1562, 1584`) |
| C | `C_FIGHT_BUILD_SKILL_LEVEL_UP` (23,96) | `bataille/handlers.py:744` | -> `S_FIGHT_PLAYER_UPDATE` `build_skill_level` (`partie.py:1526`), `S_FIGHT_BUILD_SKILL_LEVEL_UP` (23,240, `partie.py:1538`) |

### 4.12 Fire, hit, heal, death

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_FIGHT_MSG_FIRE_START` (23,52) | `bataille/handlers.py:702` | relayed as `S_FIGHT_EVENT` `event_type 9` only if > 1 human; `objets.on_fire_start` records the bullet key |
| C | `C_FIGHT_FIRE_HIT` (23,54) | `bataille/handlers.py:796` | single hit; `C_FIGHT_FIRE_HIT_EX` (23,55, `handlers.py:804`) for shotgun pellets; `C_FIGHT_CLOSE_COMBAT_HIT` (23,34, 816), `C_FIGHT_EXPLODE_HIT` (23,50, 822), `C_FIGHT_FLAME_HIT` (23,36, 828) |
| E | `_hit_scene` / `on_player_hits` | `bataille/combat.py:485-560` | scene-model hits -> `decor.on_hit`; fighters validated (`valider_touche` 105), structures queued, damage applied per target |
| E | `apply_damage` | `bataille/combat.py:259-311` | shield then hp; `battle.update_vitals(target)` at 294; `EVENT_SHOOT_HIT` 2 and `EVENT_SHOW_HIT_INFO` 8 events at 297-302; `kill` at 310 |
| E | `update_vitals` | `bataille/partie.py:327-341` | bots: `ia.push_bot`; humans: `push_joueur` |
| S | `S_FIGHT_PLAYER_UPDATE` (23,106) | `bataille/partie.py:339` | `avatar_basic: hp, shield, max_hp, max_shield, live_state` |
| S | `S_FIGHT_EVENT` (23,123) | `bataille/combat.py:196` | `event_type` + msgpack info (2 shoot hit, 8 damage number, 9 fire start, 10 fire end, ...) |
| C | `C_FIGHT_USE_ITEM` (23,5) | `bataille/handlers.py:716` | heal/shield; `C_FIGHT_CANCEL_MEDICINE` (23,27, 723) |
| S | `S_USE_CONSUME` (23,170) | `bataille/soins.py:61` | heal started (`item 0` at line 55/72 when refused/cancelled - the client needs it to accept the next heal); completion applies hp/shield then `S_FIGHT_PLAYER_UPDATE` |
| C | `C_FIGHT_START_RELOAD` (23,29) / `C_FIGHT_FINISH_RELOAD` (23,30) | `bataille/handlers.py:687` / `695` | start is relay-only (`S_FIGHT_START_RELOAD` 23,142 at `handlers.py:693`); finish updates the equip and sends `S_FIGHT_UPDATE_EQUIP` |
| E | `combat.kill` | `bataille/combat.py:313-365` | `update_vitals(victim)` 338, `annoncer_elimination` 339, `push_counts()` 345 |
| S | `S_MSG_SYS_DEAD` (21,104) | `bataille/combat.py:381` | kill-feed line: `hurt_reason, gun_name, hit_part, killer, victim, ...` |
| S | `S_FIGHT_KILL_NOTICE` (23,127) | `bataille/combat.py:395` | only when the killer is human: `notice tips_killer1, kill_count, victim_name, ...` |
| S | `S_FIGHT_HINT` (27,130) | `bataille/combat.py:190` | kill series banner (`series` 171): line 187 to the killer, line 190 to everyone (`all_flag 1`) |
| S | `S_FIGHT_PLAYER_NUM` (23,137) | `bataille/partie.py:604` | `push_counts()` after each kill: `alive_num, kill_num, total_num, alive_team_num` |
| S | `S_FIGHT_OVER` (23,135) | `bataille/partie.py:1654` | human victim -> `finish(False, ...)`: result screen (`is_win 0, rank = alive+1, killer, reward, road_map, ...`); the battle continues for him as spectator |
| S | `S_FIGHT_END` (23,173) | `bataille/partie.py:1656` | win only (see 4.14) |

### 4.13 Circle phases, zone damage, airdrops

`bataille/cercle.py`; phases come from `data/tables/ca_info_drama.json` (8 phases, ids 1000-1007; `Cercle.__init__`
`cercle.py:25-28`):

| phase | wait (s) | shrink (s) | safe radius -> next | hurt (hp/s) |
|---|---|---|---|---|
| 1000 | 60 | 0 | 34000 -> 34000 | 0 |
| 1001 | 200 | 180 | 34000 -> 12288 | 1 |
| 1002 | 150 | 90 | 12288 -> 6144 | 2 |
| 1003 | 120 | 90 | 6144 -> 4096 | 3 |
| 1004 | 120 | 90 | 4096 -> 2048 | 5 |
| 1005 | 120 | 60 | 2048 -> 1024 | 5 |
| 1006 | 90 | 40 | 1024 -> 512 | 5 |
| 1007 | 90 | 30 | 512 -> 0 | 5 |

(durations divided by `BATTLE_CIRCLE_SPEED = 1.0`, damage multiplied by `BATTLE_ZONE_DAMAGE = 1.0`; phase 1000 does
not shrink (`CARTE_ENTIERE = True`), the first real shrink is phase 1001.)

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| S | `S_FIGHT_UPDATE_POISON_STATUS` (23,122) | `bataille/cercle.py:213` (`send` 197) | `{fight_id, show_center 0, safe_depth 200, cur_x/z/radius, next_x/z/radius, start_time, wait_time, in_time, shrink_time}` |
| E | transitions | `cercle.py:114-133` | tick: wait ends -> `shrinking = True` -> `send()` (125); shrink ends -> `_end_phase` (105) -> `_begin_phase` (97, picks next centre within `ratio` of the radius delta, `send()` 103); last phase -> `finished`, final `send()` (112). Reconnexion/join gets the current state via `accueillir` -> `cercle.send()` (392) |
| E | zone damage | `cercle.py:135-168` -> `combat.zone_damage` (`combat.py:705`) | every 1 s for fighters outside `current()`; `apply_damage(..., HIT_TYPE_POISON, HURT_ZONE, ignore_shield=True)` -> `S_FIGHT_PLAYER_UPDATE`, `S_MSG_SYS_DEAD`; bots are protected for `COINCE_DEHORS = 30 s` and teleported back inside if stuck |
| E | airdrop trigger | `bataille/partie.py:1054-1060` | in `tick` every second: at circle phases `PHASES = (1002, 1004, 1006)` (`largages.py:28`) once per game, guarded by `any((not h.in_plane for h in humains if not h.alive))` at line 1058 (as decompiled, fires only when a human is dead; likely a BT bug or pycdc artefact) |
| S | `S_FIGHT_AIRDROP_LAUNCH` (23,172) | `bataille/largages.py:111` | item 9102, sound |
| S | `S_FIGHT_ADD_AIRDROP_TIP` (23,187) | `bataille/largages.py:112` | map marker |
| S | `S_FIGHT_AOI_UPDATE_TREASURE` (23,157) | `bataille/largages.py:113` | `is_airdrop 1, landed 0` |
| S | `S_FIGHT_SYNC_AIRDROP_POS` (27,197) | `bataille/largages.py:119` | descent target/speed (`sync` 117; sent again when landed by `tick` 121-129) |
| S | `S_FIGHT_DEL_AIRDROP_TIP` (23,188) | `bataille/largages.py:142` | airdrop opened (`open_` 131) |
| S | `S_FIGHT_UNIT_DESTROY` (23,104) | `bataille/largages.py:150` | empty airdrop removed 15 s later |

### 4.14 Victory, results

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| E | `check_victory` | `bataille/partie.py:1073-1086` | called from `combat.kill` (`combat.py:365`) and bot deaths in `ia/`; `len(alive) == 1 and humans alive` -> `finish(True, f=human)`; no human alive and <= 1 survivor -> `end_spectate` |
| E | `finish` | `bataille/partie.py:1634-1662` | rank 1 if win else `alive + 1`; computes gold/exp (`gains` 1664), pushes result |
| S | `S_FIGHT_OVER` (23,135) | `bataille/partie.py:1654` | to the human only (`a=p`): `is_win, total, rank, timeout 15, killer, reward, dead_reason, team_mode 1, road_map (last 200 pts), kill, human_damage, build_num, move_dist, collect_material_num, live_exp, kill_exp, rank_exp, battle_gold_num, level, exp, appearance, alive_team_num, death_time` |
| S | `S_FIGHT_END` (23,173) | `bataille/partie.py:1656` | if win: to all humans `{winner: name, timeout: 15, team_mode: 1}`; `self.over = True` stops the tick |
| E | `end_spectate` | `bataille/partie.py:1088-1097` | dead player watching, last bot wins -> `S_FIGHT_END` (23,173) at line 1095 |
| E | ranking/rewards | `partie.py:1118` (`cloturer_classement`), `1681` (`recompenser`), `1700` (`annoncer_niveau`) | local path writes `role` and saves the account |
| S | `S_GAME_UPDATE_AVATAR_INFO` (24,192) | `bataille/partie.py:1711` | on the **lobby** connection (still open): `progression.champs_niveau(role)` (lv/exp/gold) |
| S | `S_MSG_BANNER` (21,105) | `bataille/partie.py:584` | `push_tip`: level-up / jackpot banner on the lobby connection |
| E | online result | `jeu_en_ligne.py:675` (`appliquer_classique`) | after return to lobby, read from `RESULTATS` via `/resultat?cle=...`; adds ranking points, missions, gold, exp |
| S | `S_GAME_UPDATE_AVATAR_INFO` (24,192) | `jeu_en_ligne.py:612` | `_diamants_niveau` on the lobby connection; `S_MSG_TELL` (21,101) on messages/jackpot |

For Duo/Squad (`equipes_jeu` present) `finish` delegates to `bataille/equipes.py` (`S_FIGHT_TEAM_*`, knockdown/rescue
flow) and the place is the team's; for the 1v1 duel `duel.py` sends its own HUD (`S_FIGHT_*`); EndGame has its own
subclass (`bataille/endgame.py`). All reuse `accueillir` / `start_match` / `tick` / `finish` messages.

### 4.15 Back to lobby

| dir | message (cmd,subcmd) | source | note |
|---|---|---|---|
| C | `C_FIGHT_QUIT` (23,2) | `bataille/handlers.py:767` | battle connection |
| E | `fight_quit` | `bataille/handlers.py:768-783` | multi-human / invited guest -> `depart_humain`; local host -> `b.abandon()` (780), `b.over = True`, `PENDING.pop`, `sess.closed = True` (no reply message on the battle socket) |
| E | `abandon` | `bataille/partie.py:1132-1158` | counts the player as eliminated now if the match is running (rank = alive), closes ranking |
| C | `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` (26,66) or `C_GAME_BATTLE_CONN_FAIL` (24,99) | `handlers/match.py:105` | on the lobby connection (client returns to lobby UI) |
| E | `back_to_lobby` | `handlers/match.py:106-109` | `amis_jeu.fin_partie(sess)`; if `sess.state['duel_en_ligne']`: `jeu_en_ligne.resultat(sess)` |
| E | `resultat` | `jeu_en_ligne.py:536` | polls game server `/resultat?cle=...`, `_appliquer_une_fois` (440) -> `appliquer` (571) -> for Classique `appliquer_classique` (675) |
| C | `C_GAME_RECEIVED_FIGHT_OVER_MSG` (24,18), `C_GAME_WATCH_QUIT`, `C_GAME_UPDATE_REC_STATUS` | `handlers/match.py:117` | ack stub (`pass`) |
| E | dedicated cleanup | `bataille/en_ligne.py:154` (`oublier`) | 60 s after `over`: `PENDING` tickets dropped, sessions closed |

### 4.16 BT flow vs our CD `offline_server.py` flow (step map)

| step | BT Revival | CD `offline_server.py` (Reborn v1.2) |
|---|---|---|
| login/gate | `S_SYS_GAME_ENCRYPT_SEED`, `C_LOGIN_AUTH` -> `S_LOGIN_AUTH`, gate `S_LOGIN_GATE_PREPARE` + `S_LOGIN_JOIN_QUEUE`, `C_LOGIN_ENTER` -> `S_LOGIN_RES` + `S_AVATAR_GAME_PLAYER` | same messages (one TCP endpoint), `S_LOGIN_AUTH` encoded with the 3.0.271.0 table (different `zone_list`) |
| lobby | `C_GAME_GET_AVATAR_INFO` -> `S_GAME_GET_AVATAR_INFO` + `S_GAME_GET_DANCE_SLOT_LIST_SIMPLE` + `S_GAME_SEASON_BADGE_INIT` + `after_avatar_info` burst (8 further pushes) | `C_GAME_GET_AVATAR_INFO` -> `S_GAME_GET_AVATAR_INFO` only (no unsolicited season/task/mail/clan burst) |
| start match | `S_GAME_MATCHING_INFO` (online) -> `S_GAME_MATCH_SUCCESS` + `S_GAME_SWITCH_TO_BATTLE` | directly `S_GAME_MATCH_SUCCESS` + `S_GAME_SWITCH_TO_BATTLE` (`offline_server.py:430-432`) |
| battle login | `S_SYS_BATTLE_ENCRYPT_SEED`, `C_FIGHT_REQ_LOGIN`/`REQ_RELOGIN` -> `S_FIGHT_JOIN_FIGHT` | `S_SYS_BATTLE_ENCRYPT_SEED`, `C_FIGHT_REQ_LOGIN`/`C_FIGHT_LOGIN` -> `S_FIGHT_JOIN_FIGHT` (`offline_server.py:448-456`), then later `S_FIGHT_STATE_INFO` + `S_FIGHT_PLAYER_INIT` in `battle_start_prepare` (`503-522`) |
| pre-lobby/countdown | `S_FIGHT_JOIN_FIGHT` -> `S_FIGHT_STATE_INFO(1)` + `S_FIGHT_PLAYER_INIT` + bag/counts/AOI + `S_FIGHT_WAIT_BEFORE_START` + `S_FIGHT_AIRLINE_PREPARE` + `S_FIGHT_UPDATE_POISON_STATUS`; island bots | `S_FIGHT_STATE_INFO(stage 1)` + `INIT` + bag; `S_FIGHT_WAIT_BEFORE_START` only when `cmd_start` runs (`offline_server.py:703`); no airline prepare, no poison, bot pre-lobby is CD-server side |
| show | **none** (messages exist in table, unused) | `S_FIGHT_NOTIFY_SHOW_EXTERIOR` + `S_FIGHT_START_SHOW_EXTERIOR`, `show = 15 s` (`offline_server.py:607-609`) |
| bus | `S_FIGHT_STATE_INFO(2)`, `S_FIGHT_AIRLINE_START`, `S_FIGHT_AIRLINE_UPDATE` (2 s), `S_FIGHT_AIRLINE_LEAVE`; `AIRLINE_PREPARE` was already sent at login | `S_FIGHT_STATE_INFO(2)`, `S_FIGHT_AIRLINE_PREPARE`, `S_FIGHT_AIRLINE_START`, `S_FIGHT_AIRLINE_UPDATE` (1 s), `S_FIGHT_AIRLINE_LEAVE` (`offline_server.py:616-636`) |
| jump/parachute | `C_FIGHT_START_PARACHUTE` -> `S_FIGHT_START_PARACHUTE`; `C_FIGHT_UPDATE_PARACHUTE_STATE` relay; bots via `S_FIGHT_PLAYER_INIT`/`UPDATE` | same `S_FIGHT_START_PARACHUTE` (`639-650`); `C_FIGHT_UPDATE_PARACHUTE_STATE` ignored (no other players) |
| landed | `C_FIGHT_END_PARACHUTE` (or implicit ground position) -> `S_FIGHT_PLAYER_UPDATE(player_state 13)` + loot lists; `C_FIGHT_SYNC_TOUCH_GROUND` relay only | `C_FIGHT_END_PARACHUTE` **or** `C_FIGHT_SYNC_TOUCH_GROUND` -> `S_FIGHT_UPDATE_EQUIP` + `S_FIGHT_PLAYER_UPDATE(using_weapon_slot)` (`659-686`) |
| loot | `S_FIGHT_PICK_ITEM_RESULT`, `S_FIGHT_SCENE_ITEM_UPDATE` + `S_FIGHT_UNIT_DESTROY`, `S_FIGHT_ADD_BAG_ITEM`/`UPDATE_BAG_ITEM`, `S_FIGHT_ADD_EQUIP`/`UPDATE_EQUIP`, chest `S_FIGHT_AOI_UPDATE_TREASURE` + `S_FIGHT_BURST_ITEMS` | `S_FIGHT_PICK_ITEM_RESULT`, `S_FIGHT_AOI_DEL_SCENE_ITEM`, `S_FIGHT_ADD_BAG_ITEM`/`UPDATE_BAG_ITEM`, `S_FIGHT_UPDATE_EQUIP` |
| fire/hit | full server-side damage (`C_FIGHT_FIRE_HIT` -> hp updates, events, kill feed) | **no damage handlers** (no `C_FIGHT_FIRE_HIT`); bots fight each other, player takes no damage |
| circle | `S_FIGHT_UPDATE_POISON_STATUS` (8 phases) + zone damage + airdrops | none |
| end/results | `S_FIGHT_OVER`, `S_FIGHT_END`, `S_MSG_SYS_DEAD`, `S_FIGHT_HINT`, `S_FIGHT_KILL_NOTICE`, `S_FIGHT_PLAYER_NUM` | only `S_FIGHT_KILL_NOTICE` (bots killing each other, `offline_server.py:1397`) + one `S_FIGHT_PLAYER_NUM`; no `S_FIGHT_OVER`/`S_FIGHT_END` |
| back to lobby | `C_FIGHT_QUIT`, `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE`, online result application | no `C_FIGHT_QUIT` handler; client leaves with `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` (ignored, 0 handlers) |

---

## 5. Task 4 - gap notes (high level): BT-implemented messages our CD server lacks

Baseline: `offline_server.py` registers **38** `C_*` handlers, of which **20** are battle (`C_FIGHT_*` /
`C_SYS_BATTLE_ECHO`) and 18 are login/profile/rename/echo (4 of those are no-ops: `on_ignored`); BT registers 308 names
(240 non-stub), of which 64 non-stub + 16 stubs are on the battle connection (50 of the 64 non-stub names are not
handled by CD at all). Of BT's 243 sent `S_*` names, `offline_server.py` references 51 (50 passed to a send/encode
call). Grouped by what likely matters for a CD match (ids are the 3.0.271.0 table's; always encode with the CD table,
not BT's):

1. **Combat / damage pipeline (highest impact).** BT handles and acts on `C_FIGHT_FIRE_HIT` (23,54),
   `C_FIGHT_FIRE_HIT_EX` (23,55), `C_FIGHT_MSG_FIRE_START` (23,52), `C_FIGHT_MSG_FIRE_TRY` (23,82),
   `C_FIGHT_MSG_FIRE_END` (23,53), `C_FIGHT_EXPLODE_HIT` (23,50), `C_FIGHT_FLAME_HIT` (23,36),
   `C_FIGHT_CLOSE_COMBAT_START` (23,33) / `C_FIGHT_CLOSE_COMBAT_HIT` (23,34, CD only uses it for pickaxe hits on
   chests), `C_FIGHT_FALL_DAMAGE` (23,45); heals `C_FIGHT_USE_ITEM` (23,5), `C_FIGHT_CANCEL_MEDICINE` (23,27);
   reload/weapon handling `C_FIGHT_START_RELOAD` (23,29), `C_FIGHT_FINISH_RELOAD` (23,30), `C_FIGHT_CANCEL_RELOAD`
   (23,31), `C_FIGHT_SET_USING_WEAPON` (27,63 in BT - a BT-only name whose id is CD's `C_FIGHT_SLOTBAG_SWAP_ITEM`),
   `C_FIGHT_SET_USING_WEAPON_SLOT` (23,11); inventory `C_FIGHT_DEL_BAG_ITEM`
   (23,18), `C_FIGHT_SWAP_EQUIP` (23,7). Resulting CD-side messages our server never sends today: `S_FIGHT_PLAYER_UPDATE`
   with `hp/shield/live_state` from hits (it sends bot moves only), `S_FIGHT_EVENT` (23,123), `S_MSG_SYS_DEAD` (21,104),
   `S_FIGHT_HINT` (27,130), `S_USE_CONSUME` (23,170), `S_FIGHT_START_RELOAD` (23,142); `S_FIGHT_UPDATE_EQUIP`/
   `S_FIGHT_UPDATE_BAG_ITEM` are only sent on pickups, never on use/reload. Without these the player cannot damage bots
   with real hits, bots cannot damage the player, heals never complete.
2. **Storm / zone + airdrops.** No circle at all: missing `S_FIGHT_UPDATE_POISON_STATUS` (23,122; identical in CD
   3.0.271.0), the 8-phase scheduler (`ca_info_drama`), zone damage feeding `apply_damage`/`S_MSG_SYS_DEAD`, and the
   airdrop sequence at phases 1002/1004/1006 (`S_FIGHT_AIRDROP_LAUNCH` 23,172, `S_FIGHT_ADD_AIRDROP_TIP` 23,187,
   `S_FIGHT_AOI_UPDATE_TREASURE` with `is_airdrop 1`, `S_FIGHT_SYNC_AIRDROP_POS` 27,197, `S_FIGHT_DEL_AIRDROP_TIP`
   23,188) plus loot at the landing spot.
3. **Match end / results.** Missing `S_FIGHT_OVER` (23,135, CD layout differs from BT's), `S_FIGHT_END` (23,173,
   identical), the end-of-spectate `S_FIGHT_END`, and live `S_FIGHT_PLAYER_NUM` updates (`alive_num/kill_num/
   total_num`; CD sends one static `S_FIGHT_PLAYER_NUM` at spawn). `S_FIGHT_KILL_NOTICE` already exists in CD for bot
   kills.
4. **Bots and world simulation messages.** BT drives bots entirely through `S_FIGHT_PLAYER_INIT` (23,105) when a bot
   spawns/jumps/lands, `S_FIGHT_PLAYER_UPDATE` (23,106) with `move_info` + `avatar_basic` (hp, live_state,
   using_weapon_unit_id, jump/parachute state, `sync_sn`), `S_FIGHT_UNIT_DESTROY` (23,104) when a bot leaves
   visibility or dies, `S_FIGHT_ACTION` (23,159, already used by our bots for shot mode) for bot heals/build
   animations, `S_FIGHT_EVENT` (23,123) for bot shots/hits, `S_USE_CONSUME` only for humans. CD's
   `offline_server.py`/`bots.py` already send some
   `S_FIGHT_PLAYER_INIT`/`UPDATE`/`ACTION`/`UNIT_DESTROY` for its own bots; the missing piece is feeding real combat
   results (hp/live_state from hits, kills) into those, plus `S_FIGHT_EVENT` so the client plays hit/impact effects.
5. **Building / destruction follow-through.** BT handles `C_FIGHT_DESTROY_STRUCT` (83,3), `C_FIGHT_RESET_STRUCT`
   (83,2, door/window edits) and `C_FIGHT_BUILD_SKILL_LEVEL_UP` (23,96); sends `S_FIGHT_RESET_STRUCT` (83,112),
   `S_FIGHT_INFORM_STRUCT_DAMAGE` (83,105), `S_FIGHT_INFORM_DT_UNIT_DAMAGE` (83,106, decor models),
   `S_FIGHT_INFORM_RELATED_DESTROY` (83,108 via collapse groups),
   `S_FIGHT_BUILD_SKILL_LEVEL_UP` (23,240) and `S_FIGHT_PLAYER_UPDATE` with `build_skill_level`. CD already sends
   `S_FIGHT_CREATE_STRUCT_RESULT`/`S_FIGHT_INFORM_DT_UNIT_DAMAGE`/`S_FIGHT_INFORM_RELATED_DESTROY` for single pieces,
   but has no edit/demolish/skill-level handlers.
6. **Battle session lifecycle and misc relays.** `C_FIGHT_QUIT` (23,2, currently unhandled: client just drops the
   connection -> use it to close the match cleanly), `C_FIGHT_REQ_RELOGIN` (23,48), `C_FIGHT_ACTION` (23,39),
   `C_FIGHT_SYNC_JUMP_STATE` (23,4), `C_FIGHT_CLIENT_LOG_INFO` (23,66, BT uses it as a client-side diagnostic channel
   + anti-cheat signal), and the oracle pair `S_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,218) /
   `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (23,80) that BT uses to get ground heights from the client for bot landing,
   loot and airdrops. Relays (`C_FIGHT_MOVE_BASIC`, `C_FIGHT_OP_MOVE`, `C_FIGHT_SYNC_STATE`, `C_FIGHT_SYNC_CAMERA`,
   `C_FIGHT_SYNC_JUMP_STATE`, `C_FIGHT_ACTION`) only matter once more than one human is in the match.
7. **Loot / equipment representation differences to respect.** BT's `S_FIGHT_ADD_EQUIP` (27,208) and
   `S_FIGHT_DEL_EQUIP` (27,207) do not exist in the CD 3.0.271.0 table; the CD equivalents our server already uses
   are `S_FIGHT_UPDATE_EQUIP` (23,114, note `#13` is `custom_id INT32` in CD, not BT's `level UINT8`) and
   `S_FIGHT_AOI_DEL_SCENE_ITEM` instead of BT's `S_FIGHT_SCENE_ITEM_UPDATE` + `S_FIGHT_UNIT_DESTROY`. BT's
   `S_FIGHT_BAG_INFO` (23,145) is not sent by CD at all (bag is built incrementally).
8. **Duo / Squad and social features (optional).** BT has 25 registered (15 non-stub) `fight2_pto` handlers covering knockdown/rescue
   (`C_FIGHT_TEAM_DO_RESCURE`, `C_FIGHT_TEAM_CANCEL_RESCURE`), team chat (`C_BATTLE_CHAT_MSG` 27,27), auto-parachute,
   map marks, traps, customs dances; our CD server is Solo-only, so these are lower priority and many team messages
   have type drift between the two tables (`S_FIGHT_TEAM_*`: 3-5 wire changes each).
9. **Lobby surface (out of match scope, for completeness).** BT answers 125 `C_*` names in `handlers/lobby.py`
   (plus 24 avatar, 23 clan, 19 friends, 14 squad, 2 gifts) and sends 88 `S_*` names on the lobby connection; our CD
   server has 18 non-battle handlers in total (6 login incl. wiz/random-name, 12 game/profile/rename/echo, 4 of them
   no-ops). Most visible gaps are task/season/pass/mail/clan/friends/shop flows that BT implements with local saves
   (or stubs for online meta-servers).

---

## 6. Files produced by this analysis

All under `C:\Users\HP\Desktop\cd-revive\work\btrevival-analysis\tools\`:

| file | produced by | content |
|---|---|---|
| `proto_crossref.py` / `proto_crossref.json` | task 1 | full diff data: stats, module matrix, 27 id mismatches, 39 collisions, per-name records with field-level diffs, only-BT/only-CD groups |
| `proto_body_differences.md` | task 1 | 189 shared names with differing bodies (class, wire count, compact changes) |
| `proto_battle_diffs.md` | task 1 | battle + login/game modules: differing bodies, id mismatches, BT-only / CD-only |
| `proto_id_mismatches.md` | task 1 | id mismatches + same-id collisions |
| `proto_only_bt.md`, `proto_only_cd.md` | task 1 | 221 BT-only and 318 CD-only names grouped by module/CMD |
| `scan_referenced.py` / `referenced_messages.json` / `referenced_messages.md` | task 2 | 308 registered C_ handlers (240 non-stub / 68 stub), 243 S_ sent, grouped by file, missing-from-protos (none), never-referenced protos names |
| `flow_refs.py` / `match_flow_refs.json` / `match_flow_refs.md` | task 3 | 154 line-checked flow references (message, `(cmd,subcmd)`, `file:line`, note) |

Re-run (Python 3.12):

```
C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe work\btrevival-analysis\tools\proto_crossref.py
C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe work\btrevival-analysis\tools\scan_referenced.py
C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe work\btrevival-analysis\tools\flow_refs.py
```

(`flow_refs.py` prints `all 154 flow references verified` when the cited lines still match the decompiled tree.)

---

## 7. Caveats

* The BT source is pycdc 0.8.4 output; `bataille/session.py:124-149` (`frame_loop`) and `core.py` `Session.run` are
  mis-decompiled in harmless ways (details and `.pyc` verification in `01-transport-protocol.md`). Line numbers are
  the ones of the decompiled text; the logic attributed to them (`tick`, `flush_frame`, `S_FIGHT_FRAME`) is confirmed
  by `01-transport-protocol.md`'s `.pyc` checks and by the shipped log messages.
* BT's `protos.json` is the table exported from the BuildTopia client the server is built for (`proto_ver 276659`),
  not Creative Destruction's. All "identical/differ" statements are about table rows, not about observed wire
  captures; they predict what the CD 3.0.271.0 client codec will accept or drop (unknown tags are skipped by
  `skip_len` using the tag's wire class, which is why wire-class changes, not only renames, are called out).
* `S_FIGHT_UPDATE_POISON_STATUS` has the same name and body in BT and CD 3.0.271.0, so a storm port can reuse the
  BT message unchanged; `S_FIGHT_OVER` and `S_FIGHT_JOIN_FIGHT`/`S_FIGHT_PLAYER_INIT`/`PLAYER_UPDATE` must be encoded
  with the CD 3.0.271.0 layouts (CD's `medal_commit`, `using_weapon_slot`, `custom_id`, etc.).
* CD 3.0.271.0's 99 new messages include none used by BT's server logic; the 3.0.210 -> 3.0.271.0 body changes affect
  58 shared names, 21 of which BT still has in their old 3.0.210 shape (BT's table was not updated for them, and
  neither for the other 37 where BT differs from both CD tables).
