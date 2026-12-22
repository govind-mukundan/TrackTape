import virtual
import naming
import artwork
from concurrent.futures import ThreadPoolExecutor
import numpy as np

# Half-second fingerprints: average normalized spectral energy plus pitch classes.
def fingerprints(data):
    x = np.frombuffer(data, '<i2')
    n = len(x)//48000
    x = x[:n*48000].reshape(n,6,4000,2).astype(np.float32)
    power = (abs(np.fft.rfft(x*np.hanning(4000).astype('f')[None,None,:,None],axis=2))**2).sum(axis=3)
    spectrum = np.sqrt(power[:,:,4:1500]).mean(axis=1)
    hz = np.arange(4,1500)*12
    bands = np.geomspace(48,18000,33)
    pitch = np.round(12*np.log2(hz/440)) % 12
    def features(groups):
        v = np.stack([spectrum[:,mask].sum(axis=1) for mask in groups],axis=1)
        v = np.sqrt(v)
        return v / np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-8)
    return np.hstack([features([(hz>=a)&(hz<b) for a,b in zip(bands,bands[1:])]),
                      .55*features([(pitch==i)&(hz<1500) for i in range(12)])])


def changes(features, sensitivity):
    # Compare both short and sustained changes, allowing for overlapping fades.
    x = np.asarray(features,dtype=float)
    if len(x)<120:
        return []
    totals = np.vstack([np.zeros(x.shape[1]),x.cumsum(axis=0)])
    centers = np.arange(60,len(x)-59)
    def distance(w):
        return np.linalg.norm(totals[centers+w]+totals[centers-w]-2*totals[centers],axis=1)/w
    score = .45*distance(16)+.55*distance(48)
    base = np.median(score)
    cutoff = max(.125,min(base+3*np.median(abs(score-base)),base*1.6+.08)) * sensitivity
    peaks = np.where((score>=cutoff)&(score>=np.roll(score,1))&(score>np.roll(score,-1)))[0]
    accepted = []
    for i in peaks[np.argsort(-score[peaks])]:
        if all(abs(i-j)>=60 for j in accepted):
            accepted.append(int(i))
    return sorted(int(centers[i])*25 for i in accepted)


def watch(folder, stop, position, profile=None):
    with ThreadPoolExecutor(max_workers=1) as covers:
        _watch(folder, stop, position, profile, covers)


def _watch(folder, stop, position, profile, covers):
    from gi.repository import Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION,None)
    except GLib.Error:
        return
    def call(name,path,interface,method,args=None):
        return bus.call_sync(name,path,interface,method,args,None,
                             Gio.DBusCallFlags.NO_AUTO_START,500,None).unpack()[0]
    player = previous = pending = None
    saved = last_art = None
    while not stop.is_set():
        try:
            if not player:
                names = call('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','ListNames')
                names = [s for s in names if s.startswith('org.mpris.MediaPlayer2.')]
            else:
                names = [player]
            for name in names:
                if profile in ('existing-firefox','existing-chrome'):
                    browser = profile.split('-')[1]
                    service = name.lower().split('.')[3]
                    if service != browser and not (browser=='chrome' and service=='chromium'):
                        continue
                elif profile:
                    pid = call('org.freedesktop.DBus','/org/freedesktop/DBus',
                               'org.freedesktop.DBus','GetConnectionUnixProcessID',
                               GLib.Variant('(s)',(name,)))
                    if not virtual.owns_profile(pid,profile):
                        if name == player:
                            player = previous = pending = None
                        continue
                props = call(name,'/org/mpris/MediaPlayer2','org.freedesktop.DBus.Properties',
                             'GetAll',GLib.Variant('(s)',('org.mpris.MediaPlayer2.Player',)))
                if props.get('PlaybackStatus')!='Playing':
                    continue
                meta = props.get('Metadata',{})
                key = meta.get('xesam:title') or meta.get('mpris:trackid')
                if not key:
                    continue
                player = name
                if previous is None:
                    onset = position()
                if previous is None or key==previous:
                    previous,pending = key,None
                elif pending and pending[0]==key:
                    onset = pending[1]
                    with (folder/'player.txt').open('a') as f:
                        print(pending[1],file=f)
                    previous,pending = key,None
                else:
                    pending = (key,position())
                if pending is None:
                    album = meta.get('xesam:album') or ''
                    song = (onset, *naming.fields(meta), album)
                    art = (onset, meta.get('mpris:artUrl'))
                    if art[1] and art != last_art:
                        covers.submit(artwork.cache, folder, *art)
                        last_art = art
                    if song != saved:
                        try:
                            naming.save(folder, *song)
                        except OSError:
                            pass  # Naming must never interrupt boundary detection.
                        saved = song
                break
        except GLib.Error:
            player = previous = pending = None
        stop.wait(.25 if player else 1)
