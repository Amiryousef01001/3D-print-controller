import threading
import time
import unittest
import server

class Port:
    def __init__(self, fail=False): self.writes=[]; self.fail=fail; self.closed=False
    def write(self, data):
        if self.fail: raise OSError('write failed')
        self.writes.append(data); return len(data)
    def close(self): self.closed=True

class EmergencyTests(unittest.TestCase):
    def setUp(self):
        server.generation += 1
        server.reset('serial', '/dev/fake')
        server.state['connected'] = True
        self.port = Port()
        self.session = server.Session(self.port, server.generation)
        server.connection = self.session
    def tearDown(self):
        self.session.close()
        server.connection = None
    def test_requires_reported_capability(self):
        with self.assertRaises(ValueError): server.emergency_stop()
        self.assertTrue(server.state['connected'])
        self.assertEqual(self.port.writes, [])
    def test_bypasses_waiting_queue_and_disconnects(self):
        server.state['capabilities']['EMERGENCY_PARSER'] = True
        self.session.queue.put('G1 X50')
        server.emergency_stop()
        self.assertEqual(self.port.writes, [b'M112\n'])
        self.assertFalse(server.state['connected'])
        self.assertTrue(self.port.closed)
        self.assertTrue(self.session.stop.is_set())
        with self.assertRaises(ValueError): server.send('G28')
    def test_waiting_worker_does_not_send_after_stop(self):
        server.state['capabilities']['EMERGENCY_PARSER'] = True
        self.session.startup_delay = .2
        self.session.queue.put('G1 X100')
        worker = threading.Thread(target=self.session.run); worker.start()
        server.emergency_stop(); worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.port.writes, [b'M112\n'])
    def test_failed_emergency_write_is_not_reported_as_success(self):
        server.state['capabilities']['EMERGENCY_PARSER'] = True
        self.port.fail = True
        with self.assertRaisesRegex(ValueError, 'failed'): server.emergency_stop()
        self.assertFalse(server.state['connected'])
    def test_console_m112_does_not_enter_normal_queue(self):
        with self.assertRaises(ValueError): server.send('M112')
        self.assertTrue(self.session.queue.empty())
    def test_simulated_stop_does_not_touch_hardware(self):
        server.reset('demo', 'Simulator'); server.state.update(connected=True, hotend_target=200, bed_target=60, fan=100)
        server.emergency_stop()
        self.assertFalse(server.state['connected'])
        self.assertEqual(server.state['hotend_target'], 0)
        self.assertEqual(self.port.writes, [])

if __name__ == '__main__': unittest.main()
