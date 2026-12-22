"""Opt-in integration check. Opens real Qt and a disposable browser profile."""
import subprocess
import threading
import http.server
import json
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

import listening
import virtual
from qt_app import Studio


def wait_for(predicate, timeout=10):
    deadline = time.monotonic()+timeout
    while not predicate():
        if time.monotonic()>deadline:
            raise TimeoutError('UI did not reach expected state')
        QTest.qWait(50)


def firefox_page(tone):
    page = b"""<!doctype html><title>TrackTape audio test</title>
    <h1>TrackTape audio test</h1><audio controls src="/tone.wav"></audio>
    <script>
    navigator.mediaSession.metadata = new MediaMetadata({title:"Stereo check",artist:"TrackTape"});
    const audio = document.querySelector("audio");
    setTimeout(()=>audio.play().then(()=>fetch("/playing")).catch(e=>fetch("/error-"+e.name)),1200)
    </script>"""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/tone.wav':
                body, kind = tone.read_bytes(), 'audio/wav'
            else:
                body, kind = page, 'text/html'
            self.send_response(200)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    server = http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server


def routes():
    nodes = json.loads(subprocess.check_output(['pw-dump']))
    props = {n['id']:(n.get('info') or {}).get('props',{}) for n in nodes}
    result = {}
    for n in nodes:
        link = n.get('info') or {}
        src = props.get(link.get('output-node-id'),{})
        dst = props.get(link.get('input-node-id'),{})
        if src.get('media.class')=='Stream/Output/Audio' and dst.get('media.class')=='Audio/Sink':
            result[src['object.serial']] = dst['node.name']
    return result


def main():
    firefox = '--firefox' in sys.argv
    app = QApplication([])
    app.setStyle('Fusion')
    baseline = routes()
    assert not any(s.startswith(virtual.NAME) for s in virtual.sinks()), 'Close the other recorder first'
    parent = Path.home()/'snap/firefox/common' if firefox else None
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        root = Path(tmp)
        listening.CONFIG = root/'settings.json'
        tone = root/'tone.wav'
        def samples(freq):
            t = np.arange(48000*3)/48000
            left = np.sin(2*np.pi*freq*t)*1200
            return np.column_stack([left,left/2]).astype('<i2').tobytes()
        with wave.open(str(tone),'wb') as out:
            out.setparams((2,2,48000,0,'NONE',''))
            out.writeframes(samples(440)+bytes(384000)+samples(660))
        profile = root/('firefox' if firefox else 'chrome')
        if firefox:
            # A fresh Firefox profile otherwise blocks automatic audio playback.
            profile.mkdir(mode=0o700)
            (profile/'user.js').write_text(
                'user_pref("media.autoplay.default", 0);\n'
                'user_pref("browser.shell.checkDefaultBrowser", false);\n'
                'user_pref("browser.aboutwelcome.enabled", false);\n')
            virtual.firefox_profile = lambda:profile
            launch_firefox = virtual.firefox
            server = firefox_page(tone)
            virtual.firefox = lambda path,sink:launch_firefox(path,f'http://127.0.0.1:{server.server_port}/',sink=sink)
        original_browser = virtual.browser
        virtual.browser = lambda _:original_browser(profile)
        w = Studio(root/'sessions')
        w.setWindowTitle('TrackTape Qt • Live test')
        w.show()
        try:
            QTest.qWait(350)
            w.routes['Firefox' if firefox else 'Chrome'][1].click()
            assert w.source.currentText()==virtual.LABEL, w.status.text()
            w.profile = profile
            w.first.setValue(64)
            w.set_directory(str(root))
            w.record.click()
            assert w.state=='live',w.status.text()
            if firefox:
                def firefox_signal():
                    if not w.browser_process or w.browser_process.poll() is not None:
                        raise RuntimeError('Firefox exited before playback. Check launcher diagnostics.')
                    return max(w.meter.values)>-45
                wait_for(firefox_signal,20)
                current = routes()
                print('Firefox peaks',w.meter.values)
                assert virtual.owns_profile(w.browser_process.pid,profile)
                assert w.firefox_sink in current.values(), current
                assert all(current.get(k,v)==v for k,v in baseline.items()), (baseline,current)
                print('Dedicated Firefox isolated from previous streams')
                QTest.qWait(8500)
                print('Firefox metadata', (w.folder/'songs.jsonl').exists())
                w.record.click()
                wait_for(lambda:w.state=='idle')
                print(w.status.text())
                paths=sorted(root.glob('*.mp3'))
                assert len(paths)==2
                assert paths[0].name=='064 - TrackTape - Stereo check.mp3',paths
                print('Firefox metadata and export verified')
                return
            wait_for(lambda:w.warning.isVisible(),8)
            print('Silence warning OK')
            speaker = w.listener.findData(listening.TEST_SPEAKER) if listening.TEST_SPEAKER else -1
            if speaker>=0:
                w.listener.setCurrentIndex(speaker)
                w.pick_speaker()
                QTest.qWait(650)
                links = subprocess.check_output(['pw-link','-l'],text=True)
                assert 'TrackTapeListen' in links and 'pw-record' in links
                w.listener.setCurrentIndex(0)
                w.pick_speaker()
                QTest.qWait(350)
                links = subprocess.check_output(['pw-link','-l'],text=True)
                assert 'TrackTapeListen' not in links and 'pw-record' in links
                print('Monitoring on/off during silence OK')
            opener = original_browser(profile,tone.as_uri())
            opener.wait(timeout=5)
            wait_for(lambda:max(w.meter.values)>-45)
            QTest.qWait(350)
            print('Peak dB', w.meter.values)
            assert not w.warning.isVisible()
            print('Profile matched',virtual.owns_profile(w.browser_process.pid,profile))
            w.compact.click()
            QTest.qWait(250)
            w.compact.click()
            w.theme.click()
            QTest.qWait(8300)
            print('Timer',w.clock.text(),'metadata', (w.folder/'songs.jsonl').exists())
            w.record.click()
            wait_for(lambda:w.state=='idle')
            print(w.status.text())
            assert (w.folder/'songs.jsonl').exists()
            paths=sorted(root.glob('*.mp3'))
            print([(p.name[:9],p.stat().st_size) for p in paths])
            assert len(paths)==2 and all(p.name.startswith((f'{i:03} -',f'Track {i:03}')) for i,p in enumerate(paths,64))
            w.format.setCurrentIndex(1)
            w.retry.click()
            wait_for(lambda:w.state=='idle')
            print(w.status.text())
            tracks=sorted(w.destination.glob('*.wav'))
            assert len(tracks)==2
            for p,freq in zip(tracks,[440,660]):
                with wave.open(str(p)) as f:
                    x=np.frombuffer(f.readframes(f.getnframes()),'<i2')[::2]
                    peak=np.argmax(abs(np.fft.rfft(x)))*48000/len(x)
                    print('Recovered Hz',peak)
                    assert abs(peak-freq)<2
            assert w.tracks.count()==4
            print('Live test passed')
        finally:
            if firefox:
                server.shutdown()
                server.server_close()
            if w.state=='live':
                w.record.click()
            if w.browser_process and w.browser_process.poll() is None:
                w.browser_process.terminate()
                w.browser_process.wait(timeout=8)
            wait_for(lambda:w.state=='idle')
            w.close()
            QTest.qWait(400)
            assert not any(s.startswith(virtual.NAME) for s in virtual.sinks())


if __name__=='__main__':
    main()
