from pathlib import Path
import mp3
import artwork
import naming
import detection
import json
import subprocess
import wave
import numpy as np

RATE = 48000
FRAME = 4
WINDOW = RATE // 50
BLOCK = WINDOW * FRAME


def output_devices():
    nodes = json.loads(subprocess.check_output(['pw-dump']))
    sinks = {}
    for node in nodes:
        p = (node.get('info') or {}).get('props', {})
        if p.get('media.class') == 'Audio/Sink':
            sinks[str(p['object.serial'])] = (p['node.name'], p.get('node.description') or p['node.name'])
    return sinks


def outputs():
    return {serial: label for serial, (_, label) in output_devices().items()}


def capture(serial, errors):
    return subprocess.Popen([
        'pw-record', '--target', serial, '-P',
        '{ stream.capture.sink = true node.dont-reconnect = true node.dont-fallback = true }',
        '--rate', str(RATE), '--channels', '2', '--format', 's16', '--raw', '-'
    ], stdout=subprocess.PIPE, stderr=errors)


def levels(data):
    samples = np.frombuffer(data, dtype='<i2').astype(float)
    power = np.mean(samples.reshape(-1, WINDOW*2)**2, axis=1)
    return 10*np.log10(np.maximum(power, .001)/32768**2)


def regions(db, threshold, gap, markers):
    # Partition at manual marks first, so even a continuous mix can be cut.
    edges = sorted({0, len(db), *(m for m in markers if 0 < m < len(db))})
    for start, end in zip(edges, edges[1:]):
        active = np.flatnonzero(db[start:end] >= threshold) + start
        if not active.size:
            continue
        breaks = np.flatnonzero(np.diff(active)-1 >= round(gap*50))+1
        for part in np.split(active, breaks):
            # Keep up to 200 ms on each side for fades.
            yield max(start, int(part[0])-10), min(end, int(part[-1])+11)


def player_cuts(db, threshold, gap, manual, reported):
    """Discard late player updates that duplicate a quiet-gap split."""
    active = np.flatnonzero(db >= threshold)
    starts = active[1:][np.diff(active)-1 >= round(gap*50)]
    for m in reported:
        if not 0 < m < len(db) or any(abs(m-u) <= 150 for u in manual):
            continue
        i = np.searchsorted(starts, m) - 1
        # Require uninterrupted sound from a real post-gap onset through
        # the marker. Keep isolated markers in gapless music and manual cuts.
        if i >= 0 and m-starts[i] <= 50 and np.all(db[starts[i]:m+1] >= threshold):
            continue
        yield m


HYBRID = 0
LEGACY = 4


def hybrid_regions(db, threshold, gap, manual, events, tolerance):
    """Yield trimmed spans and original metadata keys in 20 ms units."""
    active = np.flatnonzero(db >= threshold)
    if not active.size:
        return
    breaks = np.flatnonzero(np.diff(active)-1 >= round(gap*50))
    gaps = [(int(active[i])+1,int(active[i+1])) for i in breaks]
    window = round(tolerance*50)
    manual = sorted({m for m in manual if 0 < m < len(db)})
    ticks = sorted(events)
    # Associate each boundary with the incoming song, even when the
    # original notification is outside the trimmed audio interval.
    edges = {0:ticks[0]}
    for i,t in enumerate(ticks[1:],1):
        # A single gap or manual mark must not consume two player changes.
        low = (ticks[i-1]+t)//2+1
        high = (t+ticks[i+1])//2 if i+1<len(ticks) else len(db)-1
        override = [m for m in manual if low<=m<=high and abs(t-m)<=150]
        if override:
            cut = min(override,key=lambda m:abs(m-t))
        else:
            candidates = []
            for left,right in gaps:
                # Preserve a marker already in the gap. Otherwise allow
                # 200 ms of padding on both sides of the quiet boundary.
                if left <= t <= right:
                    candidates.append((0,t))
                elif right < t and t-right <= window and low <= right-10:
                    candidates.append((t-right,right-10))
                elif t < left and left-t <= window and left+10 <= high:
                    candidates.append((left-t,left+10))
            cut = min(candidates,default=(0,t))[1]
        edges[cut] = t

    points = sorted(set(edges).union(manual,[len(db)]))
    for left,right in zip(points,points[1:]):
        if left in edges:
            key = edges[left]
        a,b = np.searchsorted(active,[left,right])
        if a < b:
            start = max(left,int(active[a])-10)
            end = min(right,int(active[b-1])+11)
            yield (start,end),key


