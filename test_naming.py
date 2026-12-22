from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import audio
import naming


class Naming(unittest.TestCase):
    def test_delayed_notification_keeps_audio(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sound = b'\x00\x20'*(audio.BLOCK//2)
            (folder/'session.pcm').write_bytes(sound*100+bytes(100*audio.BLOCK)+sound*200)
            (folder/'player.txt').write_text('222')
            original,n = audio.split(folder)
            naming.save(folder,0,'Intro','')
            naming.save(folder,222,'Two / Three','')
            naming.save(folder,222,'Two / Three','Band')
            dest,count = audio.split(folder)
            self.assertEqual((n,count),(2,2))
            for i,name in enumerate(['001 - Intro.wav','002 - Band - Two Three.wav'],1):
                self.assertEqual((original/f'Track {i:03}.wav').read_bytes(),(dest/name).read_bytes())

    def test_missing_and_dirty_metadata(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            naming.save(folder,0,'🎵'*100,'a/b')
            with (folder/'songs.jsonl').open('a') as f:
                f.write('{"tick":')
            first,second = naming.filenames(folder,[(0,200),(300,400)])
            self.assertLess(len(first.encode()),256)
            self.assertNotIn('/',first)
            self.assertEqual(second,'Track 002.wav')
            self.assertEqual(naming.fields({'xesam:artist':['A','B']}),('','A, B'))
