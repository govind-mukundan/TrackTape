import ctypes as c
from pathlib import Path
import tempfile
import unittest
import numpy as np
import audio
import naming


class MP3Export(unittest.TestCase):
    def test_bitrate_tags_and_decoding(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            tone = (9000*np.sin(np.arange(96000)*2*np.pi*440/48000)).astype('<i2').repeat(2)
            (folder/'session.pcm').write_bytes(tone.tobytes())
            naming.save(folder,0,'One / Two','Björk')
            dest,n = audio.split(folder,output='mp3')
            self.assertEqual(n,1)
            path = dest/'001 - Björk - One Two.mp3'
            data = path.read_bytes()
            self.assertIn('One / Two'.encode('utf-16'),data)
            self.assertIn('Björk'.encode('utf-16'),data)
            pos = 10 + sum(b << shift for b,shift in zip(data[6:10],(21,14,7,0)))
            # MPEG-1 Layer III, 320 kbps, 48 kHz. Each frame is 960 bytes.
            self.assertEqual((len(data)-pos)%960,0)
            self.assertGreater(len(data)-pos,79000)
            for i in range(pos,len(data),960):
                self.assertEqual(data[i:i+3],bytes.fromhex('ff fb e4'))
            lib = c.CDLL('libsndfile.so.1')
            lib.sf_open.restype = c.c_void_p
            info = (c.c_longlong*8)()
            handle = c.c_void_p(lib.sf_open(bytes(path),0x10,info))
            self.assertTrue(handle)
            try:
                decoded = np.empty_like(tone)
                self.assertEqual(lib.sf_readf_short(handle,c.c_void_p(decoded.ctypes.data),c.c_longlong(96000)),96000)
                self.assertGreater(np.corrcoef(decoded,tone)[0,1],.99)
            finally:
                lib.sf_close(handle)