def analyze(folder, threshold=-48, gap=1.2, mode=HYBRID, first_number=1,
            title_first=False, tolerance=5):
    """Read-only export plan shared by Split again and the comparison tool."""
    markers = folder/'marks.txt'
    marks = list(map(int, markers.read_text().split())) if markers.exists() else []
    player = folder/'player.txt'
    reported = list(map(int,player.read_text().split())) if player.exists() and mode != 3 else []
    events = naming.load_events(folder)
    # A missing title or change record makes the timeline ambiguous.
    reliable = (mode == HYBRID and bool(events) and all(t>=0 and v[0].strip() for t,v in events.items())
                and set(reported) == set(events)-{min(events)})
    estimate = mode in (HYBRID,1,LEGACY) and not reported and not reliable
    chunks, features = [], []
    with (folder/'session.pcm').open('rb') as src:
        while data := src.read(BLOCK*500):
            if estimate and len(data)>=96000:
                features.append(detection.fingerprints(data))
            chunks.append(levels(data + bytes(-len(data)%BLOCK)))
    if not chunks:
        raise ValueError('No audio received. Check the selected output.')
    db = np.concatenate(chunks)
    aligned = cuts = None
    if reliable:
        aligned = dict(hybrid_regions(db,threshold,gap,marks,events,tolerance))
        spans = list(aligned)
    else:
        if reported:
            marks = marks + list(player_cuts(db, threshold, gap, marks, reported))
        spans = list(regions(db, threshold, gap, marks))
        if features:
            guesses = detection.changes(np.concatenate(features), .72 if mode==1 else 1)
            cuts = [m for m in guesses if any(a+1500<=m<=b-1500 for a,b in spans)]
            spans = list(regions(db, threshold, gap, marks+cuts))
    if not spans:
        raise ValueError('No sound above the threshold. Try a lower dB setting.')
    exports = list(naming.tracks(folder, spans, first_number, title_first, aligned=aligned))
    return exports,cuts


def split(folder, threshold=-48, gap=1.2, mode=HYBRID, output='wav', first_number=1, title_first=False, mp3_dir=None, progress=None, exported_paths=None, tolerance=5):
    exports,cuts = analyze(folder,threshold,gap,mode,first_number,title_first,tolerance)
    if cuts is not None:
        (folder/'estimates.txt').write_text(''.join(f'{m}\n' for m in cuts))
    if not exports:
        raise ValueError('All detected tracks were labelled Advertisement. No files exported.')
    with (folder/'session.pcm').open('rb') as src:
        if output == 'mp3' and mp3_dir:
            dest = Path(mp3_dir)
            if not dest.is_dir():
                raise ValueError('MP3 folder unavailable. Choose another folder and use Split again.')
        else:
            dest = folder/'Tracks'
            i = 1
            while dest.exists():
                i += 1
                dest = folder/f'Tracks {i}'
            dest.mkdir()
        for index, ((a,b), track) in enumerate(exports,first_number):
            if progress:
                progress(index-first_number+1, len(exports))
            stem, title, artist, album, tick = track
            src.seek(a*BLOCK)
            chunks = read_blocks(src, (b-a)*BLOCK)
            if output == 'mp3':
                saved = mp3.encode(dest/(stem+'.mp3'),chunks,RATE,title,artist,index,
                           album,artwork.read(folder,tick))
            else:
                with wave.open(str(dest/(stem+'.wav')), 'wb') as out:
                    out.setparams((2,2,RATE,0,'NONE',''))
                    for buf in chunks:
                        out.writeframesraw(buf)
                saved = dest/(stem+".wav")
            if exported_paths is not None:
                exported_paths.append(str(saved))
    return dest, len(exports)


def read_blocks(src, remaining):
    while remaining and (buf := src.read(min(remaining, BLOCK*500))):
        yield buf
        remaining -= len(buf)
