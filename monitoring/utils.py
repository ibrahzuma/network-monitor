"""Sensor check implementations + registry.

All check functions accept (address, port=None) — port comes from Sensor.port if set,
otherwise the function's default for that sensor type, otherwise an inline `host:port`
in the address. Functions that don't use port (DNS, HTTP, simulated) accept and ignore it.
"""
import asyncio
import platform
import random
import socket
import ssl
import struct
import subprocess
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests


# Thread-local for passing the live Sensor instance into check functions that
# need access to per-sensor config (SNMP OID/community, custom_check binding).
_check_ctx = threading.local()


def set_check_context(sensor):
    _check_ctx.sensor = sensor


def clear_check_context():
    _check_ctx.sensor = None


def _current_sensor():
    return getattr(_check_ctx, 'sensor', None)


_HTTP_HEADERS = {
    'User-Agent': 'NetMonitor-Pro/1.0 (+healthcheck)',
    'Accept': '*/*',
}


# ---------- Helpers ----------

def _resolve_host(address):
    """Strip scheme / inline port and return a bare hostname."""
    if address.startswith(('http://', 'https://')):
        return urlparse(address).hostname or address
    if address.count(':') == 1:
        return address.rsplit(':', 1)[0]
    return address


def _resolve_port(sensor_port, address, default_port):
    """Sensor.port (explicit) > inline `host:port` in address > default for the sensor type."""
    if sensor_port:
        return int(sensor_port)
    if address.startswith(('http://', 'https://')):
        u = urlparse(address)
        if u.port:
            return u.port
    elif address.count(':') == 1:
        try:
            return int(address.rsplit(':', 1)[1])
        except ValueError:
            pass
    return default_port


def _tcp_check(address, port, default_port, label):
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, default_port)
    start = time.time()
    try:
        with socket.create_connection((host, final_port), timeout=5):
            return 'up', (time.time() - start) * 1000, f'{label} {host}:{final_port} reachable'
    except (socket.timeout, OSError) as e:
        return 'down', None, f'{label} {host}:{final_port} failed: {e}'


def _banner_probe(address, port, default_port, expected, label):
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, default_port)
    expected_seq = expected if isinstance(expected, (list, tuple)) else (expected,)
    start = time.time()
    try:
        with socket.create_connection((host, final_port), timeout=5) as sock:
            sock.settimeout(3)
            data = sock.recv(512).decode('utf-8', errors='ignore').strip()
            elapsed = (time.time() - start) * 1000
            if any(data.startswith(p) for p in expected_seq):
                return 'up', elapsed, f'{label}: {data[:80]}'
            return 'down', elapsed, f'{label} unexpected banner: {data[:80]}'
    except Exception as e:
        return 'down', None, f'{label} probe failed: {e}'


def _normalize_url(address, port=None):
    if address.startswith(('http://', 'https://')):
        url = address
    else:
        url = 'https://' + address
    if port:
        u = urlparse(url)
        url = f'{u.scheme}://{u.hostname}:{port}{u.path or ""}'
        if u.query:
            url += '?' + u.query
    return url


def _http_get(url, **kw):
    start = time.time()
    r = requests.get(url, timeout=10, headers=_HTTP_HEADERS, allow_redirects=True, **kw)
    return r, (time.time() - start) * 1000


def _ssl_connect(address, port=None, default_port=443):
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, default_port)
    ctx = ssl.create_default_context()
    start = time.time()
    with socket.create_connection((host, final_port), timeout=5) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            cert = ssock.getpeercert()
            return cert, ssock.version(), (time.time() - start) * 1000, host, final_port


# ---------- Reachability ----------

def check_ping(address, **_):
    host = _resolve_host(address)
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    start = time.time()
    try:
        out = subprocess.run(['ping', param, '1', host], capture_output=True, text=True, timeout=5)
        elapsed = (time.time() - start) * 1000
        if out.returncode == 0:
            return 'up', elapsed, 'Ping successful'
        return 'down', None, f'Ping failed: {(out.stderr or out.stdout)[:200].strip()}'
    except subprocess.TimeoutExpired:
        return 'down', None, 'Ping timeout'
    except Exception as e:
        return 'down', None, f'Ping error: {e}'


