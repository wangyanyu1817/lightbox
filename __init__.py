#coding:utf-8
# try is off
import struct
import json
from .config import *
from wiringpi import *
from threading import Thread, Event
from .tcp_bus import tcp_client
# from pyb import UART, Pin, delay, LED
# from sn74 import Sn74
from log import *
print = logger.info

# 自动门输入输出有效电平是低电平
led_map = [
    # 数据池索引        标号        描述      实例 状态
    [0,             3,    'led1',      None,  0],
    [1,            1,    'led2',      None,  0],
    [2,         11,    'led3',      None,  0],
    [3,           9,    'led4',      None,  0],
    [4,             12,    'led5',      None,  0],
    [5,            14,    'led6',      None,  0],
    [6,           17,    'led7',      None,  0],  # a
    [7,         19,   'led8',      None,  0],  # b # 复位占用
]
key_map = [
    # 数据池索引        标号        描述      实例 状态
    [ 0,             4,    'key1',      None,  0],
    [ 1,            2,    'key2',      None,  0],
    [ 2,         10,    'key3',      None,  0],
    [ 3,           8,    'key4',      None,  0],
    [ 4,            13,    'led5',      None,  0],
    [ 5,            15,    'led6',      None,  0],
    [ 6,           16,    'led7',      None,  0],  # a
    [ 7,         18,   'led8',      None,  0],  # b # 复位占用
]

comm_map = [
    # [2, 115200, '有线485', None, []],
    [3, 115200, 'WIFI', None, []],
    # [4, 115200, '串口屏幕', None, []],
]

button_cnt = 8 # 实际有几个按键
# KEY 到位信号
def key_init(datapool, key_map):
    for key in key_map:
        pinMode(key[1], INPUT)
    #     keys[3] = Pin(keys[1], Pin.IN, Pin.PULL_UP) 
    # sn_key_map[1] = Sn74(sn_key_map[0][0][0], sn_key_map[0]
    #                      [1][0], sn_key_map[0][2][0])
    # s = sn_key_map[1].read()
    # datapool['address'] = s & 0x7F
    # print('address is ', datapool['address'])
    # # 信号输出模式由拨码最高位判断，True是脉冲输出信号， False是连续输出信号
    # if s & 0x80:
    #     datapool['pulse_enable'] = True
    #     print("signal mode: pulse")
    # else:
    #     datapool['pulse_enable'] = False
    #     print("signal mode: continue")
  
# 到位信号采集
def key_handle(datapool, key_map):
    '''key fresh to datapool'''
    i = 0
    for key in key_map:
        datapool['last_key'][key[0]] = datapool['key'][key[0]]
        datapool['key'][key[0]] = digitalRead(key[1]) if i < button_cnt else 0
        #datapool['key'][0] = led_stat.enable # 模拟开门到位信号
        #datapool['key'][2] = led_stat.enable # 模拟关门到位信号
        #到位信号使能，输出信号复位
        if datapool['key'][key[0]] == key_stat.enable and datapool['led'][led_map[i][0]] == led_stat.enable:
            datapool['state'][led_map[i][0]] = led_stat.disable
        i += 1

def key_readall(key_map):
    m = map(lambda key: digitalRead(key[1]), key_map)
    # # print("read key: ", list(m))

# LED 控制信号
def led_init(led_map):
    l = list(map(lambda led: pinMode(led[1], OUTPUT), led_map))

def led_handle(datapool, led_map):
    for leds in led_map:
        # 根据gpio是否使能，控制gpio的电平
        if datapool['state'][leds[0]] == led_stat.enable:
            digitalWrite(leds[1], HIGH)
        elif datapool['state'][leds[0]] == led_stat.disable:
            digitalWrite(leds[1], LOW)
        # 返回gpio实际状态 True 对应 High
        if digitalRead(leds[1]):
            datapool['led'][leds[0]] = 0
        else:
            datapool['led'][leds[0]] = 1

box_dir_down_head = 0x1F
box_dir_down_length = 0x05

box_dir_up_head = 0x0C
box_dir_up_length = 0x09
class COMMAND:
    state= 0xF2 
    light= 0xF2
    dark= 0xEE # 灭灯请求和灭灯应答功能码
    reset= 0xE0

