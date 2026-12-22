# TrackTape Qt preview

This worktree contains the PySide6 desktop app on branch `ui/pyside6`. The original GTK launcher remains available as `./TrackTape`. Finish any recording and close the other version before switching. Both use the same audio devices, browser profiles and session folders.

Run `./TrackTape-Qt` here. This Ubuntu worktree has a local virtual environment. To recreate it with system NumPy, PyGObject and Pillow available, run

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-qt.txt
```

The current backend requires Linux PipeWire, WirePlumber, MPRIS and libmp3lame. Windows capture and routing remain future work. Qt initially reads GTK preferences, then keeps its own changes in `qt.json` beside the GTK settings.

- **Audio & browsers** lets you choose the source, listening output and existing or dedicated browser. Start recording switches to Stop & split. Mark track adds a boundary. The deck shows player metadata during capture, independent L/R peaks and a warning after five seconds below −60 dBFS.
- **Detection & export** controls splitting, export format, MP3 folder, numbering and naming. During export the bar counts completed tracks.
- **Recordings** selects the session for Split again. Double-click an exported file to open it with the default player. History includes session subfolders and custom exports indexed by this version in `qt-exports.json`. Older external exports have no index.
- **Compact** hides the tabs and bottom actions. Expand to change listening or review history.

Run `.venv/bin/python -m unittest discover` for offline checks. The separate check scripts use live services and are outside this suite. The previews use simulated data.

[Audio controls](previews/routing.png) · [Dark theme](previews/recording.png) · [Export options](previews/settings.png)

## Original GTK version and shared features


Run `./TrackTape` in this directory on Ubuntu with PipeWire, GTK 4, Python GI and NumPy. This PC already has these dependencies.

1. Connect your speakers and select them in Ubuntu Sound settings. In TrackTape press Refresh and select that same output. Dummy Output is virtual.
2. Start recording before playback. Check that the meter moves. All apps on the selected output are captured, including alerts. Stop and start a new session if you switch devices.
3. Leave Song detection on Automatic for gapless or crossfaded playlists. Use Mark next track for known transitions if needed.
4. Click Stop and split, then Open session. Tracks contains numbered stereo MP3s by default. The Export format menu remembers your choice of 320 kbps MP3 (requires libmp3lame.so.0) or WAV. MP3 files include available title, artist and track number tags. Split again creates another folder with revised settings. After restarting the app these controls use the latest session.

By default 1.2 seconds below −48 dBFS separates songs. If quiet passages are split, increase the gap or lower the threshold to −60. For missed gaps try 0.6 seconds or −40. Leading and trailing quiet audio is trimmed with up to 0.2 seconds of padding. Brief sounds can produce extra tracks.

Sessions live in ~/Music/TrackTape. Allow about 835 MB per hour with MP3 or 1.4 GB per hour with WAV for the original and one export combined. Keep session.pcm for reprocessing (signed 16-bit little-endian stereo, 48 kHz). marks.txt stores positions in 20 ms units. Only record audio you have permission to copy.

Run `python3 -m unittest` for offline tests. The optional `python3 check.py` plays and records test tones on Dummy Output only and discards its temporary files.

## Automatic song detection

During capture TrackTape follows the first playing MPRIS player it finds. Keep other players paused. It saves change times in player.txt and available title and artist information in songs.jsonl in the session folder. A player can update early or late, and repeated titles may be missed. Timing is collected even if you choose Off so you can re-export later.

Automatic uses these times when present. Otherwise it compares the frequency balance and pitch content before and after possible cuts. Audio estimates require at least 30 seconds on either side and can mistake a section change for a new song. Crossfades stay mixed at the cut. Estimates are saved in estimates.txt in 20 ms units when analysis runs.

Use Split again with higher sensitivity for missed audio changes, or Player changes only to avoid audio guesses. Off ignores both methods. All modes retain manual marks and quiet-gap detection. For a player that reports only some changes, automatic audio estimation is skipped for the entire session.

Test the player integration with `dbus-run-session -- python3 check_player.py`.

## Chrome routing

- **Existing Chrome • all tabs** → **Route Chrome** uses your signed-in Chrome windows. Audio from all Chrome tabs and profiles can be recorded. Keep unrelated tabs quiet. Allow about a second for new streams to move.
- **Dedicated Chrome • separate login** → **Open Chrome** launches the isolated profile described below. This is the default.

Chrome and Firefox remember separate choices. Select one browser per session. Restart TrackTape before switching browsers or modes.

### Dedicated Chrome window

Click **Open Chrome** before starting a recording. TrackTape creates and selects TrackTape Virtual Output. Keep your usual Ubuntu output as the system default. With no physical speakers, Other Apps (silent) takes the place of Dummy Output. Use the new Chrome window only for music. All tabs in its separate profile share the output. Logins are saved separately in ~/.config/tracktape-chrome.

Play a few seconds to check the meter after pressing Start recording. Close the music browser before quitting TrackTape. The virtual devices disappear on exit and a still-playing browser may fall back to your speakers. Reopen the music browser from TrackTape each session. If you disconnect your normal speakers, check the system default again before recording.

## Firefox routing

Choose a mode before routing. TrackTape remembers the choice, but only routes audio after you click the button. Restart TrackTape to switch modes once routing has started.

- **Existing Firefox • all tabs** → **Route Firefox** uses your signed-in windows. All Firefox playback, including new tabs and other Firefox profiles, goes to the recording output. Keep unrelated Firefox tabs silent. Allow a second for new streams to move.
- **Dedicated Firefox • separate login** → **Open Firefox** uses the isolated music profile. This is the default.

### Dedicated Firefox window

Click **Open Firefox**. TrackTape opens an independent Firefox process with its own profile and selects TrackTape Virtual Output. Sign in once in this new window. The Snap profile lives in `~/snap/firefox/common/tracktape-profile`, and the native Firefox profile in `~/.config/tracktape-firefox`.

Keep the system default on your everyday speakers. Only the new process receives the virtual output setting. All tabs and windows opened in that dedicated instance share its route. Regular Firefox windows keep their existing audio destination. If using the old all-Firefox routing, finish the recording and close the old TrackTape first. Close the dedicated browser before quitting TrackTape, and restart TrackTape to switch between dedicated browsers.

The media player must match the dedicated profile for TrackTape to accept its song metadata. When that cannot be verified, automatic mode can still use audio analysis and quiet gaps.

## Recording and listening outputs

**Recording output** is the device whose audio TrackTape captures. Choose a Firefox mode and click **Route Firefox** or **Open Firefox**. Choose a speaker or headphones under **Listening output** to hear a copy. You can change this choice during recording. **Off** stops only the copy. If you record a physical speaker directly, that speaker still plays. Selecting the same device twice adds no extra playback.

TrackTape remembers your listening choice and waits for disconnected speakers to return. It refreshes listening devices every two seconds. On launch, select a source, route a browser or start recording to activate the remembered choice. Closing TrackTape stops monitoring. Pause Firefox first to prevent playback moving to the default speaker.

### Late player updates

When a qualifying quiet gap already separates two songs, TrackTape ignores a player change within the first second of the new song if the signal stays above the threshold through that change. This prevents a late notification from cutting off the intro. Manual marks always take priority. A genuine track shorter than a second after a gap may need a manual mark.

## Automatic filenames

New recordings use the media information shared by the player during capture. Files are named `001 - Artist - Title.mp3`, `001 - Title.mp3` or `Track 001.mp3` according to availability. Sites may report a page title or channel name. TrackTape saves this information locally even with song detection off. Split again uses the saved information. Earlier timestamp-only sessions retain numbered filenames.

## Album and cover tags

For new recordings, TrackTape saves the player’s album name in songs.jsonl and caches available artwork under covers/ for repeat exports. MP3s include the album (TALB) and front cover (APIC) when available. The player may supply a thumbnail instead of the album cover.

Artwork requires Pillow. Local file and inline image URLs are supported. TrackTape skips remote URLs, unreadable images and inputs over 8 MB or 16 megapixels. Each JPEG is at most 600 pixels on its longest side and 100,000 bytes. Missing art does not stop export. Older sessions without these fields still work.

## Advertisement filtering

MP3 and WAV exports skip tracks whose saved title is exactly Advertisement, ignoring case and surrounding whitespace. Filenames and MP3 track tags are numbered consecutively in playback order. Unlabelled audio is retained. The original session recording and metadata stay intact.

## Filename preferences

Choose **Start at** (1–99999) and **Artist – Track name** or **Track name – Artist** under Export format. The example updates as you edit. For example, choose 27 and title first for `027 - Track name - Artist.mp3`. The same order applies to WAV. MP3 track tags follow the numbering. Skipped advertisements consume no numbers.

TrackTape remembers the chosen starting number for each export. To continue a collection, set it to the next unused number. Split again applies these preferences to the latest session in a new folder. Existing files stay unchanged.

## MP3 destination

With MP3 selected, click **Choose folder…** before recording or using **Split again**. TrackTape remembers the folder and writes MP3s directly there. **Open** shows that folder. **Use session** restores the default of creating a fresh Tracks folder inside the session. Existing filenames receive a suffix such as ` (2)` on the new copy. The track number stays the same.

Raw recordings, metadata and WAV exports stay in the session folder. If an external drive is offline, reconnect it or choose a different folder and use **Split again**. Changing the destination leaves previous exports in place.

### Firefox Snap live check (Qt)

Dedicated Firefox uses a fresh PipeWire device name for each Qt session to avoid restoring unrelated streams previously assigned to the all-tabs output. The display name remains TrackTape Virtual Output.

Run the app normally with `./TrackTape-Qt` in a desktop terminal. A restricted test runner can prevent snap-confine from starting Firefox. To run the opt-in integration check from Ubuntu's desktop user session, close TrackTape first and run this from the Qt worktree.

```sh
systemd-run --user --wait --pipe --collect --same-dir "$PWD/.venv/bin/python" -u "$PWD/check_qt_live.py" --firefox
```

This opens a temporary Firefox profile, plays two generated tones from a loopback-only local page, checks routing, metadata and export, then removes the test files. Autoplay is enabled only in the disposable profile. No changes to Snap permissions are required.
