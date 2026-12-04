#!/usr/bin/env python3
"""Local monitoring dashboard. This is not a print-streaming engine."""
import json
import os
import queue
import argparse
import webbrowser
from pathlib import Path
import re
import stat
import glob
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None

lock = threading.RLock()
connection = None
generation = 0
state = {}

def reset(mode=None, port=None):
    state.clear()
    state.update(connected=False, mode=mode, port=port, hotend=None, hotend_target=None,
                 bed=None, bed_target=None, fan=None, position=None, firmware=None, serial_settings=None,
                 capabilities={}, last_temperature_at=None, last_response_at=None,
                 link_error=None, commands=[])

reset()

def log(line):
    with lock:
        state['commands'] = (state['commands'] + [line])[-150:]

def parse_line(line, now=None):
    """Parse only values actually reported by Marlin; absence remains unknown."""
    now = time.time() if now is None else now
    with lock:
        state['last_response_at'] = now
        if 'FIRMWARE_NAME:' in line:
            state['firmware'] = line.split('FIRMWARE_NAME:', 1)[1].split(' SOURCE_CODE_URL:', 1)[0].strip()
        match = re.search(r'\bCap:([^:\s]+):([01])', line, re.I)
        if match:
            state['capabilities'][match.group(1).upper()] = match.group(2) == '1'
        found_temp = False
        for name, key in [('T', 'hotend'), ('B', 'bed')]:
            match = re.search(r'(?:^|\s)' + name + r'(?:0)?:\s*(-?\d+(?:\.\d+)?)(?:\s*/\s*(-?\d+(?:\.\d+)?))?', line)
            if match:
                state[key] = float(match.group(1))
                if match.group(2) is not None: state[key + '_target'] = float(match.group(2))
                found_temp = True
        if found_temp: state['last_temperature_at'] = now
        # M114's Count: coordinates are motor steps, not another position report.
        pos = re.split(r'\bCount\b:?', line, maxsplit=1, flags=re.I)[0]
        coords = dict(re.findall(r'\b([XYZE]):\s*(-?\d+(?:\.\d+)?)', pos))
        if all(k in coords for k in ('X', 'Y', 'Z')):
            state['position'] = {k.lower(): float(v) for k, v in coords.items()}

def serial_ports():
    if serial is None:
        return []
    ports = {p.device for p in list_ports.comports()}
    ports.update(path for path in glob.glob('/dev/serial/by-id/*') if os.path.exists(path))
    if os.path.exists('/dev/printctl'): ports.add('/dev/printctl')
    return sorted(ports)

def validate_serial_settings(data):
    port = data.get('port')
    if not isinstance(port, str) or not port.startswith('/dev/') or '\x00' in port:
        raise ValueError('Enter an absolute serial device path under /dev/')
    # Resolve links too, preventing an arbitrary file outside /dev from being opened.
    real = os.path.realpath(port)
    if not real.startswith('/dev/'):
        raise ValueError('Serial device must resolve under /dev/')
    try:
        if not stat.S_ISCHR(os.stat(real).st_mode): raise ValueError('Serial port must be a character device')
    except FileNotFoundError:
        raise ValueError('Serial device does not exist')
    try:
        baud = int(data.get('baud', 115200))
        bits = int(data.get('data_bits', 8))
        stop_bits = float(data.get('stop_bits', 1))
        startup = float(data.get('startup_delay', 2))
        ack_timeout = float(data.get('ack_timeout', 8))
        poll_interval = float(data.get('poll_interval', 3))
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Invalid serial settings')
    parity = data.get('parity', 'N')
    if not 300 <= baud <= 4000000: raise ValueError('Baud rate must be between 300 and 4000000')
    if bits not in (5, 6, 7, 8) or parity not in ('N', 'E', 'O', 'M', 'S') or stop_bits not in (1, 1.5, 2):
        raise ValueError('Invalid data bits, parity or stop bits')
    if not 0 <= startup <= 15 or not 2 <= ack_timeout <= 60 or not 1 <= poll_interval <= 60:
        raise ValueError('Timing settings are outside the allowed range')
    return dict(port=port, baud=baud, data_bits=bits, parity=parity, stop_bits=stop_bits,
                startup_delay=startup, ack_timeout=ack_timeout, poll_interval=poll_interval)

