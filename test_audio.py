import unittest
from pathlib import Path
import tempfile
import wave
import audio


class TestSplit(unittest.TestCase):
    def test_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tone = b'\x00\x20'*(audio.BLOCK//2)*100
            quiet = bytes(audio.BLOCK*65)
            raw = folder/'session.pcm'
            raw.write_bytes(tone+quiet+tone)
            dest,n = audio.split(folder)
            self.assertEqual(n,2)
            dest2,n = audio.split(folder,gap=2)
            self.assertEqual(n,1)
            self.assertNotEqual(dest,dest2)
            raw.write_bytes(tone+tone)
            (folder/'marks.txt').write_text('100')
            dest3,n = audio.split(folder)
            self.assertEqual(n,2)
            for path in dest3.glob('*.wav'):
                with wave.open(str(path)) as f:
                    self.assertEqual(f.readframes(f.getnframes()),tone)
            raw.write_bytes(quiet)
            with self.assertRaises(ValueError):
                audio.split(folder)


if __name__ == '__main__':
    unittest.main()
