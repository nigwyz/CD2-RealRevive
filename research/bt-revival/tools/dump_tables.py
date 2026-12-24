# -*- coding: utf-8 -*-
"""Dump full contents of small tables / samples of large ones for the report."""
import json, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE = r'C:\BT Revival\serveur\data\tables'
DATA = r'C:\BT Revival\serveur\data'

def load(name, folder=BASE):
    with open(os.path.join(folder, name), encoding='utf-8') as f:
        return json.load(f)

def full(name):
    d = load(name + '.json')
    print('=' * 20, name, len(d), '=' * 20)
    print(json.dumps(d, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    for n in ['ca_info_battle_battle', 'ca_info_drama', 'ca_info_scene',
              'ca_info_close_combat', 'ca_info_show_kill_dist',
              'ca_info_small_img_for_gun', 'ca_info_structure_level',
              'ca_info_temperature_const', 'ca_info_buff']:
        full(n)
