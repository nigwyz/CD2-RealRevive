# BT vs CD 3.0.271.0 - cmd/subcmd mismatches and collisions

## Same name, different (cmd,subcmd) (27)

| name | dir | module | BT (cmd,sub) | CD (cmd,sub) | CD msg at BT id | BT msg at CD id | CD 3.0.210 id |
|---|---|---|---|---|---|---|---|
| C_FIGHT_CHANGE_UPGRADE_APPEARANCE | C | fight2_pto | 27,86 | 27,62 | - | C_FIGHT_REBORN | 27,62 |
| C_FIGHT_SET_FLY_SPEED_RATE | C | fight2_pto | 27,84 | 27,59 | - | C_FIGHT_SELECT_REBORN | 27,59 |
| C_FIGHT_THROWABLE_TRAP_HIT | C | fight2_pto | 27,88 | 204,3 | - | - | 204,3 |
| C_FIGHT_USE_THROWABLE_TRAP | C | fight2_pto | 27,87 | 204,2 | - | - | 204,2 |
| C_FIGHT_VEHICLE_CREATE | C | fight2_pto | 27,65 | 27,54 | - | C_FIGHT_ALTAR_DELIVERY | 27,54 |
| C_GAME_ACTIVITY_SUM_GET_REWARD | C | game4_pto | 29,27 | 201,50 | - | - | 201,50 |
| C_GAME_GET_BREAKTHROUGH_REWARD | C | game4_pto | 29,26 | 201,63 | - | - | 201,63 |
| C_GAME_SEASON_CLOTHES_REENTRY_BUY | C | activity_pto | 103,40 | 201,70 | - | - | 201,70 |
| C_GAME_SEASON_CLOTHES_REENTRY_GET_INFO | C | activity_pto | 103,39 | 201,69 | - | - | 201,69 |
| C_GAME_SEASON_CLOTHES_REENTRY_REFRESH_DISCOUNT | C | activity_pto | 103,38 | 201,68 | - | - | 201,68 |
| C_SOCIAL_GET_FREE_FRIEND_LIST | C | social_pto | 61,47 | 61,44 | - | C_SOCIAL_SEARCH_NEARBY_USER_UIDS | 61,44 |
| S_FIGHT_DUP_USED_SPACE | S | fight2_pto | 27,226 | 27,190 | - | S_FIGHT_MEDAL_SMALLMAP_TOP_PLAYER | 27,190 |
| S_FIGHT_ENTER_DISTURB_AUDIO_AREA | S | fight2_pto | 27,246 | 204,110 | S_FIGHT_CAKE_AIRDROP_OPEN_TIP | - | 204,110 |
| S_FIGHT_QUIT_DISTURB_AUDIO_AREA | S | fight2_pto | 27,247 | 204,111 | - | - | 204,111 |
| S_FIGHT_SMALLMAP_REBORN_POINT | S | fight2_pto | 27,239 | 27,242 | S_FIGHT_DEL_SLOTBAG_ITEM | S_FIGHT_UPDATE_UPGRADE_PROGRESS | 27,242 |
| S_FIGHT_SYNC_MOUNT_PARA_POSITION | S | fight2_pto | 27,234 | 204,104 | - | - | 204,104 |
| S_FIGHT_THROWABLE_TRAP_DELETE | S | fight2_pto | 27,245 | 204,109 | S_FIGHT_ANNIVERSARY_TASK_INFO | - | 204,109 |
| S_FIGHT_THROWABLE_TRAP_INFO_UPDATE | S | fight2_pto | 27,244 | 204,108 | S_FIGHT_LIGHT_CAKE_AIRDROP | - | 204,108 |
| S_FIGHT_UPDATE_UPGRADE_PROGRESS | S | fight2_pto | 27,242 | 27,241 | S_FIGHT_SMALLMAP_REBORN_POINT | S_FIGHT_S4_ALTAR_NOTICE | 27,241 |
| S_FIGHT_USE_THROWABLE_TRAP | S | fight2_pto | 27,243 | 204,107 | S_FIGHT_SLOTBAG_SWAP_ITEM | - | 204,107 |
| S_GAME_ACTIVITY_SUM_REWARD_STATUS | S | game4_pto | 29,108 | 201,140 | - | - | 201,140 |
| S_GAME_SEASON_CLOTHES_REENTRY_GET_INFO | S | activity_pto | 103,123 | 201,154 | - | - | 201,154 |
| S_GAME_SEASON_CLOTHES_REENTRY_RED_POINT | S | activity_pto | 103,125 | 201,156 | - | - | 201,156 |
| S_GAME_SEASON_CLOTHES_REENTRY_REFRESH_DISCOUNT | S | activity_pto | 103,124 | 201,155 | - | - | 201,155 |
| S_ROOM_INVITE_FRIEND_ENTER_ROOM | S | room_pto | 121,116 | 121,117 | S_ROOM_PLAYGROUND_SETTING_CHANGE | - | 121,117 |
| S_ROOM_PLAYGROUND_SETTING_CHANGE | S | room_pto | 121,115 | 121,116 | S_ROOM_CLOSE | S_ROOM_INVITE_FRIEND_ENTER_ROOM | 121,116 |
| S_SOCIAL_GET_FREE_FRIEND_LIST | S | social_pto | 61,141 | 61,138 | - | S_SOCIAL_SEARCH_NEARBY_USER_UIDS | 61,138 |

