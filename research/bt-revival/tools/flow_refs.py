# -*- coding: utf-8 -*-
"""Machine-checked reference list for the end-to-end Battle Royale match flow of the BT Revival server.

Every entry is (step, dir, message-or-event, file, line, note). The script asserts that the message
name (or the checked keyword for internal steps) really is on that source line, then writes
  match_flow_refs.json  and  match_flow_refs.md
which are what report 08-protocol-crossref.md was built from.
"""
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = r'C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur'
BT_PATH = r'C:\BT Revival\serveur\data\protos.json'
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# dir: 'S' server->client, 'C' client->server, 'E' internal server step/event
FLOW = [
    # ------------------------------------------------------------------ 1. login
    ('1. Login', 'E', 'on_connect', 'core.py', 122, 'Session.on_connect: every game session starts by sending the seed message'),
    ('1. Login', 'S', 'S_SYS_GAME_ENCRYPT_SEED', 'core.py', 123, 'no encryption/handshake (seeds 0)'),
    ('1. Login', 'C', 'C_LOGIN_AUTH', 'handlers/login.py', 33, 'login server (port 47100)'),
    ('1. Login', 'S', 'S_LOGIN_AUTH', 'handlers/login.py', 40, 'zone_list with gate ip/port + role_list'),
    ('1. Login', 'C', 'C_LOGIN_CREATE', 'handlers/login.py', 64, 'character creation -> login_ok (line 76)'),
    ('1. Login', 'C', 'C_LOGIN_ENTER', 'handlers/login.py', 78, 'enter game with role uid -> login_ok (line 87)'),
    ('1. Login', 'S', 'S_LOGIN_RES', 'handlers/login.py', 56, 'err_code 0, login_key, is_relogin 0'),
    ('1. Login', 'S', 'S_AVATAR_GAME_PLAYER', 'handlers/avatar.py', 393, 'via avatar.send_initial (login.py:58)'),
    ('1. Login', 'C', 'C_LOGIN_RELOGIN', 'handlers/login.py', 91, 'auto-reconnect path'),
    ('1. Login', 'S', 'S_LOGIN_RES', 'handlers/login.py', 103, 'relogin reply (is_relogin 1, no avatar push)'),

    # ------------------------------------------------------------------ 2. gate
    ('2. Gate', 'E', "on_connect('passerelle')", 'handlers/login.py', 42, 'gate server (port 47101)'),
    ('2. Gate', 'S', 'S_LOGIN_GATE_PREPARE', 'handlers/login.py', 31, 'timestamp/timezone'),
    ('2. Gate', 'S', 'S_LOGIN_JOIN_QUEUE', 'handlers/login.py', 47, 'queue_pos -1 = immediate entry'),

    # ------------------------------------------------------------------ 3. lobby
    ('3. Lobby', 'C', 'C_GAME_GET_AVATAR_INFO', 'handlers/avatar.py', 402, 'first lobby request'),
    ('3. Lobby', 'S', 'S_GAME_GET_AVATAR_INFO', 'handlers/avatar.py', 407, 'full profile (bag chunked by S_GAME_UPDATE_AVATAR_INFO)'),
    ('3. Lobby', 'S', 'S_GAME_GET_DANCE_SLOT_LIST_SIMPLE', 'handlers/avatar.py', 398, 'send_dances'),
    ('3. Lobby', 'S', 'S_GAME_SEASON_BADGE_INIT', 'handlers/avatar.py', 411, ''),
    ('3. Lobby', 'E', 'after_avatar_info', 'handlers/lobby.py', 2688, 'unsolicited lobby push burst (called at avatar.py:413)'),
    ('3. Lobby', 'S', 'S_GAME_SEASON_ACCOUNT_INFO', 'handlers/lobby.py', 2698, ''),
    ('3. Lobby', 'S', 'S_GAME_TASK_STATE', 'handlers/lobby.py', 547, 'send_task_state (lobby.py:2699)'),
    ('3. Lobby', 'S', 'S_FIGHTTEAM_MY_TEAM_INFO', 'handlers/clan_jeu.py', 235, 'clan_jeu.connexion (lobby.py:2700); team_id 0 variant at line 294'),
    ('3. Lobby', 'S', 'S_MAIL_LIST', 'handlers/lobby.py', 1328, 'send_mail_list (lobby.py:2701)'),
    ('3. Lobby', 'S', 'S_GAME_RENAME_CNT_INFO', 'handlers/lobby.py', 2703, ''),
    ('3. Lobby', 'S', 'S_GAME_OPENED_ACTIVITY', 'handlers/lobby.py', 2704, ''),
    ('3. Lobby', 'S', 'S_GAME_SEVEN_DAY_SIGN_IN_INFO', 'handlers/lobby.py', 2705, ''),
    ('3. Lobby', 'S', 'S_GAME_UPDATE_AVATAR_INFO', 'handlers/lobby.py', 160, 'send_update(sess, pass_reward_update) at lobby.py:2706'),

    # ------------------------------------------------------------------ 4. start match
    ('4. Start match', 'C', 'C_GAME_START_MATCH2', 'handlers/match.py', 27, 'match_queues: game_mode 16 (Classique), team_modes [1]=Solo/[2]=Duo/[3]=Squad'),
    ('4. Start match', 'S', 'S_GAME_MATCHING_INFO', 'jeu_en_ligne.py', 297, 'online only (Classique/Duo/Squad, EndGame, 1v1, Showdown)'),
    ('4. Start match', 'S', 'S_GAME_MATCH_SUCCESS', 'handlers/match.py', 97, 'local Bataille path'),
    ('4. Start match', 'S', 'S_GAME_SWITCH_TO_BATTLE', 'handlers/match.py', 98, 'local: ip/port (KCP 47200, unused)/login_key/tcp_port 47201'),
    ('4. Start match', 'S', 'S_GAME_MATCH_SUCCESS', 'jeu_en_ligne.py', 398, 'online match found'),
    ('4. Start match', 'S', 'S_GAME_SWITCH_TO_BATTLE', 'jeu_en_ligne.py', 399, 'online: remote game server ip/port + ticket cle'),
    ('4. Start match', 'E', 'PENDING[self.login_key]', 'bataille/partie.py', 192, 'ticket -> battle registry (ClassiqueEnLigne registers each ticket at classique_en_ligne.py:66)'),

    # ------------------------------------------------------------------ 5. battle login
    ('5. Battle login', 'E', 'battle_conn', 'serveur_local.py', 272, 'battle TCP port 47201'),
    ('5. Battle login', 'E', 'BattleSession', 'bataille/session.py', 56, 'frames 20 Hz + oracle'),
    ('5. Battle login', 'S', 'S_SYS_BATTLE_ENCRYPT_SEED', 'bataille/session.py', 69, ''),
    ('5. Battle login', 'C', 'C_FIGHT_REQ_LOGIN', 'bataille/handlers.py', 39, 'login_key = ticket; C_FIGHT_REQ_RELOGIN at line 30'),
    ('5. Battle login', 'E', 'PENDING.get(key)', 'bataille/handlers.py', 42, 'unknown/expired ticket -> S_FIGHT_QUIT_FIGHT (refuser)'),
    ('5. Battle login', 'E', 'battle.connexion(sess, key)', 'bataille/handlers.py', 48, 'dedicated online game (ClassiqueEnLigne.connexion, classique_en_ligne.py:129)'),
    ('5. Battle login', 'E', 'def join(', 'bataille/partie.py', 343, 'local Bataille.join: create_player + create bots + accueillir'),
    ('5. Battle login', 'E', 'accueillir', 'bataille/partie.py', 370, 'everything the joining human receives'),

    # ------------------------------------------------------------------ 6. pre-lobby + countdown
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_JOIN_FIGHT', 'bataille/partie.py', 377, 'fight_id, unit_id, frame_idx, battle_id, scene_name, mode, team_mode, ...'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_STATE_INFO', 'bataille/partie.py', 379, 'stage 1 = PREPARE (stage 2 = START, sent at takeoff)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_PLAYER_INIT', 'bataille/partie.py', 380, 'own fighter, first_init 1'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_BAG_INFO', 'bataille/partie.py', 577, 'push_bag(p), called at line 381'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_PLAYER_NUM', 'bataille/partie.py', 604, 'push_counts(p), called at line 382'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_WIZ_CMD_RESP', 'bataille/partie.py', 880, 'envoyer_diamants(p) msgpack {"bt_diamants":0}, called at line 383'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_UPDATE_AOI_GRID_IDS', 'bataille/partie.py', 617, 'push_aoi(p), called at line 385 (17x17 construction grids)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_WAIT_BEFORE_START', 'bataille/partie.py', 387, 'start_time = unix(started + BATTLE_PREPARE_TIME=30 s)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_AIRLINE_PREPARE', 'bataille/partie.py', 390, 'airline start/end preview (route already chosen in __init__)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_UPDATE_POISON_STATUS', 'bataille/cercle.py', 213, 'cercle.send() at partie.py:392: phase 1000, started False, wait_time = 60 + delay'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_PLAYER_INIT', 'bataille/ia/directeur.py', 708, 'island bot appears (ile.apparaitre 63 -> d.spawn 94, up to BATTLE_ILE_BOTS=10)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_PLAYER_UPDATE', 'bataille/ia/directeur.py', 874, 'island bot walks (ile.promener 105 -> d.send_state 121)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_UNIT_DESTROY', 'bataille/ia/directeur.py', 720, 'island bots removed at takeoff (ile.fin 123 -> d.hide 138)'),
    ('6. Pre-lobby / countdown', 'S', 'S_FIGHT_WAIT_BEFORE_START', 'bataille/classique_en_ligne.py', 315, 'online: takeoff postponed 5 s while players load (surveiller)'),
    ('6. Pre-lobby / countdown', 'E', 'self.start_match()', 'bataille/partie.py', 1013, 'tick(): stage PREPARE and elapsed >= start_at -> takeoff'),

    # ------------------------------------------------------------------ 8. bus
    ('8. Bus (airplane)', 'S', 'S_FIGHT_STATE_INFO', 'bataille/partie.py', 645, 'stage 2 = START, start_stage_time = now'),
    ('8. Bus (airplane)', 'E', 'def start(self)', 'bataille/cercle.py', 75, 'zone clock starts with takeoff (cercle.start() from partie.py:648; send at line 80)'),
    ('8. Bus (airplane)', 'S', 'S_FIGHT_AIRLINE_START', 'bataille/partie.py', 667, 'airline_id 1, flight_velo, pos, player_state 11, before_para 2, open_door_time, force_jump_time, left_player_num, duration 0'),
    ('8. Bus (airplane)', 'S', 'S_FIGHT_SYNC_MOUNT_PARA_POSITION', 'bataille/partie.py', 686, 'only if a human has a flying-mount parachute (item type 907)'),
    ('8. Bus (airplane)', 'S', 'S_FIGHT_AIRLINE_UPDATE', 'bataille/partie.py', 727, 'every 2 s (next_update at line 724): pos, flight_velo, left_player_num'),
    ('8. Bus (airplane)', 'S', 'S_FIGHT_START_PARACHUTE', 'bataille/partie.py', 706, 'end of flight: forced jump for mount riders only'),
    ('8. Bus (airplane)', 'S', 'S_FIGHT_AIRLINE_LEAVE', 'bataille/partie.py', 707, 'plane removed; all humans still aboard become in_air'),

    # ------------------------------------------------------------------ 9. jump / parachute
    ('9. Jump / parachute', 'C', 'C_FIGHT_START_PARACHUTE', 'bataille/handlers.py', 566, ''),
    ('9. Jump / parachute', 'E', 'on_parachute_start', 'bataille/partie.py', 757, 'position read from extra.pos_x/y/z'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_START_PARACHUTE', 'bataille/partie.py', 773, 'echo to the jumper only (a=p)'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_PLAYER_UPDATE', 'bataille/partie.py', 734, 'etat_en_vol: only when >= 2 humans, sauf=p, zone visibility'),
    ('9. Jump / parachute', 'C', 'C_FIGHT_UPDATE_PARACHUTE_STATE', 'bataille/handlers.py', 573, '10 Hz-ish client state'),
    ('9. Jump / parachute', 'E', 'on_parachute_update', 'bataille/partie.py', 779, 'no server reply to self; relayed as S_FIGHT_PLAYER_UPDATE (line 786 via etat_en_vol)'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_PLAYER_INIT', 'bataille/bots.py', 401, 'bot jumps: _start_air (player_state 12, using_weapon_unit_id 0)'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_PLAYER_UPDATE', 'bataille/bots.py', 409, 'bot in free fall / parachute (_send_air at AIR_SEND rate)'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_FRAME', 'bataille/session.py', 120, 'outer envelope of every battle message: {frame_idx, msg_list:[{msg_buf}]}; 20 Hz (FRAME_DT session.py:10, frame_loop 124, start_frames 150)'),
    ('9. Jump / parachute', 'S', 'S_FIGHT_QUERY_POINT_LIST_HEIGHT', 'bataille/session.py', 161, 'oracle: server asks the client game for ground heights / line of sight'),
    ('9. Jump / parachute', 'C', 'C_FIGHT_QUERY_POINT_LIST_HEIGHT', 'bataille/handlers.py', 97, 'client reply -> BattleSession.on_oracle_reply'),

    # ------------------------------------------------------------------ 10. landed
    ('10. Landed', 'C', 'C_FIGHT_END_PARACHUTE', 'bataille/handlers.py', 579, 'not always sent by newer clients'),
    ('10. Landed', 'E', 'on_parachute_end', 'bataille/partie.py', 797, 'also reached via atterrissage_implicite (partie.py:788) on a ground C_FIGHT_MOVE_BASIC'),
    ('10. Landed', 'S', 'S_FIGHT_PLAYER_UPDATE', 'bataille/partie.py', 805, 'own player_state 13 (START)'),
    ('10. Landed', 'S', 'S_FIGHT_UNIT_DESTROY', 'bataille/partie.py', 754, 'to other humans (_recreer_chez_les_autres), only when vues inactive'),
    ('10. Landed', 'S', 'S_FIGHT_PLAYER_INIT', 'bataille/partie.py', 755, 'fresh avatar for other humans (parachute_state 0 = ground)'),
    ('10. Landed', 'S', 'S_FIGHT_AOI_ADD_SCENE_ITEM_LIST', 'bataille/objets.py', 258, 'announce_items() of the loot spawned around the landing point (spawn_loot_around partie.py:938, scheduled at 812)'),
    ('10. Landed', 'S', 'S_FIGHT_AOI_ADD_TREASURE_LIST', 'bataille/partie.py', 820, 'announce_chests (817) chunks of 100'),
    ('10. Landed', 'C', 'C_FIGHT_SYNC_TOUCH_GROUND', 'bataille/handlers.py', 307, ''),
    ('10. Landed', 'S', 'S_FIGHT_SYNC_TOUCH_GROUND', 'bataille/handlers.py', 311, 'relay to other humans only; BT has no landing logic on this message'),

    # ------------------------------------------------------------------ 11. loot / build
    ('11. Loot / chests / build', 'C', 'C_FIGHT_PICK_SCENE_ITEM', 'bataille/handlers.py', 648, ''),
    ('11. Loot / chests / build', 'E', 'def pick(', 'bataille/objets.py', 459, ''),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_PICK_ITEM_RESULT', 'bataille/objets.py', 463, 'succ 0/1, amount, item_id'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_SCENE_ITEM_UPDATE', 'bataille/objets.py', 495, 'remaining amount on the ground item'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_UNIT_DESTROY', 'bataille/objets.py', 498, 'item depleted'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_ADD_BAG_ITEM', 'bataille/objets.py', 308, 'give_stack: new bag stack (also S_FIGHT_UPDATE_BAG_ITEM at 327 for existing stacks)'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_ADD_EQUIP', 'bataille/objets.py', 355, 'send_add_equip: BT-only name (absent from both CD tables; CD uses S_FIGHT_UPDATE_EQUIP)'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_UPDATE_EQUIP', 'bataille/objets.py', 359, 'send_update_equip: upgrade/bullets of an existing equip'),
    ('11. Loot / chests / build', 'C', 'C_FIGHT_OPEN_TREASURE', 'bataille/handlers.py', 585, 'after C_FIGHT_START_OPEN_TREASURE (stub in BT, handlers.py:401)'),
    ('11. Loot / chests / build', 'E', 'def open_treasure', 'bataille/partie.py', 899, 'chest -> hit_chest (822), airdrop -> largages.open_'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_AOI_UPDATE_TREASURE', 'bataille/partie.py', 827, 'chest hp 100 -> 50 -> 0'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_BURST_ITEMS', 'bataille/objets.py', 287, 'loot burst from an opened chest/airdrop'),
    ('11. Loot / chests / build', 'C', 'C_FIGHT_CREATE_STRUCT', 'bataille/handlers.py', 735, ''),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_CREATE_STRUCT_RESULT', 'bataille/partie.py', 1551, 'per-structure ans/ticket'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_INFORM_STRUCT_DAMAGE', 'bataille/partie.py', 1250, 'damage_structure (1242)'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_INFORM_RELATED_DESTROY', 'bataille/partie.py', 1284, 'destroy_structures (1265); same message for scene models from decor.py:78'),
    ('11. Loot / chests / build', 'S', 'S_FIGHT_INFORM_DT_UNIT_DAMAGE', 'bataille/decor.py', 60, 'hit on a destructible scene model (C_FIGHT_FIRE_HIT with hit_part 12)'),

    # ------------------------------------------------------------------ 12. fire / hit / heal / death
    ('12. Fire / hit / heal / death', 'C', 'C_FIGHT_MSG_FIRE_START', 'bataille/handlers.py', 702, 'relayed as S_FIGHT_EVENT event_type 9 only when >1 human'),
    ('12. Fire / hit / heal / death', 'C', 'C_FIGHT_FIRE_HIT', 'bataille/handlers.py', 796, 'C_FIGHT_FIRE_HIT_EX at 804, C_FIGHT_CLOSE_COMBAT_HIT 816, C_FIGHT_EXPLODE_HIT 822, C_FIGHT_FLAME_HIT 828'),
    ('12. Fire / hit / heal / death', 'E', 'def on_player_hits', 'bataille/combat.py', 485, 'hit validation against pieces, damage per target'),
    ('12. Fire / hit / heal / death', 'E', 'def apply_damage', 'bataille/combat.py', 259, 'shield then hp; kill at line 310'),
    ('12. Fire / hit / heal / death', 'E', 'def update_vitals', 'bataille/partie.py', 327, 'called from apply_damage (combat.py:294)'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_PLAYER_UPDATE', 'bataille/partie.py', 339, 'avatar_basic: hp, shield, max_hp, max_shield, live_state'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_EVENT', 'bataille/combat.py', 196, 'events: 2 shoot hit, 8 hit info, 9 fire start, 10 fire end, ...'),
    ('12. Fire / hit / heal / death', 'C', 'C_FIGHT_USE_ITEM', 'bataille/handlers.py', 716, ''),
    ('12. Fire / hit / heal / death', 'S', 'S_USE_CONSUME', 'bataille/soins.py', 61, 'heal start (item 0 at 55/72 on refusal/cancel)'),
    ('12. Fire / hit / heal / death', 'C', 'C_FIGHT_START_RELOAD', 'bataille/handlers.py', 687, ''),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_START_RELOAD', 'bataille/handlers.py', 693, 'relay only (multi-human)'),
    ('12. Fire / hit / heal / death', 'E', 'def kill(', 'bataille/combat.py', 313, ''),
    ('12. Fire / hit / heal / death', 'S', 'S_MSG_SYS_DEAD', 'bataille/combat.py', 381, 'kill feed entry (annoncer_elimination 374)'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_KILL_NOTICE', 'bataille/combat.py', 395, 'only when the killer is a human'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_HINT', 'bataille/combat.py', 190, 'kill series announcements (series 171)'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_PLAYER_NUM', 'bataille/partie.py', 604, 'push_counts (combat.py:345) updated alive/kill counters'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_OVER', 'bataille/partie.py', 1654, 'human victim -> finish(False): personal result screen, battle continues as spectator'),
    ('12. Fire / hit / heal / death', 'S', 'S_FIGHT_END', 'bataille/partie.py', 1656, 'win case only'),

    # ------------------------------------------------------------------ 13. circle phases
    ('13. Circle phases / airdrops', 'E', 'self.phases =', 'bataille/cercle.py', 28, '8 phases 1000..1007 from ca_info_drama (wait 60..200 s, shrink 0..180 s, radius 34000 -> 0, hurt 0..5 hp/s)'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_UPDATE_POISON_STATUS', 'bataille/cercle.py', 213, 'cur/next centre+radius, start_time, wait_time, in_time, shrink_time, safe_depth 200'),
    ('13. Circle phases / airdrops', 'E', 'self.send()', 'bataille/cercle.py', 125, 'tick: shrink begins -> send'),
    ('13. Circle phases / airdrops', 'E', 'def _begin_phase', 'bataille/cercle.py', 97, 'next phase picked (_pick_next 82) -> send (103)'),
    ('13. Circle phases / airdrops', 'E', 'def _end_phase', 'bataille/cercle.py', 105, 'shrink finished -> _begin_phase or finished -> send (112)'),
    ('13. Circle phases / airdrops', 'E', 'def damage(self)', 'bataille/cercle.py', 135, 'every second for fighters outside the current circle'),
    ('13. Circle phases / airdrops', 'E', 'combat.zone_damage', 'bataille/cercle.py', 167, '-> combat.py:705 apply_damage(HIT_TYPE_POISON, HURT_ZONE)'),
    ('13. Circle phases / airdrops', 'E', 'largages.launch', 'bataille/partie.py', 1060, 'one airdrop at circle phases 1002, 1004, 1006 (largages.PHASES, largages.py:28)'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_AIRDROP_LAUNCH', 'bataille/largages.py', 111, ''),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_ADD_AIRDROP_TIP', 'bataille/largages.py', 112, 'map marker'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_AOI_UPDATE_TREASURE', 'bataille/largages.py', 113, 'is_airdrop 1, landed 0'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_SYNC_AIRDROP_POS', 'bataille/largages.py', 119, 'descent target/speed (sync again once landed, tick 121)'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_DEL_AIRDROP_TIP', 'bataille/largages.py', 142, 'airdrop opened (open_ 131)'),
    ('13. Circle phases / airdrops', 'S', 'S_FIGHT_UNIT_DESTROY', 'bataille/largages.py', 150, 'empty airdrop removed after 15 s'),

    # ------------------------------------------------------------------ 14. victory / results
    ('14. Victory / results', 'E', 'def check_victory', 'bataille/partie.py', 1073, 'called from combat.kill (combat.py:365) and bots deaths'),
    ('14. Victory / results', 'E', 'def finish(', 'bataille/partie.py', 1634, ''),
    ('14. Victory / results', 'S', 'S_FIGHT_OVER', 'bataille/partie.py', 1654, 'is_win, total, rank, killer, reward, road_map, kills, damage, exp, gold, level, ...'),
    ('14. Victory / results', 'S', 'S_FIGHT_END', 'bataille/partie.py', 1656, 'winner, timeout 15, team_mode 1 (to all humans)'),
    ('14. Victory / results', 'E', 'def end_spectate', 'bataille/partie.py', 1088, 'player dead and only one bot left: end of battle'),
    ('14. Victory / results', 'S', 'S_FIGHT_END', 'bataille/partie.py', 1095, 'spectator end'),
    ('14. Victory / results', 'E', 'def recompenser', 'bataille/partie.py', 1681, 'gold/exp saved on the role (local path)'),
    ('14. Victory / results', 'E', 'def annoncer_niveau', 'bataille/partie.py', 1700, ''),
    ('14. Victory / results', 'S', 'S_GAME_UPDATE_AVATAR_INFO', 'bataille/partie.py', 1711, 'lobby connection: new lv/exp/gold (online: jeu_en_ligne.appliquer_classique)'),
    ('14. Victory / results', 'S', 'S_MSG_BANNER', 'bataille/partie.py', 584, 'push_tip: level-up banner on the lobby connection'),
    ('14. Victory / results', 'E', 'def appliquer_classique', 'jeu_en_ligne.py', 675, 'online return: ranking points, missions, gold, exp'),
    ('14. Victory / results', 'S', 'S_GAME_UPDATE_AVATAR_INFO', 'jeu_en_ligne.py', 612, '_diamants_niveau (jeu_en_ligne.py:605)'),

    # ------------------------------------------------------------------ 15. back to lobby
    ('15. Back to lobby', 'C', 'C_FIGHT_QUIT', 'bataille/handlers.py', 767, ''),
    ('15. Back to lobby', 'E', 'def fight_quit', 'bataille/handlers.py', 768, 'multi_humains / invite -> depart_humain; local host -> abandon'),
    ('15. Back to lobby', 'E', 'b.abandon()', 'bataille/handlers.py', 780, 'then b.over = True, PENDING.pop, sess.closed = True'),
    ('15. Back to lobby', 'E', 'def abandon', 'bataille/partie.py', 1132, 'counts as eliminated if match running; closes ranking'),
    ('15. Back to lobby', 'C', 'C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE', 'handlers/match.py', 105, 'lobby connection; C_GAME_BATTLE_CONN_FAIL shares the handler'),
    ('15. Back to lobby', 'E', 'def back_to_lobby', 'handlers/match.py', 106, 'amis_jeu.fin_partie(sess)'),
    ('15. Back to lobby', 'E', 'jeu_en_ligne.resultat(sess)', 'handlers/match.py', 109, 'online games only (sess.state["duel_en_ligne"])'),
    ('15. Back to lobby', 'E', 'async def resultat', 'jeu_en_ligne.py', 536, 'polls /resultat?cle=... then _appliquer_une_fois -> appliquer'),
    ('15. Back to lobby', 'C', 'C_GAME_RECEIVED_FIGHT_OVER_MSG', 'handlers/match.py', 117, 'ack stub (battle_ack, with C_GAME_WATCH_QUIT, C_GAME_UPDATE_REC_STATUS)'),
    ('15. Back to lobby', 'E', 'def oublier', 'bataille/en_ligne.py', 154, 'dedicated games drop PENDING tickets and close sessions 60 s after over'),
]


def main():
    bt = json.load(open(BT_PATH, encoding='utf-8'))
    ids = {}
    for m in bt['messages']:
        ids.setdefault(m['name'], (m['cmd'], m['subcmd'], m['module']))
    cache = {}
    errors = []
    out = []
    for step, d, what, frel, line, note in FLOW:
        if frel not in cache:
            cache[frel] = open(os.path.join(ROOT, frel.replace('/', os.sep)), encoding='utf-8', errors='replace').read().splitlines()
        lines = cache[frel]
        ok = line <= len(lines) and (what in lines[line - 1])
        if not ok:
            # try to locate the exact line to help fix the table
            found = [i for i, l in enumerate(lines, 1) if what in l]
            errors.append((step, what, frel, line, found[:5]))
        cmd = sub = module = None
        if d in ('C', 'S') and what in ids:
            cmd, sub, module = ids[what]
        out.append({'step': step, 'dir': d, 'message': what, 'file': frel, 'line': line,
                    'cmd': cmd, 'subcmd': sub, 'module': module, 'note': note, 'verified': ok})
    if errors:
        print('LINE CHECK FAILURES:')
        for e in errors:
            print('  ', e)
    else:
        print('all %d flow references verified against source lines' % len(out))
    with open(os.path.join(OUT_DIR, 'match_flow_refs.json'), 'w', encoding='utf-8') as f:
        json.dump({'generated_by': 'tools/flow_refs.py', 'entries': out}, f, ensure_ascii=False, indent=1)

    # markdown
    L = ['# BT Revival - Battle Royale match flow references', '',
         'Generated and line-checked by `tools/flow_refs.py`. `dir`: C = client->server, S = server->client, E = internal step.', '']
    cur = None
    for e in out:
        if e['step'] != cur:
            cur = e['step']
            L += ['', '## %s' % cur, '', '| dir | message / step | (cmd,subcmd) | source | note |', '|---|---|---|---|---|']
        ident = ('%d,%d' % (e['cmd'], e['subcmd'])) if e['cmd'] is not None else ''
        L.append('| %s | %s | %s | `%s:%d` | %s |' % (e['dir'], e['message'], ident, e['file'], e['line'], e['note'].replace('|', '\\|')))
    with open(os.path.join(OUT_DIR, 'match_flow_refs.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    print('entries:', len(out))


if __name__ == '__main__':
    main()
