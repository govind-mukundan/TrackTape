import json
import os
from pathlib import Path
import subprocess
import virtual

CONFIG = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'tracktape'/'settings.json'
ECHO = 'bluez_output.00_00_00_00_00_00'


def load():
    try:
        values = json.loads(CONFIG.read_text())
        if (type(values['listen']) is bool and 0.4 <= values['gap'] <= 30
                and -90 <= values['threshold'] <= -10 and type(values['mode']) is int
                and 0 <= values['mode'] <= 3):
            return values
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return dict(listen=False, gap=1.2, threshold=-48, mode=0)


def save(listen, gap, threshold, mode, output=None, first_number=None, title_first=False, mp3_dir=None):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix('.tmp')
    values = dict(listen=listen, gap=gap, threshold=threshold, mode=mode)
    if mp3_dir:
        values['mp3_dir'] = str(mp3_dir)
    if output:
        values['output'] = output
    if first_number is not None:
        values.update(first_number=first_number, title_first=title_first)
    tmp.write_text(json.dumps(values))
    tmp.replace(CONFIG)


class Monitor:
    def __init__(self):
        self.proc = self.targets = None

    def stop(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
            self.proc = self.targets = None

    def update(self, enabled):
        if not enabled:
            self.stop()
            return 'Listening off'
        sinks = virtual.sinks()
        source = sinks.get(virtual.NAME)
        speaker = next((serial for name,serial in sinks.items()
                        if name == ECHO or name.startswith(ECHO+'.')),None)
        if self.targets != (source,speaker):
            self.stop()
        if not source:
            return 'Waiting for TrackTape Virtual Output'
        if not speaker:
            return 'Waiting for Echo Dot-6BU'
        if self.proc is not None:
            if self.proc.poll() is None:
                return 'Listening on Echo Dot-6BU'
            self.stop()
            return 'Listening interrupted • retrying'
        # Pin both ends to their current serials. Never fall back to the default sink.
        self.proc = subprocess.Popen([
            'pw-loopback','-n','TrackTapeListen','-C',source,'-P',speaker,
            '-i','{ stream.capture.sink=true node.dont-fallback=true node.dont-reconnect=true }',
            '-o','{ node.dont-fallback=true node.dont-reconnect=true }'])
        self.targets = (source,speaker)
        return 'Connecting to Echo Dot-6BU…'
