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


class PlayerTiming(unittest.TestCase):
    def test_late_change_and_unrelated_splits(self):
        # 440 ms late notification, then a real gapless change and a quiet gap.
        db = np.r_[np.full(200,-20),np.full(172,-90),np.full(600,-25),
                   np.full(90,-90),np.full(250,-20)]
        cuts = list(audio.player_cuts(db,-48,1.2,[],[394,700]))
        self.assertEqual(cuts,[700])
        self.assertEqual(list(audio.regions(db,-48,1.2,cuts)),
                         [(0,210),(362,700),(700,982),(1052,1312)])
        self.assertEqual(list(audio.player_cuts(db,-48,1.2,[],[25,423])),[25,423])
        db[390] = -80
        self.assertEqual(list(audio.player_cuts(db,-48,1.2,[],[394])),[394])

    def test_manual_boundary_survives(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sound = b'\x00\x20'*(audio.BLOCK//2)
            (folder/'session.pcm').write_bytes(sound*100+bytes(100*audio.BLOCK)+sound*200)
            (folder/'player.txt').write_text('222')
            self.assertEqual(audio.split(folder)[1],2)
            (folder/'marks.txt').write_text('222')
            self.assertEqual(audio.split(folder)[1],3)
