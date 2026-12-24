# BT Revival - Battle Royale match flow references

Generated and line-checked by `tools/flow_refs.py`. `dir`: C = client->server, S = server->client, E = internal step.


## 1. Login

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| E | on_connect |  | `core.py:122` | Session.on_connect: every game session starts by sending the seed message |
| S | S_SYS_GAME_ENCRYPT_SEED | 65534,101 | `core.py:123` | no encryption/handshake (seeds 0) |
| C | C_LOGIN_AUTH | 1,1 | `handlers/login.py:33` | login server (port 47100) |
| S | S_LOGIN_AUTH | 1,102 | `handlers/login.py:40` | zone_list with gate ip/port + role_list |
| C | C_LOGIN_CREATE | 1,2 | `handlers/login.py:64` | character creation -> login_ok (line 76) |
| C | C_LOGIN_ENTER | 1,3 | `handlers/login.py:78` | enter game with role uid -> login_ok (line 87) |
| S | S_LOGIN_RES | 1,103 | `handlers/login.py:56` | err_code 0, login_key, is_relogin 0 |
| S | S_AVATAR_GAME_PLAYER | 22,101 | `handlers/avatar.py:393` | via avatar.send_initial (login.py:58) |
| C | C_LOGIN_RELOGIN | 1,4 | `handlers/login.py:91` | auto-reconnect path |
| S | S_LOGIN_RES | 1,103 | `handlers/login.py:103` | relogin reply (is_relogin 1, no avatar push) |

## 2. Gate

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| E | on_connect('passerelle') |  | `handlers/login.py:42` | gate server (port 47101) |
| S | S_LOGIN_GATE_PREPARE | 1,111 | `handlers/login.py:31` | timestamp/timezone |
| S | S_LOGIN_JOIN_QUEUE | 1,108 | `handlers/login.py:47` | queue_pos -1 = immediate entry |

## 3. Lobby

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_GAME_GET_AVATAR_INFO | 24,70 | `handlers/avatar.py:402` | first lobby request |
| S | S_GAME_GET_AVATAR_INFO | 24,191 | `handlers/avatar.py:407` | full profile (bag chunked by S_GAME_UPDATE_AVATAR_INFO) |
| S | S_GAME_GET_DANCE_SLOT_LIST_SIMPLE | 28,132 | `handlers/avatar.py:398` | send_dances |
| S | S_GAME_SEASON_BADGE_INIT | 24,187 | `handlers/avatar.py:411` |  |
| E | after_avatar_info |  | `handlers/lobby.py:2688` | unsolicited lobby push burst (called at avatar.py:413) |
| S | S_GAME_SEASON_ACCOUNT_INFO | 28,118 | `handlers/lobby.py:2698` |  |
| S | S_GAME_TASK_STATE | 24,200 | `handlers/lobby.py:547` | send_task_state (lobby.py:2699) |
| S | S_FIGHTTEAM_MY_TEAM_INFO | 62,111 | `handlers/clan_jeu.py:235` | clan_jeu.connexion (lobby.py:2700); team_id 0 variant at line 294 |
| S | S_MAIL_LIST | 101,101 | `handlers/lobby.py:1328` | send_mail_list (lobby.py:2701) |
| S | S_GAME_RENAME_CNT_INFO | 24,188 | `handlers/lobby.py:2703` |  |
| S | S_GAME_OPENED_ACTIVITY | 24,194 | `handlers/lobby.py:2704` |  |
| S | S_GAME_SEVEN_DAY_SIGN_IN_INFO | 24,216 | `handlers/lobby.py:2705` |  |
| S | S_GAME_UPDATE_AVATAR_INFO | 24,192 | `handlers/lobby.py:160` | send_update(sess, pass_reward_update) at lobby.py:2706 |

