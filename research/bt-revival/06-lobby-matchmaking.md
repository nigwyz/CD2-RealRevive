# 06 — BT Revival local server: login, profile, lobby, rooms, matchmaking

Scope: decompiled Python 3.11 server from `C:\BT Revival\serveur\*.pyc`
(`C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur`), config `config.py`. Service path from
first TCP connect to entering battle. All line references are to the decompiled tree unless noted.
Message IDs (`cmd`/`subcmd` on the wire) were read from the live table `C:\BT Revival\serveur\data\protos.json`
(PROTO_VER 276659, 1536 messages: 739 `C_`, 797 `S_`).

> Big picture: this "local server" is a **hybrid**. Login, profile, lobby UI, mail, tasks, shop, clan UI,
> friends list, settings and the *local* Battle-Royale-with-bots fallback run in-process over TCP on
> `127.0.0.1`. **All real matchmaking for 1v1 Buildfight, Classique (Solo/Duo/Squad), EndGame,
> Sans construction, BT Showdown, friend challenges and custom rooms is delegated over HTTPS to remote
> "jeu" servers** (`jeu_en_ligne.py`) using tokens/account id supplied by the Windows launcher
> (`BT_COMPTE_ID`, `BT_PSEUDO`, `BT_API`, `BT_JETON`, `BT_JEU_JETON`). Without those env vars (dev `.bat`),
> `C_GAME_START_MATCH2` for those modes is **refused** (`S_GAME_CANCEL_MATCH` + message) — the local server does
> **not** queue players and does **not** start Classique/Duel against bots (except the dead fallback branch, §6.3).

---

## 1. Process, ports, wiring

`serveur_local.py:277-305` starts 4 listeners on `config.HOST = '127.0.0.1'` (`config.py:2-7`):

| Port | const | asyncio callback | Session kind | Purpose |
|---|---|---|---|---|
| 47080 | `HTTP_PORT` | `http_handle` (`serveur_local.py:122-260`) | — | plain HTTP: server lists, `/bt/*` patches/endpoints, `/bt/arret` kills server (`:230-238`) |
| 47100 | `GAME_PORT` | `login_conn` (`:262-265`) | `'login'` | login/auth (`S_SYS_GAME_ENCRYPT_SEED` only, no connect hook) |
| 47101 | `GATE_PORT` | `gate_conn` (`:267-270`) | `'passerelle'` | game gate: login enter/create, lobby, matchmaking, chat… |
| 47201 | `BATTLE_TCP_PORT` | `battle_conn` (`:272-275`) → `BattleSession` | `'bataille'` | local battle over **TCP** (frames 20 Hz) |
| (47200) | `BATTLE_PORT` | none | — | KCP/UDP port, **never bound**; advertised as `port` while `tcp_port` = 47201 (client patched to force TCP) |

Both TCP gateways (`login`, `passerelle`, `bataille`) share one framing/codec (`core.py:60-170`, `nex.py`):

* Frame = `u16 LE (len(payload)+2)` + payload. Minimum frame length 5 else connection closed (`core.py:95-97`).
* Payload = `u16 cmd | u8 subcmd | tagged fields` (`nex.py:3-10, 267-277`). Unknown cmd/sub → ignored with warning
  (`core.py:149-151`). Unknown fields skipped, missing fields defaulted.
* RC4 is **disabled**: `Session.on_connect` sends `S_SYS_GAME_ENCRYPT_SEED {need_encrypt:0,in_seed:0,out_seed:0,need_handshake:0}`
  (65534/101) (`core.py:122-123`); battle sends `S_SYS_BATTLE_ENCRYPT_SEED` (65534/102) (`bataille/session.py:68-69`).
  `nex.Rc4` + `client_seed_transform` exist but are unused (`nex.py:280-315`).
* Dispatch: `@core.handler(*names)` fills `core.HANDLERS[name]` (`core.py:28-34`). If no handler → **silently dropped**
  (`core.py:158-159`). Handler exceptions are caught + logged only (`core.py:162-168`); no protocol error is returned.
  20 undecodable messages close the connection (`core.py:140-148`).
