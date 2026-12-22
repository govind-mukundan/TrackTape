# TrackTape

TrackTape records playback from a Linux audio output, finds song boundaries and exports individual tracks. Record a browser through a virtual speaker while your other applications keep using their usual speakers. Choose a listening device independently or record in silence.

**Tested with Firefox on Ubuntu**, including a live test with the Firefox Snap, a dedicated profile, stereo playback, media metadata and MP3 export. Chrome routing is also supported. The desktop interface uses PySide6. The audio backend requires Linux with PipeWire and WirePlumber.

![TrackTape recording from Firefox with independent listening output and stereo meters](docs/recording.png)

## Responsible use

Only record material you own or have permission to record. Respect copyright, applicable laws and the terms of the service you use. **Do not use TrackTape to bypass DRM, defeat access controls or copy protected content without authorization.** The software license grants no rights to music, recordings or artwork.

## Install on Ubuntu

Use a desktop session with PipeWire and WirePlumber running. Install Firefox or Google Chrome separately if you want browser routing.

```sh
sudo apt install git python3-venv python3-numpy python3-pil python3-gi gir1.2-glib-2.0 \
  pipewire-bin wireplumber libmp3lame0 libsndfile1 libxcb-cursor0
git clone https://github.com/govind-mukundan/TrackTape.git
cd TrackTape
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-qt.txt
./TrackTape
```

The [gtk branch](https://github.com/govind-mukundan/TrackTape/tree/gtk) preserves the earlier GTK 4 interface. Close one version before launching the other.

## Record a session

1. Under **Audio & browsers**, choose **Existing** to use your signed-in Firefox or Chrome windows, or **Dedicated** to open a separate music profile. Click **Route** or **Open** for that browser. Existing mode captures all playback from that browser. Dedicated mode captures the tabs and windows in the separate profile.
2. Leave **Recording output** on **TrackTape Virtual Output**. Choose headphones, Bluetooth or wired speakers under **Listening output**. **Off** stops monitoring. If you record a physical output directly, all sounds playing there are included.
3. Under **Detection & export**, choose the format, output folder, starting number and filename order.
4. Click **Start recording** and play the audio. Check the left and right meters. A warning appears after five seconds without a detectable signal. Use **Mark track** for a manual split.
5. Click **Stop & split** and then **Open exports**. To try different settings, select a session under **Recordings** and click **Split again**.

Pause playback before quitting. The virtual speaker disappears when TrackTape closes. Restart the application to change browser routing modes.

## Exported tracks

![Numbered MP3 files with titles, artists, album covers and file sizes](docs/exported-tracks.png)

- Export 320 kbps MP3 or stereo PCM WAV. MP3 tags include track number and available title, artist, album and cover art. Local or inline covers are resized to at most 600 pixels and 100 KB.
- Choose artist first or title first. Tracks explicitly titled “Advertisement” are skipped. Remaining tracks receive consecutive numbers. Existing MP3 filenames get a suffix on the new copy.
- Hybrid detection follows the player’s song changes and uses nearby quiet gaps to refine their timing. See below for fallbacks and limitations.
- Sessions live in `~/Music/TrackTape`. The original 48 kHz, 16-bit stereo PCM recording takes about 691 MB per hour and is retained for reprocessing. A 320 kbps MP3 export adds about 144 MB per hour. Session metadata, including song titles, is stored locally.

## Automatic numbering

Choose an MP3 folder under **Detection & export**. With **Auto** checked, **Start at** uses the highest numbered MP3 filename in that folder plus one. For example, both `104 - Artist - Song.mp3` and `Track 104.mp3` suggest 105. Empty folders start at 1. The scan ignores subfolders, unnumbered names and other file types. It uses filenames only, so old or missing ID3 tags cannot change the sequence.

Edit **Start at** to override Auto. TrackTape remembers the override until you check **Auto** again. Automatic numbering refreshes on folder selection, before export and after export. Both filenames and MP3 track tags use the chosen sequence. WAV and session-folder exports keep manual numbering.

## Hybrid and Legacy detection

**Hybrid** replaces the previous Automatic selection. With a complete title timeline, each player change starts a new interval. The splitter looks for a qualifying quiet gap within the tolerance (default ±5 seconds, adjustable from 0 to 15). It keeps the original timestamp when there is no matching gap, preserves internal pauses, and omits entire intervals titled “Advertisement”. A nearby manual mark takes precedence. Other manual marks split the interval without discarding its title.

**Legacy • automatic** retains the previous independent silence and player cuts. Hybrid falls back to this method if titles are missing or inconsistent with the saved change timestamps. Without player changes or titles, the fallback estimates transitions from audio. A player that silently stops changing its title can cause unrelated songs to be grouped. Use manual marks or Legacy for those sessions. No method can undo a crossfade.

To compare the proposed tracks without exporting, pass one or more session directories to the read-only comparison command. The CSV contains session-relative numbers, seconds, metadata and matching spans. Keep the report private if it contains listening history.

```sh
.venv/bin/python compare_splits.py --gap 1.5 --threshold -48 --tolerance 5 ~/Music/TrackTape/20*/ > comparison.csv
```

## Tests

Run the offline suite with `.venv/bin/python -m unittest discover`. It uses simulated devices and temporary recordings.

For the optional live Firefox Snap test, close TrackTape first and run the following from the repository in an Ubuntu desktop session. It launches a disposable browser profile, plays generated tones from a local test page and checks routing, metadata and exported files.

```sh
systemd-run --user --wait --pipe --collect --same-dir "$PWD/.venv/bin/python" -u "$PWD/check_qt_live.py" --firefox
```

## License

TrackTape is released under the [MIT License](LICENSE). Third-party libraries and media shown in screenshots retain their respective licenses and ownership.
