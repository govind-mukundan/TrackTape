import virtual, subprocess,time,tempfile,threading,audio
from pathlib import Path
import numpy as np
import wave

v=virtual.Outputs()
with tempfile.TemporaryDirectory() as tmp:
    chrome = rec = None
    try:
        serial=v.start()
        time.sleep(.5)
        default=subprocess.check_output(['wpctl','inspect','@DEFAULT_AUDIO_SINK@'],text=True)
        assert 'tracktape_music' not in default
        path=Path(tmp)/'tone.wav'
        with wave.open(str(path),'wb') as f:
            f.setparams((2,2,48000,0,'NONE',''))
            f.writeframes((1500*np.sin(np.arange(48000*5)*2*np.pi*440/48000)).astype('<i2').repeat(2).tobytes())
        rec=audio.capture(serial,None)
        data=bytearray()
        thread=threading.Thread(target=lambda:data.extend(rec.stdout.read()))
        thread.start()
        chrome=virtual.browser(Path(tmp)/'profile',path.as_uri())
        time.sleep(6)
    finally:
        for p in [chrome,rec]:
            if p:
                p.terminate()
                p.wait(timeout=5)
        v.close()
    thread.join()
    print(len(data),max(np.frombuffer(data,dtype='<i2'),default=0))
    assert np.max(np.frombuffer(data,dtype='<i2'))>100
