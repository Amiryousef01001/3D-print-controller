import queue
import threading
import time
import unittest
import server

class FakePort:
    def __init__(self):
        self.input = queue.Queue()
        self.writes = []
        self.closed = False
    def write(self, data):
        self.writes.append(data.decode().strip())
        if data.startswith(b'M115'):
            self.input.put(b'FIRMWARE_NAME:Marlin 2.1\n')
            self.input.put(b'Cap:AUTOREPORT_TEMP:1\n')
            self.input.put(b'ok\n')
        elif data.startswith(b'M105'):
            self.input.put(b'ok T:23.5 /0 B:22.0 /0\n')
        else: self.input.put(b'ok\n')
    def readline(self):
        try: value = self.input.get(timeout=0.1)
        except queue.Empty: return b''
        if isinstance(value, Exception): raise value
        return value
    def close(self): self.closed = True

class SessionTests(unittest.TestCase):
    def setUp(self):
        server.generation += 1
        server.reset('serial', '/dev/fake')
        server.state['connected'] = True
        self.port = FakePort()
        self.session = server.Session(self.port, server.generation)
        server.connection = self.session
    def tearDown(self):
        self.session.close()
        server.connection = None
    def test_firmware_and_temperature_are_requested_and_parsed(self):
        reader = threading.Thread(target=self.session.read, daemon=True)
        worker = threading.Thread(target=self.session.run, daemon=True)
        reader.start(); worker.start()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and server.state['hotend'] is None:
            time.sleep(.01)
        self.assertEqual(self.port.writes[:2], ['M115', 'M105'])
        self.assertEqual(server.state['hotend'], 23.5)
        self.assertTrue(server.state['capabilities']['AUTOREPORT_TEMP'])
    def test_cable_loss_marks_link_down_and_rejects_commands(self):
        threading.Thread(target=self.session.read, daemon=True).start()
        self.port.input.put(OSError('device disconnected'))
        deadline = time.monotonic() + 2
        while server.state['connected'] and time.monotonic() < deadline: time.sleep(.01)
        self.assertFalse(server.state['connected'])
        self.assertIn('device disconnected', server.state['link_error'])
        with self.assertRaises(ValueError): server.send('G28')
    def test_old_reader_cannot_change_new_session(self):
        threading.Thread(target=self.session.read, daemon=True).start()
        server.generation += 1
        server.reset('demo', 'Simulator')
        server.state.update(connected=True, hotend=25.0)
        self.port.input.put(b'ok T:999 /0\n')
        time.sleep(.15)
        self.assertEqual(server.state['hotend'], 25.0)

if __name__ == '__main__': unittest.main()