## Same (dir,cmd,subcmd) but different name (39)

| dir | cmd | subcmd | BT name (module) | CD name (module) |
|---|---|---|---|---|
| C | 1 | 9 | C_LOGIN_ENTER_CREATE_ROLE (login_pto) | C_LOGIN_INNER_GET_GATE_CONF (login_pto) |
| S | 1 | 113 | S_LOGIN_SIMPLE_AUTH (login_pto) | S_LOGIN_INNER_GATE_CONF (login_pto) |
| C | 27 | 54 | C_FIGHT_ALTAR_DELIVERY (fight2_pto) | C_FIGHT_VEHICLE_CREATE (fight2_pto) |
| C | 27 | 59 | C_FIGHT_SELECT_REBORN (fight2_pto) | C_FIGHT_SET_FLY_SPEED_RATE (fight2_pto) |
| C | 27 | 60 | C_FIGHT_BEST_SHOW_REPLAY (fight2_pto) | C_FIGHT_JUMP_RESTART (fight2_pto) |
| C | 27 | 61 | C_FIGHT_DO_REPLAY (fight2_pto) | C_FIGHT_USE_THROW_WEAPON (fight2_pto) |
| C | 27 | 62 | C_FIGHT_REBORN (fight2_pto) | C_FIGHT_CHANGE_UPGRADE_APPEARANCE (fight2_pto) |
| C | 27 | 63 | C_FIGHT_SET_USING_WEAPON (fight2_pto) | C_FIGHT_SLOTBAG_SWAP_ITEM (fight2_pto) |
| C | 27 | 73 | C_FIGHT_LIGHTEN_ALTAR (fight2_pto) | C_FIGHT_SWITCH_USING_THROW_ITEM (fight2_pto) |
| C | 27 | 74 | C_FIGHT_SKATE_DIST (fight2_pto) | C_FIGHT_SWITCH_USING_SENIOR_ITEM (fight2_pto) |
| S | 27 | 159 | S_FIGHT_JINLI_NOTICE (fight2_pto) | S_FIGHT_TERRAIN_FORTUNAIRE (fight2_pto) |
| S | 27 | 190 | S_FIGHT_MEDAL_SMALLMAP_TOP_PLAYER (fight2_pto) | S_FIGHT_DUP_USED_SPACE (fight2_pto) |
| S | 27 | 237 | S_FIGHT_TEAM_ELIMINATE_NOTICE (fight2_pto) | S_FIGHT_UPDATE_SLOTBAG_ITEM (fight2_pto) |
| S | 27 | 238 | S_FIGHT_FIRE_TRAJECTORY (fight2_pto) | S_FIGHT_ADD_SLOTBAG_ITEM (fight2_pto) |
| S | 27 | 239 | S_FIGHT_SMALLMAP_REBORN_POINT (fight2_pto) | S_FIGHT_DEL_SLOTBAG_ITEM (fight2_pto) |
| S | 27 | 240 | S_FIGHT_S4_ALTAR_INFO (fight2_pto) | S_FIGHT_SLOTBAG_INFO (fight2_pto) |
| S | 27 | 241 | S_FIGHT_S4_ALTAR_NOTICE (fight2_pto) | S_FIGHT_UPDATE_UPGRADE_PROGRESS (fight2_pto) |
| S | 27 | 242 | S_FIGHT_UPDATE_UPGRADE_PROGRESS (fight2_pto) | S_FIGHT_SMALLMAP_REBORN_POINT (fight2_pto) |
| S | 27 | 243 | S_FIGHT_USE_THROWABLE_TRAP (fight2_pto) | S_FIGHT_SLOTBAG_SWAP_ITEM (fight2_pto) |
| S | 27 | 244 | S_FIGHT_THROWABLE_TRAP_INFO_UPDATE (fight2_pto) | S_FIGHT_LIGHT_CAKE_AIRDROP (fight2_pto) |
| S | 27 | 245 | S_FIGHT_THROWABLE_TRAP_DELETE (fight2_pto) | S_FIGHT_ANNIVERSARY_TASK_INFO (fight2_pto) |
| S | 27 | 246 | S_FIGHT_ENTER_DISTURB_AUDIO_AREA (fight2_pto) | S_FIGHT_CAKE_AIRDROP_OPEN_TIP (fight2_pto) |
| C | 28 | 94 | C_GAME_REENTER_OR_QUIT_FIGHT (game3_pto) | C_GAME_GET_PASS_SECRET_REWARD (game3_pto) |
| S | 28 | 155 | S_GAME_SET_BUTTON_HIGHLIGHT (game3_pto) | S_GAME_ANNIV_TASK_REWARD_NOTICE (game3_pto) |
| S | 28 | 156 | S_GAME_SHOP_BUY_RARE_SMEDAL (game3_pto) | S_GAME_PASS_SECRET_INFO (game3_pto) |
| C | 41 | 21 | C_FIGHT_VEHICLE_SYNC_DRIVE_DIR (vehicle_pto) | C_FIGHT_VEHICLE_JET_SPEED_UP (vehicle_pto) |
| S | 41 | 116 | S_FIGHT_BEE_TIP (vehicle_pto) | S_FIGHT_VEHICLE_JET_SPEED_UP (vehicle_pto) |
| C | 61 | 44 | C_SOCIAL_SEARCH_NEARBY_USER_UIDS (social_pto) | C_SOCIAL_GET_FREE_FRIEND_LIST (social_pto) |
| S | 61 | 138 | S_SOCIAL_SEARCH_NEARBY_USER_UIDS (social_pto) | S_SOCIAL_GET_FREE_FRIEND_LIST (social_pto) |
| C | 81 | 6 | C_WPEEK_RANK_GET_TOP (rank_pto) | C_COMPETITION_RANK_GET_TOP_RANK_PAGE (rank_pto) |
| C | 81 | 7 | C_WPEEK_RANK_GET_SELF (rank_pto) | C_COMPETITION_RANK_GET_SELF_RANK_MSG (rank_pto) |
| S | 81 | 106 | S_WPEEK_RANK_GET_TOP (rank_pto) | S_COMPETITION_RANK_GET_TOP_RANK_PAGE (rank_pto) |
| S | 81 | 107 | S_WPEEK_RANK_GET_SELF (rank_pto) | S_COMPETITION_RANK_GET_SELF_RANK_MSG (rank_pto) |
| C | 103 | 33 | C_GAME_GET_HSS_POPULAR_REWARD (activity_pto) | C_GAME_RECEIVE_RECALL_REWARD (activity_pto) |
| C | 103 | 34 | C_GAME_GET_HSS_BASIC_INFO (activity_pto) | C_GAME_VERIFY_RECALL_CODE (activity_pto) |
| S | 103 | 121 | S_GAME_HSS_BASIC_INFO (activity_pto) | S_GAME_ANNI2020_RECALL_INFO (activity_pto) |
| S | 121 | 115 | S_ROOM_PLAYGROUND_SETTING_CHANGE (room_pto) | S_ROOM_CLOSE (room_pto) |
| S | 121 | 116 | S_ROOM_INVITE_FRIEND_ENTER_ROOM (room_pto) | S_ROOM_PLAYGROUND_SETTING_CHANGE (room_pto) |
| C | 127 | 3 | C_PLAYGROUND_CHANGE_BUILD_LEVEL (playground_pto) | C_PLAYGROUND_CHANGE_BUILD_PROP (playground_pto) |
