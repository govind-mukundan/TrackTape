import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import listening
import virtual


class ChromeRouting(unittest.TestCase):
    @patch('virtual.subprocess.run')
    @patch('virtual.subprocess.check_output')
    def test_existing_chrome(self,dump,run):
        def node(i,name,binary):
            return {'id':i,'info':{'props':{'media.class':'Stream/Output/Audio',
                    'application.name':name,'application.process.binary':binary}}}
        dump.return_value=json.dumps([
            {'id':1,'info':{'props':{'node.name':virtual.NAME,'media.class':'Audio/Sink'}}},
            node(2,'Google Chrome',''), node(3,'Chromium','chrome'),
            node(4,'Firefox','firefox'), node(5,'Chromium','chromium'),
            node(6,'Google Chrome','chrome'),
            {'info':{'output-node-id':6,'input-node-id':1}}])
        self.assertEqual(virtual.follow_browser('Chrome'),3)
        self.assertEqual({call.args[0][3] for call in run.call_args_list},{'2','3'})

    @patch('virtual.subprocess.Popen')
    def test_dedicated_chrome(self,launch):
        with patch.dict(os.environ,PULSE_SINK='normal'):
            virtual.browser(Path('/example/profile'))
            self.assertIn('--user-data-dir=/example/profile',launch.call_args.args[0])
            self.assertEqual(launch.call_args.kwargs['env']['PULSE_SINK'],virtual.NAME)
            self.assertEqual(os.environ['PULSE_SINK'],'normal')

    def test_choice(self):
        with TemporaryDirectory() as d, patch.object(listening,'CONFIG',Path(d)/'prefs.json'):
            listening.save(False,1.2,-48,0,chrome_mode='existing',firefox_mode='dedicated')
            self.assertEqual(listening.load()['chrome_mode'],'existing')
            self.assertEqual(listening.load()['firefox_mode'],'dedicated')

    @patch.object(Path,'read_bytes')
    def test_rewritten_profile_argument(self,read):
        read.return_value = b'/opt/google/chrome/chrome --user-data-dir=/tmp/music profile --no-first-run --no-default-browser-check --new-window about:blank\0'
        self.assertTrue(virtual.owns_profile(123,Path('/tmp/music profile')))
        self.assertFalse(virtual.owns_profile(123,Path('/tmp/music')))
