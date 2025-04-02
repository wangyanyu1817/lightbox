#coding:utf-8
import asyncio
import socket
import threading
import time
import traceback
from enum import Enum
from types import MethodType
from socketserver import BaseRequestHandler, TCPServer
import socketserver
from asyncio.tasks import sleep
from log import *

print = logger.info

# 2021年9月11日 16点57分 加人mqtt 以及线程退出 未测试
# 2021年9月15日 09点26分 加入接收超时设置 未测试
# 2021年9月16日 16点47分 测试mqtt，发送缓冲机制，完成
# 2021年10月7日 09点24分 在试验车上测试发送缓冲机制
# 2021年10月13日 16点47分 增加initpoweron 控制canet模块
# 2021年10月13日 16点48分 增加报警表
# 2021年10月15日 08点58分 测试分支，创建move-alarm并合并
# 1 2 3 456 789

# print=logger.debug
class ClientSession(threading.Thread):
    async def get(self, host, port):
        reader, writeer = await asyncio.open_connection(
            host, port, loop=self._loop
        )
        pass


class tcp_stat(Enum):
    init = 0
    connect = 1
    dis_connect = 2
    lost = 2
    close = 3


class EchoHandler(BaseRequestHandler):
    clients = {}
    lock = threading.Lock()
    cb = [None]

    def setup(self):
        self.event = threading.Event()
        with self.lock:
            self.clients[self.client_address] = self.request
        return super().setup()

    def recv_handle(self):

        pass

    def handle(self):
        print('Got connection from', self.client_address)
        while not self.event.is_set():
            try:
                msg = self.request.recv(8192)
            except Exception as e:
                print("{0}".format(e))
                continue
            if not msg:
                with self.lock:
                    self.clients.pop(self.client_address)
                    self.request.close()
                break
            if self.cb[0] != None:
                msg = self.cb[0](msg)
                self.request.sendall(msg)
            expc = []  # 记录sock出错时对应的clients
            with self.lock:
                for c, sk in self.clients.items():
                    try:
                        pass
                    except:
                        expc.append(c)
                for c in expc:
                    self.clients.pop(c)
        pass

    def finish(self):
        self.event.set()
        with self.lock:
            if self.client_address in self.clients:
                self.clients.pop(self.client_address)
        return super().finish()


class tcp_client(threading.Thread):
    def __init__(self, ip, port):
        threading.Thread.__init__(self, daemon=True)
        print("tcp client init\n")
        self.dev = None
        self.recv_handle = None
        self.stat = tcp_stat.init
        # self.start()
        self.creat_sock()
        self.open(ip, port)

    def open(self, host, port):
        self.host, self.port = host, port
        # self.port = port

        self.stat = tcp_stat.dis_connect
        if getattr(self.sock, '_closed') == True:
            self.creat_sock()

    def creat_sock(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        except Exception as e:
            print('creat socket failed error:{}'.format(str(e)))
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        pass

    def is_conn(self):
        return True if self.stat == tcp_stat.connect else False
        pass

    def doConnect(self):
        if self.stat in [tcp_stat.connect, tcp_stat.init]:
            return self.stat
        while True:
            print("tcp client do connect\n")
            try:
                self.sock.close()
                self.creat_sock()
                # 连接超时时间
                socket.setdefaulttimeout(5)
                self.sock.connect((self.host, self.port))
                # 接收超时时间
                self.sock.settimeout(5)
                print('client start connect to host/port:{}/{}\n'.format(self.host, self.port))
                return tcp_stat.connect
            except Exception as e:
                print('do connect to {}:{}error:{}\n'.format(self.host, self.port, str(e)))
            time.sleep(1)

    def run(self):
        print("tcp thread start\n")
        self.stat = self.doConnect()
        while True:
            if self.stat == tcp_stat.close:
                time.sleep(0.1)
                continue
            if self.stat == tcp_stat.init:
                time.sleep(0.2)
                continue
            if self.stat != tcp_stat.connect:
                print("wait connect to {}:{}".format(self.host, self.port))
                self.stat = self.doConnect()
                time.sleep(1)
                continue
            try:
                self.recv_msg()
            except Exception as e:
                print('recv failed err:{} host/port:{}/{}'.format(str(e), self.host, self.port))
                self.stat = tcp_stat.dis_connect
        print("tcp send thread exit")
        pass

    def recv_msg(self):
        try:
            data = self.sock.recv(10240)
        except socket.timeout:
            return

        if data == b'':
            return
        try:
            if self.dev is not None:
                self.dev.recv_handle(data)
            if self.recv_handle is not None:
                self.recv_handle(data)
        except Exception as e:
            print('recv handle failed. err:{} host/port:{}/{}'.format(str(e), self.host, self.port))
        pass

    def register_recv(self, recv):
        self.recv_handle = MethodType(recv, self)

    def register_dev(self, dev):
        self.dev = dev

    def send_msg(self, msg):
        try:
            if self.is_conn() == True:
                self.sock.sendall(msg)
            else:
                print("tcp not connect\n")
        except Exception as e:
            print('send_msg faile err:{}'.format(e))
            self.stat = tcp_stat.dis_connect

    def close(self):
        try:
            self.sock.close()
        except Exception as e:
            print('close faile err:{}'.format(e))
        self.stat = tcp_stat.close
        return tcp_stat.close
        pass

    pass


class tcp_server(socketserver.ThreadingTCPServer):
    '''
    继承与python标准库中得多线程tcp服务器，需要注册回调函数， self.clients[] 中保存所有得连接
    '''
    allow_reuse_address = True

    def __init__(self, argname, local_host, local_port):
        threading.Thread.__init__(self, name=argname)
        print("Bus start", argname, local_host, local_port)
        self.name = argname
        allow_reuse_address = True
        super().__init__((local_host, local_port), EchoHandler)
        self.daemon_threads = True  # 设置所有创建的线程都为Daemo线程
        self.sthread = threading.Thread(target=self.serve_forever, name=self.name + " server", daemon=True)
        self.sthread.start()
        pass

    def open(self):
        pass

    def send_msg(self, msg):
        self.RequestHandlerClass.request.sendall(msg)

    def register_recv(self, recv):
        self.RequestHandlerClass.cb[0] = recv

    def close(self):
        pass
