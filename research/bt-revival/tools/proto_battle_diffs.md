# BT vs CD 3.0.271.0 - battle and login/game modules in detail

## Battle messages (fight_pto, fight2_pto, fight_tool_pto)

- shared names: 442, body differs: 70, id differs: 14, BT-only: 60, CD-only: 16

### Shared messages with body differences (70)

| name | dir | module | class | wire | changes |
|---|---|---|---|---|---|
| C_FIGHT_ACTION | C | fight_pto | fields_removed_in_cd | 0 | +BT #4 UINT8 source (absent in CD) |
| C_FIGHT_AUTO_PARACHUTE | C | fight_pto | type_changed | 1 | +BT #7 VARSTR ack (absent in CD); ~#6 op_type: BT INT8 -> CD VARSTR [WIRE]; order differs (BT 1,2,3,4,5,6 / CD 6,1,2,3,4,5) |
| C_FIGHT_EXPLODE_HIT | C | fight_pto | fields_added_in_cd | 0 | +CD #9 VARINT time_stamp (absent in BT) |
| C_FIGHT_FINISH_RELOAD | C | fight_pto | fields_removed_in_cd | 0 | +BT #1 INT32 equip_unit_id (absent in CD) |
| C_FIGHT_FIRE_HIT | C | fight_pto | fields_added_in_cd | 0 | +CD #26 VARINT time_stamp (absent in BT) |
| C_FIGHT_FIRE_HIT_EX | C | fight_pto | fields_added_in_cd | 0 | +CD #3 VARINT time_stamp (absent in BT) |
| C_FIGHT_MSG_FIRE_START | C | fight_pto | fields_removed_in_cd | 0 | +BT #9 INT32 equip_unit_id (absent in CD) |
| C_FIGHT_MUTI_HIT_UNITS | C | fight2_pto | type_changed | 1 | +CD #4 ARRAY units (absent in BT); +CD #5 INT32 bullet_key (absent in BT); +CD #6 INT32 equip (absent in BT); +CD #7 VARINT time_stamp (absent in BT); ~#1 units: BT ARRAY -> CD FLOAT [WIRE]; #1 units nested shape differs; ~#2 bullet_key: BT INT32 -> CD FLOAT; ~#3 equip: BT INT32 -> CD FLOAT |
| C_FIGHT_OP_MOVE | C | fight_pto | fields_added_in_cd | 0 | info[1] +CD #13 UINT8 basic_dir (absent in BT); info[1] +CD #14 FVEC3 pet_pos (absent in BT) |
| C_FIGHT_SET_FIRE | C | fight2_pto | fields_removed_in_cd | 0 | +BT #5 FVEC3 fov (absent in CD) |
| C_FIGHT_SET_USING_WEAPON_SLOT | C | fight_pto | fields_added_in_cd | 0 | +CD #2 UINT8 slot_bag_slot (absent in BT) |
| C_FIGHT_START_SKATING | C | fight2_pto | type_changed | 1 | +BT #3 VARINT unit_id (absent in CD); ~#2 type: BT VARINT -> CD INT32 [WIRE] |
| C_FIGHT_SYNC_CAMERA | C | fight_pto | fields_removed_in_cd | 0 | info[1] +BT #6 UINT8 force (absent in CD) |
| C_FIGHT_THROWABLE_TRAP_HIT | C | fight2_pto | fields_added_in_cd | 0 | +CD #27 OPTIONAL extra (absent in BT) |
| C_FIGHT_UAV_FIRE_HIT | C | fight_tool_pto | fields_added_in_cd | 0 | +CD #15 VARINT time_stamp (absent in BT) |
| C_START_CUSTOM_DANCE | C | fight2_pto | fields_added_in_cd | 0 | +CD #2 INT8 visible (absent in BT) |
| S_FIGHT_ACTION | S | fight_pto | fields_removed_in_cd | 0 | +BT #6 UINT8 source (absent in CD) |
| S_FIGHT_ADD_AIRDROP_TIP | S | fight_pto | fields_removed_in_cd | 0 | +BT #7 UINT8 is_open (absent in CD); +BT #8 INT32 disappear_time (absent in CD); +BT #9 INT32 start_countdown_time (absent in CD); +BT #10 INT8 use_state (absent in CD) |
| S_FIGHT_ADD_BAG_ITEM | S | fight_pto | type_changed | 1 | +CD #7 VARINT max_cd (absent in BT); #3 name: BT amount -> CD custom_id; ~#4 durability: BT VARINT -> CD INT32 [WIRE]; #6 name: BT power -> CD left_cd |
| S_FIGHT_ADD_OB_PLAYER | S | fight_pto | fields_removed_in_cd | 0 | +BT #16 INT8 camp_id (absent in CD) |
| S_FIGHT_ADD_TMPBAG_ITEM | S | fight2_pto | type_changed | 1 | item[2] +CD #7 VARINT max_cd (absent in BT); item[2] #3 name: BT amount -> CD custom_id; item[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; item[2] #6 name: BT power -> CD left_cd |
| S_FIGHT_ADD_TRAPBAG_ITEM | S | fight_pto | type_changed | 1 | item[2] +CD #7 VARINT max_cd (absent in BT); item[2] +CD #8 UINT8 slot (absent in BT); item[2] +CD #9 INT32 appearance (absent in BT); item[2] #3 name: BT amount -> CD custom_id; item[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; item[2] #6 name: BT power -> CD left_cd |
| S_FIGHT_AIRDROP_LAUNCH | S | fight_pto | fields_removed_in_cd | 0 | +BT #1 INT16 item_id (absent in CD) |
| S_FIGHT_AIRDROP_TIPS | S | fight_pto | fields_removed_in_cd | 0 | tips[1] +BT #7 UINT8 is_open (absent in CD); tips[1] +BT #8 INT32 disappear_time (absent in CD); tips[1] +BT #9 INT32 start_countdown_time (absent in CD); tips[1] +BT #10 INT8 use_state (absent in CD) |
| S_FIGHT_AOI_ADD_SCENE_ITEM | S | fight_pto | fields_added_in_cd | 0 | +CD #15 VARINT kill_count_unit_id (absent in BT); +CD #16 VARINT kill_count_camp_id (absent in BT); +CD #17 OPTIONAL ugc_option (absent in BT); +CD #18 INT32 custom_id (absent in BT); extra[8] +CD #6 INT8 oa_temp (absent in BT) |
| S_FIGHT_AOI_ADD_SCENE_ITEM_LIST | S | fight_pto | fields_added_in_cd | 0 | item_list[1] +CD #15 VARINT kill_count_unit_id (absent in BT); item_list[1] +CD #16 VARINT kill_count_camp_id (absent in BT); item_list[1] +CD #17 OPTIONAL ugc_option (absent in BT); item_list[1] +CD #18 INT32 custom_id (absent in BT); item_list[1].extra[8] +CD #6 INT8 oa_temp (absent in BT) |
| S_FIGHT_AOI_ADD_TRAP | S | fight_pto | fields_removed_in_cd | 0 | mirror[12].appearance[2] +BT #4 OPTIONAL extra (absent in CD) |
| S_FIGHT_AOI_ADD_TREASURE_LIST | S | fight_pto | type_changed | 4 | treasure_list[1] +CD #17 UINT8 style2 (absent in BT); treasure_list[1] ~#7 hp: BT INT16 -> CD INT32 [WIRE]; treasure_list[1] ~#12 disappear_time: BT INT32 -> CD FLOAT; treasure_list[1] ~#13 start_countdown_time: BT INT32 -> CD VARSTR [WIRE]; treasure_list[1] ~#14 force_destroy: BT INT8 -> CD UINT8; treasure_list[1] ~#15 use_state: BT INT8 -> CD INT32 [WIRE]; treasure_list[1] ~#16 create_time: BT FLOAT -> CD UINT8 [WIRE] |
| S_FIGHT_AOI_INIT_FLAME | S | fight2_pto | fields_added_in_cd | 0 | +CD #3 FVEC3 normal (absent in BT) |
| S_FIGHT_AOI_UPDATE_BOX | S | fight_pto | fields_added_in_cd | 0 | +CD #15 VARINT kill_count_unit_id (absent in BT); +CD #16 VARINT kill_count_camp_id (absent in BT); +CD #17 OPTIONAL ugc_option (absent in BT); +CD #18 INT32 custom_id (absent in BT); extra[8] +CD #6 INT8 oa_temp (absent in BT) |
| S_FIGHT_AOI_UPDATE_TREASURE | S | fight_pto | type_changed | 4 | +CD #17 UINT8 style2 (absent in BT); ~#7 hp: BT INT16 -> CD INT32 [WIRE]; ~#12 disappear_time: BT INT32 -> CD FLOAT; ~#13 start_countdown_time: BT INT32 -> CD VARSTR [WIRE]; ~#14 force_destroy: BT INT8 -> CD UINT8; ~#15 use_state: BT INT8 -> CD INT32 [WIRE]; ~#16 create_time: BT FLOAT -> CD UINT8 [WIRE] |
| S_FIGHT_AURORA_AIRDROP_TASK_INFO | S | fight2_pto | fields_added_in_cd | 0 | +CD #5 INT8 first_finish (absent in BT) |
| S_FIGHT_AUTO_PARACHUTE_REQUIRE | S | fight_pto | fields_removed_in_cd | 0 | auto_parachute[5] +BT #6 INT8 op_type (absent in CD) |
| S_FIGHT_BAG_INFO | S | fight_pto | type_changed | 1 | avatar_bag[2] +CD #7 VARINT max_cd (absent in BT); avatar_bag[2] #3 name: BT amount -> CD custom_id; avatar_bag[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; avatar_bag[2] #6 name: BT power -> CD left_cd |
| S_FIGHT_BURST_ITEMS | S | fight_pto | fields_added_in_cd | 0 | items[1] +CD #15 VARINT kill_count_unit_id (absent in BT); items[1] +CD #16 VARINT kill_count_camp_id (absent in BT); items[1] +CD #17 OPTIONAL ugc_option (absent in BT); items[1] +CD #18 INT32 custom_id (absent in BT); items[1].extra[8] +CD #6 INT8 oa_temp (absent in BT) |
| S_FIGHT_CROOM_RESULT | S | fight_pto | fields_removed_in_cd | 0 | +BT #3 INT32 start_time (absent in CD); +BT #4 INT32 end_time (absent in CD); results[1] +BT #10 INT16 rank_score (absent in CD); results[1] +BT #11 INT16 kill_score (absent in CD) |
| S_FIGHT_ENTER_REPLAY | S | fight_pto | fields_removed_in_cd | 0 | +BT #5 UINT8 break_type (absent in CD); +BT #6 UINT8 head_time (absent in CD); +BT #7 UINT8 tail_time (absent in CD) |
| S_FIGHT_FOLLOW_PLAYER | S | fight_pto | fields_removed_in_cd | 0 | +BT #11 INT8 is_teammate (absent in CD) |
| S_FIGHT_FOLLOW_PLAYER_INIT | S | fight_pto | type_changed | 2 | +CD #8 OPTIONAL avatar_throw_bag (absent in BT); +CD #9 OPTIONAL avatar_senior_bag (absent in BT); +CD #10 OPTIONAL avatar_pet_info (absent in BT); item_list[2] +CD #7 VARINT max_cd (absent in BT); item_list[2] #3 name: BT amount -> CD custom_id; item_list[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; item_list[2] #6 name: BT power -> CD left_cd; equip_list[3] ~#13 level: BT UINT8 -> CD INT32 [WIRE] |
| S_FIGHT_FORCE_SHOW_RESULT | S | fight2_pto | fields_removed_in_cd | 0 | +BT #1 UINT8 for_quit (absent in CD) |
| S_FIGHT_GO | S | fight_pto | fields_removed_in_cd | 0 | +BT #5 FLOAT move_dir (absent in CD) |
| S_FIGHT_INIT_UAV | S | fight_tool_pto | fields_added_in_cd | 0 | +CD #10 INT32 item_unit_id (absent in BT) |
| S_FIGHT_JOIN_FIGHT | S | fight_pto | type_changed | 1 | +BT #21 INT32 game_mode_fight_num (absent in CD); +BT #22 UINT8 is_freshman_fight (absent in CD); +BT #23 UINT8 use_signal (absent in CD); +BT #24 UINT8 use_poison_new (absent in CD); ~#9 mode: BT UINT8 -> CD VARINT [WIRE] |
| S_FIGHT_JUMP_FINISH | S | fight2_pto | fields_added_in_cd | 0 | +CD #1 VARINT clear_time (absent in BT) |
| S_FIGHT_MEDAL_RANKS_SOLO | S | fight_pto | fields_removed_in_cd | 0 | +BT #4 OPTIONAL honor_roll (absent in CD); ranks[1] +BT #8 INT8 is_pass (absent in CD); ranks[1] +BT #9 FLOAT rank_score (absent in CD); ranks[1] +BT #10 UINT16 medal_left (absent in CD); ranks[1] +BT #11 INT32 head_on_frame (absent in CD); ranks[1] +BT #12 VARSTR profile_photo_url (absent in CD); ranks[1] +BT #13 VARINT linger_time_most (absent in CD) |
| S_FIGHT_MEDAL_RANKS_TEAM | S | fight2_pto | fields_removed_in_cd | 0 | +BT #6 OPTIONAL honor_roll (absent in CD); teams[1] +BT #6 INT8 is_pass (absent in CD); teams[1] +BT #7 FLOAT rank_score (absent in CD); teams[1] +BT #8 UINT16 medal_left (absent in CD); teams[1] +BT #9 VARINT linger_time_most (absent in CD); teams[1].players[5] +BT #8 INT8 is_pass (absent in CD); teams[1].players[5] +BT #9 FLOAT rank_score (absent in CD); teams[1].players[5] +BT #10 UINT16 medal_left (absent in CD); ... (+3 more) |
| S_FIGHT_MEDAL_TOP_RANK | S | fight_pto | fields_removed_in_cd | 0 | ranklist[1] +BT #5 UINT16 medal_bag_count (absent in CD) |
| S_FIGHT_NOTIFY_SHOW_EXTERIOR | S | fight_pto | type_changed | 2 | info[1] +CD #9 OPTIONAL multi_mount_info (absent in BT); info[1].appearance[6] +BT #4 OPTIONAL extra (absent in CD); info[1] ~#7 is_jinli: BT INT8 -> CD INT32 [WIRE]; info[1] ~#8 dance_id: BT INT32 -> CD VARSTR [WIRE] |
| S_FIGHT_OB_LIST | S | fight_pto | fields_removed_in_cd | 0 | ob_list[1] +BT #16 INT8 camp_id (absent in CD) |
| S_FIGHT_OVER | S | fight_pto | type_changed | 3 | +BT #64 ARRAY kill_pos (absent in CD); +BT #65 INT32 medal_count (absent in CD); +BT #68 INT8 has_best_show (absent in CD); appearance[33] +BT #4 OPTIONAL extra (absent in CD); ~#61 medal_commit: BT INT32 -> CD OPTIONAL [WIRE]; #61 medal_commit nested shape differs; ~#62 flag_medal_commit: BT INT8 -> CD INT32 [WIRE]; ~#63 medal_commit_info: BT ARRAY -> CD INT32 [WIRE]; ... (+1 more) |
| S_FIGHT_PLAYER_INIT | S | fight_pto | type_changed | 12 | move_info[2] +CD #27 FLOAT pet_pos_x (absent in BT); move_info[2] +CD #28 FLOAT pet_pos_y (absent in BT); move_info[2] +CD #29 FLOAT pet_pos_z (absent in BT); avatar_basic[3] +BT #11 INT32 live_state_ts (absent in CD); avatar_basic[3] +BT #67 UINT8 in_active_beehive (absent in CD); avatar_basic[3] +BT #68 UINT8 phx_in_active_beehive (absent in CD); avatar_basic[3] +BT #69 INT32 using_weapon_unit_id (absent in CD); avatar_basic[3] +BT #70 UINT16 signal (absent in CD); ... (+34 more) |
| S_FIGHT_PLAYER_NUM | S | fight_pto | fields_removed_in_cd | 0 | +BT #4 UINT8 alive_team_num (absent in CD) |
| S_FIGHT_PLAYER_UPDATE | S | fight_pto | type_changed | 5 | move_info[2] +CD #27 FLOAT pet_pos_x (absent in BT); move_info[2] +CD #28 FLOAT pet_pos_y (absent in BT); move_info[2] +CD #29 FLOAT pet_pos_z (absent in BT); avatar_basic[3] +BT #11 INT32 live_state_ts (absent in CD); avatar_basic[3] +BT #67 UINT8 in_active_beehive (absent in CD); avatar_basic[3] +BT #68 UINT8 phx_in_active_beehive (absent in CD); avatar_basic[3] +BT #69 INT32 using_weapon_unit_id (absent in CD); avatar_basic[3] +BT #70 UINT16 signal (absent in CD); ... (+14 more) |
| S_FIGHT_QUIT_REPLAY | S | fight_pto | fields_removed_in_cd | 0 | +BT #2 INT8 reenter_fight (absent in CD) |
| S_FIGHT_SCENE_ITEM_UPDATE | S | fight_pto | fields_added_in_cd | 0 | update[2] +CD #15 VARINT kill_count_unit_id (absent in BT); update[2] +CD #16 VARINT kill_count_camp_id (absent in BT); update[2] +CD #17 OPTIONAL ugc_option (absent in BT); update[2] +CD #18 INT32 custom_id (absent in BT); update[2].extra[8] +CD #6 INT8 oa_temp (absent in BT) |
| S_FIGHT_SYNC_MOUNT_PARA_POSITION | S | fight2_pto | mixed | 0 | info[1] +CD #7 INT8 position (absent in BT); info[1] +CD #8 ARRAY passenger_info (absent in BT); info[1] +CD #9 FLOAT mount_pos_x (absent in BT); info[1] +CD #10 FLOAT mount_pos_y (absent in BT); info[1] +CD #11 FLOAT mount_pos_z (absent in BT); info[1] +CD #12 FLOAT mount_move_dir (absent in BT); info[1] +CD #13 INT8 enable_apply_join (absent in BT); info[1] +CD #14 INT8 driver_leave (absent in BT); ... (+8 more) |
| S_FIGHT_TEAM_INFORM_RESULT | S | fight_pto | type_changed | 3 | member_result[6] +BT #50 INT32 medal_count (absent in CD); member_result[6] +BT #51 INT8 super_show_buff (absent in CD); member_result[6].appearance[22] +BT #4 OPTIONAL extra (absent in CD); member_result[6] ~#47 medal_commit: BT INT32 -> CD OPTIONAL [WIRE]; member_result[6] #47 medal_commit nested shape differs; member_result[6] ~#48 medal_commit_info: BT ARRAY -> CD INT32 [WIRE]; member_result[6] #48 medal_commit_info nested shape differs; member_result[6] ~#49 kill_pos: BT ARRAY -> CD INT32 [WIRE]; ... (+1 more) |
| S_FIGHT_TEAM_INIT | S | fight_pto | type_changed | 5 | team_info[2].member_info[3] +BT #25 UINT8 kill_count (absent in CD); team_info[2].member_info[3] ~#20 auto_para_type: BT INT8 -> CD OPTIONAL [WIRE]; team_info[2].member_info[3] #20 auto_para_type nested shape differs; team_info[2].member_info[3] ~#21 pair_para_info: BT OPTIONAL -> CD INT8 [WIRE]; team_info[2].member_info[3] #21 pair_para_info nested shape differs; team_info[2].member_info[3] ~#22 signal: BT UINT16 -> CD INT32 [WIRE]; team_info[2].member_info[3] ~#23 gender: BT INT8 -> CD INT32 [WIRE]; team_info[2].member_info[3] ~#24 has_mount_para: BT INT8 -> CD VARSTR [WIRE] |
| S_FIGHT_TEAM_MEMBER_JOIN | S | fight_pto | type_changed | 5 | member_info[4] +BT #25 UINT8 kill_count (absent in CD); member_info[4] ~#20 auto_para_type: BT INT8 -> CD OPTIONAL [WIRE]; member_info[4] #20 auto_para_type nested shape differs; member_info[4] ~#21 pair_para_info: BT OPTIONAL -> CD INT8 [WIRE]; member_info[4] #21 pair_para_info nested shape differs; member_info[4] ~#22 signal: BT UINT16 -> CD INT32 [WIRE]; member_info[4] ~#23 gender: BT INT8 -> CD INT32 [WIRE]; member_info[4] ~#24 has_mount_para: BT INT8 -> CD VARSTR [WIRE] |
| S_FIGHT_TEAM_MEMBER_UPDATE | S | fight_pto | type_changed | 5 | update_info[2] +BT #25 UINT8 kill_count (absent in CD); update_info[2] ~#20 auto_para_type: BT INT8 -> CD OPTIONAL [WIRE]; update_info[2] #20 auto_para_type nested shape differs; update_info[2] ~#21 pair_para_info: BT OPTIONAL -> CD INT8 [WIRE]; update_info[2] #21 pair_para_info nested shape differs; update_info[2] ~#22 signal: BT UINT16 -> CD INT32 [WIRE]; update_info[2] ~#23 gender: BT INT8 -> CD INT32 [WIRE]; update_info[2] ~#24 has_mount_para: BT INT8 -> CD VARSTR [WIRE] |
| S_FIGHT_THROWABLE_TRAP_INFO_UPDATE | S | fight2_pto | fields_added_in_cd | 0 | +CD #24 INT32 set_time (absent in BT); +CD #25 FLOAT set_time_micro_sec (absent in BT) |
| S_FIGHT_TRAINING_INFO | S | fight_pto | fields_removed_in_cd | 0 | info[3] +BT #7 UINT8 step (absent in CD); info[3] +BT #8 UINT8 submit_medal (absent in CD); info[3] +BT #9 UINT8 medal_cnt (absent in CD); info[3] +BT #10 UINT8 collect_medal (absent in CD) |
| S_FIGHT_TRAPBAG_INFO | S | fight_pto | fields_added_removed | 0 | +BT #2 ARRAY avatar_bag (absent in CD); +CD #6 OPTIONAL avatar_trap_bag (absent in BT) |
| S_FIGHT_UNRELIABLE_UPDATE | S | fight_pto | type_changed | 1 | +BT #3 VARINT pos_ts (absent in CD); +BT #4 FVEC3 pos (absent in CD); +BT #5 INT8 move_state (absent in CD); ~#2 sync_sn: BT VARINT -> CD OPTIONAL [WIRE]; #2 sync_sn nested shape differs |
| S_FIGHT_UPDATE_BAG_ITEM | S | fight_pto | type_changed | 1 | info[1] +CD #7 VARINT max_cd (absent in BT); info[1] #3 name: BT amount -> CD custom_id; info[1] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; info[1] #6 name: BT power -> CD left_cd |
| S_FIGHT_UPDATE_EQUIP | S | fight_pto | type_changed | 1 | info[2] ~#13 level: BT UINT8 -> CD INT32 [WIRE] |
| S_FIGHT_UPDATE_RELICS_CHEST | S | fight2_pto | fields_added_in_cd | 0 | +CD #8 VARINT kill_count_unit_id (absent in BT); +CD #9 VARINT kill_count_camp_id (absent in BT); +CD #10 FLOAT hp (absent in BT) |
| S_FIGHT_UPDATE_TMPBAG_ITEM | S | fight2_pto | type_changed | 1 | info[2] +CD #7 VARINT max_cd (absent in BT); info[2] #3 name: BT amount -> CD custom_id; info[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; info[2] #6 name: BT power -> CD left_cd |
| S_FIGHT_UPDATE_TRAP | S | fight_pto | fields_removed_in_cd | 0 | info[1].mirror[12].appearance[2] +BT #4 OPTIONAL extra (absent in CD) |
| S_FIGHT_UPDATE_TRAPBAG_ITEM | S | fight_pto | type_changed | 1 | info[2] +CD #7 VARINT max_cd (absent in BT); info[2] +CD #8 UINT8 slot (absent in BT); info[2] +CD #9 INT32 appearance (absent in BT); info[2] #3 name: BT amount -> CD custom_id; info[2] ~#4 durability: BT VARINT -> CD INT32 [WIRE]; info[2] #6 name: BT power -> CD left_cd |