* Module import order `handlers/__init__.py:3-14`: http, sysmsg, login, avatar, match, chat, amis_jeu, clan_jeu,
  equipe_jeu, cadeaux, lobby. `lobby.lobby_handler` (`handlers/lobby.py:119-133`) never overwrites a message owned by
  another module. Only collision: `C_GAME_CHECK_GIVE_PRESENT` (cadeaux wins, lobby's stub skipped).
* Total handlers registered (handlers/* + bataille/handlers.py): 308 distinct `C_` names; every name exists in
  `protos.json`; every `S_` name sent exists too.
* `Session` fields: `account` (full JSON dict from `saves/compte_<sdkuid>.json`), `player` (reference to
  `account['roles'][0]`), `state` (per-connection dict, not persisted), `rc4_in/out=None` (`core.py:40-58`).
  `on_close` calls `core.CLOSE_HOOKS` (`nuage.session_fermee`, `serveur_local.py:288`).
* Gate connect hook (`login.py:42-47`): sends `S_LOGIN_GATE_PREPARE` (1/111) then
  `S_LOGIN_JOIN_QUEUE {conn_key:'', queue_pos:-1, line_time:0.0}` (1/108) → **no queue**, direct entry.
* Config defaults (`config.py`): local identity, `UNLOCK_ALL=False`, `PLAYER_ROLES=[]`, `START_LEVEL=1`,
  `START_GOLD/STAR/DIAMOND=0`, `BATTLE_BOTS=99`, `BATTLE_AIRPLANE=True`, `BATTLE_PREPARE_TIME=30`,
  `BATTLE_START_MATERIALS=0`, `BATTLE_BUILD_COST=5`, `COMMANDES_TRICHE=False`, `JOURNAL_DETAIL=False`.

HTTP routes that matter for discovery (served on 47080, plain text responses):
* `GET /loginlist.txt` & `/loginlist_rel_cn.txt` → `"1 127.0.0.1 47100 local\n"` (`login.py:15-18`).
* `GET /client_zonelist.txt` & `/client_zonelist_rel_cn.txt` → `"1 Serveur-Local hybrid 202001010000 1 local\n"` (`login.py:20-23`).
* Others (`serveur_local.py:132-238`): `/bt/langue?l=fr|en`, `/bt/boutique_jour`, `/bt/pack_taux`,
  `/bt/showdown/<action>`, `/bt/photo[...]`, `/bt/defi[...]`, `/bt/salon[?serveur=eu|sg]`,
  `/bt/classement/photos`, `/bt/serie`, `/bt/reseau[?choisir=eu|sg|auto]`, `/bt/arret` (flush saves then `os._exit(0)`).

---

## 2. Message-ID cheat sheet (wire `cmd`/`sub`)

Login / gate:
| Message | cmd/sub | Message | cmd/sub |
|---|---|---|---|
| `C_LOGIN_AUTH` | 1/1 | `S_LOGIN_AUTH` | 1/102 |
| `C_LOGIN_CREATE` | 1/2 | `S_LOGIN_RES` | 1/103 |
| `C_LOGIN_ENTER` | 1/3 | `S_LOGIN_GATE_PREPARE` | 1/111 |
| `C_LOGIN_RELOGIN` | 1/4 | `S_LOGIN_JOIN_QUEUE` | 1/108 |
| `C_LOGIN_ENTER_CREATE_ROLE` | 1/9 (ignored) | `S_AVATAR_GAME_PLAYER` | 22/101 |
| `S_SYS_GAME_ENCRYPT_SEED` | 65534/101 | `C_SYS_GAME_ECHO` / `S_SYS_GAME_ECHO` | 65534/1, 65534/103 |

Lobby / match:
| Message | cmd/sub | Message | cmd/sub |
|---|---|---|---|
| `C_GAME_GET_AVATAR_INFO` | 24/70 | `S_GAME_GET_AVATAR_INFO` | 24/191 |
| `S_GAME_UPDATE_AVATAR_INFO` | 24/192 | `C_GAME_GET_MATCH_STATE` | 24/39 |
| `S_GAME_MODE_MATCH_STATES` | 26/130 | `C_GAME_START_MATCH2` | 24/22 |
| `S_GAME_MATCHING_INFO` | 24/156 | `S_GAME_MATCH_SUCCESS` | 24/171 |
| `S_GAME_SWITCH_TO_BATTLE` | 24/163 | `S_GAME_CANCEL_MATCH` | 24/157 |
| `C_GAME_CANCEL_MATCH` | 24/23 | `C_GAME_BATTLE_CONN_FAIL` | 24/99 |
| `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` | 26/66 | `C_GAME_CONFIRM_RECONNECT_BATTLE` | 24/19 |
| `S_GAME_INFORM_RECONNECT_STATE` | 24/109 | `C_GAME_GET_PZ_MAIN_PAGE` | 26/80 |
| `S_GAME_GET_PZ_MAIN_PAGE` | 26/166 | `C_GAME_GET_USER_INFO` | 24/21 |
| `S_GAME_GET_USER_INFO` | 24/154 | `C_GAME_GET_USER_CLOTHES_INFO` | 26/81 |
| `S_GAME_GET_USER_CLOTHES_INFO` | 26/167 | `C_GAME_GET_ALL_GRADING_INFO` | 26/96 |
| `S_GAME_GET_USER_GRADING_INFO` | 26/180 | `C_GAME_GET_USER_SET` / `S_GAME_USER_SET` | 28/14, 26/141 |
| `S_GAME_TASK_STATE` | 24/200 | `S_GAME_WIZ_CMD_RESP` | 24/102 (bt_objectifs) |
| `S_MAIL_LIST` | 101/101 | `S_GAME_SEVEN_DAY_SIGN_IN_INFO` | 24/216 |
| `S_GAME_RENAME_CNT_INFO` | 24/188 | `S_GAME_SEASON_ACCOUNT_INFO` | 28/118 |
| `S_GAME_SEASON_BADGE_INIT` | 24/187 | `S_GAME_OPENED_ACTIVITY` | 24/194 |
| `S_GAME_GET_DANCE_SLOT_LIST_SIMPLE` | 28/132 | `S_MSG_TELL` / `S_MSG_BANNER` | 21/101, 21/105 |
| `C_CHAT_NEW_MSG` | 82/1 | `S_CHAT_NEW_MSG` | 82/102 |

Rooms `C_ROOM_*` are cmd 121: `LIST`=1, `ENTER`=2, `QUIT`=3, `CREATE`=4, `SEARCH`=5, `CHANGE_POS`=6,
`CHANGE_USER_AREA`=7, `KICK_USER`=8, `START_FIGHT`=9, `CHANGE_HOST`=10, `GET_ROOM_INFO`=11, `GET_USER_ROOM_DIGEST`=12,
`REFRESH_ROOM_LIST`=13, `OPEN_ROOM_UI`=14, `DELETE_ROOM`=15. `S_ROOM_LIST`=121/101, `S_ROOM_INFO`=121/102,
`S_ROOM_SEARCH_RESULT`=121/107, `S_ROOM_OPEN_ROOM_UI_RESULT`=121/110, `S_ROOM_NOT_IN_ROOM`=121/111,
`S_ROOM_START_FIGHT_FAILED`=121/112.

Friends-team: `C_GAME_INVITE_FRIEND_TEAM` 24/24, `C_GAME_DEAL_INVITE_TEAM` 24/25, `C_GAME_APPLY_FRIEND_TEAM` 24/26,
`C_GAME_DEAL_APPLY_TEAM` 24/27, `C_GAME_LEAVE_TEAM` 24/28, `C_GAME_TEAM_MEMBER_READY` 24/29,
`C_GAME_TEAM_KICK_MEMBER` 24/38, `C_GAME_TEAM_CHANGE_LEADER` 24/37, `C_GAME_QUERY_TEAM_INFO` 24/32,
`C_GAME_TEAM_CHANGE_FILL` 24/36, `C_GAME_TEAM_RTA_INFO` 24/44, `C_GAME_INVITE_MERGE_TEAM` 28/70,
`C_GAME_DEAL_INVITE_MERGE_TEAM` 28/72, `C_GAME_USER_CHANGE_MATCH_QUEUES` 28/43.
Responses: `S_GAME_SYNC_TEAM_INFO` 24/160, `S_GAME_INVITE_FRIEND_TEAM` 24/158, `S_GAME_MEMBER_LEAVE_TEAM` 24/161.

Clan = protocol "fightteam" (`C_FIGHTTEAM_*` cmd 62, `S_FIGHTTEAM_*` cmd 62). Battle connection:
`C_FIGHT_REQ_LOGIN` 23/47, `C_FIGHT_REQ_RELOGIN` 23/48, `S_FIGHT_JOIN_FIGHT` 23/102, `S_FIGHT_QUIT_FIGHT` 23/103,
`S_FIGHT_STATE_INFO` 23/225, `S_FIGHT_PLAYER_INIT` 23/105, `S_FIGHT_FRAME` 23/101, `C_SYS_BATTLE_ECHO` 65534/2,
`S_SYS_BATTLE_ECHO` 65534/104.

---

## 3. Minimal sequence: cold start → logged in → lobby → battle

### 3.1 Discovery + auth (login port 47100)

1. Client GETs `/loginlist*.txt` and `/client_zonelist*.txt` (HTTP 47080) → host/port 47100 & zone 1.
2. TCP connect 47100 → server immediately sends `S_SYS_GAME_ENCRYPT_SEED` (no encryption).
3. Client sends **`C_LOGIN_AUTH`** (1/1). Body: `proto_svn_ver:INT32, sauth_json:VARSTR, platform:VARSTR,
   channel:VARSTR, sdkuid:VARSTR, device_id, app_channel, client_version, sdk_version, udid, ip_info, auth_platform`
   (all VARSTR). Handler `login_auth` (`handlers/login.py:33-40`):
   * `sdkuid = accounts.sdkuid_courant(data.sdkuid)` (`accounts.py:32-37`): if env `BT_COMPTE_ID` is all digits →
     `'compte_<BT_COMPTE_ID>'`, else `data.sdkuid` or `'local_player'`. **No password/credential check at all.**
   * `acc = accounts.load_account(sdkuid)` (`accounts.py:63-77`): JSON file `saves/compte_<sdkuid>.json`; new account =
     `{'sdkuid', 'aid': 100001, 'created', 'roles': [], 'next_uid': 1000001}`.
   * `accounts.imposer_pseudo(acc)` (`accounts.py:39-49`): if launcher `BT_PSEUDO` set and account id numeric, rename
     every role to that pseudo.
   * Reply **`S_LOGIN_AUTH`** (1/102) (`login.py:25-26,40`):
     `err_code:0`, `err_msg:''`, `warn_msg:''`, `unisdk_login_json` = base64(`{"sdkuid":<sdkuid>,"aid":"100001",
     "access_token":"session_locale"}`), `auth_hostid:1`, `auth_sn:'sn-local'`,
     `zone_list:[{zone_id:1, gate_hostid:1, gate_ip:'127.0.0.1', gate_port:47101,
     role_list:[{role_uid:<uid>, name:<role.name>, auth_platform:<role.platform|'ad'>}, …]}]`,
     `origin_account:<sdkuid>`, `aid:100001`, `sdk_username:<BT_PSEUDO or 'Joueur local'>`,
     `used_name:[<pseudo>]` or `[]`, `is_ntes_pc_auth:0`, `need_realname:0`, `need_realname_v2:0`,
     `create_need_realname:0`. (`_loginlist`/`_zonelist` are stubs; real redirection is this `zone_list`.)

### 3.2 Gate connect (47101) + enter/create

4. Client opens TCP 47101 (`'passerelle'`). On connect server pushes (before any request):
   * `S_SYS_GAME_ENCRYPT_SEED` (65534/101)
   * `S_LOGIN_GATE_PREPARE` (1/111) `{is_test_branch:0, timestamp:<unix>, timezone:<UTC offset h>}` (`login.py:28-31`)
   * `S_LOGIN_JOIN_QUEUE` (1/108) `{conn_key:'', queue_pos:-1, line_time:0.0}` (`login.py:42-47`)
5. Client sends either:
   * **`C_LOGIN_CREATE`** (1/2) `{auth_hostid, auth_sn, device_id, name:VARSTR, gender:INT8, basic_info,
     cid:VARINT, face_type, skin_color, hair_type, hair_color, use_random_name, platform, auth_platform,
     select_mobile_pf}` (`login.py:64-76`). Behaviour:
     `acc = sess.account or load_account(sdkuid_courant())`; `uid = acc['next_uid']++` (starts 1000001);
     role = `{uid, name: BT_PSEUDO or data.name or 'Joueur', gender (def 1), cid (def 0), hair_type, hair_color,
     face_type, skin_color, created, guide_finish:135, platform: select_mobile_pf or 'ad'}` plus
     `lv:1, exp:0, gold:0, star:0, diamond:0` when `BT_PSEUDO` active (`login.py:71-72`); **replaces**
     `acc['roles'] = [role]` (one character per account), saves, then `login_ok`.
   * **`C_LOGIN_ENTER`** (1/3) `{auth_hostid, auth_sn, device_id, uid:INT32, basic_info, platform, auth_platform,
     force_login, select_mobile_pf}` (`login.py:78-89`): `role = find_role(acc, uid) or roles[0]`; if none →
     `S_LOGIN_RES {err_code:101, err_msg:'TID_PY_LOGIN_FAILED'}`. Else `login_ok` + `classement.prechauffer()`
     (background HTTP preload of online rankings; blocks handler ~150 ms observed).
   * **`C_LOGIN_RELOGIN`** (1/4) `{login_key, device_id, uid, platform, client_version}` (`login.py:91-104`): reloads
     account, finds role, replies **only** `S_LOGIN_RES {err_code:0, err_msg:'', info:{client_version:'1.0.254.0',
     login_key:'cle-locale-<uid>'}, is_relogin:1, server_region:'CN'}`. **No `S_AVATAR_GAME_PLAYER`, no
     `nuage.session_active`, no avatar.send_initial** (client must re-request avatar info; decompiled quirk to copy or
     fix). Error reply has `is_relogin:1`.
   * `C_LOGIN_ENTER_CREATE_ROLE` (1/9) is accepted silently (`sysmsg.py:15`).
6. **`login_ok`** (`login.py:52-62`):
   * `sess.player = role`; `nuage.session_active(sess)` (`nuage.py:682-689`: registers session for admin-panel pushes,
     schedules quick poll for gift/login-series adjustments).
   * Sends **`S_LOGIN_RES`** (1/103): `err_code:0, err_msg:'', info:{client_version:'1.0.254.0',
     login_key:'cle-locale-<uid>'}, is_relogin:0, server_region:'CN'`. (`login_key` is cosmetic, never checked.)
   * `avatar.send_initial(sess)` (`avatar.py:389-393`): `ensure_role_state(role)` (fills defaults, `save` rewrites
     account JSON + `nuage.signaler`), then **`S_AVATAR_GAME_PLAYER`** (22/101):
     `uid, aid(<acc.aid>), name(clan-prefixed), gender, guide_finish: role.guide_finish | 135,
     is_inner_host:1, is_daily_first:0, do_rename_guide:1, user_game_experience: role.user_exp or 2, in_battle:0`
     (fields `good_uid`, `is_ov_user`, `verify_info`, `verify_type` are omitted → client defaults 0/'').
   * If `jeu_en_ligne.disponible()` → `asyncio.ensure_future(jeu_en_ligne.reprendre(sess))` (`jeu_en_ligne.py:461-493`,
     after 4 s: unfinished online game → `S_GAME_INFORM_RECONNECT_STATE`, §6.7).

### 3.3 Lobby bootstrap

The client then requests its profile. Order observed/expected:
`C_GAME_GET_AVATAR_INFO` first (triggers the big push in `avatar.get_avatar_info` + `lobby.after_avatar_info`),
plus typically `C_GAME_GET_PZ_MAIN_PAGE` (self), `C_GAME_GET_MATCH_STATE`, `C_GAME_GET_SEASON_INFO`,
`C_GAME_GET_USER_SET`, `C_SOCIAL_GET_FRIEND_UIDS` / `C_SOCIAL_TOTAL_UNREAD_NUM` (marks lobby "ready"),
`C_GAME_GET_TASK_STATE` (optional pseudo-request), `C_MAIL_LIST` (pseudo), `C_GAME_GET_ALL_GRADING_INFO`.

**`C_GAME_GET_AVATAR_INFO`** (24/70) → handler `avatar.get_avatar_info` (`avatar.py:402-413`):

1. **`S_GAME_GET_AVATAR_INFO`** (24/191) with `avatar.avatar_info()` (`avatar.py:373-381`) — see §4.4 field list.
2. If bag > 2500 entries, extra **`S_GAME_UPDATE_AVATAR_INFO {update:{bag:[…]}}`** chunks (`BAG_CHUNK=2500`,
   `avatar.py:400-409`).
3. **`S_GAME_GET_DANCE_SLOT_LIST_SIMPLE`** (28/132) `{slot_list:[{slot_id,is_meta_dance,id,icon:id}], gender,
   custom_dance_infos:[]}` from `role['dances'][gender]` (`avatar.py:395-398`).
4. **`S_GAME_SEASON_BADGE_INIT`** (24/187) `{now:1, data:[{season_id:5, level:role.lv, grading, sub_grading}]}`
   (best record, `classement.badge_saison` `classement.py:1218-1223`).
5. `lobby.after_avatar_info(sess)` (`lobby.py:2688-2707`), in this exact order:
   * **`S_GAME_SEASON_ACCOUNT_INFO`** (28/118) `{now:5, has_account:1, finish_season_view:1,
     data:[{season_id:5, overall_score:<best pts>, grading, sub_grading}]}` (`classement.compte_saison` `:1225-1229`).
   * `send_task_state` (`lobby.py:541-547`): **`S_GAME_WIZ_CMD_RESP`** (24/102) `{result:0,
     resp:'bt_objectifs:'+json}` (definitions of challenges/objectives, `lobby.py:512-517`), then
     **`S_GAME_TASK_STATE`** (24/200) `{doing_task:[…blocks by type…]}` (`lobby.py:501-510`):
     daily tasks (type 1), pass daily (5), pass weekly (6, with locked twins), item-skin missions (8), clan tasks
     block (`clan_jeu.bloc_taches`), objective tabs (`objectifs.TYPES`).
   * `clan_jeu.connexion(sess)` (`clan_jeu.py:283-300`): **`S_FIGHTTEAM_MY_TEAM_INFO`** (62/111)
     `{team_id:0}` when no clan (else full team_info/member_info/welfare_info/mail_info; live updates
     `S_FIGHTTEAM_UPDATE_MY_TEAM_INFO` 62/114 via 20 s background sync, never during battle).
   * `send_mail_list(sess)` (`lobby.py:1325-1330`): **`S_MAIL_LIST`** (101/101) `{mail_list:[{uid, mail_id:0,
     mail_type, mail_title, mail_text, status, mail_sendtime, items:[{item_id,item_cnt}]}]}` — always includes
     uid 1 "Bienvenue sur BT Revival" info mail (`lobby.py:80`), role mails, account-server gifts, login-series /
     giveaway / showdown / jackpot mails.
   * **`S_GAME_RENAME_CNT_INFO`** (24/188) `{free_rename_cnt: 0 if BT_PSEUDO else 1, pay_rename_cnt:0, tip_flag:0}`.
   * **`S_GAME_OPENED_ACTIVITY`** (24/194) `{activity_nids:[7]}` (login series event id).
   * **`S_GAME_SEVEN_DAY_SIGN_IN_INFO`** (24/216) `{sign_in_num, awarded_sign_in_ls, has_sign_in:1, nid:7}`
     (`serie.info`, `serie.py:66-73`).
   * `send_update(sess, pass_reward_update(st))` → **`S_GAME_UPDATE_AVATAR_INFO`** only if some pass reward was
     already claimed (`pass_season_reward` / `pass_luxury_reward` `[{lv,state:2}]`, `lobby.py:875-883`).
   * `save(sess)`.

**Other lobby handlers useful at startup (all in `handlers/lobby.py`):**
* `C_GAME_GET_PZ_MAIN_PAGE` (26/80) `{uid:VARINT}` → for self (`uid` 0 or own) **`S_GAME_GET_PZ_MAIN_PAGE`** (26/166)
  `{uid, name, lv, exp, gender, cid, country:'', province, city, sign, head_on_frame, profile_photo_url,
  country_code:'FR', fteam_id:str(clan id or ''), fteam_name, is_ov_user, verify_type, verify_info}`
  (`:1445-1460`). For ranking bots/other accounts it may answer asynchronously from `classement`/account server.
* `C_GAME_GET_USER_INFO` (24/21) `{uid, ui_page}`: if `ui_page==0` → **`S_GAME_GET_PZ_MAIN_PAGE`**; if `ui_page>=1`
  → **`S_GAME_GET_USER_INFO`** (24/154) `{uid, name, lv, exp, gender, cid, mode_infos, appearance, ui_page,
  head_on_frame, country_code}` (`:1468-1484`).
* `C_GAME_GET_USER_CLOTHES_INFO` (26/81) → **`S_GAME_GET_USER_CLOTHES_INFO`** (26/167) `{uid, cid, gender,
  exterior_score:0, clothes_suit_index, clothes_suit}` (`:1486-1499`). Client crashes if `clothes_suit_index` lacks
  the cid (comment `:1488`).
* `C_GAME_GET_MATCH_STATE` (24/39) → **`S_GAME_MODE_MATCH_STATES`** (26/130) `{states:[{game_mode:16, state:3,
  rest_time:0}]}` — only mode 16 advertised open (`:1810-1814`).
* `C_GAME_GET_SEASON_INFO` (26/74) → **`S_GAME_GET_SEASON_INFO`** (26/160) `{week_idx:13, red_dot:[], create_week_idx:1}`
  (`PASS_WEEKS = max(zone in PASS_WEEKLY_TASKS) = 13`, `lobby.py:111,115,846-851`).
* `C_GAME_GET_USER_SET` (28/14) → **`S_GAME_USER_SET`** (26/141) `{setting_str:<b64-decoded bytes or b''>,
  version_time:<str or '0'>}`; `C_GAME_USER_SET` stores base64 in `role['lobby']['user_set']`, no reply (`:1409-1428`).
* `C_GAME_GET_ALL_GRADING_INFO` (26/96) → **`S_GAME_GET_USER_GRADING_INFO`** (26/180) (rank tab; response name differs
  from request) (`:1073-1082`, `classement.grading_info` `classement.py:1130-1155`).
* `C_GAME_GET_BREAKTHROUGH_REWARD` (29/26) → same `S_GAME_GET_USER_GRADING_INFO` ± `S_GAME_COMMON_REWARD` (`:1084-1102`).
* `C_GAME_GET_TASK_STATE` (24/72) and `C_MAIL_LIST` (101/5) are pseudo-requests never sent by the client (same push).
* `C_GAME_GET_USER_POPULAR_VALUE`, `C_GAME_GET_USER_PHOTOS` (26/89, flag 3 self = photo upload list via account
  server; flag 1/2 empty), `C_GAME_GET_PHOTO_MSG_LIST`, `C_GAME_USER_RECENTLY_MATCH_INFO`,
  `C_GAME_GET_USER_MATCH_INFO`, `C_GAME_GET_USER_RECV_GIFT_INFO/RECORD`, `C_GAME_GET_USER_CONTRI_RANK`,
  `C_GAME_SET_USER_SIGN` (stored `role.lobby.sign`, up to 100 chars), `C_GAME_SET_LOCATION_INFO` (province/city
  50 chars, **no reply**), `C_RANK_GET_TOP_RANK_PAGE`, `C_RANK_GET_SELF_RANK_MSG`, `C_RANKLIST_*`,
  `C_WPEEK_*`, social stubs (empty lists), `C_GAME_START_SER_ACT_CHEST_DATA` (empty), `C_GAME_GET_FP_TOKEN`
  / `C_GAME_SET_PROFILE_PHOTO` (photos.py), `C_GAME_QUERY_GAME_MODE_GRADE_MSG` etc. See §5.
* Friends readiness: first `C_SOCIAL_GET_FRIEND_UIDS` (61/18) or `C_SOCIAL_TOTAL_UNREAD_NUM` (61/15) calls
  `amis_jeu._pret` (`amis_jeu.py:183-195`): only if `amis.actif()` (BT_API + BT_JETON) sets `pret=True`, starts
  `defis.demarrer`, `equipe_jeu.demarrer`, and the 2 s friend list sync (`_suivre`). Without account: replies empty
  lists (`S_SOCIAL_GET_FRIEND_UIDS {uids:[], online_friends_num:0}`, `S_SOCIAL_TOTAL_UNREAD_NUM {num:0}`) and one
  `S_MSG_TELL` explanation on first `C_SOCIAL_GET_FRIEND_LIST` page 0.
* Guide: `C_GAME_ENTER_GUIDE` (24/60) → **`S_GAME_REENTER_GUIDE_CONFIRM`** (24/182) `{battle_id:<echo>}` (client
  offers to skip since the tutorial battle is not implemented, `lobby.py:1430-1434`); `C_GAME_FINISH_GUIDE` (24/61)
  → no reply, sets `guide_finish |= 7` (`:1436-1440`).
* Chat: `C_CHAT_NEW_MSG` (82/1) `{channel, text, …}` → echo **`S_CHAT_NEW_MSG`** (82/102) `{channel, uid, name,
  head:str(cid), text, voice:'', voice_time:0, ts, level, text_args:[], head_on_frame, grading, sub_grading,
  profile_photo_url}` (`chat.py:13-18, 201-225`); channel 6 (`clan_jeu.CANAL_CLAN`) also forwards to clan chat;
  text starting `#` runs commands (`#classement`, `#rang` always; `#points/#cadre/#rejoindre/#serie/#defis/#missions/
  #giveaway/#cdnova` gated by `config.COMMANDES_TRICHE=False`; otherwise `calendrier.commande` then
  `bataille.triche.run`).
* Heartbeat: `C_SYS_GAME_ECHO` (65534/1) → **`S_SYS_GAME_ECHO`** (65534/103) `{timestamp:<echo>, svr_ts, svr_ms}`
  (`sysmsg.py:8-11`).

### 3.4 Entering battle (short form)

7. Client sends **`C_GAME_START_MATCH2`** (24/22) `{fill_member:UINT8, match_queues:[{game_mode:UINT8,
   team_modes:[UINT8…]}]}` (`handlers/match.py:27-98`).
8. Online modes (needs launcher token, `jeu_en_ligne.disponible()`): async HTTPS search → **`S_GAME_MATCHING_INFO`**
   (24/156) `{ave_wait_time, waited_time:0, fill_member, game_modes:[game_mode]}` → when found
   **`S_GAME_MATCH_SUCCESS`** (24/171) `{game_mode, team_mode}` and **`S_GAME_SWITCH_TO_BATTLE`** (24/163)
   `{ip, port, login_key:<ticket>, tcp_port}` (remote server IP/port, e.g. `141.95.72.19:47401`).
   If no token: `S_GAME_CANCEL_MATCH` (24/157) + `S_MSG_TELL` (21/101).
9. Local fallback mode: **immediately** creates `Bataille` with **99 bots** and sends
   `S_GAME_MATCH_SUCCESS {game_mode, team_mode}` then `S_GAME_SWITCH_TO_BATTLE {ip:'127.0.0.1', port:47200,
   login_key:'bataille-<fight_id>-<6 random digits>', tcp_port:47201}`.
10. Client TCP-connects to `ip:tcp_port`, gets `S_SYS_BATTLE_ENCRYPT_SEED`, sends **`C_FIGHT_REQ_LOGIN`** (23/47)
    `{uid:INT32, login_key:VARSTR}`. Server resolves `PENDING[login_key]`, starts/rejoins game (local) or finds
    the dedicated game-server match (online), replies **`S_FIGHT_JOIN_FIGHT`** (23/102) + initial world state,
    then 20 Hz `S_FIGHT_FRAME` (23/101).

---

## 4. Character / avatar / profile model

### 4.1 Persistence

* File `serveur/saves/compte_<sdkuid>.json` (`accounts.py:63-90`), atomic write via `.tmp` + `os.replace`, global
  lock; JSON indented. Every write calls `nuage.signaler(acc)` which schedules an HTTPS PUT of the file to the
  account server when `BT_COMPTE_ID` is numeric and account server active (`nuage.py:29-31, 204-213, 232-263`).
* Account object keys: `sdkuid, aid(100001), created, roles:[role], next_uid(1000001+)`.
* Role is a raw dict shared with in-memory account; keys written across modules (real save example
  `saves/compte_compte_709.json`):

| Group | Keys |
|---|---|
| identity | `uid, name, gender(1/2), cid(16 male / 17 female default; CIDS=16,17,11000..11005), hair_type, hair_color, face_type, skin_color, created, platform, guide_finish, user_exp` |
| currencies | `lv, exp, gold, star, diamond, medal, ft_medal` (+ computed `fragment/rare_fragment/rare_smedal` = 0 unless UNLOCK_ALL) |
| wardrobe | `suits{"1":{"1":{slot:item},"2":{},"3":{}},"2":{…}}, pets{"1":{"1":557,"2":557,"3":557},"2":{…}}, suit_index{cid:1..3}, battle_suit_index{cid}, warehouse_index{"1":1,"2":1}, character{"1":{hoe,parachute,skateboard},"2":{…}}, share_character{slot:item}, cloth_info{item_id:[{sub_item_id,color,texture,te_color}]}, extra_items{item_id:count}, inited_char[cid], apparence{gender:{hair_type,face_type,hair_color,skin_color}}, dances{gender:[{slot_id,is_meta_dance,id}]}` |
| display | `weapon('scar'), weapon_item_id(507), hoe_item_id(533), hall_show_hoe(1), hall_show_pet(1), battle_show_pet(1), head_on_frame(0), profile_photo_url, bonus_exp, cadres_temps{frame_id:unix_end}, skins_base_v1` |
| systems | `lobby{day,daily,pass_*,track,user_set,sign,province,city,mode_attitude,mail{created,status,deleted,recu,cadeaux},missions,missions_objets,tirages,objectifs,…}, passe{saison,type,niveau,exp}, classement{…}, serie_connexion, calendrier, cdnova_retire, cadeaux_offerts[], achats_semaine, boutique_clan, niveau_diamants, bonus{}` |

### 4.2 `avatar.ensure_role_state(role)` (`avatar.py:38-87`)

Fills missing fields on every send/save; called by `avatar_info`, `battle_appearance`, `send_initial`,
`clan_jeu.fiche`, `lobby._role`.
* gender from cid; unknown cid → 16 (male) / 17 (female). `lv,exp,gold,star,diamond` defaults from config (1/0/0/0/0).
* `guide_finish` default `GUIDE_ALL_DONE = 135`; `user_exp` default `USER_EXP_MASTER = 2`.
* `suits`: if absent, for each gender `{'1': {'clothes_all': template.clothes_all or 3000 (M 3000 / F 3004)}, '2':{}, '3':{}}`.
* `pets`: default `557` in all 3 slots of both genders.
* `suit_index`/`battle_suit_index`: `1` for every cid of `gd.CIDS`.
* `warehouse_index` 1/1; `character` `{hoe:533, parachute:15, skateboard:18}` (DEFAULT_SLOT_MODEL); `share_character`
  `{hall_scene:10500, footmark:8000, vehicle_skin:21000, car_skin:21005}`.
* `weapon:'scar'`, `weapon_item_id:507` (SKIN_DE_BASE scar), `hoe_item_id:533`, show flags 1, `head_on_frame:0`,
  `cloth_info:{}`, `extra_items:{}`.
* `inited_char`: `[role.cid]` normally; all CIDS if `config.UNLOCK_ALL`.
* Then `skins_de_base` (one-shot `skins_base_v1`: strips forced skin 1071 if not owned), `variantes_en_objets_de_base`,
  `migrer_danses` (default wheel = first 12 `gd.dance_ids(gender)`), `pieces_cd_nova` (removes CD Nova set 94040-94047
  if mail 103 not claimed or `cdnova_retire`), `drop_missing_models` (**removes equipped items whose 3D model is
  absent** per `gd.game_item_ok` / gender fit; reset to defaults; re-adds `clothes_all` if a suit became empty).

### 4.3 Unlock flags / inventories

* `config.UNLOCK_ALL` (default **False**; config comment: account was reset 16/10/2026): when True everything cosmetic
  unlocked (`bag` = all cosmetic ids, `medal/fragment/rare_fragment/rare_smedal=99999` and ft_medal=99999, all frames,
  all characters in `inited_char`, pass = type 3 level 100). When False:
  * `bag` (`avatar.bag_list` `:270-290`) = every `extra_items` id with count > 0 (`{item_id,count,is_used:1}` +
    optional `cloth_info`) ∪ `gd.danses_offertes()` (free dances).
  * `head_own_frames` = ids in `extra_items` whose item type == 202 and no `group` (permanent frames) plus
    `role['cadres_temps']` not expired (`{head_frame_id, expire}`).
  * `medal` from role; `ft_medal` from role; `fragment/rare_fragment/rare_smedal` = 0.
  * `bag` chunked 2500 per `S_GAME_UPDATE_AVATAR_INFO`.
* `lobby.grant(sess, [(item_id, cnt)])` (`lobby.py:184-253`) maps "virtual" item ids to profile fields:
  `12000→gold, 12003→star, 12004→diamond, 14125→ft_medal, 12002→medal, 12001→EXP_JOUEUR (progression.gagner_exp →
  lv/exp/next_exp + level-up diamonds), 12012/12014/12018→pass XP (passe.ajouter_exp), 12008→diamond*15,
  12017→bonus_exp (+0.10 each, max 1.0)`; item type 202 → frame or timed frame; COSMETIC_TYPES → `extra_items[base]=1`
  (collected as owned only; `objet_de_base` normalises variants); others (boxes, packs, cards) → stackable
  `extra_items`. Returns an `update` dict for `S_GAME_UPDATE_AVATAR_INFO`.
* Item id 12050 = rename card, 12051 = appearance card (`CARTE_RENOMMAGE`/`CARTE_APPARENCE`), 12035/12036 pass
  discount coupons (`passe.py`).

### 4.4 `S_GAME_GET_AVATAR_INFO` fields actually populated (`avatar.avatar_info` `:373-381` + `passe.champs`)

`uid, aid(acc.aid), name([Clan] Pseudo), avatar_pic_id:0, lv, exp, mode_infos:[4 entries mode_id 1..4: {mode_id,
win_num, rank_ladder1(top10), rank_ladder2(top25), defeat_num(elims!), fight_num, grading, sub_grading, die_num(morts)}],
gold, star, diamond, bag[], training:[], gender, cid, share_character:[{slot,item_id}], character:[{gender, info:[{slot,
item_id}]}], clothes_suit_index:[{cid,index,gender}], clothes_suit:[{gender, info:[{slot:<slot><idx>, item_id}, …;
extra jxw<idx> pet + apparence slots hair_type/face_type/hair_color/skin_color + idx]}, …both genders], battle_clothes_suit_index,
online:10, medal, create_time, buffs[](cartes), item_count_limit[{item_id,day_count:0,week_count}], fragment:0,
rare_fragment:0, rare_smedal:0, ft_medal, shop_count_limit[{shop_type:16,item_id,day_count:0,week_count}],
giftbag_buy_num[], head_own_frames[], head_on_frame (0 if not owned), profile_photo_url, exp_bonus(float),
version_reward:1, map_reward:[114], advance_permission:1, country_code:'FR', weapon, weapon_item_id, hoe_item_id,
hall_show_hoe, hall_show_pet, battle_show_pet, inited_char[], selected_match_queues:[{game_mode:16,team_modes:[1]}]
(always constant!), certification: is_ov_user/verify_type/verify_info from `accounts.TITRES` (cloud) or
config.PLAYER_ROLES (empty → 0/0/''), pass_type, pass_level, pass_exp`.
Not sent (client default 0/''): `next_exp, exterior_score, gun_score, opened_activity, cards_status, match_private,
history_match_private, country/province/city, birthday, template_exchange_info, week/month card, tradable_diamond,
tier fields, weekend_*`.
`mode_infos` must never appear in `S_GAME_UPDATE_AVATAR_INFO` (comment `classement.py:1076`: client crashes).

`S_GAME_UPDATE_AVATAR_INFO` (24/192) = `{update:{<any subset of the above keys>}}` — used for all increments
(diamond, gold, lv/exp/next_exp, bag, clothes_suit, character, share_character, cid/gender/inited_char, head_on_frame,
head_own_frames, weapon, pass_*, name on clan/pseudo change, profile_photo_url, exp_bonus, buffs, …).

### 4.5 Outfits / skins structure

* **Outfits (`suits`)**: per gender `'1'|'2'`, 3 slots `'1'|'2'|'3'` each a dict `{slot: item_id}`. Slots seen:
  `clothes_all` (whole outfit, default 3000 M / 3004 F) or parts `clothes_hair, clothes_head, clothes_face,
  clothes_upper, clothes_leg, clothes_mask, clothes_glasses, clothes_back, clothes_tail, clothes_arm` (mask/glasses/
  back/tail/arm kept when switching to `clothes_all`, `KEEP_WITH_OUTFIT` `avatar.py:30`).
  `suit_list` (`:246-259`) flattens both genders, all 3 indexes: `{slot: <slot><idx>, item_id}` for suit entries, for
  `apparence` (hair/face/colors as item ids), and `{slot:'jxw<idx>', item_id: pet}`.
* **Pets**: `pets[gender][idx] = item_id` (default 557); equip via `C_GAME_USE_ITEM` type 40 writes all 3 slots.
* **Character items** (`character[gender]`): from `C_GAME_USE_ITEM` by item type (`CHARACTER_TYPES` `:27`):
  2→`hoe`, 5/907→`parachute`, 6→`doodle`, 20→`broadcast`, 30→`skateboard`, 7→`flight_effect`.
* **Share/lobby cosmetics** (`share_character`): `SHARE_TYPES = {1,9,16,33,34,37}` (`:28`), slot from item
  (`slot` field): gun skins keyed by gun name (`scar`, `ts`, …; type 1 → also sends `S_GAME_FASHION_CHANGE
  {use_item_id, replace_item_id}`), `hall_scene`, `footmark`, `vehicle_skin`, `car_skin`, `doodle`, etc.
* **Frames**: item type 202; `C_GAME_SET_HEAD_FRAME {item_id}` accepts 0 or owned/non-expired.
* **Cloth colours**: `cloth_info[item_id] = [{sub_item_id,color,texture,te_color}]`, set via
  `C_GAME_SET_ITEM_CLOTH_COLOR/TEXTURE`, echoed in `bag[].cloth_info` and in `battle_appearance` entries.
* **Appearance** (`apparence[gender]`): `hair_type/face_type/hair_color/skin_color` stored as item ids from
  `APPARENCE_OBJETS` (`:225`; hair 246/744-748 (M) 248/749-753 (F); face 76/78/80/82 vs 77/79/81/83; colors 113/111/112;
  skin 100/101). Entered at creation as raw ints (`C_LOGIN_CREATE`/`C_GAME_INIT_NEW_CHAR`) and mapped into `apparence`.
  `C_GAME_CHANGE_FACE` consumes an appearance card (12051) to change them; without card sends `S_MSG_TELL`.
* **Dances** (`C_GAME_EQUIP_CUSTOM_DANCE` 28/33 `{id,is_use,is_meta_dance,slot_id,gender}`,
  `C_GAME_DANCE_SLOT_SWAP` 28/62, `C_GAME_PLAY_DANCE` 28/60 → `S_GAME_PLAY_CUSTOM_DANCE` 28/133 `{uid,dance:msgpack}`,
  `C_GAME_STOP_DANCE` → `S_GAME_STOP_CUSTOM_DANCE` 28/134). Ownership: UNLOCK_ALL, free dances, `extra_items`, or
  already in wheel.
* **Battle appearance** (`battle_appearance` `:292-318`): flat `[{slot,item_id(,cloth_info)}]` from
  `battle_template_base(gender)` (minus `clothes_all`, `clothes_mask`) overlaid with battle suit slot
  (`battle_suit_index[cid]`), `character[gender]`, non-hall `share_character`, `apparence`, plus `clothes_base: cid`,
  `jxw: pet`; filtered by `gd.game_item_ok`. Sent in `S_FIGHT_PLAYER_INIT.avatar_basic.appearance` and
  `S_GAME_GET_USER_INFO.appearance`.

### 4.6 Avatar actions handled (`handlers/avatar.py`)

`C_GAME_USE_ITEM` (24/42) `{item_id}` → `S_GAME_USE_ITEM_SUCC` (24/186) / `S_GAME_USE_ITEM_FAIL` (26/128) `{item_id}`;
branches: reward containers (`reward_id_ls` or type 26) → `lobby.ouvrir_objet` / `utiliser_carte` (+
`S_GAME_COMMON_REWARD`); type 11 character (sets `cid/gender`, adds to `inited_char`, pushes update + dances); SUIT
types {3,4,12,29} or 40 pet → equip to `warehouse_index[gender]` slot (removing removed slots, sends
`S_GAME_UPDATE_AVATAR_INFO` + `S_GAME_USE_ITEM_SUCC`); CHARACTER_TYPES; SHARE_TYPES; frame type 202.
Other handlers: `C_GAME_SELECT_USER_EXP` (28/85 `{status}` → re-send `S_AVATAR_GAME_PLAYER`),
`C_GAME_CANCEL_FASHION` (24/46), `C_GAME_SET_CLOTHES_INDEX` (24/57 → `clothes_index`),
`C_GAME_SET_BATTLE_CLOTHES_INDEX` (28/41), `C_GAME_SET_WAREHOUSE_CLOTHES_INDEX` (28/42),
`C_GAME_SET_SHOW_GUN_SKIN` (28/47), `C_GAME_HALL_SHOW_HOE` (24/101), `C_GAME_HALL_SHOW_PET` (29/23 `{is_show,type}`
type 2 = battle), `C_GAME_SET_HEAD_FRAME` (26/75), `C_GAME_SET_ITEM_CLOTH_COLOR/TEXTURE` (28/4, 28/5),
`C_GAME_INIT_NEW_CHAR` (28/81 `{cid,hair_type,face_type,hair_color,skin_color}`), `C_GAME_CHANGE_FACE` (28/98),
`C_GAME_APPLY_RENAME` (24/66), dance handlers. Ignored (no-op): `C_GAME_SEE_ITEM` (28/8), `C_GAME_TOUCH_ITEM`
(26/20), `C_GAME_ONE_CLICK_APPEARANCE` (28/64), `C_GAME_BREAK_ITEM` (28/79) (`:589-591`). No handler for
`C_GAME_GET_DANCE_SLOT_LIST*` (dance wheel only pushed after avatar info).

### 4.7 Name rules & rename (`avatar.py:628-701`)

* Creation: `name = BT_PSEUDO or C_LOGIN_CREATE.name or DEFAULT_PLAYER_NAME('Joueur')` — no charset/length validation
  server-side locally; when launcher account active the pseudo is **imposed** (`BT_PSEUDO`) and overrides any name.
  Display name = `clan_jeu.nom_joueur(role)` = `"[ClanName] Pseudo"` if in a clan (`clan_jeu.py:112-120`).
* `C_GAME_APPLY_RENAME` (24/66) `{new_name:VARSTR}` → **`S_GAME_RENAME_RESULT`** (24/189) `{err_code:INT16,
  new_name:VARSTR}`. Codes: OK 0, `RENAME_PRIS` 103, `RENAME_INVALIDE` 104, `RENAME_ECHEC` 105, `RENAME_SANS_CARTE` 108,
  `RENAME_DIAMANTS` 109. Empty name → 104.
  * Dev/no account (`not accounts.pseudo_impose()`): directly sets `role['name']`, saves, returns 0 + name.
  * Account mode: need rename card 12050 in `extra_items`; else need ≥ `PRIX_RENOMMAGE=120` diamonds (else 109).
    If `amis.actif()` false → chat bubble + 105. Calls account server `POST /v1/pseudo {pseudo}` in background
    (`amis.changer_pseudo`, `amis.py:123`); on error: `pseudo_pris`→103; other `pseudo_*` except `pseudo_recent`→104;
    else (incl. `pseudo_recent`, network)→105. On success: consume one card (or 120 diamonds, push update), set
    `accounts.PSEUDO` + `role['name']`, save, `S_GAME_RENAME_RESULT {err_code:0, new_name:[clan] pseudo}`.
* `S_GAME_RENAME_CNT_INFO`: `free_rename_cnt` 1 only without account, else 0.

### 4.8 Guide / tutorial

`guide_finish` persisted (default 135 = bits 0,1,2,7). `S_AVATAR_GAME_PLAYER.guide_finish = guide_finish | 135`,
`do_rename_guide:1` (new-character name screen), `user_game_experience: 2`. `C_GAME_ENTER_GUIDE` just answers
`S_GAME_REENTER_GUIDE_CONFIRM` so the client can skip; `C_GAME_FINISH_GUIDE` ORs 7 (`=135`). No tutorial battle exists.

---

## 5. Lobby handler coverage (`handlers/lobby.py`, `handlers/avatar.py`, `handlers/clan_jeu.py`)

**Fully implemented / meaningful**: avatar info & all avatar actions (§4), tasks/missions (`C_GAME_GET_TASK_STATE`,
`C_GAME_RECEIVE_TASK_REWARD` → `S_GAME_RECEIVE_TASK_REWARD_RESULT {succ_task_ids}`, `C_GAME_REPLACE_TASK` →
`S_GAME_REPLACE_TASK_RESULT`, `C_GAME_DELETE_TASK` → `S_GAME_DELETE_TASK_RESULT {succ_task_ids,notice}`,
`C_GAME_UPDATE_TASKS_TRACK_STATE` → `S_GAME_UPDATE_TASK_STATE`, plus server-pushed `S_GAME_ADD_NEW_TASK`),
mail (`C_MAIL_READ` / `C_MAIL_GET_ITEMS` → `S_MAIL_STATUS {mail_status_list:[{uid,status}]}` (+`S_GAME_COMMON_REWARD`
when items credited), `C_MAIL_DETAIL` → `S_MAIL_DETAIL {uid,mail_text}`, `C_MAIL_DELETE` → `S_MAIL_DELETE {uids}`),
7-day login series (`C_GAME_GET_SEVEN_DAY_SIGN_IN_REWARD {reward_id}` → `S_GAME_COMMON_REWARD` + refreshed
`S_GAME_SEVEN_DAY_SIGN_IN_INFO`), profile/fiche handlers, photos, rankings, pass (`C_GAME_GET_PASS_REWARD {lv,is_luxury,
all}` → `S_GAME_SINGLE_PASS_REWARD {result,items,btn_type,level}`, `C_GAME_BUY_LUXURY_PASS {buy_type}` →
`S_GAME_BUY_LUXURY_PASS {luxury_type}`, `C_GAME_PASS_SHOP_BUY_GOODS` → `S_GAME_PASS_SHOP_BUY_GOODS`), shops
(`C_GAME_SHOP_BUY_GOODS`, `C_GAME_SHOP_BUY_CHINA_BOX`, `C_GAME_CHINA_EXCHANGE_ITEM`, `C_GAME_SHOP_BUY_BUNDLE`,
`C_GAME_GET_BUNDLE_PRICE`, `C_GAME_MEDAL_SHOP_BUY_GOODS`, `C_GAME_GET_PAY_RECORD`, `C_GAME_GM_TOKEN`,
`C_GAME_DIAMOND_EXCHANGE_STAR`, `C_GAME_SHOP_BUY_RARE_SMEDAL`), rooms (§6.4), clan (`C_FIGHTTEAM_*`, `clan_jeu.py`
relays to account-server `/v1/clans*` via `clans.py`, pushes `S_FIGHTTEAM_MY_TEAM_INFO` (62/111) /
`S_FIGHTTEAM_UPDATE_MY_TEAM_INFO` (62/114) / member & request lists; create costs 500 diamonds, rename 1000;
clan chat channel 6; clan tasks/activity/boxes/shop), gifts (`handlers/cadeaux.py`: `C_GAME_GIVE_PRESENT` 102/1 →
`S_GAME_GIVE_PRESENT_RESULT` 102/103 `{result:0 ok | 1 fail}`, checks nuage active, lv ≥ 10, item giftable
cosmetic in shop, diamonds ≥ price, recipient is friend; calls account server `POST /v1/cadeaux {a,objet,offre}`,
then debits diamonds locally and records `role['cadeaux_offerts']`; `C_GAME_CHECK_GIVE_PRESENT` 102/4 →
`S_GAME_CHECK_GIVE_PRESENT` 102/104 `{result:0|2,recv_uid,item_id}`), friends list (`amis_jeu.py`).

**Stubs that send a fixed/empty reply** (`lobby.py:1648-1820, 2391-2417`): rank/exterior/popular/wpeek (empty
ranklist), close-friend, social search/recommend/recent/fixed-team, `C_GAME_HALL_TEAM_LIST {game_teams:[]}`,
`C_GAME_GET_GOLD_RECORD`, `C_GAME_TEAM_GET_RTA`/`C_GAME_TEAM_RTA_INFO`, all live-stream `C_GAME_RTL_*`/`RT_LIVE_PROMOTE`,
`C_GAME_SUGGEST_OB_LIST`, `C_GAME_QUERY_GAME_MODE_GRADE_MSG`, `C_GAME_START_SER_ACT_CHEST_DATA`, `C_GAME_GET_PAY_RECORD`,
`C_GAME_GM_TOKEN`, `C_GAME_CHECK_GIVE_PRESENT` (shadowed), `C_SOCIAL_GET_SERVER_CHAT_FORBID_INFO` (echo origin only if
valid JSON object). `amis_jeu.py:386-396`: `C_SOCIAL_FRIEND_CHAT_MSG`/`C_ROOM_GET_USER_ROOM_DIGEST`/`C_GAME_GIVE_GOLD`
answer with `S_MSG_TELL` only (private chat/TODO).

**Explicitly ignored, no response**:
* `sysmsg.py:15`: `C_GAME_NET_DELAY` (24/98), `C_GAME_P2_LOG` (24/78), `C_GAME_PERFORM_STAT_INFO` (28/12),
  `C_GAME_UPLOAD_ANTI_CHEAT_INFO` (26/13), `C_LOGIN_ENTER_CREATE_ROLE` (1/9), `C_GAME_RTA_MIC_OPEN` (24/47),
  `C_GAME_SET_MATCH_PRIVATE` (26/85), `C_GAME_SET_HISTORY_MATCH_PRIVATE` (26/86).
* `lobby.py:2684-2686`: `C_SOCIAL_LBS_INFO, C_GAME_MOBILE_BIND_STATE, C_GAME_GET_BARGIN_SPECIAL,
  C_GAME_BARGIN_GET_TOTAL_CUT, C_GAME_ALREADY_CHECK_NEW_TASK, C_GAME_SET_OPENED_ACTIVITY_CHECK,
  C_GAME_SET_NEW_COMMENT_NOTIFY, C_SOCIAL_NEED_PUSH_ONLINE_STATE, C_SOCIAL_READ_FRIEND_CHAT,
  C_SOCIAL_DISMISS_SOMETHING, C_GAME_GET_BUMBLEBEE_H5_URL, C_GAME_NOTICE_PUSH_RECORD, C_GAME_SUBSCRIBE,
  C_GAME_BACK_FROM_BG, C_GAME_DETECT_SIMULATOR_RESULT, C_GAME_NOTIFY_CONTROLLER, C_GAME_ENTER_SHOP_PAGE,
  C_GAME_COMMIT_BUG, C_GAME_COMMIT_REPORT, C_GAME_HALL_TEAM_INVITE_VALID, C_GAME_OB_VALID,
  C_GAME_SET_NGPUSH_OFFLINE_PRIVATE_CHAT, C_GAME_TEAM_SETTINGS, C_GAME_FINISH_SEASON_VIEW,
  C_GAME_UPLOAD_SHADER_CACHE, C_GAME_UPLOAD_LIVE_LOG, C_SOCIAL_CHANGE_FRIEND_NICK, C_GAME_OPEN_GM_PANEL`.
* `match.py:117-119`: `C_GAME_RECEIVED_FIGHT_OVER_MSG` (24/18), `C_GAME_WATCH_QUIT` (26/35),
  `C_GAME_UPDATE_REC_STATUS` (28/28). `C_GAME_BATTLE_CONN_FAIL` (24/99) is same handler as
  `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` (no reply).
* `lobby.py:2646-2648`: `C_ROOM_KICK_USER, C_ROOM_CHANGE_HOST, C_ROOM_CHANGE_POS, C_ROOM_CHANGE_USER_AREA`.
* `equipe_jeu.py:563-565`: `C_GAME_DEAL_APPLY_TEAM, C_GAME_DEAL_INVITE_MERGE_TEAM`; `C_GAME_TEAM_RTA_INFO` →
  `S_GAME_TEAM_RTA_INFO {team_rta:[]}`; `C_GAME_APPLY_FRIEND_TEAM`/`C_GAME_INVITE_MERGE_TEAM` → bubble only.
* `lobby.py:853-863`: `C_GAME_SET_SEASON_GOOD_DOT` updates red-dot list silently.
* `lobby.py:1638-1646`: `C_GAME_SET_LOCATION_INFO` saves, no reply. `avatar.py:589-591` item marks ignored.
* Anything else not in `HANDLERS` is dropped (`core.py:158`).

`QUIET` logging sets: `sysmsg.py:6,13` and `bataille/handlers.py:12` (echoes, fight frames, client logs, anti-cheat).

---

## 6. Matchmaking, queues, rooms, teams, duel, showdown

### 6.1 What "queue" means here

* **No local matchmaking queue for humans.** `S_LOGIN_JOIN_QUEUE.queue_pos=-1`. The only local battle players are
  the local session (+ at most invite(s) from a custom room/`#rejoindre` in dev mode); everything else is bots.
* Real matchmaking = remote "jeu" server REST calls (`jeu_en_ligne.py`). Base URL per server id
  (`jeu_en_ligne.py:44-49, 63-78`):
  * `'eu'`: `https://ns3209592.ip-141-95-72.eu/jeu` (default; override `BT_JEU_API_EU`).
  * `'sg'`: `BT_JEU_API_SG` or `BT_JEU_API` or `amis.API + '/jeu'`.
  * token: `BT_JEU_JETON` or `amis.JETON`; disabled if `BT_JEU=0`. `disponible()` = token present and at least one
    server URL and `BT_JEU != '0'`. Server choice (`mode()/choisi()`): persisted in `saves/reseau.json`
    (`{'choix':'auto'|'eu'|'sg'}`), default `auto` = lowest TCP-connect ping measured every 4 s with 15 ms hysteresis
    (`:134-180`); `/bt/reseau?choisir=` from the client patch changes it. Query strings in `S_GAME_SWITCH_TO_BATTLE`
    are never inspected locally.
  * `SHOWDOWN_SERVEUR='eu'`, `CLASSIQUE_SERVEUR='eu'`, `DEFI_SERVEUR='eu'`; 1v1 (`duel`) uses `choisi()`.
* `jeu_en_ligne.rechercher(sess, game_mode, showdown=None, prive=None, classique=None)` (`:235-399`, decompiled
  **incomplete** at line 747; body has duplicated unreachable tail after `return` at :354, the real loop is
  poll `/etat?id=` every `SONDE_S=1 s` until `etat=='trouve'`/`refuse`/`expire`):
  1. Build **carte** = `salons.carte(role)` (`salons.py:68-86`): `{nom, genre(1/2), cid, uid, apparence:[{slot,item_id,
     cloth_info?}], skins{hall_scene,footmark,vehicle_skin,car_skin,owned gun skins}, outil(hoe weapon id 1001/1002/
     1003/1011), outil_skin(hoe_item_id), familier(0/1), lv, cadre, photo, danses{slot:dance_id}}`; then
     `+ exp, or_double(bool), bonus_exp(float)`; if classique mode: `+ points_doubles(bool)` (`jeu_en_ligne.py:205-218`).
     `points` = `classement.points_duel(role)` for 1v1, else `points_mode(role, 1|2|3|14|'sansconstruction'|'endgame')`.
  2. `POST {api}{prefix}/chercher` with JSON `{carte, points, cartes:['upgrade_4096','demo_4096'], [showdown:<id>],
     [mode, groupe, taille_groupe, remplir], [prive:<cle>]}`; prefix `''` (1v1), `'/showdown'`, `'/classique'`.
     Response must contain `id` (queue id), else refusal `{'etat':'refuse',message,message_en}` → `S_GAME_CANCEL_MATCH`
     + `S_MSG_TELL` (or `echec` callback for rooms).
  3. If `ui` and not private-room: sends **`S_GAME_MATCHING_INFO`** (24/156) `{ave_wait_time:int(r.max or 20),
     waited_time:0, fill_member: 1 if classique and classique.remplir and team_mode_classique(mode)>1 else 0,
     game_modes:[game_mode]}`.
  4. Poll `GET {prefix}/etat?id=<id>` every 1 s (5 network-error tolerance). Stop on cancel
     (`C_GAME_CANCEL_MATCH` → `jeu_en_ligne.annuler` sets `rech['annulee']`, sends `POST {prefix}/annuler {id}`),
     disconnect, `surveiller()` callback returning a text (battle not sent → `S_GAME_CANCEL_MATCH`+tell), or expiry.
  5. On `etat=='trouve'` response fields `{cle, ip, port, equipe?, attente?, bot?, adversaire?}`: records
     `sess.state['duel_en_ligne'] = {cle, applique:False, serveur, showdown:bool, ami:bool(prive), classique:<mode|None>}`,
     appends to `saves/parties_en_ligne.json` via `noter_partie` unless private (`{cle, serveur, type:'duel'|'classique'|
     'endgame'|'sans_construction'|'showdown', mode:<team_mode 1..3>, debut, uid}`), calls `trouve(r)` callback,
     `amis_jeu.debut_partie(sess)` (friends presence "en_partie", clan paused), then:
     * **if `ui`**: **`S_GAME_MATCH_SUCCESS`** (24/171) `{game_mode:<echo of request>, team_mode:<mode_jeu>}`
       (`mode_jeu` = `team_mode_classique(classique.mode)` for classique/endgame/sansconstruction: 14→1, 21→1, 22→2,
       23→3; else 1 for duel/showdown).
     * **always**: **`S_GAME_SWITCH_TO_BATTLE`** (24/163) `{ip:r.ip, port:int(r.port), login_key:r.cle,
       tcp_port:int(r.port)}` — **remote IP and port**, both fields same value.
     * Note: when `ui` is False (custom room, `prive['ui']=False`), **no `S_GAME_MATCHING_INFO` and no
       `S_GAME_MATCH_SUCCESS`** are sent — only `S_GAME_SWITCH_TO_BATTLE`.

### 6.2 `C_GAME_START_MATCH2` decision tree (`handlers/match.py:27-98`)

Input `{fill_member:UINT8, match_queues:[{game_mode:UINT8, team_modes:[UINT8]}]}` (nested array). Server only reads
`queues[0]`. Defaults if missing: `game_mode=16`, `team_modes=[1]`, `team_mode = team_modes[0] or 1`. If
`game_mode==16` and any of `team_modes` ∈ `CLASSIQUE_MODES (1,2,3)`: `team_mode = max(classiques)` (e.g. `[1,2,3]`→3).
Constants: `DUEL_TEAM_MODE=11` (`bataille/duel.py:30`), `showdown.TEAM_MODE=12`, `defis.TEAM_MODE=13`,
`ENDGAME_TEAM_MODE=14`, sans-construction modes `21=Solo,22=Duo,23=Escouade` (`jeu_en_ligne.py:51`).

Order of checks (first match wins):

| # | Condition | Action |
|---|---|---|
| 1 | `team_mode == 13` (défi) | `defis.rechercher(sess, game_mode)` (`defis.py:109-139`): takes prepared challenge (`_etat['prepare']`, 30 s validity, created via HTTP `/bt/defi/lancer?uid=` or `/bt/defi/repondre?id=&ok=1`, stored in `_etat['prepare']` with `{role, id, cle, pseudo, serveur, quand}`). If none/stale → `S_GAME_CANCEL_MATCH` + "Ce défi a expiré…". Else async `rechercher(... prive={'cle':p.cle,'serveur':p.serveur or 'eu','quoi':'defi','ui':True,'surveiller':<poll /v1/defis/id for refuse/expire/annule>,'annule':<POST /annuler>,'texte':'Défi envoyé à …','expire':…})`. Result: `S_GAME_CANCEL_MATCH`+tell on failure, else `S_GAME_MATCHING_INFO` (fill_member 0, game_modes [game_mode]) then `S_GAME_MATCH_SUCCESS`+`S_GAME_SWITCH_TO_BATTLE` (remote). |
| 2 | `team_mode == 12` (showdown) | `showdown.prendre_partie()` (`showdown.py:98-105`) pops `_etat['prochaine']` prepared by HTTP `/bt/showdown/jouer?id=<sid>` → `preparer()` calls `POST {eu}/showdown/verifier {showdown:sid, cartes:[...]}`; `preparer` stores response (`numero, parties_max, titre, titre_en, showdown:<id>, cle, ip, port…`) valid `PARTIE_VALIDE_S=300 s`. If none → `S_GAME_CANCEL_MATCH` + "Cette partie du BT Showdown a expiré…". Else async `rechercher(sess, game_mode, showdown=tournoi)` → POST `/showdown/chercher {carte, points (points_duel), cartes, showdown: tournoi.showdown}`; same replies as row 1 (ui=True). |
| 3 | `team_mode == 14` (EndGame) | If `not disponible()` → `S_GAME_CANCEL_MATCH` + "L'EndGame se joue en ligne…". Else `rechercher(sess, game_mode, classique={'mode':14,'remplir':False})` → POST `/classique/chercher {carte, points:points_mode(role,1), cartes, mode:14, groupe:None, taille_groupe:1, remplir:False}`; on result `S_GAME_MATCH_SUCCESS {game_mode, team_mode:1}`. |
| 4 | `team_mode == 11` (1v1 Buildfight) | If `not disponible()` → `S_GAME_CANCEL_MATCH` + "Le 1v1 se joue en ligne…". Else `rechercher(sess, game_mode)` → POST `{api(choisi())}/chercher {carte, points:points_duel(role), cartes}` (no mode/prefix, server eu or sg per `choisi()`); result `S_GAME_MATCH_SUCCESS {game_mode, team_mode:1}`. **No local bot duel**: the later `if duel` local branch (`match.py:91-98`) is dead code because both here and in showndown branch return. |
| 5 | `game_mode == 16` and some `m ∈ team_modes` in `{21,22,23}` (Sans construction) | `team_mode = max(sc)`. If `not classique_local()` (`BT_CLASSIQUE_LOCAL != '1'`): if `not disponible()` → cancel + "Le mode Sans construction se joue en ligne…"; else `rechercher(sess, game_mode, classique={'mode':team_mode,'remplir':bool(fill_member)})`; result `S_GAME_MATCH_SUCCESS {game_mode, team_mode: team_mode_classique(mode)}` (21→1, 22→2, 23→3). If `BT_CLASSIQUE_LOCAL=1` (dev): **local** `SansConstructionLocale(sess, game_mode=16, team_mode=1|2|3)` → bots (99 Solo / per team: `Bataille.nombre_bots`), sends `S_GAME_MATCH_SUCCESS`+`S_GAME_SWITCH_TO_BATTLE` local (127.0.0.1:47201). |
| 6 | `game_mode == 16` and `team_mode ∈ {1,2,3}` | If `not classique_local()`: if `not disponible()` → cancel + "Le Classique se joue en ligne…"; else `rechercher(sess, game_mode, classique={'mode':team_mode,'remplir':bool(fill_member)})` (this is the common live path: log `Classique en ligne (mode 1/2/3) : recherche … sur eu`). If `BT_CLASSIQUE_LOCAL=1`: falls through to local `Bataille` (row 7). |
| 7 | **anything else** (e.g. `game_mode=16, team_modes=[4|5]`, other `game_mode` values) | **Local** `b = Bataille(sess, game_mode, team_mode)` (`handlers/match.py:93-98`): `sess.state['battle']=b`; `amis_jeu.debut_partie(sess)`; **`S_GAME_MATCH_SUCCESS {game_mode, team_mode}`** then **`S_GAME_SWITCH_TO_BATTLE {ip:config.HOST='127.0.0.1', port:config.BATTLE_PORT=47200, login_key:'bataille-<fight_id>-<6 digits>', tcp_port:config.BATTLE_TCP_PORT=47201}`**. Battle immediately has `config.BATTLE_BOTS=99` bots when the client connects (`bataille/partie.py:358-360`), no queue, no waiting for other humans. |

Cancel: `C_GAME_CANCEL_MATCH` (24/23) → `jeu_en_ligne.annuler(sess)` (marks pending search cancelled; if a search is
in flight the coroutine posts `/annuler` and returns; note `cancel_match` always answers `S_GAME_CANCEL_MATCH`);
for team searches also handled via `C_GAME_TEAM_MEMBER_READY 20` (§6.5).

### 6.3 Local `Bataille` (offline Battle Royale with bots)

`bataille/partie.py:110-192`: `fight_id = Bataille.next_fight_id++` (process-wide from 1); `login_key =
'bataille-<fight_id>-<rand 0..999999>'`; registered `PENDING[login_key]=self` (`:192`). `game_mode`, `team_mode`
copied from request. `BATTLE_ID=1016`, `scene_name = carte_jeu.NOM` (`'demo_4096'` by default, `carte_jeu.py:21,37`).
Defaults from config: `BATTLE_AIRPLANE=True` → `stage=STAGE_PREPARE(1)`, `start_at=30 s` on island, then plane →
jump; `BATTLE_CIRCLE=True`; spawn `ISLAND_POS=(13722.47,780,-9725)`; `BATTLE_START_MATERIALS=0` (no build materials
unless >0); `BATTLE_BUILD_COST=5` (`m_consume_rate = 50`); `BATTLE_STARTER_KIT=False`; `BATTLE_BOTS=99` (override
`BT_ESSAI_BOTS`). `join(sess)` (`:343-368`): creates player (`create_player` `:506-524`, appearance from
`avatar.battle_appearance`, hoe weapon from `battle_util.hoe_weapon_item(role)`: hoe item sub_type 1→1001, 3→1002,
4→1003 else 1011), then `bots.create_bots(self, 99)` on first join, `accueillir(...)`.
`C_GAME_BATTLE_CONN_FAIL` from lobby only calls `amis_jeu.fin_partie` + optional online result poll (no local battle
teardown; local battle ends on its own / disconnect hooks).

### 6.4 Custom rooms (`C_ROOM_*`, `handlers/lobby.py:2419-2682`)

Depends on `salons.actif()` = `amis.API and amis.JETON` (`salons.py:28-31`); otherwise `C_ROOM_CREATE`/`C_ROOM_ENTER`
only send `S_MSG_TELL` "Connecte-toi avec ton compte BT Revival…". Room server = account-server directory
(`/v1/salons*` via `amis._appel`). Room type always normal (1); game mode always 1v1 Buildfight on the remote game
server chosen via HTTP `/bt/salon?serveur=eu|sg` (`salons.serveur_choisi()`, default eu). `SALON_BATTLE_ID=1016`,
`SALON_MODE=1`, `custom_mode=16`, `max_user_num=2`.
* `C_ROOM_OPEN_ROOM_UI` (121/14) → `S_ROOM_OPEN_ROOM_UI_RESULT {succ:1}`.
* `C_ROOM_LIST` (121/1) `{last_room_id, num, custom_mode, room_type}` → `S_ROOM_LIST {list:[_entree_salon…],
  room_type}`; `last_room_id != 0` → empty list. Entry: `{room_id, room_name:"<nom> · <server name>", user_num,
  max_user_num, battle_id:1016, mode:1, host:<uid from directory>, has_psw, custom_mode:16, team_random:0,
  open_aurora_airdrop:0, room_type:1, fight_start_time:0, extra:{dup_name:''}}`.
* `C_ROOM_REFRESH_ROOM_LIST` (121/13) `{room_ids[], room_type}` → `S_ROOM_REFRESH_ROOM_LIST {list, remove_list, room_type}`.
* `C_ROOM_SEARCH` (121/5) `{room_id, room_type}` → `S_ROOM_SEARCH_RESULT` (entry + room_type) or `{room_id:0, room_type}`.
* `C_ROOM_CREATE` (121/4) `{room_name, max_user_num, battle_id, mode, poision_speed, resource_rate, host_die_ob, pwd,
  custom_mode, material_consume_pct, team_random, delay_ob, open_aurora_airdrop, room_type}` → `POST /v1/salons {nom
  (30), mot_de_passe (32), serveur, carte}`; on success `sess.state['room']={vue, hote:True}` and **`S_ROOM_INFO`**
  (121/102) `{room_id:vue.numero, room_name, user_num, max_user_num:2, battle_id:1016, mode:1, custom_mode:16,
  team_random:0, room_type:1, host:<own uid>, can_other_enter:1, enter_room:1, match_area:[{uid,name,country_code:'FR',
  pos:1, sub_pos:1}, (pos 2 for guest)], ob_area:[], wait_area:[]}` + `S_MSG_TELL` with room number. Background
  `_boucle_salon` polls `GET /v1/salons/<n>` every 2 s.
* `C_ROOM_ENTER` (121/2) `{room_id, psw}` → `POST /v1/salons/<id>/rejoindre {mot_de_passe, carte}`; errors mapped to
  `S_MSG_TELL` TIDs (`TID_PY_ROOM_PSW_WRONG`, `TID_PY_ROOM_FULL`, `TID_PY_ROOM_NOT_FOUND`,
  `TID_PY_ROOM_FIGHT_STARTED`, default `TID_PY_ROOM_ENTER_FAIL`); success → `S_ROOM_INFO` (`enter_room:1`, host uid
  = 50000000+host account id).
* `C_ROOM_QUIT` / `C_ROOM_DELETE_ROOM` (121/3, 121/15) → leave directory + **`S_ROOM_NOT_IN_ROOM`** (121/111).
* `C_ROOM_GET_ROOM_INFO` (121/11) → `S_ROOM_INFO` if in room else `S_ROOM_NOT_IN_ROOM`.
* `C_ROOM_START_FIGHT` (121/9): must be host else `S_ROOM_START_FIGHT_FAILED {room_type:1}` + bubble
  `TID_PY_ROOM_ONLY_HOST_CAN_START_GAME`; calls `POST /v1/salons/<n>/lancer` (error `sans_invite` →
  `S_ROOM_START_FIGHT_FAILED` + `TID_PY_ROOM_PLAYER_NOT_ENOUGH`). Directory returns `vue.partie` with shared private key
  and game server; then `_partie_du_salon` → `jeu_en_ligne.rechercher(sess, 16, prive={'cle':…, 'serveur':…, 'quoi':
  'salon N', 'ui':False, 'echec':…, 'trouve':…, 'expire':…})`. Guest's local server sees `etat=='lancee'` in its
  2 s poll and calls the same. On found: `trouve` clears `sess.state['room']`, host posts `/quitter` after 5 s,
  **only `S_GAME_SWITCH_TO_BATTLE` (remote ip/port/key)** is sent. On failure `S_ROOM_START_FIGHT_FAILED` + bubble.
* `C_ROOM_KICK_USER/CHANGE_HOST/CHANGE_POS/CHANGE_USER_AREA` ignored.

### 6.5 Friend team (`C_GAME_TEAM_*`, `handlers/equipe_jeu.py`)

Team state lives on the account server (`/v1/equipe`), followed by a long-poll `GET /v1/equipe?version=&attendre=25`
started in `equipe_jeu.demarrer(sess)` from `amis_jeu._pret` (only when `amis.actif()`). Server pushes
**`S_GAME_SYNC_TEAM_INFO`** (24/160) `{team_id:str, leader:uid, status:20 attente|21 recherche, region:0,
fill_member, scene_type:0, match_queues:[{game_mode:16 or 119, team_modes:[2|3]}], users:[friend-team profile with
uid (own uid for self, 50000000+account_id for others), state:10 pret|20 pas pret|30 en partie|40 en recherche,
level,cid,gender,clothes_suit_index,clothes_suit,grading_info,pass_type,exp_bonus,country_code,weapon,weapon_item_id,
hoe_item_id,profile_photo_url,hall_show_hoe,hall_show_pet,…]}`. Team of 1 not shown; leaving sends
`S_GAME_MEMBER_LEAVE_TEAM {uid}` (24/161) + `S_SOCIAL_FRIEND_CHANGE_ATTR`. Invites: `S_GAME_INVITE_FRIEND_TEAM`
(24/158) `{uid, name, head, level, head_on_frame, grading, sub_grading, country_code, fight_team_id, fight_team_name,
profile_photo_url, game_mode:16, tag, invite_src:1}`.
Handlers (all actions relayed to `/v1/equipe/*`):
`C_GAME_INVITE_FRIEND_TEAM` (24/24) → `/v1/equipe/inviter {id, carte}`; `C_GAME_DEAL_INVITE_TEAM` (24/25
`{friend_uid, choice}`; choice 30 = accept, else refuse) → `/v1/equipe/invitations/<id>/accepter|refuser {carte}`;
`C_GAME_LEAVE_TEAM` (24/28) → `/quitter`; `C_GAME_TEAM_KICK_MEMBER` (24/38 `{member_uid}`) → `/exclure {id}`;
`C_GAME_TEAM_CHANGE_LEADER` (24/37) → `/chef {id}`; `C_GAME_TEAM_MEMBER_READY` (24/29 `{ready}`: 10 = Prêt for
members, or for the leader **start team search** `/v1/equipe/recherche {action:'lancer', mode:<2 Duo|3 Escouade|22
NoBuild Duo|23 NoBuild Squad>}`; 20 = Not ready / cancel search for whole team `/recherche {action:'annuler', cle}`);
`C_GAME_TEAM_CHANGE_FILL` (24/36 `{fill_member}`) → `/reglages {remplir}`; `C_GAME_USER_CHANGE_MATCH_QUEUES` (28/43
`{match_queues}`: only leader in a team; maps game_mode 16 or 119 to team mode 2/3 (+20 for NoBuild) → `/reglages
{mode}`; solo: no-op); `C_GAME_QUERY_TEAM_INFO` (24/32) → re-send current `S_GAME_SYNC_TEAM_INFO` (force) or nothing.
When the long-poll shows `equipe.recherche.etat == 'en_cours'` with a shared `cle`, each member's local server calls
`jeu_en_ligne.rechercher(sess, 16, classique={'mode': mode, 'groupe': cle, 'taille_groupe': r.taille, 'remplir':
r.remplir, 'surveiller':…, 'echec':…, 'trouve':<POST /v1/equipe/recherche {action:'partie', cle}>})` — i.e.
POST `/classique/chercher` with `groupe`=team key. Cancel/refusal sends `S_GAME_CANCEL_MATCH` + bubble and posts
`/v1/equipe/recherche {action:'annuler'}`. `C_GAME_TEAM_RTA_INFO` → empty `S_GAME_TEAM_RTA_INFO`; `C_GAME_APPLY_FRIEND_TEAM`,
`C_GAME_INVITE_MERGE_TEAM` → bubble only (no team merging).

### 6.6 BT Showdown (HTTP + team mode 12)

* Client screens call local HTTP `/bt/showdown/<liste|detail|stats|inscription|desinscription|jouer>?…`
  (`serveur_local.py:163-171`, `showdown.py:48-96`) which proxies to account server `/v1/showdown*` with token
  (`_appel` via `amis._appel`). `jouer` → `preparer()` POST `{eu}/showdown/verifier {showdown:<sid>, cartes}` →
  stores `_etat['prochaine']` for 300 s (single use). `/bt/showdown/file` → `jeu_en_ligne.file_showdown()` (queue
  banner text `{actif, joueurs, places, reste}` or `{actif, texte}`).
* Game start: `C_GAME_START_MATCH2` with `team_modes:[12]` → remote `/showdown/chercher` (§6.2 row 2).
* In-game HUD score and results are handled by dedicated game-server code (`showdown_en_ligne.py`) / old local hooks
  in `bataille/partie.py` (`showdown_mod.resultat_joueur/resultats_bots` only for non-dedicated battles, which are
  no longer created). Returned result `r` (from `/resultat?cle=`) with `showdown_mode` → `appliquer_showdown`
  (`jeu_en_ligne.py:645-673`): gold, exp, missions, `S_MSG_BANNER` with tournament points (`+%d points (place…,
  éliminations…)`) or error text.

### 6.7 Online result, reconnect and lobby return

* `jeu_en_ligne.reprendre(sess)` (scheduled 4 s after `login_ok`, `jeu_en_ligne.py:461-493`): reads
  `saves/parties_en_ligne.json`, for each entry of this uid calls `GET {server}/partie?cle=<cle>`. If `r.retour` and
  type ∈ `classique|showdown|endgame|sans_construction` → sets `sess.state['retour_en_ligne']={…e, ip, port}` and sends
  **`S_GAME_INFORM_RECONNECT_STATE`** (24/109) `{need_reconnect:1, confirm:1, team_mode:e.mode, rank:0, credit:0,
  gold:0, exp:0, guide:0, delay_ob:0, platform_conflict:0}`. If `etat` ∈ `inconnu|annule` → drop entry; else
  `lire_plus_tard` polls `GET /resultat?cle=` until `etat=='fini'` and applies.
* Client answers `C_GAME_CONFIRM_RECONNECT_BATTLE` (24/19) `{ans:1|0}` → `jeu_en_ligne.confirmer_retour`
  (`:495-510`): if yes and `e.ip` present → sets `sess.state['duel_en_ligne']`, `amis_jeu.debut_partie`, sends
  **`S_GAME_SWITCH_TO_BATTLE {ip:e.ip, port:int(e.port), login_key:e.cle, tcp_port:int(e.port)}`**; if no →
  `lire_plus_tard` (result applied later; poll window `PLUS_TARD_S=(5,900)` s but decompiled loop returns after first
  non-final poll — likely bug in decompile/upstream).
* Back to lobby: `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` (26/66) or `C_GAME_BATTLE_CONN_FAIL` (24/99) →
  `amis_jeu.fin_partie(sess)` (friends presence "en_jeu", clan sync resumes) and, if `duel_en_ligne` set,
  `jeu_en_ligne.resultat(sess)` (`:536-569`, up to `RESULTAT_S=180 s` polling `GET /resultat?cle=` every 1.5 s,
  applying once). Result types in `appliquer` (`:571-603`): `showdown_mode`→`appliquer_showdown`,
  `endgame`→`appliquer_endgame`, `classique_mode`→`appliquer_classique` (gold, exp/level via `progression.gagner_exp`,
  missions, `classement.fin_classique_en_ligne`, `S_GAME_UPDATE_AVATAR_INFO` level fields, `S_MSG_TELL` level-up
  diamonds, `S_MSG_BANNER` etc.), `ami`→log only (no rewards), otherwise 1v1 duel:
  `classement.fin_duel_en_ligne` + `lobby.objectifs_duel` + gold + exp + `S_GAME_UPDATE_AVATAR_INFO`.
  Also `_cadeaux` (Christmas gift item) and `_gros_lot` jackpot announcement (`nuage.sonder_vite`).
* No local leaderboard/queue persistence; remote endpoints only `POST {prefix}/chercher`,
  `GET {prefix}/etat?id=`, `POST {prefix}/annuler {id}`, `GET /partie?cle=`, `GET /resultat?cle=`.

---

## 7. Battle connection handshake (local vs online tickets)

**Local** (`bataille/session.py`, `bataille/handlers.py`, `bataille/partie.py`):
1. TCP connect to `ip:tcp_port` (127.0.0.1:47201). `BattleSession.on_connect` sends
   `S_SYS_BATTLE_ENCRYPT_SEED {need_encrypt:0,in_seed:0,out_seed:0,need_handshake:0}` (`session.py:68-69`).
2. Client sends `C_FIGHT_REQ_LOGIN` (23/47) `{uid:INT32, login_key:VARSTR}` (or `C_FIGHT_REQ_RELOGIN` (23/48) —
   same data, sets `sess.relogin_client=True` so `S_FIGHT_JOIN_FIGHT.is_relogin` is 1) (`handlers.py:30-60`).
3. `battle = PENDING.get(key)`; unknown key → **`S_FIGHT_QUIT_FIGHT`** (23/103) `{}` (client goes back to loading/
   lobby, `handlers.py:23-28,43-46`).
   * if `battle.dedie` (online game-server match: `DuelEnLigne`, `ClassiqueEnLigne`, `ShowdownEnLigne`,
     `SansConstructionEnLigne`): `battle.connexion(sess, key)` — first ticket presented for that match becomes host
     (`Bataille.player`), other tickets become invites, same ticket = relogin (`en_ligne.py:277-303`,
     `classique_en_ligne.py:129-165`); if refused (late after takeoff, cancelled) returns without `sess.battle` →
     `S_FIGHT_QUIT_FIGHT`.
   * if `key in battle.invites` (local room/host battle): `battle.join_invite(sess, key, carte)` with `carte` from
     `salons.carte(player)` (`partie.py:433-456`).
   * else local host: `battle.join(sess, relogin=battle.joined)` (`partie.py:343-368`).
4. `join` → first time: `create_player`, spawn bots (`create_bots`, 99, or `create_bots_showdown` if showdown);
   `accueillir` (`partie.py:370-431`) sends on this connection:
   * **`S_FIGHT_JOIN_FIGHT`** (23/102): `fight_id, unit_id, frame_idx:1, battle_id:1016, scene_name:'demo_4096',
     x,y,z (spawn or island +2), mode:<game_mode, 16>, is_relogin:0, fight_type:2, training_id:0,
     total_fight_num:10, open_build_elf:1, quality:0, m_consume_rate: build_cost()*10 (=50), camp_id:0,
     team_mode:<team_mode>, fight_sn:'local-<fight_id>', game_mode_fight_num:0, is_freshman_fight:0, use_signal:0,
     use_poison_new:1`.
   * `S_FIGHT_STATE_INFO` (23/225) `{stage:1 PREPARE | 2 START, start_stage_time:<unix>}`
   * `S_FIGHT_PLAYER_INIT` (23/105) (own, `first_init:1`) `{unit_id, move_info{pos_x,pos_y,pos_z,pos_ts_sec,
     pos_ts_ms,move_dir,move_v,move_v_inc,pitch_angle}, avatar_basic{live_state,hp,max_hp,strength,move_state,jump_state,
     pose,is_prot,shield,max_shield,veh_unit_id,veh_seat_no,ghilliesuit,gender,cid,appearance[],using_weapon_unit_id,
     show_pet, build_skill_level, net fields…; `player_state:13` PLAYER_STATE_START only once on the ground at
     STAGE_START, 11/12 in plane/parachute for other-player inits}, avatar_equip_set[], is_robot:0, first_init:1}`
     (`partie.py:536-574`).
   * `S_FIGHT_BAG_INFO` (23/145) `{avatar_bag:[{…stack info, durability:0,gain_amount:0,power:0}]}`,
     `S_FIGHT_PLAYER_NUM` (23/137) `{alive_num,total_num,kill_num,alive_team_num}`,
     `S_FIGHT_WIZ_CMD_RESP` (24/102) with msgpack `{bt_diamonds:0}`.
   * If island stage (`use_plane`): **`S_FIGHT_WAIT_BEFORE_START`** (23/169) `{start_time:<unix now+30>}`,
     `S_FIGHT_AIRLINE_PREPARE` (27/138) `{airlines:[{airline_id:1,start_jump_pos,end_jump_pos}]}`, circle state if
     `BATTLE_CIRCLE`.
   * `S_FIGHT_PLAYER_INIT` for each visible bot/human; items/chests/airdrops/structures already present.
5. After join, server runs `BattleSession.frame_loop` at 20 Hz (`FRAME_DT=0.05`, `session.py:124-154`; started by
   `accueillir` → `sess.start_frames()` `partie.py:421`): batches queued messages into `S_FIGHT_FRAME` (23/101)
   `{frame_idx, msg_list:[{msg_buf:<full encoded frame incl. length prefix>}]}` (max 60000 bytes per batch).
6. Client heartbeats: `C_SYS_BATTLE_ECHO` (65534/2) → `S_SYS_BATTLE_ECHO` (65534/104) `{timestamp,svr_ts,svr_ms,
   echo_id}` (`handlers.py:62-68`); server-to-client ground/LOS oracle `S_FIGHT_QUERY_POINT_LIST_HEIGHT` (23/218)
   answered by `C_FIGHT_QUERY_POINT_LIST_HEIGHT` (23/80) (`session.py:156-201`).
7. Other battle handlers: 80 `C_FIGHT_*` handlers registered in `bataille/handlers.py` (movement, fire, build,
   loot, parachute, revive, quit, etc. — out of scope here). On disconnect (`session.py:71-81`,
   `partie.py:481-504`): host disconnect logs; showdown schedules 30 s abandon; invites lose by forfeit in duel;
   disconnected invites removed from human list.

**Online game-server matches**: same protocol on the *remote* jeu server at `ip:tcp_port` returned by
`S_GAME_SWITCH_TO_BATTLE` (`port == tcp_port == r.port`). Ticket (`login_key`) is `r['cle']` from `/chercher`
(not the local `bataille-…` key). The remote game server (`bataille/en_ligne.py`, `classique_en_ligne.py`,
`showdown_en_ligne.py`, `sans_construction.py`) is the same codebase: `PartieDediee` subclasses register
`PENDING[cle]=partie` for each player ticket; first player to present a ticket becomes host; others join as invites.
Classique rooms hold 100 players: `PLACES=100`, `TAILLE={1:1,2:2,3:4}`; missing slots filled with ranking bots
(`ClassiqueEnLigne.nombre_bots` `classique_en_ligne.py:75-85`), optional team completion with bot teammates
(`remplir` / `a_completer`). `DuelEnLigne` is 1v1 or vs bot (3 rounds, `bataille/duel.py`: `MANCHES=3`,
`MATERIAUX=999`, `NIVEAU_CONSTRUCTION=3`, `DUREE_MAX=240`, `ARMES 1213/1413/1313`, `SOINS`, `MUNITIONS`).

---

## 8. Error handling, env/libraries, decompilation caveats

**Environment variables** (`accounts.py:17-18`, `amis.py:26-27`, `jeu_en_ligne.py:44-78`, `config.py`, `langue.py`):
`BT_COMPTE_ID` (numeric → account mode, save `compte_compte_<id>.json`), `BT_PSEUDO` (imposed display name), `BT_API`
(account server base URL), `BT_JETON` (12 h game token), `BT_JEU_JETON`, `BT_JEU_API`, `BT_JEU_API_EU`,
`BT_JEU_API_SG`, `BT_JEU=0` (disable online matchmaking), `BT_LANGUE=fr|en`, `BT_CLASSIQUE_LOCAL=1` (dev: local
Classique/NoBuild with bots), `BT_CARTE` (`demo_4096` default / `upgrade_4096`), `BT_ESSAI_BOTS`, `BT_TRACE`/
`BT_TRACE_UNIT` (fight trace file), `BT_JOURNAL_DETAIL=0`.

**Libraries**: pure stdlib (`asyncio`, `struct`, `json`, `logging`, `threading`, `urllib.request/parse/error`,
`ssl`, `base64`, `zlib`, `hashlib`, `secrets`, `random`, `itertools`, `statistics`, `datetime`, `re`, `uuid`,
`ctypes`) + `msgpack` (dance payloads, `bt_diamonds` HUD, showdown signal) + `sdl`? (manette.py, not scope).
`reseau.installer()` (`reseau.py:20-26`) installs a urllib opener with Mozilla CA bundle `data/cacert.pem` for all
HTTPS calls (account server, game servers); `data/protos.json` is the protocol table; `data/tables/*.json` +
`data/objets_cd.json`, `armes_bt.json`, `objets_noel.json` are game data (`gamedata.py`). Saves: JSON under
`serveur/saves/` (`compte_<sdkuid>.json`, `classement.json`, `parties_en_ligne.json`, `reseau.json`,
`compte_<sdkuid>.nuage.json`). `network` HTTP calls in `amis.py:72-88` / `jeu_en_ligne.py:116-132` run in
`asyncio.to_thread` or `amis.en_arriere_plan` (never blocking the event loop in handlers, except
`C_LOGIN_ENTER → classement.prechauffer` which spawns threads only).

**Decompiler artefacts / code smells to know** (pycdc output):
* `handlers/equipe_jeu.py` ends with `# WARNING: Decompyle incomplete` (:567); loops like `_boucle` (`:321-338`),
  `suivre_fiche` (`:340-368`) are missing `while`/`continue` and look single-shot; `_entier` (`:112-120`) has broken
  boolean flow; `deal_invite_team` (`:442`) has `if {}.get('id') == compte` (never true) — intent was
  `i['de']['id'] == compte`. `jeu_en_ligne.py:747` also incomplete; `rechercher` has the found-path `return` at
  :354 followed by duplicated unreachable code :355-399 and missing poll `while` header; `lire_plus_tard` (:512-534)
  returns after first sleep. `defis.py:141` incomplete; `defis._boucle` missing loop; `showdown._envoyer` (:118-129)
  lost its `_appel` call inside `try`. `bataille/session.py:141-146` frame_loop lost indentation (tick call looks
  outside the loop). `lobby.py:820` `if not role is None or not item_id` should be `if role is None or not item_id`.
  `bataille/partie.py:228-235` push_sessions has `return` inside the `for` loop. `equipe_jeu.py:233` and
  `clan_jeu.py:190` have garbled expressions (e.g. `e_type: (sess,)`, `events` list comprehension always empty).
  Treat structure as intent, verify against a reference implementation when reimplementing.
* `handlers/login.py:91-104` `C_LOGIN_RELOGIN` does not send `S_AVATAR_GAME_PLAYER`/`S_GAME_GET_AVATAR_INFO`
  bootstrap (whereas `login_ok` does); likely incomplete vs original behavior.

**Error behaviour summary**:
* Unknown/unsupported `C_` → no response at all (log only when DEBUG; `QUIET` suppresses). Client must not block on
  a reply for messages listed as "ignored" or "no reply" in §5.
* Handler crash → logged traceback, connection stays open, client gets nothing.
* Corrupt/oversized/unknown frames → skipped; 20 decode errors close the socket.
* Account/file errors: `accounts.save_account` uses tmp + `os.replace` under a lock; cloud failures never block
  local play (deferred `nuage` upload, `saves/*.nuage.json` meta).
* HTTP handlers wrap account-server errors in `{'erreur': {'code', 'message'}}` JSON (showdown/defis/salons style)
  or `S_MSG_TELL` bubbles (game messages).

---

## 9. Reimplementation checklist (decompiled server → what a replacement must answer)

1. Gate/login: no auth check; `C_LOGIN_AUTH` returns `zone_list` pointing to gate; gate pushes
   `S_SYS_GAME_ENCRYPT_SEED`, `S_LOGIN_GATE_PREPARE`, `S_LOGIN_JOIN_QUEUE(queue_pos=-1)`. `C_LOGIN_ENTER`/`CREATE` →
   `S_LOGIN_RES(err_code 0, info{client_version, login_key}, is_relogin 0, server_region 'CN')` +
   `S_AVATAR_GAME_PLAYER(guide_finish|135, do_rename_guide 1, user_game_experience 2, is_inner_host 1)`.
   `C_LOGIN_RELOGIN` → only `S_LOGIN_RES(is_relogin 1)`.
2. `C_GAME_GET_AVATAR_INFO` must return the full profile (§4.4) and then push in order: bag chunks, dance slots,
   season badge, season account info, `bt_objectifs` wiz cmd, task state, clan/team info (`team_id:0` when none),
   mail list (at least welcome mail uid 1), rename count, opened activity `[7]`, 7-day sign-in info, optional pass
   reward update. `C_GAME_GET_PZ_MAIN_PAGE`/`GET_USER_INFO` self must answer `S_GAME_GET_PZ_MAIN_PAGE`.
3. `C_GAME_GET_MATCH_STATE` → only mode 16 open (`state 3`). `C_GAME_USER_CHANGE_MATCH_QUEUES` is a no-op solo;
   `selected_match_queues` is hard-coded `[{game_mode:16, team_modes:[1]}]`.
4. `C_GAME_START_MATCH2`: the *only* offline route to a bot battle is a queue not handled by the online branches
   (`game_mode=16, team_modes=[4|5]` or another game_mode); it instantly yields `S_GAME_MATCH_SUCCESS{…}` +
   `S_GAME_SWITCH_TO_BATTLE{ip, port:47200, login_key:'bataille-…', tcp_port:47201}`. Classique 1/2/3, Duel 11,
   Showdown 12, Défi 13, EndGame 14, NoBuild 21-23 **require** the launcher online stack; offline they answer
   `S_GAME_CANCEL_MATCH` + `S_MSG_TELL`. (Decide deliberately whether to keep that refusal or wire these modes to
   local `Bataille`/`Duel`/`ClassiqueEnLigne` code that already exists in `bataille/`.)
5. Local battle: accept TCP on `tcp_port`, send `S_SYS_BATTLE_ENCRYPT_SEED`, wait `C_FIGHT_REQ_LOGIN{uid,login_key}`,
   validate key against pending battles, reply `S_FIGHT_JOIN_FIGHT` (§7 field list) + state/player/bag/counts + island
   messages, then `S_FIGHT_FRAME` at 20 Hz. Bad key → `S_FIGHT_QUIT_FIGHT {}`.
6. Rooms/teams/friends/clans/gifts/rename/7-day-series/shops/missions are account-server relays or local simulators;
   all produce `S_MSG_TELL` bubbles on refusal instead of error codes. `COMMANDES_TRICHE=False` in shipped config.