class Session:
    def __init__(self, device, gen, startup_delay=2, ack_timeout=8, poll_interval=3):
        self.device, self.gen = device, gen
        self.startup_delay, self.ack_timeout, self.poll_interval = startup_delay, ack_timeout, poll_interval
        self.queue = queue.Queue(maxsize=32)
        self.stop = threading.Event()
        self.ack = threading.Event()
        self.write_lock = threading.Lock()

    def close(self, reason=None):
        global connection
        self.stop.set()
        self.ack.set()
        while True:
            try: self.queue.get_nowait()
            except queue.Empty: break
        try: self.device.close()
        except Exception: pass
        with lock:
            if connection is self and generation == self.gen:
                connection = None
                state.update(connected=False, link_error=reason)
                log('Link lost: ' + reason if reason else 'Disconnected')

    def read(self):
        try:
            while not self.stop.is_set():
                line = self.device.readline().decode('utf-8', errors='replace').strip()
                if not line: continue
                with lock:
                    if self.stop.is_set() or connection is not self or generation != self.gen: return
                    log('< ' + line)
                    parse_line(line)
                    if re.match(r'^(ok\b|error:)', line, re.I): self.ack.set()
        except Exception as exc:
            if not self.stop.is_set(): self.close(str(exc))

    def run(self):
        # Opening an Arduino serial port can reset it. Allow its bootloader to finish.
        if self.stop.wait(self.startup_delay): return
        last_poll = 0
        pending = ['M115']
        try:
            while not self.stop.is_set():
                if pending: cmd = pending.pop(0)
                else:
                    try: cmd = self.queue.get(timeout=0.2)
                    except queue.Empty:
                        if time.monotonic() - last_poll < self.poll_interval: continue
                        cmd = 'M105'
                self.ack.clear()
                with self.write_lock:
                    if self.stop.is_set(): return
                    self.device.write((cmd + '\n').encode('ascii'))
                log('> ' + cmd)
                if cmd == 'M105': last_poll = time.monotonic()
                if not self.ack.wait(self.ack_timeout):
                    self.close('No acknowledgement from printer; reconnect to retry.')
                    return
        except Exception as exc:
            if not self.stop.is_set(): self.close(str(exc))

def demo_loop(gen):
    while True:
        time.sleep(1)
        with lock:
            if generation != gen or not state['connected'] or state['mode'] != 'demo': return
            for key in ('hotend', 'bed'):
                target = state[key + '_target'] or 22
                current = state[key]
                state[key] = round(current + max(-0.8, min(1.8, (target - current) * 0.05)), 1)
            state['last_temperature_at'] = state['last_response_at'] = time.time()

def send(command):
    command = command.strip()
    if not command or '\n' in command or '\r' in command or len(command) > 200 or not command.isascii():
        raise ValueError('Invalid command')
    if re.match(r'^M112(?:\s|$)', command, re.I): raise ValueError('Use the emergency stop button instead of the console')
    with lock:
        if not state['connected']: raise ValueError('Connect to a printer first')
        if state['mode'] == 'serial':
            if not connection or connection.stop.is_set(): raise ValueError('Serial connection is closed')
            try: connection.queue.put_nowait(command)
            except queue.Full: raise ValueError('Command queue is full')
        else:
            log('> ' + command)
            for prefix, key in [('M104 S', 'hotend_target'), ('M140 S', 'bed_target')]:
                if command.startswith(prefix): state[key] = float(command[len(prefix):])
            if command.startswith('M106 S'): state['fan'] = round(int(command[6:]) / 255 * 100)
            if command == 'M107': state['fan'] = 0
            log('< ok (simulated)')

