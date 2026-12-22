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

    @patch('virtual.subprocess.run')
    @patch('virtual.subprocess.check_output')
    def test_existing_only_moves_unrouted_firefox(self, dump, run):
        import json
        def node(i, kind, name):
            return {'id':i,'info':{'props':{'media.class':kind,'node.name':name,'application.name':name}}}
        nodes = [node(1,'Audio/Sink',virtual.NAME),node(2,'Stream/Output/Audio','Firefox'),
                 node(3,'Stream/Output/Audio','Chrome'),node(4,'Stream/Output/Audio','Firefox'),
                 node(5,'Stream/Input/Audio','Firefox'),{'info':{'output-node-id':4,'input-node-id':1}}]
        dump.return_value = json.dumps(nodes)
        self.assertEqual(virtual.follow_browser('Firefox'),2)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][3:6],['2','target.object',virtual.NAME])

    def test_firefox_choice_saved(self):
        import listening
        with TemporaryDirectory() as d, patch.object(listening,'CONFIG',Path(d)/'prefs.json'):
            for mode in ('existing','dedicated'):
                listening.save(False,1.2,-48,0,firefox_mode=mode,chrome_mode='dedicated')
                self.assertEqual(listening.load()['chrome_mode'],'dedicated')
                self.assertEqual(listening.load()['firefox_mode'],mode)

    @patch('virtual.subprocess.Popen')
    def test_private_output_avoids_remembered_routes(self, launch):
        with TemporaryDirectory() as d:
            sink = virtual.private_sink()
            self.assertNotEqual(sink,virtual.NAME)
            self.assertNotEqual(sink,virtual.private_sink())
            virtual.firefox(Path(d),sink=sink)
            self.assertEqual(launch.call_args.kwargs['env']['PULSE_SINK'],sink)