### Shared messages with different (cmd,subcmd) (14)

- `C_FIGHT_CHANGE_UPGRADE_APPEARANCE`: BT 27,86 vs CD 27,62
- `C_FIGHT_SET_FLY_SPEED_RATE`: BT 27,84 vs CD 27,59
- `C_FIGHT_THROWABLE_TRAP_HIT`: BT 27,88 vs CD 204,3
- `C_FIGHT_USE_THROWABLE_TRAP`: BT 27,87 vs CD 204,2
- `C_FIGHT_VEHICLE_CREATE`: BT 27,65 vs CD 27,54
- `S_FIGHT_DUP_USED_SPACE`: BT 27,226 vs CD 27,190
- `S_FIGHT_ENTER_DISTURB_AUDIO_AREA`: BT 27,246 vs CD 204,110
- `S_FIGHT_QUIT_DISTURB_AUDIO_AREA`: BT 27,247 vs CD 204,111
- `S_FIGHT_SMALLMAP_REBORN_POINT`: BT 27,239 vs CD 27,242
- `S_FIGHT_SYNC_MOUNT_PARA_POSITION`: BT 27,234 vs CD 204,104
- `S_FIGHT_THROWABLE_TRAP_DELETE`: BT 27,245 vs CD 204,109
- `S_FIGHT_THROWABLE_TRAP_INFO_UPDATE`: BT 27,244 vs CD 204,108
- `S_FIGHT_UPDATE_UPGRADE_PROGRESS`: BT 27,242 vs CD 27,241
- `S_FIGHT_USE_THROWABLE_TRAP`: BT 27,243 vs CD 204,107

