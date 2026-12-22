import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import audio
import naming


class Hybrid(unittest.TestCase):
    def test_shift_both_directions_and_gapless(self):
        db = np.r_[np.zeros(300),np.full(100,-90),np.zeros(700)]
        for t in (195,350,422,550):
            with self.subTest(t=t):
                self.assertEqual(list(audio.hybrid_regions(db,-48,1.5,[],[0,t],5)),
                                 [((0,310),0),((390,1100),t)])
        self.assertEqual(list(audio.hybrid_regions(db,-48,1.5,[],[0,550],1)),
                         [((0,550),0),((550,1100),550)])
        self.assertEqual(list(audio.hybrid_regions(np.zeros(800),-48,1.5,[],[0,355],5)),
                         [((0,355),0),((355,800),355)])

    def test_manual_override_and_internal_marker(self):
        spans = list(audio.hybrid_regions(np.zeros(1500),-48,1.5,[200,803],[0,800],5))
        self.assertEqual(spans,
                         [((0,200),0),((200,803),0),((803,1500),800)])

    def test_multi_part_ad_and_preserved_pause(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            tone = b'\x00\x20'*(audio.BLOCK//2)*100
            quiet = bytes(audio.BLOCK*100)
            (d/'session.pcm').write_bytes(quiet.join([tone]*5))
            for t,title in [(0,'A'),(422,'Advertisement'),(822,'B')]:
                naming.save(d,t,title,'Band')
            (d/'player.txt').write_text('422 822')
            legacy,_ = audio.analyze(d,mode=audio.LEGACY)
            self.assertEqual(len(legacy),4)
            rows,_ = audio.analyze(d)
            self.assertEqual([(span,t[1],t[4]) for span,t in rows],
                             [((0,310),'A',0),((790,900),'B',822)])
            self.assertFalse((d/'Tracks').exists())

    def test_missing_metadata_fallback(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'session.pcm').write_bytes(b'\x00\x20'*audio.BLOCK*200)
            (d/'player.txt').write_text('200')
            naming.save(d,0,'First','Band')
            self.assertEqual(audio.analyze(d),audio.analyze(d,mode=audio.LEGACY))