## 4. Start match

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_GAME_START_MATCH2 | 24,22 | `handlers/match.py:27` | match_queues: game_mode 16 (Classique), team_modes [1]=Solo/[2]=Duo/[3]=Squad |
| S | S_GAME_MATCHING_INFO | 24,156 | `jeu_en_ligne.py:297` | online only (Classique/Duo/Squad, EndGame, 1v1, Showdown) |
| S | S_GAME_MATCH_SUCCESS | 24,171 | `handlers/match.py:97` | local Bataille path |
| S | S_GAME_SWITCH_TO_BATTLE | 24,163 | `handlers/match.py:98` | local: ip/port (KCP 47200, unused)/login_key/tcp_port 47201 |
| S | S_GAME_MATCH_SUCCESS | 24,171 | `jeu_en_ligne.py:398` | online match found |
| S | S_GAME_SWITCH_TO_BATTLE | 24,163 | `jeu_en_ligne.py:399` | online: remote game server ip/port + ticket cle |
| E | PENDING[self.login_key] |  | `bataille/partie.py:192` | ticket -> battle registry (ClassiqueEnLigne registers each ticket at classique_en_ligne.py:66) |

## 5. Battle login

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| E | battle_conn |  | `serveur_local.py:272` | battle TCP port 47201 |
| E | BattleSession |  | `bataille/session.py:56` | frames 20 Hz + oracle |
| S | S_SYS_BATTLE_ENCRYPT_SEED | 65534,102 | `bataille/session.py:69` |  |
| C | C_FIGHT_REQ_LOGIN | 23,47 | `bataille/handlers.py:39` | login_key = ticket; C_FIGHT_REQ_RELOGIN at line 30 |
| E | PENDING.get(key) |  | `bataille/handlers.py:42` | unknown/expired ticket -> S_FIGHT_QUIT_FIGHT (refuser) |
| E | battle.connexion(sess, key) |  | `bataille/handlers.py:48` | dedicated online game (ClassiqueEnLigne.connexion, classique_en_ligne.py:129) |
| E | def join( |  | `bataille/partie.py:343` | local Bataille.join: create_player + create bots + accueillir |
| E | accueillir |  | `bataille/partie.py:370` | everything the joining human receives |

## 6. Pre-lobby / countdown

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| S | S_FIGHT_JOIN_FIGHT | 23,102 | `bataille/partie.py:377` | fight_id, unit_id, frame_idx, battle_id, scene_name, mode, team_mode, ... |
| S | S_FIGHT_STATE_INFO | 23,225 | `bataille/partie.py:379` | stage 1 = PREPARE (stage 2 = START, sent at takeoff) |
| S | S_FIGHT_PLAYER_INIT | 23,105 | `bataille/partie.py:380` | own fighter, first_init 1 |
| S | S_FIGHT_BAG_INFO | 23,145 | `bataille/partie.py:577` | push_bag(p), called at line 381 |
| S | S_FIGHT_PLAYER_NUM | 23,137 | `bataille/partie.py:604` | push_counts(p), called at line 382 |
| S | S_FIGHT_WIZ_CMD_RESP | 23,115 | `bataille/partie.py:880` | envoyer_diamants(p) msgpack {"bt_diamants":0}, called at line 383 |
| S | S_FIGHT_UPDATE_AOI_GRID_IDS | 83,101 | `bataille/partie.py:617` | push_aoi(p), called at line 385 (17x17 construction grids) |
| S | S_FIGHT_WAIT_BEFORE_START | 23,169 | `bataille/partie.py:387` | start_time = unix(started + BATTLE_PREPARE_TIME=30 s) |
| S | S_FIGHT_AIRLINE_PREPARE | 27,138 | `bataille/partie.py:390` | airline start/end preview (route already chosen in __init__) |
| S | S_FIGHT_UPDATE_POISON_STATUS | 23,122 | `bataille/cercle.py:213` | cercle.send() at partie.py:392: phase 1000, started False, wait_time = 60 + delay |
| S | S_FIGHT_PLAYER_INIT | 23,105 | `bataille/ia/directeur.py:708` | island bot appears (ile.apparaitre 63 -> d.spawn 94, up to BATTLE_ILE_BOTS=10) |
| S | S_FIGHT_PLAYER_UPDATE | 23,106 | `bataille/ia/directeur.py:874` | island bot walks (ile.promener 105 -> d.send_state 121) |
| S | S_FIGHT_UNIT_DESTROY | 23,104 | `bataille/ia/directeur.py:720` | island bots removed at takeoff (ile.fin 123 -> d.hide 138) |
| S | S_FIGHT_WAIT_BEFORE_START | 23,169 | `bataille/classique_en_ligne.py:315` | online: takeoff postponed 5 s while players load (surveiller) |
| E | self.start_match() |  | `bataille/partie.py:1013` | tick(): stage PREPARE and elapsed >= start_at -> takeoff |

## 8. Bus (airplane)

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| S | S_FIGHT_STATE_INFO | 23,225 | `bataille/partie.py:645` | stage 2 = START, start_stage_time = now |
| E | def start(self) |  | `bataille/cercle.py:75` | zone clock starts with takeoff (cercle.start() from partie.py:648; send at line 80) |
| S | S_FIGHT_AIRLINE_START | 23,138 | `bataille/partie.py:667` | airline_id 1, flight_velo, pos, player_state 11, before_para 2, open_door_time, force_jump_time, left_player_num, duration 0 |
| S | S_FIGHT_SYNC_MOUNT_PARA_POSITION | 27,234 | `bataille/partie.py:686` | only if a human has a flying-mount parachute (item type 907) |
| S | S_FIGHT_AIRLINE_UPDATE | 23,139 | `bataille/partie.py:727` | every 2 s (next_update at line 724): pos, flight_velo, left_player_num |
| S | S_FIGHT_START_PARACHUTE | 23,134 | `bataille/partie.py:706` | end of flight: forced jump for mount riders only |
| S | S_FIGHT_AIRLINE_LEAVE | 23,140 | `bataille/partie.py:707` | plane removed; all humans still aboard become in_air |

## 9. Jump / parachute

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_FIGHT_START_PARACHUTE | 23,25 | `bataille/handlers.py:566` |  |
| E | on_parachute_start |  | `bataille/partie.py:757` | position read from extra.pos_x/y/z |
| S | S_FIGHT_START_PARACHUTE | 23,134 | `bataille/partie.py:773` | echo to the jumper only (a=p) |
| S | S_FIGHT_PLAYER_UPDATE | 23,106 | `bataille/partie.py:734` | etat_en_vol: only when >= 2 humans, sauf=p, zone visibility |
| C | C_FIGHT_UPDATE_PARACHUTE_STATE | 23,24 | `bataille/handlers.py:573` | 10 Hz-ish client state |
| E | on_parachute_update |  | `bataille/partie.py:779` | no server reply to self; relayed as S_FIGHT_PLAYER_UPDATE (line 786 via etat_en_vol) |
| S | S_FIGHT_PLAYER_INIT | 23,105 | `bataille/bots.py:401` | bot jumps: _start_air (player_state 12, using_weapon_unit_id 0) |
| S | S_FIGHT_PLAYER_UPDATE | 23,106 | `bataille/bots.py:409` | bot in free fall / parachute (_send_air at AIR_SEND rate) |
| S | S_FIGHT_FRAME | 23,101 | `bataille/session.py:120` | outer envelope of every battle message: {frame_idx, msg_list:[{msg_buf}]}; 20 Hz (FRAME_DT session.py:10, frame_loop 124, start_frames 150) |
| S | S_FIGHT_QUERY_POINT_LIST_HEIGHT | 23,218 | `bataille/session.py:161` | oracle: server asks the client game for ground heights / line of sight |
| C | C_FIGHT_QUERY_POINT_LIST_HEIGHT | 23,80 | `bataille/handlers.py:97` | client reply -> BattleSession.on_oracle_reply |

## 10. Landed

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_FIGHT_END_PARACHUTE | 23,26 | `bataille/handlers.py:579` | not always sent by newer clients |
| E | on_parachute_end |  | `bataille/partie.py:797` | also reached via atterrissage_implicite (partie.py:788) on a ground C_FIGHT_MOVE_BASIC |
| S | S_FIGHT_PLAYER_UPDATE | 23,106 | `bataille/partie.py:805` | own player_state 13 (START) |
| S | S_FIGHT_UNIT_DESTROY | 23,104 | `bataille/partie.py:754` | to other humans (_recreer_chez_les_autres), only when vues inactive |
| S | S_FIGHT_PLAYER_INIT | 23,105 | `bataille/partie.py:755` | fresh avatar for other humans (parachute_state 0 = ground) |
| S | S_FIGHT_AOI_ADD_SCENE_ITEM_LIST | 23,108 | `bataille/objets.py:258` | announce_items() of the loot spawned around the landing point (spawn_loot_around partie.py:938, scheduled at 812) |
| S | S_FIGHT_AOI_ADD_TREASURE_LIST | 23,158 | `bataille/partie.py:820` | announce_chests (817) chunks of 100 |
| C | C_FIGHT_SYNC_TOUCH_GROUND | 27,3 | `bataille/handlers.py:307` |  |
| S | S_FIGHT_SYNC_TOUCH_GROUND | 27,104 | `bataille/handlers.py:311` | relay to other humans only; BT has no landing logic on this message |

## 11. Loot / chests / build

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_FIGHT_PICK_SCENE_ITEM | 23,6 | `bataille/handlers.py:648` |  |
| E | def pick( |  | `bataille/objets.py:459` |  |
| S | S_FIGHT_PICK_ITEM_RESULT | 23,156 | `bataille/objets.py:463` | succ 0/1, amount, item_id |
| S | S_FIGHT_SCENE_ITEM_UPDATE | 23,241 | `bataille/objets.py:495` | remaining amount on the ground item |
| S | S_FIGHT_UNIT_DESTROY | 23,104 | `bataille/objets.py:498` | item depleted |
| S | S_FIGHT_ADD_BAG_ITEM | 23,111 | `bataille/objets.py:308` | give_stack: new bag stack (also S_FIGHT_UPDATE_BAG_ITEM at 327 for existing stacks) |
| S | S_FIGHT_ADD_EQUIP | 27,208 | `bataille/objets.py:355` | send_add_equip: BT-only name (absent from both CD tables; CD uses S_FIGHT_UPDATE_EQUIP) |
| S | S_FIGHT_UPDATE_EQUIP | 23,114 | `bataille/objets.py:359` | send_update_equip: upgrade/bullets of an existing equip |
| C | C_FIGHT_OPEN_TREASURE | 23,41 | `bataille/handlers.py:585` | after C_FIGHT_START_OPEN_TREASURE (stub in BT, handlers.py:401) |
| E | def open_treasure |  | `bataille/partie.py:899` | chest -> hit_chest (822), airdrop -> largages.open_ |
| S | S_FIGHT_AOI_UPDATE_TREASURE | 23,157 | `bataille/partie.py:827` | chest hp 100 -> 50 -> 0 |
| S | S_FIGHT_BURST_ITEMS | 23,233 | `bataille/objets.py:287` | loot burst from an opened chest/airdrop |
| C | C_FIGHT_CREATE_STRUCT | 83,1 | `bataille/handlers.py:735` |  |
| S | S_FIGHT_CREATE_STRUCT_RESULT | 83,104 | `bataille/partie.py:1551` | per-structure ans/ticket |
| S | S_FIGHT_INFORM_STRUCT_DAMAGE | 83,105 | `bataille/partie.py:1250` | damage_structure (1242) |
| S | S_FIGHT_INFORM_RELATED_DESTROY | 83,108 | `bataille/partie.py:1284` | destroy_structures (1265); same message for scene models from decor.py:78 |
| S | S_FIGHT_INFORM_DT_UNIT_DAMAGE | 83,106 | `bataille/decor.py:60` | hit on a destructible scene model (C_FIGHT_FIRE_HIT with hit_part 12) |

## 12. Fire / hit / heal / death

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_FIGHT_MSG_FIRE_START | 23,52 | `bataille/handlers.py:702` | relayed as S_FIGHT_EVENT event_type 9 only when >1 human |
| C | C_FIGHT_FIRE_HIT | 23,54 | `bataille/handlers.py:796` | C_FIGHT_FIRE_HIT_EX at 804, C_FIGHT_CLOSE_COMBAT_HIT 816, C_FIGHT_EXPLODE_HIT 822, C_FIGHT_FLAME_HIT 828 |
| E | def on_player_hits |  | `bataille/combat.py:485` | hit validation against pieces, damage per target |
| E | def apply_damage |  | `bataille/combat.py:259` | shield then hp; kill at line 310 |
| E | def update_vitals |  | `bataille/partie.py:327` | called from apply_damage (combat.py:294) |
| S | S_FIGHT_PLAYER_UPDATE | 23,106 | `bataille/partie.py:339` | avatar_basic: hp, shield, max_hp, max_shield, live_state |
| S | S_FIGHT_EVENT | 23,123 | `bataille/combat.py:196` | events: 2 shoot hit, 8 hit info, 9 fire start, 10 fire end, ... |
| C | C_FIGHT_USE_ITEM | 23,5 | `bataille/handlers.py:716` |  |
| S | S_USE_CONSUME | 23,170 | `bataille/soins.py:61` | heal start (item 0 at 55/72 on refusal/cancel) |
| C | C_FIGHT_START_RELOAD | 23,29 | `bataille/handlers.py:687` |  |
| S | S_FIGHT_START_RELOAD | 23,142 | `bataille/handlers.py:693` | relay only (multi-human) |
| E | def kill( |  | `bataille/combat.py:313` |  |
| S | S_MSG_SYS_DEAD | 21,104 | `bataille/combat.py:381` | kill feed entry (annoncer_elimination 374) |
| S | S_FIGHT_KILL_NOTICE | 23,127 | `bataille/combat.py:395` | only when the killer is a human |
| S | S_FIGHT_HINT | 27,130 | `bataille/combat.py:190` | kill series announcements (series 171) |
| S | S_FIGHT_PLAYER_NUM | 23,137 | `bataille/partie.py:604` | push_counts (combat.py:345) updated alive/kill counters |
| S | S_FIGHT_OVER | 23,135 | `bataille/partie.py:1654` | human victim -> finish(False): personal result screen, battle continues as spectator |
| S | S_FIGHT_END | 23,173 | `bataille/partie.py:1656` | win case only |

## 13. Circle phases / airdrops

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| E | self.phases = |  | `bataille/cercle.py:28` | 8 phases 1000..1007 from ca_info_drama (wait 60..200 s, shrink 0..180 s, radius 34000 -> 0, hurt 0..5 hp/s) |
| S | S_FIGHT_UPDATE_POISON_STATUS | 23,122 | `bataille/cercle.py:213` | cur/next centre+radius, start_time, wait_time, in_time, shrink_time, safe_depth 200 |
| E | self.send() |  | `bataille/cercle.py:125` | tick: shrink begins -> send |
| E | def _begin_phase |  | `bataille/cercle.py:97` | next phase picked (_pick_next 82) -> send (103) |
| E | def _end_phase |  | `bataille/cercle.py:105` | shrink finished -> _begin_phase or finished -> send (112) |
| E | def damage(self) |  | `bataille/cercle.py:135` | every second for fighters outside the current circle |
| E | combat.zone_damage |  | `bataille/cercle.py:167` | -> combat.py:705 apply_damage(HIT_TYPE_POISON, HURT_ZONE) |
| E | largages.launch |  | `bataille/partie.py:1060` | one airdrop at circle phases 1002, 1004, 1006 (largages.PHASES, largages.py:28) |
| S | S_FIGHT_AIRDROP_LAUNCH | 23,172 | `bataille/largages.py:111` |  |
| S | S_FIGHT_ADD_AIRDROP_TIP | 23,187 | `bataille/largages.py:112` | map marker |
| S | S_FIGHT_AOI_UPDATE_TREASURE | 23,157 | `bataille/largages.py:113` | is_airdrop 1, landed 0 |
| S | S_FIGHT_SYNC_AIRDROP_POS | 27,197 | `bataille/largages.py:119` | descent target/speed (sync again once landed, tick 121) |
| S | S_FIGHT_DEL_AIRDROP_TIP | 23,188 | `bataille/largages.py:142` | airdrop opened (open_ 131) |
| S | S_FIGHT_UNIT_DESTROY | 23,104 | `bataille/largages.py:150` | empty airdrop removed after 15 s |

## 14. Victory / results

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| E | def check_victory |  | `bataille/partie.py:1073` | called from combat.kill (combat.py:365) and bots deaths |
| E | def finish( |  | `bataille/partie.py:1634` |  |
| S | S_FIGHT_OVER | 23,135 | `bataille/partie.py:1654` | is_win, total, rank, killer, reward, road_map, kills, damage, exp, gold, level, ... |
| S | S_FIGHT_END | 23,173 | `bataille/partie.py:1656` | winner, timeout 15, team_mode 1 (to all humans) |
| E | def end_spectate |  | `bataille/partie.py:1088` | player dead and only one bot left: end of battle |
| S | S_FIGHT_END | 23,173 | `bataille/partie.py:1095` | spectator end |
| E | def recompenser |  | `bataille/partie.py:1681` | gold/exp saved on the role (local path) |
| E | def annoncer_niveau |  | `bataille/partie.py:1700` |  |
| S | S_GAME_UPDATE_AVATAR_INFO | 24,192 | `bataille/partie.py:1711` | lobby connection: new lv/exp/gold (online: jeu_en_ligne.appliquer_classique) |
| S | S_MSG_BANNER | 21,105 | `bataille/partie.py:584` | push_tip: level-up banner on the lobby connection |
| E | def appliquer_classique |  | `jeu_en_ligne.py:675` | online return: ranking points, missions, gold, exp |
| S | S_GAME_UPDATE_AVATAR_INFO | 24,192 | `jeu_en_ligne.py:612` | _diamants_niveau (jeu_en_ligne.py:605) |

## 15. Back to lobby

| dir | message / step | (cmd,subcmd) | source | note |
|---|---|---|---|---|
| C | C_FIGHT_QUIT | 23,2 | `bataille/handlers.py:767` |  |
| E | def fight_quit |  | `bataille/handlers.py:768` | multi_humains / invite -> depart_humain; local host -> abandon |
| E | b.abandon() |  | `bataille/handlers.py:780` | then b.over = True, PENDING.pop, sess.closed = True |
| E | def abandon |  | `bataille/partie.py:1132` | counts as eliminated if match running; closes ranking |
| C | C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE | 26,66 | `handlers/match.py:105` | lobby connection; C_GAME_BATTLE_CONN_FAIL shares the handler |
| E | def back_to_lobby |  | `handlers/match.py:106` | amis_jeu.fin_partie(sess) |
| E | jeu_en_ligne.resultat(sess) |  | `handlers/match.py:109` | online games only (sess.state["duel_en_ligne"]) |
| E | async def resultat |  | `jeu_en_ligne.py:536` | polls /resultat?cle=... then _appliquer_une_fois -> appliquer |
| C | C_GAME_RECEIVED_FIGHT_OVER_MSG | 24,18 | `handlers/match.py:117` | ack stub (battle_ack, with C_GAME_WATCH_QUIT, C_GAME_UPDATE_REC_STATUS) |
| E | def oublier |  | `bataille/en_ligne.py:154` | dedicated games drop PENDING tickets and close sessions 60 s after over |
