import unittest
import server

class TelemetryTests(unittest.TestCase):
    def setUp(self): server.reset('serial', '/dev/test')
    def test_temperature_and_optional_target(self):
        server.parse_line('ok T:201.5 /210.0 B:60.2 /60.0', now=123)
        self.assertEqual((server.state['hotend'], server.state['hotend_target']), (201.5, 210))
        self.assertEqual((server.state['bed'], server.state['bed_target']), (60.2, 60))
        self.assertEqual(server.state['last_temperature_at'], 123)
        server.parse_line('T:202.0', now=124)
        self.assertEqual(server.state['hotend_target'], 210)
    def test_position_not_motor_steps(self):
        server.parse_line('X:12.5 Y:-3.0 Z:0.2 E:1.00 Count X:1000 Y:2000 Z:3000')
        self.assertEqual(server.state['position']['x'], 12.5)
    def test_capabilities_are_only_reported_values(self):
        server.parse_line('FIRMWARE_NAME:Marlin 2.1 SOURCE_CODE_URL:https://example.com')
        server.parse_line('Cap:AUTOREPORT_TEMP:1')
        server.parse_line('Cap:EEPROM:0')
        self.assertEqual(server.state['firmware'], 'Marlin 2.1')
        self.assertEqual(server.state['capabilities'], {'AUTOREPORT_TEMP':True, 'EEPROM':False})
        self.assertIsNone(server.state['fan'])
    def test_disconnect_does_not_allow_commands(self):
        with self.assertRaises(ValueError): server.send('M105')

if __name__ == '__main__': unittest.main()