### BT-only messages in these modules (60)

- `C_FIGHT_ALTAR_DELIVERY` (C 27,54) 
- `C_FIGHT_BEST_SHOW_REPLAY` (C 27,60) 
- `C_FIGHT_CANCEL_ALTAR_DELIVERY` (C 27,55) 
- `C_FIGHT_CREATE_MODEL` (C 27,76) 
- `C_FIGHT_CSDDCK` (C 27,66) 
- `C_FIGHT_DAWN_STAR_QUIT` (C 27,64) 
- `C_FIGHT_DO_REPLAY` (C 27,61) 
- `C_FIGHT_GM_QUERY_GUN_PARAM` (C 27,79) 
- `C_FIGHT_GM_UPDATE_GUN_PARAM` (C 27,80) 
- `C_FIGHT_LIGHTEN_ALTAR` (C 27,73) 
- `C_FIGHT_OVER_FOR_QUIT` (C 27,69) 
- `C_FIGHT_PLAYER_ATTACK_BAIT_ROBOT` (C 27,56) 
- `C_FIGHT_REBORN` (C 27,62) 
- `C_FIGHT_SELECT_REBORN` (C 27,59) 
- `C_FIGHT_SET_USING_WEAPON` (C 27,63) 
- `C_FIGHT_SHOW_PET` (C 27,85) 
- `C_FIGHT_SKATE_DIST` (C 27,74) 
- `C_FIGHT_SKATE_FIRE_HIT` (C 27,77) 
- `C_FIGHT_SKATE_SKILL` (C 27,75) 
- `C_FIGHT_START_CLIMB` (C 27,81) 
- `C_FIGHT_STOP_CLIMB` (C 27,82) 
- `C_FIGHT_SUMMER_BUFF_HIT` (C 27,68) 
- `C_FIGHT_SUMMER_TREASURE` (C 27,67) 
- `C_FIGHT_SWITCH_CLIMB_STATE` (C 27,83) 
- `C_FIGHT_UPDATE_SKATE_STATE` (C 27,78) 
- `S_FIGHT_ADD_EQUIP` (S 27,208) 
- `S_FIGHT_ALTAR_LIGHT_UPDATE` (S 27,227) 
- `S_FIGHT_ALTAR_MEDAL_INTEREST` (S 27,192) 
- `S_FIGHT_ALTAR_UPDATE` (S 27,228) 
- `S_FIGHT_AOI_SUMMER_VEHICLE` (S 27,217) 
- `S_FIGHT_BEEHIVE_INFO` (S 27,196) 
- `S_FIGHT_CONFIRM_ALTAR_DELIVERY` (S 27,193) 
- `S_FIGHT_CSDDCK` (S 27,211) 
- `S_FIGHT_DAWN_STAR` (S 27,210) 
- `S_FIGHT_DEL_EQUIP` (S 27,207) 
- `S_FIGHT_DRAW_LINE_MAP` (S 27,200) 
- `S_FIGHT_FIRE_TRAJECTORY` (S 27,238) 
- `S_FIGHT_FLAME_UPDATE` (S 27,216) 
- `S_FIGHT_JINLI_NOTICE` (S 27,159) 
- `S_FIGHT_MEDAL_PREPARE_END` (S 27,191) 
- `S_FIGHT_MEDAL_SMALLMAP_TOP_PLAYER` (S 27,190) 
- `S_FIGHT_REBORN_GRID_INFO` (S 27,201) 
- `S_FIGHT_REPLAYLIST_INFO` (S 27,206) 
- `S_FIGHT_REPLAY_HEAD_INFO` (S 27,204) 
- `S_FIGHT_REPLAY_MSG_END` (S 27,203) 
- `S_FIGHT_REPLAY_STATE` (S 27,215) 
- `S_FIGHT_RESPON_GUN_PARAM` (S 27,235) 
- `S_FIGHT_RTA_AIRPLANE` (S 27,213) 
- `S_FIGHT_S4_ALTAR_INFO` (S 27,240) 
- `S_FIGHT_S4_ALTAR_NOTICE` (S 27,241) 
- `S_FIGHT_SIGNAL_COUNTDOWN` (S 27,209) 
- `S_FIGHT_SP_VEHICLE_JOIN_FIGHT` (S 27,220) 
- `S_FIGHT_START_REPLAY_MSG` (S 27,214) 
- `S_FIGHT_STATIC_MODEL_UPDATE` (S 27,229) 
- `S_FIGHT_SUMMER_BANDAGE` (S 27,219) 
- `S_FIGHT_SWITCH_BEEHIVE` (S 27,199) 
- `S_FIGHT_SYNC_MEDAL_PLAYER` (S 27,194) 
- `S_FIGHT_SYNC_REBORN_POS` (S 27,202) 
- `S_FIGHT_TEAM_ELIMINATE_NOTICE` (S 27,237) 
- `S_FIGHT_UPDATE_AIRDROP_TIP` (S 27,195) 

