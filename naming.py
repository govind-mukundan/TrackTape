"""Local player metadata, timed in the same 20 ms units as player.txt."""
import json
import re
from pathlib import Path


def fields(meta):
    artists = meta.get('xesam:artist') or []
    if isinstance(artists, str):
        artists = [artists]
    return (meta.get('xesam:title') or '').strip(), ', '.join(
        a.strip() for a in artists if isinstance(a, str) and a.strip())


def save(folder, tick, title, artist, album=''):
    with (folder/'songs.jsonl').open('a', encoding='utf8') as f:
        print(json.dumps(dict(tick=tick, title=title, artist=artist, album=album), ensure_ascii=False), file=f)


def clean(text, budget):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', ' ', text)
    return ' '.join(text.split()).encode('utf8')[:budget].decode('utf8','ignore').strip(' .')


def next_mp3_number(directory):
    """Find the next filename prefix, including TrackTape's untitled files."""
    highest = 0
    for path in Path(directory).iterdir():
        if path.suffix.casefold() != '.mp3' or not path.is_file():
            continue
        match = re.match(r'^(?:track\s+)?([0-9]+)(?=$|[ ._–—-])', path.stem, re.I)
        if match:
            highest = max(highest, int(match[1]))
    return highest + 1


def filename_stem(number, title, artist, title_first=False):
    t, a = clean(title,140), clean(artist,80)
    if not t:
        return f'Track {number:03}'
    fields = (t,a) if title_first else (a,t)
    return f'{number:03} - ' + ' - '.join(filter(None, fields))


def load_events(folder):
    events = {}
    path = folder/'songs.jsonl'
    if path.exists():
        for line in path.read_text(encoding='utf8', errors='replace').splitlines():
            try:
                item = json.loads(line)
                if type(item['tick']) is int and isinstance(item['title'],str) and isinstance(item['artist'],str):
                    events[item['tick']] = item['title'], item['artist'], item.get('album','')
            except (ValueError, KeyError, TypeError):
                continue
    return events


def tracks(folder, spans, first_number=1, title_first=False, *, aligned=None):
    events = load_events(folder)
    previous_end = 0
    index = first_number - 1
    for start,end in spans:
        # Accept updates during the preceding gap or shortly after the onset.
        # Never carry a stale title across a silence-only split.
        if aligned is not None:
            tick = aligned[(start,end)]
        else:
            tick = max((t for t in events if previous_end <= t < end and t <= start+60),default=None)
        previous_end = end
        title, artist, album = events.get(tick, ('','',''))
        if title.strip().casefold() == 'advertisement':
            continue
        index += 1
        stem = filename_stem(index, title, artist, title_first)
        yield (start,end), (stem, title, artist, album if isinstance(album,str) else '', tick)


def filenames(folder, spans):
    for _, (stem, *_) in tracks(folder, spans):
        yield stem+'.wav'
