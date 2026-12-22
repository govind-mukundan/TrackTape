import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
import audio
import wave


class Detection(unittest.TestCase):
    def test_transitions(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            t = np.arange(48000)/48000
            a,b = [np.sin(2*np.pi*f*t)*9000 for f in (220,990)]
            for fade in (0,8):
                with (folder/'session.pcm').open('wb') as f:
                    for second in range(100):
                        mix = np.clip((second+t-50)/fade+.5,0,1) if fade else int(second>=50)
                        f.write(((1-mix)*a+mix*b).astype('<i2').repeat(2).tobytes())
                dest,n = audio.split(folder)
                self.assertEqual(n,2)
                with wave.open(str(dest/'Track 001.wav')) as track:
                    self.assertAlmostEqual(track.getnframes()/48000,50,delta=2)
            (folder/'player.txt').write_text('2000')
            dest,n = audio.split(folder)
            self.assertEqual(n,2)
            with wave.open(str(dest/'Track 001.wav')) as track:
                self.assertEqual(track.getnframes(),40*48000)
            self.assertEqual(audio.split(folder,mode=3)[1],1)
