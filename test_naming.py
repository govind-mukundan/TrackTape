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

    def test_ad_filter_preserves_audio_and_numbering(self):
        import wave
        import mp3
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            parts = [bytes([0,i])*audio.BLOCK*50 for i in (10,20,30)]
            (folder/'session.pcm').write_bytes(b''.join(parts))
            (folder/'player.txt').write_text('100 200')
            for i,title in enumerate(['First',' ADVERTISEMENT ','Advertisement Song']):
                naming.save(folder,i*100,title,'Band')
            dest,count = audio.split(folder)
            self.assertEqual(count,2)
            with wave.open(str(dest/'002 - Band - Advertisement Song.wav')) as w:
                self.assertEqual(w.readframes(w.getnframes()),parts[2])
            dest,count = audio.split(folder,output='mp3')
            self.assertEqual(count,2)
            self.assertTrue((dest/'002 - Band - Advertisement Song.mp3').read_bytes().startswith(
                mp3.tags('Advertisement Song','Band',2)))

    def test_custom_numbers_and_order(self):
        import mp3
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'session.pcm').write_bytes(b'\x00\x20'*audio.BLOCK*150)
            (folder/'player.txt').write_text('100 200')
            for i,title in enumerate(['First','Advertisement','Next']):
                naming.save(folder,i*100,title,'Band')
            dest,n = audio.split(folder,output='mp3',first_number=27,title_first=True)
            self.assertEqual(n,2)
            for i,title in enumerate(['First','Next'],27):
                p = dest/f'{i:03} - {title} - Band.mp3'
                self.assertTrue(p.read_bytes().startswith(mp3.tags(title,'Band',i)))
            dest,n = audio.split(folder,first_number=999)
            self.assertTrue((dest/'1000 - Band - Next.wav').exists())
            self.assertEqual(naming.filename_stem(27,'Solo','',True),'027 - Solo')
            self.assertEqual(naming.filename_stem(28,'','',True),'Track 028')

    def test_external_folder(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            library = folder/'My Music'
            library.mkdir()
            (folder/'session.pcm').write_bytes(b'\x00\x20'*audio.BLOCK*50)
            original = library/'Track 001.mp3'
            original.write_bytes(b'keep')
            dest,n = audio.split(folder,output='mp3',mp3_dir=str(library))
            self.assertEqual((dest,n),(library,1))
            self.assertEqual(original.read_bytes(),b'keep')
            self.assertTrue((library/'Track 001 (2).mp3').read_bytes().startswith(b'ID3'))
            self.assertFalse((folder/'Tracks').exists())
            self.assertEqual(audio.split(folder,mp3_dir=library)[0],folder/'Tracks')
            with self.assertRaises(ValueError):
                audio.split(folder,output='mp3',mp3_dir=folder/'unmounted')
