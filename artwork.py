"""Store small copies of player-supplied covers while they are available."""
import base64
import io
from pathlib import Path
from urllib.parse import unquote, urlsplit

MAX_BYTES = 100_000
MAX_INPUT = 8_000_000


def thumbnail(uri):
    from PIL import Image
    url = urlsplit(uri)
    if url.scheme == 'file' and url.netloc in ('','localhost'):
        path = Path(unquote(url.path))
        if not path.is_absolute() or not path.is_file() or path.stat().st_size > MAX_INPUT:
            return None
        with path.open('rb') as f:
            raw = f.read(MAX_INPUT+1)
    elif uri.startswith('data:image/') and len(uri) < 11_000_000:
        header, data = uri.split(',',1)
        if not header.endswith(';base64'):
            return None
        raw = base64.b64decode(data,validate=True)
    else:
        return None
    if len(raw)>MAX_INPUT:
        return None
    with Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP','GIF']) as image:
        if image.width*image.height > 16_000_000:
            return None
        for side,quality in [(600,85),(500,78),(360,70),(240,65)]:
            image.thumbnail((side,side))
            buf = io.BytesIO()
            image.convert('RGB').save(buf,'JPEG',quality=quality,optimize=True)
            if buf.tell()<=MAX_BYTES:
                return buf.getvalue()


def cache(folder, tick, uri):
    if not uri:
        return
    try:
        data = thumbnail(uri)
        if data:
            covers = folder/'covers'
            covers.mkdir(exist_ok=True)
            (covers/f'{tick}.jpg').write_bytes(data)
    except Exception:
        # Unavailable Pillow, invalid images and expired URLs are nonfatal.
        return


def read(folder, tick):
    if tick is not None:
        try:
            with (folder/'covers'/f'{tick}.jpg').open('rb') as f:
                data = f.read(MAX_BYTES+1)
            if len(data)<=MAX_BYTES and data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
                return data
        except OSError:
            pass
    return b''
