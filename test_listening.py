from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import listening


class Monitoring(unittest.TestCase):
    @patch('listening.subprocess.Popen')
    def test_switch_reconnect_and_feedback(self, spawn):
        spawn.side_effect = lambda args: Mock(poll=Mock(return_value=None))
        m = listening.Monitor()
        m.update('11','22','Headphones')
        first = m.proc
        m.update('11','22','Headphones')
        self.assertEqual(spawn.call_count,1)
        m.update('11','33','Speaker')
        first.terminate.assert_called_once()
        self.assertEqual(spawn.call_args.args[0][3:7],['-C','11','-P','33'])
        m.update('11',None,'Speaker')
        self.assertIsNone(m.proc)
        m.update('11','44','Speaker')
        self.assertEqual(m.targets,('11','44'))
        m.update('11','11','Source')
        self.assertIsNone(m.proc)
        self.assertEqual(spawn.call_count,3)

    def test_preferences(self):
        with tempfile.TemporaryDirectory() as d, patch.object(listening,'CONFIG',Path(d)/'settings.json'):
            listening.save(True,1.2,-48,0)
            self.assertEqual(listening.preference(listening.load())[0],listening.ECHO)
            listening.save(True,1.2,-48,0,speaker='usb',speaker_label='DAC')
            self.assertEqual(listening.preference(listening.load()),('usb','DAC'))
            listening.save(False,1.2,-48,0)
            self.assertEqual(listening.preference(listening.load()),(None,'Off'))
            self.assertEqual(listening.device_key('bluez_output.AB.2'),'bluez_output.AB')
