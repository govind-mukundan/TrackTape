"""Stream stereo signed 16-bit PCM through the system LAME library."""
import ctypes as c


def tags(title, artist, number, album='', cover=b''):
    frames = bytearray()
    for key, value in [(b'TIT2',title),(b'TPE1',artist),(b'TALB',album),(b'TRCK',str(number))]:
        if value:
            data = b'\x01' + value.replace('\0','').encode('utf-16')
            frames.extend(key + len(data).to_bytes(4,'big') + b'\0\0' + data)
    if cover:
        data = b'\x00image/jpeg\x00\x03\x00' + cover
        frames.extend(b'APIC' + len(data).to_bytes(4,'big') + b'\0\0' + data)
    size = bytes((len(frames)>>i)&127 for i in (21,14,7,0))
    return b'ID3\x03\0\0' + size + frames


def encode(path, chunks, rate, title, artist, number, album='', cover=b''):
    lib = c.CDLL('libmp3lame.so.0')
    lib.lame_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.lame_init())
    if not ctx:
        raise RuntimeError('Could not initialize LAME')

    def call(fn, *args):
        result = fn(ctx,*args)
        if result < 0:
            raise RuntimeError(f'{fn.__name__} failed ({result})')
        return result

    created = None
    try:
        call(lib.lame_set_num_channels,2)
        call(lib.lame_set_in_samplerate,rate)
        call(lib.lame_set_out_samplerate,rate)
        call(lib.lame_set_VBR,0)
        call(lib.lame_set_brate,320)
        call(lib.lame_init_params)
        buf = c.create_string_buffer(65536)
        candidate = path
        suffix = 1
        while True:
            try:
                stream = candidate.open('xb')
                created = candidate
                break
            except FileExistsError:
                suffix += 1
                candidate = path.with_name(f'{path.stem} ({suffix}).mp3')
        with stream as out:
            out.write(tags(title,artist,number,album,cover))
            start = out.tell()
            for block in chunks:
                for i in range(0,len(block),65536):
                    pcm = block[i:i+65536]
                    count = call(lib.lame_encode_buffer_interleaved,pcm,len(pcm)//4,buf,len(buf))
                    out.write(buf.raw[:count])
            count = call(lib.lame_encode_flush,buf,len(buf))
            out.write(buf.raw[:count])
            # Replace the reserved Info frame with duration and gapless padding.
            lib.lame_get_lametag_frame.restype = c.c_size_t
            count = call(lib.lame_get_lametag_frame,buf,c.c_size_t(len(buf)))
            if not 0 < count <= len(buf):
                raise RuntimeError('Missing LAME Info frame')
            out.seek(start)
            out.write(buf.raw[:count])
        return created
    except BaseException:
        if created is not None:
            created.unlink(missing_ok=True)
        raise
    finally:
        lib.lame_close(ctx)