### CD-only messages in these modules (16)

- `C_FIGHT_JUMP_RESTART` (C 27,60) [was in CD 3.0.210]
- `C_FIGHT_SLOTBAG_SWAP_ITEM` (C 27,63) [was in CD 3.0.210]
- `C_FIGHT_SWITCH_USING_SENIOR_ITEM` (C 27,74) [was in CD 3.0.210]
- `C_FIGHT_SWITCH_USING_THROW_ITEM` (C 27,73) [was in CD 3.0.210]
- `C_FIGHT_USE_THROW_WEAPON` (C 27,61) [was in CD 3.0.210]
- `S_FIGHT_ADD_SLOTBAG_ITEM` (S 27,238) [was in CD 3.0.210]
- `S_FIGHT_AIRDROP_POS` (S 23,165) [was in CD 3.0.210]
- `S_FIGHT_ANNIVERSARY_TASK_INFO` (S 27,245) [was in CD 3.0.210]
- `S_FIGHT_CAKE_AIRDROP_OPEN_TIP` (S 27,246) [was in CD 3.0.210]
- `S_FIGHT_DEL_SLOTBAG_ITEM` (S 27,239) [was in CD 3.0.210]
- `S_FIGHT_LIGHT_CAKE_AIRDROP` (S 27,244) [was in CD 3.0.210]
- `S_FIGHT_MEDAL_DIE` (S 23,163) [was in CD 3.0.210]
- `S_FIGHT_SLOTBAG_INFO` (S 27,240) [was in CD 3.0.210]
- `S_FIGHT_SLOTBAG_SWAP_ITEM` (S 27,243) [was in CD 3.0.210]
- `S_FIGHT_TERRAIN_FORTUNAIRE` (S 27,159) [was in CD 3.0.210]
- `S_FIGHT_UPDATE_SLOTBAG_ITEM` (S 27,237) [was in CD 3.0.210]