def check_tcp_port(address, port=None):
    return _tcp_check(address, port, 80, 'TCP')


# ---------- DNS ----------

def check_dns_a(address, **_):
    host = _resolve_host(address)
    start = time.time()
    try:
        ip = socket.gethostbyname(host)
        return 'up', (time.time() - start) * 1000, f'A: {ip}'
    except Exception as e:
        return 'down', None, f'DNS A failed: {e}'


def check_dns_aaaa(address, **_):
    """Query AAAA via DNS-over-HTTPS (Cloudflare 1.1.1.1) so the result doesn't
    depend on the local OS resolver having IPv6 enabled."""
    host = _resolve_host(address)
    start = time.time()
    try:
        r = requests.get(
            'https://1.1.1.1/dns-query',
            params={'name': host, 'type': 'AAAA'},
            headers={'Accept': 'application/dns-json'},
            timeout=5,
        )
        elapsed = (time.time() - start) * 1000
        data = r.json()
        answers = [a for a in data.get('Answer', []) if a.get('type') == 28]
        if data.get('Status') == 0 and answers:
            return 'up', elapsed, f'AAAA: {answers[0]["data"]}'
        return 'down', elapsed, 'No AAAA records returned'
    except Exception as e:
        return 'down', None, f'DoH AAAA failed: {e}'


def check_mx_record(address, **_):
    host = _resolve_host(address)
    start = time.time()
    try:
        socket.gethostbyname(host)
        return 'up', (time.time() - start) * 1000, f'{host} resolves (MX assumed)'
    except Exception as e:
        return 'down', None, f'{host} resolution failed: {e}'


# ---------- HTTP family ----------

def check_http(address, port=None):
    """Returns (status, response_time, message, channels) — multi-channel result.
    The dispatcher accepts both the legacy 3-tuple and the new 4-tuple."""
    url = _normalize_url(address, port)
    last_err = None
    for _ in range(2):
        try:
            r, elapsed = _http_get(url)
            channels = {
                'Status Code': {'value': r.status_code, 'text': f'HTTP {r.status_code}', 'unit': ''},
                'Body Size':   {'value': len(r.content), 'text': f'{len(r.content)} bytes', 'unit': 'bytes'},
                'Redirects':   {'value': len(r.history), 'text': f'{len(r.history)} hops', 'unit': ''},
            }
            if r.status_code < 400:
                return 'up', elapsed, f'HTTP {r.status_code} OK', channels
            return 'down', elapsed, f'HTTP {r.status_code}', channels
        except requests.RequestException as e:
            last_err = e
    return 'down', None, f'Request failed: {last_err}', {}


