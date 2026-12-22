import tempfile
import time
import subprocess
from pathlib import Path
import listening
import virtual
import audio

if not listening.TEST_SPEAKER:
    raise SystemExit('Set TRACKTAPE_TEST_SPEAKER to the listening device key first.')

with tempfile.TemporaryDirectory() as d:
    listening.CONFIG = Path(d)/'settings.json'
    listening.save(True, 2.4, -56, 1)
    assert listening.load()==dict(listen=True,gap=2.4,threshold=-56,mode=1)
    v = virtual.Outputs()
    m = listening.Monitor()
    rec = None
    try:
        assert virtual.NAME not in virtual.sinks()
        serial = v.start()
        rec = audio.capture(serial,None)
        with open('/dev/null','wb') as discard:
            import threading, shutil
            thread = threading.Thread(target=shutil.copyfileobj,args=(rec.stdout,discard),daemon=True)
            thread.start()
            try:
                for enabled in [True,False,True,False]:
                    if enabled:
                        target = next(v for k,v in virtual.sinks().items() if listening.device_key(k)==listening.TEST_SPEAKER)
                        print(m.update(serial,target,listening.TEST_SPEAKER))
                    else:
                        m.stop()
                    time.sleep(.6)
                    links=subprocess.check_output(['pw-link','-l'],text=True)
                    print([line for line in links.splitlines() if 'TrackTapeListen' in line or 'pw-record' in line])
                    assert ('TrackTapeListen' in links)==enabled
                    assert rec.poll() is None and 'pw-record' in links
                    if enabled:
                        for channel in ('FL','FR'):
                            assert f'-> input.TrackTapeListen:input_{channel}' in links
                            assert f'<- output.TrackTapeListen:output_{channel}' in links
            finally:
                rec.terminate()
                rec.wait()
                thread.join(2)
    finally:
        m.stop()
        v.close()