class LightCtrl(Thread):
    def __init__(self, addr, ip, port):
        print("Lightbox __init__")
        Thread.__init__(self)
        self.datapool = datapool
        self.ticks = self.datapool['feq']
        self.max_tick = self.datapool['feq']

        self.datapool['server_ip'] = ip
        self.datapool['server_port'] = port
        self.datapool['address'] = addr

        socket = tcp_client(ip, port)
        socket.register_dev(self)
        socket.start()

        self.com = socket

    def handle(self, datapool):
        '''uart report'''
        # 接收
        # self.recv(datapool)                
        if self.ticks != 0:
            self.ticks = self.ticks - 1
            return
        self.ticks = self.max_tick
        data = LightCtrl.protocol_producer(datapool['address'], COMMAND.state, self.box_state(), self.key_state())
        print("send {}".format( [hex(i) for i in data]))
        #print(datapool)
        #datapool['state'][0] = led_stat.enable # 模拟开门信号
        #datapool['state'][2] = led_stat.enable # 模拟关门信号
        self.com[3].send_msg(data)

    def protocol_producer(address, cmd, value2, value3):
        assert  cmd in [COMMAND.state, COMMAND.dark]
        result = 0x01 if cmd == COMMAND.dark else 0x00
        # data = list(raw_data)
        data = [
            box_dir_up_head,
            box_dir_up_length,
            address,
            cmd,
            result, # Result
            0x00,
            value2,
            0x00,
            0x00,
            0x00,
            0x00,
        ]
        for i in data[1:-1]:
            data[-1] ^= i
        raw_data = bytes(data)
        return raw_data 

    def box_state(self):
        data = 0
        for i in range(button_cnt):
            data = data | (0x01 << i) if datapool['led'][i] == led_stat.enable else data
        # print('led', bin(data), datapool['led'], led_stat.enable)
        return data
#         return 0

    def key_state(self):
        """返回按键状态"""
        data = 0
        for i in range(button_cnt):
            # data = data | (0x01 << i) if datapool['state'][i] != led_stat.dark else data
            data = data | (0x01 << i) if datapool['key'][i] == key_stat.enable else data # key 使能置一
       # print('key', bin(data), datapool['key'])
        return data

    def ack(self, indexs):
        """indexs 需要应答的灯的索引或者索引列表"""
        data = 0
        if type(indexs) == list:
            pass
        elif type(indexs) == int:
            data |= (1 << indexs)
        else:
            print("args check failed {}".format(indexs))
        return data

    def recv_handle(self, data):
        # data = self.com[3].read(box_dir_down_length + 2)
        print("recv {}".format( [hex(i) for i in data]))
        if data[0] != box_dir_down_head or data[1] != box_dir_down_length:
            print("wifi recv failed head {}".format( [hex(i) for i in data]))
            return
        if len(data) != box_dir_down_length + 2:
            print("wifi recv failed len {}".format( [hex(i) for i in data]))
            return
        if data[2] != datapool['address']:
            print("wifi recv failed address {}".format( [hex(i) for i in data]))
            return
        xor = 0
        for i in data[1:-1]:
            xor ^= i
        if data[-1] != xor:
            print("wifi recv failed xor {}".format( [hex(i) for i in data]))
            return
        for i in range(button_cnt):
            if data[5] & (0x01 << i):
                datapool['state'][led_map[i][0]] = led_stat.enable
            else:
                datapool['state'][led_map[i][0]] = led_stat.disable
    def run(self):
        max_ticks, ticks = 10, 10
        run_interval = 10
        run_tmp = 30

        wiringPiSetup()
        key_init(datapool, key_map)
        led_init(led_map)

        while True:
            try:
                delay(5)
                if run_tmp >= run_interval:
                    run_tmp = 0
                else:
                    run_tmp += 1              
                if ticks != 0:
                    ticks = ticks - 1
                    continue
                ticks = max_ticks
                # for i in range(button_cnt):
                #     datapool['last_state'][i] = datapool['state'][i]
                key_handle(datapool, key_map)
                led_handle(datapool, led_map)
                self.handle(datapool)
                
    #             print(datapool)
                
            except Exception as e:
                print("callbox handler error {}".format( e))

if __name__ == "__main__":

    light = LightCtrl(addr = 1, ip = "127.0.0.1", port = 11300)
    light.start()

    while True:
        delay(100)
