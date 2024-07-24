#coding:utf-8
class key_stat:
    enable = 0
    disable = 1
class led_stat:
    dark = 0
    enable = 0 # 1 是高电平 0是低电平
    disable = 1
    light = 1
    twink = 2
    fast_twink = 3
    unknown = 4
button_cnt = 8
datapool = {
    'address': 0,
    'server_ip': "127.0.0.1",
    'server_port': 0,
    'feq': 20,

    'pulse_enable':0,
    'address':0,
    # 'key_cnt': [0] * button_cnt, # 长短按
    # 'last_key': [0] * button_cnt, # 翻转按
    'key': [0] * button_cnt,
    'led': [0] * button_cnt,
    # 'last_state': [led_stat.dark] * button_cnt,
    'state': [led_stat.dark] * button_cnt,
    # 'fast_twink_cnt': 0,
    # 'fast_twink_max': 5,
}
