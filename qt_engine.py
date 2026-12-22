"""Capture and export workers. Only the GUI thread updates Qt widgets."""
import json
import threading
import time

import numpy as np
from PySide6.QtCore import QObject, Signal
import audio
import detection


def peaks(block):
    samples = np.frombuffer(block[:len(block)//4*4], '<i2').reshape(-1,2)
    peak = np.max(np.abs(samples.astype(float)),axis=0)
    return tuple(20*np.log10(np.maximum(peak,1)/32768))


def latest_song(folder):
    try:
        with (folder/'songs.jsonl').open('rb') as f:
            f.seek(max(0,f.seek(0,2)-65536))
            for line in reversed(f.readlines()):
                try:
                    return json.loads(line)
                except ValueError:
                    continue
    except OSError:
        pass
    return {}


class Engine(QObject):
    captured = Signal(str)
    progress = Signal(int,int)
    exported = Signal(str,int,str)

    def reset(self):
        self.count = 0
        self.level = (-96,-96)
        self.last_sound = time.monotonic()
        self.stopping = False

    def start(self,folder,serial,profile):
        self.reset()
        self.folder = folder
        folder.mkdir(parents=True)
        with (folder/'capture.log').open('w') as log:
            self.proc = audio.capture(serial,log)
        threading.Thread(target=self.read,args=(profile,)).start()

    def position(self):
        return self.count//audio.BLOCK

    def stop(self):
        self.stopping = True
        self.proc.terminate()

    def read(self,profile):
        stop = threading.Event()
        watcher = threading.Thread(target=detection.watch,
                                   args=(self.folder,stop,self.position,profile))
        watcher.start()
        error = ''
        try:
            with (self.folder/'session.pcm').open('wb') as out:
                while block := self.proc.stdout.read(5*audio.BLOCK):
                    out.write(block)
                    self.count += len(block)
                    if len(block)>=4:
                        self.level = peaks(block)
                        if max(self.level)>-60:
                            self.last_sound = time.monotonic()
        except Exception as exc:
            error = str(exc)
        finally:
            stop.set()
            self.proc.stdout.close()
            if self.proc.poll() is None:
                self.proc.terminate()
            self.proc.wait()
            watcher.join()
            if not self.stopping and not error:
                error = 'Recording output disconnected. Check capture.log or use Split again.'
            self.captured.emit(error)

    def export(self,folder,options):
        def work():
            try:
                files = []
                path,n = audio.split(folder,progress=self.progress.emit,exported_paths=files,**options)
                manifest = folder/"qt-exports.json"
                try:
                    previous = json.loads(manifest.read_text())
                except (OSError,ValueError):
                    previous = []
                if isinstance(previous,list):
                    files.extend(p for p in previous if isinstance(p,str) and p not in files)
                try:
                    temp = manifest.with_suffix('.tmp')
                    temp.write_text(json.dumps(files))
                    temp.replace(manifest)
                except OSError:
                    pass  # An unwritable history index must not invalidate completed exports.
                self.exported.emit(str(path),n,'')
            except Exception as exc:
                self.exported.emit('',0,str(exc))
        threading.Thread(target=work).start()