def emergency_stop():
    """Bypass pending commands for M112; firmware support and delivery are not guaranteed."""
    with lock:
        if not state['connected']: raise ValueError('Connect to a printer first')
        if state['mode'] == 'demo':
            state.update(connected=False, hotend_target=0, bed_target=0, fan=0,
                         link_error='Simulated emergency stop. No hardware was controlled.')
            log('> M112 (simulated); simulator disconnected')
            return
        if not state['capabilities'].get('EMERGENCY_PARSER'):
            raise ValueError('Firmware has not reported EMERGENCY_PARSER. Use the physical emergency stop or power switch.')
        session = connection
        if not session or session.stop.is_set(): raise ValueError('Serial connection is closed')
        # Stop the worker before taking the write lock so no further normal writes can begin.
        session.stop.set()
        session.ack.set()
        try:
            with session.write_lock:
                written = session.device.write(b'M112\n')
                if written != 5: raise OSError('Incomplete serial write')
            log('> M112 (urgent); delivery and printer shutdown are not confirmed')
        except Exception as exc:
            session.close('Emergency command could not be sent; use the physical emergency stop or power switch.')
            raise ValueError('Emergency command failed; use the physical emergency stop or power switch: ' + str(exc))
        session.close('Emergency command sent; reset the printer before reconnecting. Shutdown is not confirmed.')


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs): super().__init__(*args, directory=str(Path(__file__).resolve().parent / 'static'), **kwargs)
    def reply(self, obj, code=200):
        data = json.dumps(obj).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path == '/api/status':
            with lock: self.reply(state)
        elif self.path == '/api/ports':
            self.reply({'ports': serial_ports(), 'serial_available': serial is not None})
        else: super().do_GET()
    def do_POST(self):
        global connection, generation
        try:
            length = int(self.headers.get('Content-Length', 0))
            if length > 4096: raise ValueError('Request too large')
            data = json.loads(self.rfile.read(length) or b'{}')
            if self.path == '/api/connect':
                with lock:
                    if state['connected']: raise ValueError('Disconnect first')
                    mode = data.get('mode')
                    if mode not in ('demo','serial'): raise ValueError('Invalid connection mode')
                    port = data.get('port')
                    if mode == 'serial':
                        if serial is None: raise ValueError('Install pyserial to connect a printer')
                        settings = validate_serial_settings(data)
                        try:
                            device = serial.Serial(port=settings['port'], baudrate=settings['baud'], bytesize=settings['data_bits'],
                                                   parity=settings['parity'], stopbits=settings['stop_bits'], timeout=1, write_timeout=2)
                        except (PermissionError, serial.SerialException) as exc:
                            if isinstance(exc, PermissionError) or getattr(exc, 'errno', None) in (1, 13):
                                raise ValueError('Permission denied. Check device permissions and dialout group membership; log out and back in after changes.')
                            raise ValueError('Could not open serial port: ' + str(exc))
                    generation += 1
                    reset(mode, port if mode == 'serial' else 'Simulator')
                    state['connected'] = True
                    log('Connected' if mode == 'serial' else 'Simulator connected; values are simulated')
                    if mode == 'serial':
                        state['serial_settings'] = settings
                        connection = Session(device, generation, settings['startup_delay'], settings['ack_timeout'], settings['poll_interval'])
                        threading.Thread(target=connection.read, daemon=True).start()
                        threading.Thread(target=connection.run, daemon=True).start()
                    else:
                        state.update(hotend=22.0, hotend_target=0, bed=22.0, bed_target=0, fan=0, last_temperature_at=time.time(), last_response_at=time.time())
                        threading.Thread(target=demo_loop, args=(generation,), daemon=True).start()
            elif self.path == '/api/disconnect':
                with lock:
                    generation += 1
                    if connection: connection.close(); connection = None
                    state.update(connected=False, port=None); log('Disconnected')
            elif self.path == '/api/command': send(str(data.get('command','')))
            elif self.path == '/api/emergency-stop': emergency_stop()
            else: return self.reply({'error':'Not found'}, 404)
            self.reply({'ok':True})
        except Exception as exc: self.reply({'error':str(exc)}, 400)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='PrintCTL local dashboard')
    parser.add_argument('--open', action='store_true', help='Open the dashboard in a browser')
    args = parser.parse_args()
    port = int(os.environ.get('PORT', '8000'))
    host = os.environ.get('HOST', '127.0.0.1')
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f'http://127.0.0.1:{port}'
    print(f'Printer dashboard: {url}', flush=True)
    if args.open: threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try: httpd.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        if connection: connection.close()
        httpd.server_close()
