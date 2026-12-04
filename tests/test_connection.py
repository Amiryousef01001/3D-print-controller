import json
import os
import pty
import select
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import server

class SettingsTests(unittest.TestCase):
    def test_custom_serial_settings(self):
        settings = server.validate_serial_settings({'port':'/dev/null', 'baud':'230400', 'data_bits':'7', 'parity':'E', 'stop_bits':'2', 'startup_delay':'0', 'ack_timeout':'10', 'poll_interval':'5'})
        self.assertEqual((settings['baud'], settings['data_bits'], settings['parity'], settings['stop_bits']), (230400, 7, 'E', 2))
        self.assertEqual(settings['startup_delay'], 0)
    def test_invalid_paths_and_settings(self):
        for values in ({'port':'/etc/passwd'}, {'port':'/dev/no-such-printctl-device'}, {'port':'/dev/null','baud':0}, {'port':'/dev/null','poll_interval':'nan'}, {'port':'/dev/null','parity':'X'}):
            with self.subTest(values=values), self.assertRaises(ValueError): server.validate_serial_settings(values)

@unittest.skipIf(server.serial is None, 'pyserial required for pseudo-terminal integration test')
class SerialIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.master, self.slave = pty.openpty()
        self.device = os.ttyname(self.slave)
        self.done = threading.Event()
        self.commands = []
        self.http = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = 'http://127.0.0.1:%d' % self.http.server_port
        threading.Thread(target=self.firmware, daemon=True).start()
    def firmware(self):
        buffered = b''
        while not self.done.is_set():
            ready, _, _ = select.select([self.master], [], [], .1)
            if not ready: continue
            try: buffered += os.read(self.master, 4096)
            except OSError: break
            while b'\n' in buffered:
                line, buffered = buffered.split(b'\n', 1)
                line = line.strip(); self.commands.append(line)
                if line == b'M115': os.write(self.master, b'FIRMWARE_NAME:Marlin test\nCap:EEPROM:1\nok\n')
                elif line == b'M105': os.write(self.master, b'ok T:42 /200 B:25 /60\n')
                else: os.write(self.master, b'ok\n')
    def post(self, path, data):
        req = urllib.request.Request(self.url + path, data=json.dumps(data).encode(), headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=3) as response: return json.load(response)
    def tearDown(self):
        try: self.post('/api/disconnect', {})
        finally:
            self.done.set(); self.http.shutdown(); self.http.server_close()
            os.close(self.master); os.close(self.slave)
    def test_custom_device_and_baud_over_http(self):
        self.post('/api/connect', {'mode':'serial', 'port':self.device, 'baud':230400, 'startup_delay':0, 'poll_interval':1})
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            with urllib.request.urlopen(self.url + '/api/status') as response: state = json.load(response)
            if state['hotend'] is not None: break
            time.sleep(.05)
        self.assertEqual(state['hotend'], 42)
        self.assertEqual(state['serial_settings']['baud'], 230400)
        self.assertTrue(state['capabilities']['EEPROM'])
        self.assertEqual(self.commands[:2], [b'M115', b'M105'])

if __name__ == '__main__': unittest.main()