## Login / game messages (login_pto, game_pto, game2_pto, game3_pto, game4_pto)

- shared names: 515, body differs: 62, id differs: 3, BT-only: 68, CD-only: 5

### Shared messages with body differences (62)

| name | dir | module | class | wire | changes |
|---|---|---|---|---|---|
| C_GAME_APPLY_FRIEND_TEAM | C | game_pto | type_changed | 1 | +BT #3 VARINT invite_src (absent in CD); ~#2 tag: BT INT32 -> CD INT8 [WIRE] |
| C_GAME_BREAK_ITEM | C | game3_pto | type_changed | 0 | #1 break_list nested shape differs |
| C_GAME_DEAL_APPLY_TEAM | C | game_pto | fields_removed_in_cd | 0 | +BT #4 INT32 tag (absent in CD) |
| C_GAME_DEAL_INVITE_MERGE_TEAM | C | game3_pto | fields_removed_in_cd | 0 | +BT #3 INT8 source (absent in CD) |
| C_GAME_DEAL_INVITE_TEAM | C | game_pto | fields_removed_in_cd | 0 | +BT #3 INT32 tag (absent in CD) |
| C_GAME_DELETE_PHOTOS | C | game2_pto | fields_removed_in_cd | 0 | +BT #2 VARSTR file_url (absent in CD) |
| C_GAME_GET_ALL_GRADING_INFO | C | game2_pto | fields_removed_in_cd | 0 | +BT #2 UINT8 game_mode (absent in CD) |
| C_GAME_GET_BREAKTHROUGH_REWARD | C | game4_pto | fields_removed_in_cd | 0 | +BT #2 VARINT game_mode (absent in CD) |
| C_GAME_GET_USER_MATCH_INFO | C | game2_pto | fields_removed_in_cd | 0 | +BT #4 UINT8 game_mode (absent in CD) |
| C_GAME_INVITE_FRIEND_TEAM | C | game_pto | fields_removed_in_cd | 0 | +BT #2 UINT8 game_mode (absent in CD); +BT #3 INT32 tag (absent in CD); +BT #4 VARINT invite_src (absent in CD) |
| C_GAME_LIGHTING_TASK_ADD_PROGRESS | C | game3_pto | type_changed | 1 | +CD #3 INT32 task_id (absent in BT); ~#1 region_id: BT INT32 -> CD INT8 [WIRE]; #2 name: BT task_id -> CD region_id |
| C_GAME_LIGHTING_TASK_LIGHTING_REGION | C | game3_pto | type_changed | 1 | +CD #2 INT32 region_id (absent in BT); ~#1 region_id: BT INT32 -> CD INT8 [WIRE] |
| C_GAME_MEDAL_SHOP_BUY_GOODS | C | game_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #3 INT32 item_id (absent in CD) |
| C_GAME_PASS_SHOP_BUY_GOODS | C | game2_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #3 INT32 item_id (absent in CD) |
| C_GAME_SHOP_BUY_BUNDLE | C | game3_pto | fields_removed_in_cd | 0 | +BT #3 INT32 item_id (absent in CD) |
| C_GAME_SHOP_BUY_GOODS | C | game_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #4 INT32 item_id (absent in CD); buy_list[1] +BT #5 INT32 shop_buy_num (absent in CD) |
| C_GAME_START_MATCH2 | C | game_pto | type_changed | 1 | match_queues[2] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| C_GAME_TEMPLATE_SHOP_BUY_GOODS | C | game2_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #3 INT32 item_id (absent in CD) |
| C_GAME_UPDATE_AVATAR_INFO | C | game_pto | type_changed | 8 | update[1] +BT #80 INT32 ft_medal (absent in CD); update[1] +BT #81 INT8 hall_show_pet (absent in CD); update[1] +BT #82 INT8 battle_show_pet (absent in CD); update[1] +BT #83 VARINT weekend_point (absent in CD); update[1] +BT #84 ARRAY weekend_reward (absent in CD); update[1].mode_infos[7] +BT #9 VARINT die_num (absent in CD); update[1].head_own_frames[35] +CD #3 INT8 is_new (absent in BT); update[1].selected_match_queues[70] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE]; ... (+10 more) |
| C_GAME_USER_CHANGE_MATCH_QUEUES | C | game3_pto | type_changed | 1 | match_queues[1] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| C_LOGIN_AUTH | C | login_pto | fields_removed_in_cd | 0 | +BT #12 VARSTR auth_platform (absent in CD) |
| C_LOGIN_CREATE | C | login_pto | type_changed | 1 | +BT #8 VARINT face_type (absent in CD); +BT #9 VARINT skin_color (absent in CD); +BT #10 VARINT hair_type (absent in CD); +BT #11 VARINT hair_color (absent in CD); +BT #12 INT8 use_random_name (absent in CD); +BT #13 VARSTR platform (absent in CD); +BT #14 VARSTR auth_platform (absent in CD); +BT #15 VARSTR select_mobile_pf (absent in CD); ... (+1 more) |
| C_LOGIN_ENTER | C | login_pto | fields_removed_in_cd | 0 | +BT #6 VARSTR platform (absent in CD); +BT #7 VARSTR auth_platform (absent in CD); +BT #8 UINT8 force_login (absent in CD); +BT #9 VARSTR select_mobile_pf (absent in CD) |
| C_LOGIN_JUMP_QUEUE | C | login_pto | fields_removed_in_cd | 0 | +BT #2 VARSTR origin_account (absent in CD) |
| S_GAME_APPLY_FRIEND_TEAM | S | game_pto | fields_removed_in_cd | 0 | +BT #14 INT32 tag (absent in CD); +BT #15 VARINT invite_src (absent in CD) |
| S_GAME_COMMON_REWARD | S | game_pto | fields_removed_in_cd | 0 | info[4] +BT #6 INT32 exchange_id (absent in CD); info[4] +BT #7 INT8 share_hint (absent in CD); info[4].buy_list[3] +BT #3 INT32 item_id (absent in CD) |
| S_GAME_GET_AVATAR_INFO | S | game_pto | type_changed | 8 | +BT #80 INT32 ft_medal (absent in CD); +BT #81 INT8 hall_show_pet (absent in CD); +BT #82 INT8 battle_show_pet (absent in CD); +BT #83 VARINT weekend_point (absent in CD); +BT #84 ARRAY weekend_reward (absent in CD); mode_infos[7] +BT #9 VARINT die_num (absent in CD); head_own_frames[35] +CD #3 INT8 is_new (absent in BT); selected_match_queues[70] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE]; ... (+10 more) |
| S_GAME_GET_PZ_MAIN_PAGE | S | game2_pto | fields_added_in_cd | 0 | +CD #21 INT32 equipped_pet_skin (absent in BT); +CD #22 VARSTR pet_name (absent in BT) |
| S_GAME_GET_RECENT_MATCH_INFO_DETAIL | S | game3_pto | type_changed | 1 | recently_match_info[1] ~#6 game_mode: BT INT8 -> CD VARINT [WIRE] |
| S_GAME_GET_USER_CLOTHES_INFO | S | game2_pto | fields_added_in_cd | 0 | +CD #7 ARRAY share_character (absent in BT) |
| S_GAME_GET_USER_GRADING_INFO | S | game2_pto | type_changed | 1 | +BT #6 VARINT breakthrough_reward_state (absent in CD); +BT #7 VARINT breakthrough_reward_game_mode (absent in CD); +BT #8 VARINT breakthrough_reward_mode_id (absent in CD); ~#4 game_mode: BT UINT8 -> CD VARINT [WIRE]; #5 name: BT breakthrough_reward_grading -> CD breakthrough_reward_state |
| S_GAME_GET_USER_INFO | S | game_pto | fields_removed_in_cd | 0 | mode_infos[6] +BT #9 VARINT die_num (absent in CD) |
| S_GAME_GET_USER_INFO_WITH_CLOSE_VALUE | S | game_pto | fields_removed_in_cd | 0 | mode_infos[6] +BT #9 VARINT die_num (absent in CD) |
| S_GAME_GET_USER_MATCH_DETAIL_INFO | S | game2_pto | type_changed | 1 | ~#5 game_mode: BT INT8 -> CD VARINT [WIRE] |
| S_GAME_GET_USER_MATCH_INFO | S | game2_pto | fields_removed_in_cd | 0 | +BT #9 UINT8 game_mode (absent in CD); mode_infos[2] +BT #26 INT32 max_medal_count (absent in CD); mode_infos[2] +BT #27 INT32 sum_medal_count (absent in CD); mode_infos[2] +BT #28 VARINT die_num (absent in CD) |
| S_GAME_GM_TOKEN | S | game_pto | fields_removed_in_cd | 0 | +BT #4 OPTIONAL extra (absent in CD) |
| S_GAME_HALL_TEAM_LIST | S | game_pto | type_changed | 1 | game_teams[1] ~#15 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_INFORM_RECONNECT_STATE | S | game_pto | fields_removed_in_cd | 0 | +BT #10 INT8 platform_conflict (absent in CD); +BT #11 INT8 confirm (absent in CD) |
| S_GAME_INVITE_FRIEND_TEAM | S | game_pto | fields_removed_in_cd | 0 | +BT #12 UINT8 game_mode (absent in CD); +BT #13 UINT32 tag (absent in CD); +BT #14 VARINT invite_src (absent in CD) |
| S_GAME_INVITE_MERGE_TEAM | S | game3_pto | fields_removed_in_cd | 0 | +BT #13 OPTIONAL extra (absent in CD) |
| S_GAME_LIGHTING_TASK_ADD_PROGRESS | S | game3_pto | fields_added_in_cd | 0 | +CD #7 INT8 group (absent in BT) |
| S_GAME_LIGHTING_TASK_INFO | S | game3_pto | fields_added_in_cd | 0 | +CD #3 INT8 group (absent in BT); regions[1] +CD #7 INT8 cp_reward_state (absent in BT); regions[1] +CD #8 INT8 reward_state (absent in BT) |
| S_GAME_LIGHTING_TASK_LIGHTING_REGION | S | game3_pto | fields_added_in_cd | 0 | +CD #2 INT8 group (absent in BT); regions[1] +CD #7 INT8 cp_reward_state (absent in BT); regions[1] +CD #8 INT8 reward_state (absent in BT) |
| S_GAME_LOVER520_INFO | S | game2_pto | fields_removed_in_cd | 0 | +BT #8 INT32 rewarded_box (absent in CD) |
| S_GAME_MATCH_SUCCESS | S | game_pto | type_changed | 1 | ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_MODE_MATCH_STATES | S | game2_pto | type_changed | 1 | states[1] +CD #4 UINT8 show_tip (absent in BT); states[1] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_RTL_FOLLOW_LIVE_LIST | S | game_pto | fields_removed_in_cd | 0 | result[2] +BT #17 INT8 spec_rec (absent in CD) |
| S_GAME_RTL_LIVE_LIST | S | game_pto | fields_removed_in_cd | 0 | result[5] +BT #17 INT8 spec_rec (absent in CD) |
| S_GAME_RTL_SEARCH_LIVE | S | game_pto | fields_removed_in_cd | 0 | result[1] +BT #17 INT8 spec_rec (absent in CD) |
| S_GAME_SHOP_BUY_GOODS | S | game_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #3 INT32 shop_buy_num (absent in CD) |
| S_GAME_SUGGEST_OB_LIST | S | game2_pto | type_changed | 1 | ob_list[2] +BT #20 INT32 kill_count (absent in CD); ob_list[2] +BT #21 ARRAY appearance (absent in CD); ob_list[2] +BT #22 INT32 left_players (absent in CD); ob_list[2] #7 name: BT rank -> CD left_players; ob_list[2] ~#11 game_mode: BT INT8 -> CD VARINT [WIRE] |
| S_GAME_SYNC_TEAM_INFO | S | game_pto | type_changed | 2 | users[7] +CD #23 INT32 verify_type (absent in BT); users[7] +CD #24 INT32 equipped_pet (absent in BT); users[7] +CD #25 INT32 equipped_pet_skin (absent in BT); users[7] +CD #26 INT8 hall_show_pet (absent in BT); users[7] +CD #27 VARSTR pet_name (absent in BT); users[7] ~#22 hall_show_pet: BT INT8 -> CD ARRAY [WIRE]; users[7] #22 hall_show_pet nested shape differs; match_queues[10] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_TEAM_MODE_MATCH_STATES | S | game2_pto | type_changed | 1 | states[1] ~#4 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_TEAM_SYNC_PROP_INFO | S | game_pto | type_changed | 1 | match_queues[10] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE] |
| S_GAME_TEMPLATE_SHOP_BUY_GOODS | S | game2_pto | fields_removed_in_cd | 0 | buy_list[1] +BT #3 INT32 item_id (absent in CD); buy_list[1] +BT #4 VARINT item_amount (absent in CD) |
| S_GAME_TERRAIN_JINLI_DIAMOND | S | game3_pto | fields_added_in_cd | 0 | +CD #3 VARINT verify_type (absent in BT) |
| S_GAME_UPDATE_AVATAR_INFO | S | game_pto | type_changed | 8 | update[1] +BT #80 INT32 ft_medal (absent in CD); update[1] +BT #81 INT8 hall_show_pet (absent in CD); update[1] +BT #82 INT8 battle_show_pet (absent in CD); update[1] +BT #83 VARINT weekend_point (absent in CD); update[1] +BT #84 ARRAY weekend_reward (absent in CD); update[1].mode_infos[7] +BT #9 VARINT die_num (absent in CD); update[1].head_own_frames[35] +CD #3 INT8 is_new (absent in BT); update[1].selected_match_queues[70] ~#1 game_mode: BT UINT8 -> CD VARINT [WIRE]; ... (+10 more) |
| S_GAME_UPDATE_TEAM_MEMBER_INFO | S | game_pto | type_changed | 1 | update[2] +CD #18 INT32 equipped_pet (absent in BT); update[2] +CD #19 INT32 equipped_pet_skin (absent in BT); update[2] +CD #20 INT8 hall_show_pet (absent in BT); update[2] +CD #21 VARSTR pet_name (absent in BT); update[2] ~#17 hall_show_pet: BT INT8 -> CD ARRAY [WIRE]; update[2] #17 hall_show_pet nested shape differs |
| S_GAME_UPDATE_USER_INFO | S | game_pto | fields_removed_in_cd | 0 | update[1].mode_infos[6] +BT #9 VARINT die_num (absent in CD) |
| S_GAME_USER_RECENTLY_MATCH_INFO | S | game2_pto | type_changed | 1 | recently_match_info[1] +BT #7 INT32 medal_cnt (absent in CD); recently_match_info[1] +BT #8 OPTIONAL extra (absent in CD); recently_match_info[1] ~#6 game_mode: BT INT8 -> CD VARINT [WIRE] |
| S_LOGIN_AUTH | S | login_pto | type_changed | 3 | +BT #11 ARRAY used_name (absent in CD); +BT #12 INT8 is_ntes_pc_auth (absent in CD); +BT #13 INT8 need_realname (absent in CD); +BT #14 VARSTR need_realname_reason (absent in CD); +BT #15 INT8 need_realname_v2 (absent in CD); +BT #16 VARSTR need_realname_reason_v2 (absent in CD); +BT #17 INT8 create_need_realname (absent in CD); zone_list[7] +BT #2 INT32 gate_hostid (absent in CD); ... (+6 more) |
| S_LOGIN_RES | S | login_pto | fields_removed_in_cd | 0 | +BT #6 OPTIONAL aas (absent in CD) |

