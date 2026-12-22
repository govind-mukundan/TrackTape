"""Headless checks only. No real devices, browser, user settings or media."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import io
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import numpy as np
from PySide6.QtWidgets import QApplication
import qt_app
import qt_engine
import audio
import naming


class QtOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        guard = patch('subprocess.Popen',side_effect=AssertionError('Unexpected subprocess'))
        guard.start()
        self.addCleanup(guard.stop)
        self.w = qt_app.Studio(self.root,offline=True)
        self.w.source.addItem('TrackTape Virtual Output','44')
        self.w.listener.addItem('Off')
        self.w.set_state('idle')
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()

    def wait(self,condition):
        start = time.monotonic()
        while not condition():
            self.app.processEvents()
            time.sleep(.01)
            self.assertLess(time.monotonic()-start,5)

    def test_deck(self):
        w = self.w
        w.toggle_compact()
        self.assertTrue(w.tabs.isHidden())
        w.toggle_compact()
        self.assertFalse(w.tabs.isHidden())
        w.folder = self.root
        naming.save(self.root,0,'One','Artist','Collection')
        w.engine.reset()
        w.engine.last_sound -= 6
        w.metadata_key = None
        w.set_state('live')
        w.tick()
        self.assertTrue(w.warning.isVisible())
        self.assertEqual(w.song.text(),'One')
        self.assertTrue(w.listener.isEnabled())
        self.assertFalse(w.source.isEnabled())
        self.assertIn('Stop',w.record.text())
        w.mark.click()
        self.assertEqual((self.root/'marks.txt').read_text(),'0\n')
        w.engine.last_sound = time.monotonic()
        w.tick()
        self.assertFalse(w.warning.isVisible())
        self.assertFalse(w.close())
        w.set_state('idle')

    def test_preferences(self):
        w = self.w
        w.routes['Firefox'][0].setCurrentIndex(0)
        self.assertEqual(w.routes['Firefox'][1].text(),'Route Firefox')
        w.first.setValue(64)
        w.order.setCurrentIndex(1)
        w.theme.click()
        w.set_directory(str(self.root))
        restored = qt_app.Studio(self.root,offline=True)
        self.assertEqual(restored.preview.text(),'Example   064 - Track name - Artist.mp3')
        self.assertTrue(restored.dark)
        self.assertEqual(restored.mp3_dir,str(self.root))
        restored.close()

    def test_capture_and_export(self):
        w = self.w
        folder = self.root/'sample'
        out = self.root/'export'
        out.mkdir()
        w.set_directory(str(out))
        w.first.setValue(64)
        left = (12000*np.sin(np.arange(96000)*.05)).astype('<i2')
        pcm = np.column_stack((left,left//4)).tobytes()
        a,b = qt_engine.peaks(pcm)
        self.assertAlmostEqual(a-b,12,delta=.1)
        proc = Mock(stdout=io.BytesIO(pcm))
        proc.poll.return_value = 0
        def watch(path,*args):
            naming.save(path,0,'Song','Artist')
        w.folder = folder
        w.set_state('live')
        def simulated_capture(*args):
            w.engine.stopping = True
            return proc
        with patch('audio.capture',simulated_capture),patch('detection.watch',watch):
            w.engine.start(folder,'44',None)
            self.wait(lambda:w.state=='idle')
        self.assertTrue((out/'064 - Artist - Song.mp3').is_file(),w.status.text())
        self.assertEqual(w.tracks.count(),1)
        self.assertEqual(w.destination,out)
        w.format.setCurrentIndex(1)
        w.retry.click()
        self.wait(lambda:w.state=='idle')
        self.assertTrue((folder/'Tracks/064 - Artist - Song.wav').exists())

    def test_simulated_routing(self):
        w = self.w
        devices = {'44':('tracktape_music','TrackTape Virtual Output'),
                   '55':('usb','USB speaker')}
        with patch('audio.output_devices',return_value=devices), \
             patch.object(w.outputs,'start',return_value='44'), \
             patch('virtual.follow_browser',return_value=1) as follow, \
             patch.object(w.monitor,'update',return_value='Listening') as monitor:
            w.offline = False  # The timer stays stopped, all device calls are mocks.
            w.routes['Chrome'][0].setCurrentIndex(0)
            w.routes['Chrome'][1].click()
            self.assertEqual(w.profile,'existing-chrome')
            follow.assert_called_with('Chrome')
            w.set_state('live')
            w.listener.setCurrentIndex(w.listener.findData('usb'))
            w.pick_speaker()
            monitor.assert_called_with('44','55','USB speaker')
            self.assertEqual(w.source.currentData(),'44')
            w.set_state('idle')
            w.offline = True

    def test_hybrid_choices(self):
        w = self.w
        self.assertEqual(w.mode.currentText(),'Hybrid')
        self.assertEqual(w.options()['tolerance'],5)
        w.tolerance.setValue(3.5)
        w.mode.setCurrentIndex(audio.LEGACY)
        self.assertFalse(w.tolerance.isEnabled())
        restored = qt_app.Studio(self.root,offline=True)
        self.assertEqual(restored.options()['mode'],audio.LEGACY)
        restored.mode.setCurrentIndex(audio.HYBRID)
        self.assertTrue(restored.tolerance.isEnabled())
        self.assertEqual(restored.options()['tolerance'],3.5)
        restored.close()

    def test_custom_numbering(self):
        w = self.w
        out = self.root/'Music'
        out.mkdir()
        w.set_directory(str(out))
        self.assertEqual(w.first.value(),1)
        for name in ('004 - Track.mp3','Track 104.MP3','019 - Title.mp3','888.wav','song 999.mp3'):
            (out/name).touch()
        (out/'900.mp3').mkdir()
        w.set_directory(str(out))
        self.assertEqual(w.first.value(),105)
        w.first.setValue(40)
        self.assertFalse(w.auto_number.isChecked())
        w.set_directory(str(self.root))
        self.assertEqual(w.first.value(),40)
        w.auto_number.click()
        self.assertEqual(w.first.value(),1)
        w.set_directory(str(out))
        self.assertEqual(w.first.value(),105)
        w.format.setCurrentIndex(1)
        self.assertEqual(w.first.value(),40)
        w.format.setCurrentIndex(0)
        self.assertEqual(w.first.value(),105)
        restored = qt_app.Studio(self.root,offline=True)
        self.assertTrue(restored.auto_number.isChecked())
        self.assertEqual(restored.first.value(),105)
        restored.close()

    def test_auto_rechecks_folder_and_tag_on_export(self):
        w = self.w
        folder = self.root/'sample'
        folder.mkdir()
        (folder/'session.pcm').write_bytes(b'\x00\x20'*audio.BLOCK*50)
        naming.save(folder,0,'Song','Band')
        w.folder = folder
        out = self.root/'Music'
        out.mkdir()
        w.set_directory(str(out))
        (out/'104 - Latest.mp3').touch()
        w.export()
        self.wait(lambda:w.state=='idle')
        track = out/'105 - Band - Song.mp3'
        self.assertTrue(track.exists(),w.status.text())
        self.assertIn('105'.encode('utf-16'),track.read_bytes())
        self.assertEqual(w.first.value(),106)
        self.assertIn('106 - ',w.preview.text())
        w.set_directory(str(self.root/'missing'))
        w.export()
        self.assertEqual(w.state,'idle')
        self.assertIn('Cannot determine',w.status.text())
