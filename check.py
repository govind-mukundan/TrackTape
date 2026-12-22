import tempfile
import time
import audio
import numpy as np
import subprocess
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    serial, = [k for k,v in audio.outputs().items() if v == 'Dummy Output']
    with (folder/'log').open('w') as log:
        rec = audio.capture(serial,log)
        try:
            import threading
            data = bytearray()
            thread = threading.Thread(target=lambda: data.extend(rec.stdout.read()))
            thread.start()
            time.sleep(.4)
            tone = (2500*np.sin(np.arange(48000)*.08)).astype('<i2').repeat(2).tobytes()
            subprocess.run(['pw-play','--target',serial,'--raw','--rate','48000','--channels','2','--format','s16','-'],input=tone+bytes(288000)+tone,check=True,timeout=6)
        finally:
            rec.terminate()
            rec.wait(timeout=2)
            thread.join()
            print(len(data), (folder/'log').read_text())
    (folder/'session.pcm').write_bytes(data)
    print(audio.split(folder))