### Shared messages with different (cmd,subcmd) (3)

- `C_GAME_ACTIVITY_SUM_GET_REWARD`: BT 29,27 vs CD 201,50
- `C_GAME_GET_BREAKTHROUGH_REWARD`: BT 29,26 vs CD 201,63
- `S_GAME_ACTIVITY_SUM_REWARD_STATUS`: BT 29,108 vs CD 201,140

### BT-only messages in these modules (68)

- `C_GAME_ACTIVE_MC_CDK` (C 29,6) 
- `C_GAME_ALLY_BIND` (C 28,99) 
- `C_GAME_BARGIN_BUY` (C 29,15) 
- `C_GAME_BARGIN_GET_REWARD` (C 29,12) 
- `C_GAME_BARGIN_GET_TOTAL_CUT` (C 29,13) 
- `C_GAME_BARGIN_SHARE` (C 29,14) 
- `C_GAME_CHANGE_FACE` (C 28,98) 
- `C_GAME_CHINA_EXCHANGE_ITEM` (C 29,10) 
- `C_GAME_DETECT_SIMULATOR_RESULT` (C 29,3) 
- `C_GAME_DOUYIN_VIDEO_SHARE_SUCCESS` (C 29,18) 
- `C_GAME_ENTER_SHOP_PAGE` (C 29,11) 
- `C_GAME_FETCH_VOTE_INFO` (C 29,1) 
- `C_GAME_FIGHT_AGAIN` (C 29,9) 
- `C_GAME_FRIEND_TEAM_FIGHT_REWARD` (C 28,96) 
- `C_GAME_FRIEND_TEAM_FIGHT_SCORE` (C 28,97) 
- `C_GAME_FT_MEDAL_SHOP_BUY_GOODS` (C 29,20) 
- `C_GAME_GAIN_DOUYING_SHARE_REWARD` (C 29,17) 
- `C_GAME_GET_BARGIN_SPECIAL` (C 29,16) 
- `C_GAME_GET_CC_ROOM_INFO` (C 29,2) 
- `C_GAME_GET_TIMED_LOGIN_SIGN_IN_REWARD` (C 29,8) 
- `C_GAME_HALL_SHOW_PET` (C 29,23) 
- `C_GAME_IS_CC_LIVE_ONLINE` (C 28,75) 
- `C_GAME_NOTIFY_CONTROLLER` (C 29,7) 
- `C_GAME_PLAY_PET_DANCE` (C 29,24) 
- `C_GAME_RECEIVE_WEEKEND_REWARD` (C 29,25) 
- `C_GAME_REENTER_OR_QUIT_FIGHT` (C 28,94) 
- `C_GAME_SELECT_CAMP_SUMMER` (C 29,5) 
- `C_GAME_SET_NGPUSH_OFFLINE_PRIVATE_CHAT` (C 29,4) 
- `C_GAME_SHOP_BUY_GOODS_VIP` (C 29,19) 
- `C_GAME_SHOP_BUY_SUMMER_SOLD_GOODS` (C 29,21) 
- `C_GAME_TEMPLATE_TASK_SELECT` (C 29,22) 
- `C_GAME_VOTE` (C 28,95) 
- `C_LOGIN_ENTER_CREATE_ROLE` (C 1,9) 
- `C_LOGIN_REALNAME_AUTH` (C 1,12) 
- `C_LOGIN_SIMPLE_AUTH` (C 1,10) 
- `S_GAME_AAS_NOTICE` (S 28,170) 
- `S_GAME_ALLY_INFO` (S 28,165) 
- `S_GAME_AUTO_SELECT_TEAM_MODE_TIP` (S 26,186) 
- `S_GAME_BARGIN_SPECIAL_TASK` (S 29,104) 
- `S_GAME_BARGIN_TOTAL_CUT` (S 29,103) 
- `S_GAME_BENIFIT_RETURN` (S 28,152) 
- `S_GAME_CC_LIVE_ONLINE` (S 28,149) 
- `S_GAME_CC_ROOM_INFO` (S 29,101) 
- `S_GAME_CHARGE_SUCC` (S 28,158) 
- `S_GAME_DOUBLE_FIRST_PAY_INFO` (S 26,187) 
- `S_GAME_DOUYIN_SHARE_ACTIVITY_INFO` (S 29,105) 
- `S_GAME_FRIEND_TEAM_FIGHT_INFO` (S 28,164) 
- `S_GAME_FT_MEDAL_SHOP_BUY_GOODS` (S 28,173) 
- `S_GAME_GET_LIVE_URL` (S 28,153) 
- `S_GAME_GIVE_ITEM_FREE_INFO` (S 28,157) 
- `S_GAME_PLAY_PET_DANCE` (S 29,107) 
- `S_GAME_RANDOM_TASK` (S 28,169) 
- `S_GAME_REAL_DEL_FILE` (S 28,166) 
- `S_GAME_RTL_FOLLOW_LIVE` (S 28,160) 
- `S_GAME_SET_BUTTON_HIGHLIGHT` (S 28,155) 
- `S_GAME_SHARE_URL` (S 28,159) 
- `S_GAME_SHOP_BUY_CHINA_BOX` (S 28,151) 
- `S_GAME_SHOP_BUY_RARE_SMEDAL` (S 28,156) 
- `S_GAME_SINGLE_PASS_REWARD` (S 29,106) 
- `S_GAME_TIMED_LOGIN_SIGN_IN_INFO` (S 29,102) 
- `S_GAME_USER_CAMP_SUMMER` (S 28,168) 
- `S_GAME_US_RECOMMEND` (S 28,167) 
- `S_GAME_VIP_DISCOUNT_ITEMS` (S 28,171) 
- `S_GAME_VIP_SHOP_BUY_GOODS` (S 28,172) 
- `S_GAME_VOTE_INFO` (S 28,162) 
- `S_GAME_VOTE_RESP` (S 28,163) 
- `S_GAME_ZONGZI_INFO` (S 28,161) 
- `S_LOGIN_SIMPLE_AUTH` (S 1,113) 

### CD-only messages in these modules (5)

- `C_GAME_GET_PASS_SECRET_REWARD` (C 28,94) [new in 3.0.271.0]
- `C_LOGIN_INNER_GET_GATE_CONF` (C 1,9) [was in CD 3.0.210]
- `S_GAME_ANNIV_TASK_REWARD_NOTICE` (S 28,155) [was in CD 3.0.210]
- `S_GAME_PASS_SECRET_INFO` (S 28,156) [new in 3.0.271.0]
- `S_LOGIN_INNER_GATE_CONF` (S 1,113) [was in CD 3.0.210]

