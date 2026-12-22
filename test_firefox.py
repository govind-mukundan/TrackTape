import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import virtual


class FirefoxIsolation(unittest.TestCase):
    @patch('virtual.subprocess.Popen')
    def test_dedicated_process_environment(self, launch):
        with TemporaryDirectory() as d, patch.dict(os.environ, PULSE_SINK='regular'):
            profile = Path(d)/'music profile'
            virtual.firefox(profile)
            args = launch.call_args.args[0]
            self.assertIn('-no-remote',args)
            self.assertIn('-new-instance',args)
            self.assertEqual(args[args.index('-profile')+1],str(profile))
            self.assertEqual(launch.call_args.kwargs['env']['PULSE_SINK'],virtual.NAME)
            self.assertEqual(os.environ['PULSE_SINK'],'regular')
            self.assertTrue(profile.is_dir())
            self.assertEqual(launch.call_count,1)

    @patch.object(Path,'read_bytes')
    def test_player_identity(self, read):
        profile = Path('/example/music')
        for cmd, expected in [
            (b'firefox\0-profile\0/example/music\0',True),
            (b'firefox\0-profile\0/example/music-other\0',False),
            (b'firefox\0/example/music\0',False),
            (b'firefox\0',False),
            (b'chrome\0--user-data-dir=/example/music\0',True)]:
            read.return_value = cmd
            self.assertEqual(virtual.owns_profile(123,profile),expected)
        read.side_effect = PermissionError()
        self.assertFalse(virtual.owns_profile(123,profile))