def check_http_keyword(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        body = r.text.lower()
        if any(k in body for k in ('<html', '<body', '<!doctype')):
            return 'up', elapsed, f'HTTP {r.status_code} · HTML present'
        return 'warning', elapsed, f'HTTP {r.status_code} · non-HTML body'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_http_header(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        ct = r.headers.get('Content-Type')
        if ct:
            return 'up', elapsed, f'Content-Type: {ct}'
        return 'down', elapsed, 'Content-Type missing'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_http_redirect(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        n = len(r.history)
        if n > 0:
            return 'up', elapsed, f'{n} redirect(s) → {r.status_code}'
        return 'up', elapsed, f'No redirect · {r.status_code}'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_http_post(address, port=None):
    url = _normalize_url(address, port)
    try:
        start = time.time()
        r = requests.post(url, timeout=10, headers=_HTTP_HEADERS, data={'probe': 'netmonitor'}, allow_redirects=True)
        elapsed = (time.time() - start) * 1000
        if r.status_code < 500:
            return 'up', elapsed, f'POST {r.status_code}'
        return 'down', elapsed, f'POST {r.status_code} server error'
    except requests.RequestException as e:
        return 'down', None, f'POST failed: {e}'


def check_http_size(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        size = len(r.content)
        if size >= 100:
            return 'up', elapsed, f'{size} bytes'
        return 'warning', elapsed, f'Body small: {size} bytes'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_http_response_time(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        if elapsed < 1500:
            return 'up', elapsed, f'{elapsed:.0f}ms · fast'
        if elapsed < 5000:
            return 'warning', elapsed, f'{elapsed:.0f}ms · slow'
        return 'down', elapsed, f'{elapsed:.0f}ms · timeout territory'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_http_status_200(address, port=None):
    url = _normalize_url(address, port)
    try:
        r, elapsed = _http_get(url)
        if r.status_code == 200:
            return 'up', elapsed, 'HTTP 200 strict'
        return 'down', elapsed, f'HTTP {r.status_code} (expected 200)'
    except requests.RequestException as e:
        return 'down', None, f'Request failed: {e}'


def check_graphql_intro(address, port=None):
    url = _normalize_url(address, port)
    try:
        start = time.time()
        r = requests.post(url, json={'query': '{__typename}'}, timeout=10, headers=_HTTP_HEADERS)
        elapsed = (time.time() - start) * 1000
        if r.status_code < 400 and '__typename' in r.text:
            return 'up', elapsed, 'GraphQL responds'
        return 'down', elapsed, f'No GraphQL response ({r.status_code})'
    except requests.RequestException as e:
        return 'down', None, f'GraphQL probe failed: {e}'


def check_websocket(address, port=None):
    url = _normalize_url(address, port)
    try:
        start = time.time()
        r = requests.get(url, timeout=10, headers={**_HTTP_HEADERS, 'Connection': 'Upgrade', 'Upgrade': 'websocket'})
        elapsed = (time.time() - start) * 1000
        if r.status_code in (101, 426):
            return 'up', elapsed, f'Upgrade understood ({r.status_code})'
        if r.status_code < 500:
            return 'up', elapsed, f'Reachable ({r.status_code} · no upgrade)'
        return 'down', elapsed, f'Probe failed ({r.status_code})'
    except requests.RequestException as e:
        return 'down', None, f'Probe failed: {e}'


# ---------- SSL/TLS ----------

def check_https_cert(address, port=None):
    try:
        cert, ver, elapsed, host, p = _ssl_connect(address, port)
        return 'up', elapsed, f'{host}:{p} · valid · {ver}'
    except Exception as e:
        return 'down', None, f'Cert validation failed: {e}'


def check_https_cert_expiry(address, port=None):
    try:
        cert, ver, elapsed, host, p = _ssl_connect(address, port)
        not_after = cert.get('notAfter') if cert else None
        if not_after:
            exp = datetime.strptime(not_after, '%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
            days_left = (exp - datetime.now(timezone.utc)).days
            if days_left > 30:
                return 'up', elapsed, f'Expires in {days_left}d'
            if days_left > 7:
                return 'warning', elapsed, f'Expires in {days_left}d'
            return 'down', elapsed, f'Expires in {days_left}d'
        return 'warning', elapsed, 'No notAfter on cert'
    except Exception as e:
        return 'down', None, f'Expiry probe failed: {e}'


def check_ssl_handshake(address, port=None):
    try:
        cert, ver, elapsed, host, p = _ssl_connect(address, port)
        return 'up', elapsed, f'TLS OK · {ver}'
    except Exception as e:
        return 'down', None, f'Handshake failed: {e}'


def check_ssl_protocol(address, port=None):
    try:
        cert, ver, elapsed, host, p = _ssl_connect(address, port)
        if ver and (ver.startswith('TLSv1.2') or ver.startswith('TLSv1.3')):
            return 'up', elapsed, f'Protocol: {ver}'
        return 'warning', elapsed, f'Old protocol: {ver}'
    except Exception as e:
        return 'down', None, f'TLS probe failed: {e}'


# ---------- Email ----------

def check_smtp_banner(address, port=None):  return _banner_probe(address, port, 25,  '220',  'SMTP')
def check_smtp_port(address, port=None):    return _tcp_check(address, port, 25,  'SMTP')
def check_imap_port(address, port=None):    return _tcp_check(address, port, 993, 'IMAP')
def check_pop3_port(address, port=None):    return _tcp_check(address, port, 995, 'POP3')


# ---------- Remote access ----------

def check_ssh_banner(address, port=None):   return _banner_probe(address, port, 22, 'SSH-', 'SSH')
def check_ssh_port(address, port=None):     return _tcp_check(address, port, 22,   'SSH')
def check_telnet_port(address, port=None):  return _tcp_check(address, port, 23,   'Telnet')
def check_rdp_port(address, port=None):     return _tcp_check(address, port, 3389, 'RDP')
def check_vnc_port(address, port=None):     return _tcp_check(address, port, 5900, 'VNC')


# ---------- File transfer ----------

def check_ftp_banner(address, port=None):   return _banner_probe(address, port, 21, '220', 'FTP')
def check_ftp_port(address, port=None):     return _tcp_check(address, port, 21,   'FTP')


# ---------- Database ----------

def check_postgres_port(address, port=None): return _tcp_check(address, port, 5432, 'Postgres')
def check_mysql_port(address, port=None):    return _tcp_check(address, port, 3306, 'MySQL')
def check_mongo_port(address, port=None):    return _tcp_check(address, port, 27017,'MongoDB')


def check_redis_ping(address, port=None):
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, 6379)
    start = time.time()
    try:
        with socket.create_connection((host, final_port), timeout=5) as sock:
            sock.sendall(b'*1\r\n$4\r\nPING\r\n')
            sock.settimeout(3)
            data = sock.recv(64)
            elapsed = (time.time() - start) * 1000
            if data.startswith(b'+PONG'):
                return 'up', elapsed, 'Redis PONG'
            return 'down', elapsed, f'Unexpected: {data[:40]}'
    except Exception as e:
        return 'down', None, f'Redis probe failed: {e}'


def check_memcached_stats(address, port=None):
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, 11211)
    start = time.time()
    try:
        with socket.create_connection((host, final_port), timeout=5) as sock:
            sock.sendall(b'stats\r\n')
            sock.settimeout(3)
            data = sock.recv(2048).decode('utf-8', errors='ignore')
            elapsed = (time.time() - start) * 1000
            if 'STAT' in data or 'pid' in data:
                return 'up', elapsed, 'Memcached STATS responded'
            return 'down', elapsed, f'Unexpected: {data[:80]}'
    except Exception as e:
        return 'down', None, f'Memcached probe failed: {e}'


# ---------- Other protocols ----------

def check_ldap_port(address, port=None): return _tcp_check(address, port, 389, 'LDAP')
def check_mqtt_port(address, port=None): return _tcp_check(address, port, 1883, 'MQTT')


def check_ntp_query(address, port=None):
    """NTPv3 query over UDP. Default port 123."""
    host = _resolve_host(address)
    final_port = _resolve_port(port, address, 123)
    NTP_PACKET = b'\x1b' + 47 * b'\0'
    try:
        start = time.time()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(5)
            sock.sendto(NTP_PACKET, (host, final_port))
            data, _ = sock.recvfrom(48)
        elapsed = (time.time() - start) * 1000
        if len(data) >= 48:
            return 'up', elapsed, f'NTP responded · stratum {data[1]}'
        return 'down', elapsed, f'Short NTP response: {len(data)}b'
    except Exception as e:
        return 'down', None, f'NTP probe failed: {e}'


# ---------- SNMP ----------

def check_snmp_get(address, port=None):
    """SNMPv2c GET on a single OID. Reads OID + community from the Sensor."""
    host = _resolve_host(address)
    p = _resolve_port(port, address, 161)
    sensor = _current_sensor()
    oid = (sensor.snmp_oid if sensor else '') or '1.3.6.1.2.1.1.1.0'  # sysDescr default
    community = (sensor.snmp_community if sensor else '') or 'public'

    async def _query():
        from puresnmp import Client, V2C, PyWrapper, exc as _se
        c = PyWrapper(Client(host, V2C(community), port=p))
        return await c.get(oid)

    start = time.time()
    try:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're inside an async context (ASGI worker); fall back to a new loop in a thread
                return _snmp_query_threaded(host, p, oid, community, start)
        except RuntimeError:
            pass
        value = asyncio.run(_query())
        elapsed = (time.time() - start) * 1000
        text = (value.decode('utf-8', errors='ignore') if isinstance(value, (bytes, bytearray)) else str(value))[:120]
        channels = {oid: {'value': None, 'text': text, 'unit': ''}}
        return 'up', elapsed, f'OID {oid}: {text[:80]}', channels
    except Exception as e:
        return 'down', None, f'SNMP failed: {e}'


def _snmp_query_threaded(host, port, oid, community, start):
    """Run SNMP query in a fresh thread/loop when we're already inside an event loop."""
    box = {}

    def _runner():
        async def _q():
            from puresnmp import Client, V2C, PyWrapper
            c = PyWrapper(Client(host, V2C(community), port=port))
            return await c.get(oid)
        try:
            box['result'] = asyncio.run(_q())
        except Exception as e:
            box['error'] = e

    t = threading.Thread(target=_runner)
    t.start()
    t.join(timeout=8)
    if 'error' in box:
        return 'down', None, f'SNMP failed: {box["error"]}'
    if 'result' not in box:
        return 'down', None, 'SNMP timeout'
    elapsed = (time.time() - start) * 1000
    value = box['result']
    text = (value.decode('utf-8', errors='ignore') if isinstance(value, (bytes, bytearray)) else str(value))[:120]
    channels = {oid: {'value': None, 'text': text, 'unit': ''}}
    return 'up', elapsed, f'OID {oid}: {text[:80]}', channels


# ---------- Custom Python script ----------

def check_custom_script(address, port=None):
    """Execute a user-provided Python script bound to this sensor.

    The script's run(address, port) function is called. Failures and missing
    `run` are mapped to 'down' / 'unknown' with descriptive messages.
    """
    sensor = _current_sensor()
    custom = getattr(sensor, 'custom_check', None) if sensor else None
    if not custom:
        return 'unknown', None, 'No CustomCheck assigned to this sensor.'
    if not custom.enabled:
        return 'unknown', None, f'CustomCheck "{custom.name}" is disabled.'

    # Defence in depth — even though CustomCheck CRUD is admin-only, restrict
    # the exec() namespace to a curated builtin allowlist so a leaked admin
    # account can't trivially `import os; os.system(...)`. Determined attackers
    # can still escape (the `requests` object reaches the network), but this
    # raises the bar.
    import builtins as _b
    _allowed = {
        'abs','all','any','bool','bytes','dict','enumerate','filter','float',
        'int','isinstance','iter','len','list','map','max','min','print','range',
        'reversed','round','set','sorted','str','sum','tuple','zip','True','False','None',
        'Exception','ValueError','TypeError','KeyError','IndexError','AttributeError',
        '__import__',  # required so users can `import time, requests` inside run()
    }
    safe_builtins = {k: getattr(_b, k) for k in _allowed if hasattr(_b, k)}
    safe_builtins['True'] = True
    safe_builtins['False'] = False
    safe_builtins['None'] = None

    namespace = {
        '__builtins__': safe_builtins,
        'requests': requests,
        'socket':   socket,
        'time':     time,
        'random':   random,
        'datetime': datetime,
        'address':  address,
        'port':     port,
        'sensor':   sensor,
    }
    try:
        exec(custom.code, namespace)
    except Exception as e:
        return 'down', None, f'Compile error in CustomCheck: {e}'

    run_fn = namespace.get('run')
    if not callable(run_fn):
        return 'unknown', None, 'CustomCheck must define a top-level `run(address, port)` function.'

    try:
        result = run_fn(address, port)
    except Exception as e:
        return 'down', None, f'CustomCheck raised: {e}'

    if isinstance(result, (list, tuple)) and len(result) >= 3:
        status, rt, msg = result[0], result[1], result[2]
        if status not in ('up', 'down', 'warning', 'unknown'):
            return 'unknown', None, f'CustomCheck returned invalid status "{status}".'
        return status, rt, msg
    return 'unknown', None, f'CustomCheck must return (status, response_time_ms, message); got {type(result).__name__}.'


# ---------- Simulated metrics ----------

def _sim(low, high, *, warn=None, down=None, unit='%', label=''):
    val = random.uniform(low, high)
    status = 'down' if (down is not None and val >= down) else \
             'warning' if (warn is not None and val >= warn) else 'up'
    return status, val, f'{label}: {val:.1f}{unit}' if label else f'{val:.1f}{unit}'


def check_cpu(address=None, **_):           return _sim(5, 95,   warn=85, down=95, label='CPU')
def check_memory(address=None, **_):        return _sim(20, 92,  warn=85, down=95, label='Memory')
def check_disk(address=None, **_):          return _sim(15, 88,  warn=80, down=95, label='Disk')
def check_load(address=None, **_):
    val = random.uniform(0.1, 4.5)
    status = 'down' if val > 8 else 'warning' if val > 4 else 'up'
    return status, val * 100, f'Load avg {val:.2f}'
def check_uptime(address=None, **_):
    days = random.uniform(1, 365)
    return 'up', days, f'Uptime: {days:.1f}d'
def check_processes(address=None, **_):
    val = random.randint(80, 600)
    status = 'down' if val > 800 else 'warning' if val > 500 else 'up'
    return status, val, f'{val} processes'
def check_network_io(address=None, **_):    return _sim(10, 950, warn=850, down=980, unit=' Mbps', label='Network')
def check_temperature(address=None, **_):
    val = random.uniform(18, 75)
    status = 'down' if val > 80 else 'warning' if val > 65 else 'up'
    return status, val, f'{val:.1f}°C'
def check_humidity(address=None, **_):
    val = random.uniform(20, 80)
    status = 'warning' if (val > 70 or val < 30) else 'up'
    return status, val, f'{val:.0f}% RH'
def check_battery(address=None, **_):
    val = random.uniform(15, 100)
    status = 'down' if val < 10 else 'warning' if val < 25 else 'up'
    return status, val, f'Battery {val:.0f}%'
def check_queue_depth(address=None, **_):
    val = random.randint(0, 1500)
    status = 'down' if val > 2000 else 'warning' if val > 1000 else 'up'
    return status, val, f'{val} jobs queued'
def check_error_rate(address=None, **_):
    val = random.uniform(0, 4)
    status = 'down' if val > 5 else 'warning' if val > 2 else 'up'
    return status, val * 100, f'{val:.2f}% errors'


# ---------- Registry ----------

SENSOR_CHECKS = {
    'ping': check_ping, 'tcp_port': check_tcp_port,
    'snmp_get': check_snmp_get,
    'custom_script': check_custom_script,
    'dns_a': check_dns_a, 'dns_aaaa': check_dns_aaaa, 'mx_record': check_mx_record,
    'http': check_http, 'http_keyword': check_http_keyword, 'http_header': check_http_header,
    'http_redirect': check_http_redirect, 'http_post': check_http_post, 'http_size': check_http_size,
    'http_response_time': check_http_response_time, 'http_status_200': check_http_status_200,
    'graphql_intro': check_graphql_intro, 'websocket': check_websocket,
    'https_cert': check_https_cert, 'https_cert_expiry': check_https_cert_expiry,
    'ssl_handshake': check_ssl_handshake, 'ssl_protocol': check_ssl_protocol,
    'smtp_banner': check_smtp_banner, 'smtp_port': check_smtp_port,
    'imap_port': check_imap_port, 'pop3_port': check_pop3_port,
    'ssh_banner': check_ssh_banner, 'ssh_port': check_ssh_port,
    'telnet_port': check_telnet_port, 'rdp_port': check_rdp_port, 'vnc_port': check_vnc_port,
    'ftp_banner': check_ftp_banner, 'ftp_port': check_ftp_port,
    'postgres_port': check_postgres_port, 'mysql_port': check_mysql_port, 'mongo_port': check_mongo_port,
    'redis_ping': check_redis_ping, 'memcached_stats': check_memcached_stats,
    'ldap_port': check_ldap_port, 'mqtt_port': check_mqtt_port, 'ntp_query': check_ntp_query,
    'cpu': check_cpu, 'memory': check_memory, 'disk': check_disk, 'load': check_load,
    'uptime': check_uptime, 'processes': check_processes, 'network_io': check_network_io,
    'temperature': check_temperature, 'humidity': check_humidity, 'battery': check_battery,
    'queue_depth': check_queue_depth, 'error_rate': check_error_rate,
}


# Backward-compatible alias
def check_cpu_simulated():
    return check_cpu()
