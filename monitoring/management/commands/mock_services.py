"""
Pure-Python TCP listeners that respond with protocol-correct bytes so the demo
sensors (Redis, Memcached, MySQL/Mongo/RDP/VNC/MQTT) report up against localhost.

NOT a real implementation of any of these protocols — just enough to make the
NetMonitor checks succeed for showcase purposes.

Usage: python manage.py mock_services
"""
import socket
import threading
import time

from django.core.management.base import BaseCommand


# ----- Protocol responders -----

def redis_handler(conn):
    """Reply '+PONG\\r\\n' to RESP PING (and benign reply to anything else)."""
    try:
        data = conn.recv(256)
        if b'PING' in data.upper():
            conn.sendall(b'+PONG\r\n')
        else:
            conn.sendall(b'+OK\r\n')
    except Exception:
        pass


def memcached_handler(conn):
    """Reply with a fake STATS payload terminated by END."""
    try:
        data = conn.recv(256)
        if b'stats' in data.lower():
            conn.sendall(
                b'STAT pid 12345\r\n'
                b'STAT uptime 1\r\n'
                b'STAT version 1.6.0-mock\r\n'
                b'STAT curr_connections 1\r\n'
                b'END\r\n'
            )
        else:
            conn.sendall(b'END\r\n')
    except Exception:
        pass


def mysql_handler(conn):
    """Send a minimal MySQL handshake packet so anyone TCP-connecting sees real bytes."""
    try:
        # Packet length=74, seq=0; protocol=10; server version 8.0.30; thread id 1; salt; capabilities; etc.
        payload = (
            b'\x4a\x00\x00\x00'                     # length + seq
            b'\x0a'                                   # protocol version 10
            b'8.0.30-mock\x00'                        # server version
            b'\x01\x00\x00\x00'                      # connection id
            b'salt12345678\x00'                      # auth-plugin-data part 1
            b'\xff\xff'                              # capabilities low
            b'\x21'                                   # charset
            b'\x02\x00'                              # status
            b'\xff\x81'                              # capabilities high
            b'\x15'                                   # auth-plugin-data length
            b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'  # reserved
            b'morepartsalt\x00'                      # auth-plugin-data part 2
            b'mysql_native_password\x00'              # plugin name
        )
        conn.sendall(payload)
    except Exception:
        pass


def passive_handler(conn):
    """Just keep the socket open briefly to confirm TCP accept happened."""
    try:
        conn.settimeout(0.2)
        conn.recv(64)
    except Exception:
        pass


# ----- Listener -----

def serve(port, handler, label, stop_event):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(('127.0.0.1', port))
    except OSError as e:
        print(f'  [skip] :{port} {label} — {e}')
        return
    sock.listen(8)
    sock.settimeout(0.5)
    print(f'  [ok]   :{port:<6}  {label}')
    while not stop_event.is_set():
        try:
            conn, _ = sock.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        try:
            handler(conn)
        finally:
            try: conn.close()
            except Exception: pass
    sock.close()


SERVICES = [
    (3306,  mysql_handler,    'MySQL'),
    (6379,  redis_handler,    'Redis'),
    (11211, memcached_handler,'Memcached'),
    (27017, passive_handler,  'MongoDB (TCP-only)'),
    (3389,  passive_handler,  'RDP (TCP-only)'),
    (5900,  passive_handler,  'VNC (TCP-only)'),
    (1883,  passive_handler,  'MQTT (TCP-only)'),
]


class Command(BaseCommand):
    help = 'Run mock TCP listeners on standard service ports for sensor demos.'

    def handle(self, *args, **kwargs):
        stop_event = threading.Event()
        threads = []
        self.stdout.write('Starting mock services on 127.0.0.1:')
        for port, handler, label in SERVICES:
            t = threading.Thread(target=serve, args=(port, handler, label, stop_event), daemon=True)
            t.start()
            threads.append(t)

        self.stdout.write(self.style.SUCCESS('\nMock services running. Ctrl+C to stop.'))
        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            self.stdout.write('\nStopping...')
            stop_event.set()
            for t in threads:
                t.join(timeout=2)
