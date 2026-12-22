import json
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, QLockFile, QStandardPaths
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QCheckBox, QComboBox, QSpinBox, QDoubleSpinBox, QPushButton, QFrame,
    QTabWidget, QProgressBar, QFileDialog, QListWidget, QSizePolicy, QMessageBox)
import audio
import listening
import naming
import virtual
from qt_engine import Engine, latest_song
from qt_style import Stereo, style


def label(text, name=''):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setObjectName(name)
    return item


def button(text, action):
    item = QPushButton(text)
    item.setCursor(Qt.PointingHandCursor)
    item.clicked.connect(action)
    return item


def combo(items, index=0):
    box = QComboBox()
    box.addItems(items)
    box.setCurrentIndex(index)
    box.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    box.setMinimumContentsLength(8)
    box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    return box


def row(layout,*items):
    line = QHBoxLayout()
    for item in items:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    layout.addLayout(line)
    return line


def number(low,high,value,suffix='',decimal=False):
    box = QDoubleSpinBox() if decimal else QSpinBox()
    if decimal:
        box.setDecimals(1)
        box.setSingleStep(.1)
    box.setRange(low,high)
    box.setValue(value)
    box.setSuffix(suffix)
    return box


def open_path(path):
    if path:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def refill(box, pairs, selected):
    old = [(box.itemText(i),box.itemData(i)) for i in range(box.count())]
    if old == pairs and box.currentData()==selected:
        return
    box.blockSignals(True)
    box.clear()
    for text,data in pairs:
        box.addItem(text,data)
    box.setCurrentIndex(next((i for i,(_,k) in enumerate(pairs) if k==selected),0))
    box.blockSignals(False)


class Studio(QWidget):
    def __init__(self,root=None,offline=False):
        super().__init__()
        self.root = root or Path.home()/'Music'/'TrackTape'
        self.offline = offline
        self.setObjectName('main')
        self.setWindowTitle('TrackTape')
        self.resize(740,715)
        self.setMinimumWidth(620)
        self.state = 'idle'
        self.folder = self.destination = self.browser = self.profile = None
        self.browser_process = None
        self.armed = False
        self.outputs = virtual.Outputs()
        self.monitor = listening.Monitor()
        self.engine = Engine()
        self.engine.captured.connect(self.finished)
        self.engine.progress.connect(self.progress)
        self.engine.exported.connect(self.exported)
        self.config = self.root/'qt.json' if offline else listening.CONFIG.with_name('qt.json')
        try:
            prefs = json.loads(self.config.read_text())
        except (ValueError,OSError):
            prefs = {} if offline else listening.load()
        self.dark = prefs.get('dark',False)
        self.speaker,self.speaker_name = listening.preference(dict(listen=False)|prefs)
        self.mp3_dir = prefs.get('mp3_dir')
        self.main = QVBoxLayout(self)
        self.main.setContentsMargins(20,16,20,16)
        self.main.setSpacing(10)
        self.compact = button('Compact',self.toggle_compact)
        self.theme = button('',self.toggle_theme)
        row(self.main,label('TrackTape','brand'),None,self.theme,self.compact)
        self.build_deck()
        self.tabs = QTabWidget()
        self.main.addWidget(self.tabs,1)
        self.build_routing(prefs)
        self.build_export(prefs)
        self.build_history()
        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.main.addWidget(self.bar)
        self.status = label('Select a recording output or route a browser.','muted')
        self.status.setWordWrap(True)
        self.main.addWidget(self.status)
        self.retry = button('Split again',self.export)
        self.open_session = button('Open session',lambda:open_path(self.folder))
        self.open_dest = button('Open exports',lambda:open_path(self.destination))
        self.footer = QWidget()
        actions = QHBoxLayout(self.footer)
        actions.setContentsMargins(0,0,0,0)
        actions.addWidget(self.retry)
        actions.addStretch()
        actions.addWidget(self.open_session)
        actions.addWidget(self.open_dest)
        self.main.addWidget(self.footer)
        self.apply_theme()
        self.history_refresh()
        self.set_state('idle')
        self.preview_name()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.devices = QTimer(self)
        self.devices.timeout.connect(self.poll)
        if not offline:
            self.poll()
            self.devices.start(1200)

    def build_deck(self):
        deck = QFrame()
        deck.setObjectName('deck')
        layout = QVBoxLayout(deck)
        layout.setContentsMargins(20,16,20,14)
        self.cover = label('♫','cover')
        self.cover.setFixedSize(78,78)
        self.cover.setAlignment(Qt.AlignCenter)
        self.song = label('Ready to record','song')
        self.artist = label('Track information appears during playback','detail')
        self.album = label('','detail')
        self.state_label = label('READY','state')
        self.clock = label('00:00:00','timer')
        top = QHBoxLayout()
        top.setSpacing(15)
        top.addWidget(self.cover)
        titles = QVBoxLayout()
        for item in (self.song,self.artist,self.album):
            item.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            titles.addWidget(item)
        top.addLayout(titles,1)
        clock = QVBoxLayout()
        for item in (self.state_label,self.clock):
            item.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            clock.addWidget(item)
        top.addLayout(clock)
        layout.addLayout(top)
        self.meter = Stereo()
        layout.addWidget(self.meter)
        self.main.addWidget(deck)
        self.warning = label('No audio detected • Check playback and recording output')
        self.warning.setStyleSheet('background:#ffda91;color:#482b02;font-weight:bold;padding:7px;border-radius:6px')
        self.warning.hide()
        self.main.addWidget(self.warning)
        self.record = button('●   Start recording',self.toggle_record)
        self.record.setObjectName('record')
        self.mark = button('⚑   Mark track',self.add_mark)
        row(self.main,self.record,self.mark).setStretch(0,2)

    def panel(self,title):
        page = QWidget()
        self.tabs.addTab(page,title)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16,13,16,13)
        layout.setSpacing(9)
        return layout

    def build_routing(self,prefs):
        layout = self.panel('Audio && browsers')
        self.source = combo([])
        self.listener = combo([])
        self.refresh = button('Refresh',self.poll)
        self.listen_status = label('Listening off','muted')
        grid = QGridLayout()
        grid.addWidget(label('Recording output'),0,0)
        grid.addWidget(self.source,0,1)
        grid.addWidget(self.refresh,0,2)
        grid.addWidget(label('Listening output'),1,0)
        grid.addWidget(self.listener,1,1,1,2)
        grid.setColumnStretch(1,1)
        layout.addLayout(grid)
        layout.addWidget(self.listen_status)
        self.source.activated.connect(self.arm)
        self.listener.activated.connect(self.pick_speaker)
        layout.addSpacing(5)
        layout.addWidget(label('BROWSER ROUTING','heading'))
        self.routes = {}
        for name in ('Firefox','Chrome'):
            choice = combo(['Existing • all tabs','Dedicated • separate login'],
                           int(prefs.get(name.lower()+'_mode')!='existing'))
            launch = button('',lambda checked=False,n=name:self.route(n))
            launch.setMinimumWidth(155)
            self.routes[name] = (choice,launch)
            caption = label(name)
            caption.setFixedWidth(90)
            row(layout,caption,choice,launch)
            choice.currentIndexChanged.connect(self.changed)
        self.browser_note = label('Existing uses signed-in windows. Dedicated isolates one profile.','muted')
        self.browser_note.setWordWrap(True)
        layout.addWidget(self.browser_note)
        layout.addStretch()

    def build_export(self,p):
        layout = self.panel('Detection && export')
        self.mode = combo(['Hybrid','Automatic • sensitive','Player changes only','Gaps and manual marks','Legacy • automatic'],p.get('mode',0))
        self.gap = number(.4,30,p.get('gap',1.2),' s',True)
        self.threshold = number(-90,-10,p.get('threshold',-48),' dBFS')
        self.format = combo(['MP3 • 320 kbps','WAV • lossless'],int(p.get('output')=='wav'))
        self.manual_first = p.get('first_number',1)
        self.first = number(1,999999999,self.manual_first)
        self.auto_number = QCheckBox('Auto')
        self.auto_number.setChecked(p.get('auto_number',True))
        self.auto_number.setToolTip('Continue after the highest MP3 filename number. Edit Start at to override.')
        self.order = combo(['Artist – Track name','Track name – Artist'],int(p.get('title_first',False)))
        self.tolerance = number(0,15,p.get('tolerance',5),' s',True)
        self.tolerance.setToolTip('Search either side of each player change for a quiet gap')
        row(layout,label('Song detection'),self.mode,label('Tolerance ±'),self.tolerance)
        row(layout,label('Quiet gap'),self.gap,None,label('Threshold'),self.threshold)
        row(layout,label('Format'),self.format,label('Start at'),self.first,self.auto_number)
        self.path = label('')
        self.path.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.choose = button('Browse…',self.choose_directory)
        self.reset_dir = button('Use session',lambda:self.set_directory(None))
        row(layout,self.path,self.choose,self.reset_dir).setStretch(0,1)
        row(layout,label('Filename order'),self.order)
        self.preview = label('','muted')
        layout.addWidget(self.preview)
        layout.addStretch()
        self.refresh_number()
        self.auto_number.toggled.connect(self.toggle_numbering)
        self.format.currentIndexChanged.connect(self.numbering_changed)
        self.first.valueChanged.connect(self.override_number)
        for box in (self.mode,self.order):
            box.currentIndexChanged.connect(self.changed)
        for spin in (self.threshold,self.gap,self.tolerance):
            spin.valueChanged.connect(self.changed)

    def build_history(self):
        layout = self.panel('Recordings')
        self.history = combo([])
        self.history.currentIndexChanged.connect(self.select_session)
        row(layout,label('Session'),self.history,button('Reload',self.history_refresh))
        self.tracks = QListWidget()
        self.tracks.itemDoubleClicked.connect(lambda item:open_path(item.data(Qt.UserRole)))
        layout.addWidget(self.tracks)
        layout.addWidget(label('Double-click to open a track. Split again uses the selected session.','muted'))

    def history_refresh(self):
        sessions = sorted(self.root.glob('*/session.pcm'),reverse=True)
        refill(self.history,[(f.parent.name,str(f.parent)) for f in sessions],str(self.folder))
        self.select_session()

    def select_session(self):
        value = self.history.currentData()
        self.folder = Path(value) if value else None
        self.destination = None
        self.tracks.clear()
        if self.folder:
            try:
                paths = [Path(s) for s in json.loads((self.folder/'qt-exports.json').read_text())]
            except (OSError,ValueError):
                paths = []
            paths = [p for p in paths if p.is_file() and p.suffix.lower() in ('.mp3','.wav')]
            for p in sorted(self.folder.glob('*/*')):
                if p.suffix.lower() in ('.mp3','.wav') and p not in paths:
                    paths.append(p)
            if paths:
                self.destination = paths[0].parent
            for p in paths:
                self.tracks.addItem(f'{p.parent.name}   /   {p.name}')
                self.tracks.item(self.tracks.count()-1).setData(Qt.UserRole,str(p))
        self.set_state(self.state)

    def apply_theme(self):
        self.setStyleSheet(style(self.dark))
        self.theme.setText('Light theme' if self.dark else 'Dark theme')

    def toggle_theme(self):
        self.dark = not self.dark
        self.apply_theme()
        self.changed()

    def toggle_compact(self):
        small = not self.tabs.isHidden()
        if small:
            self.normal_size = self.size()
        self.tabs.setVisible(not small)
        self.footer.setVisible(not small)
        self.compact.setText('Expand' if small else 'Compact')
        self.main.activate()
        if small:
            self.resize(620,self.minimumSizeHint().height())
        else:
            self.resize(self.normal_size)

    def choose_directory(self):
        path = QFileDialog.getExistingDirectory(self,'Choose MP3 folder',self.mp3_dir or str(self.root))
        if path:
            self.set_directory(path)

    def set_directory(self,path):
        self.mp3_dir = path
        self.numbering_changed()

    def override_number(self,value):
        self.manual_first = value
        if self.format.currentIndex()==0:
            self.auto_number.blockSignals(True)
            self.auto_number.setChecked(False)
            self.auto_number.blockSignals(False)
        self.number_error = ''
        self.changed()

    def toggle_numbering(self,enabled):
        if not enabled:
            self.manual_first = self.first.value()
        self.numbering_changed()

    def numbering_changed(self):
        self.refresh_number()
        self.changed()

    def refresh_number(self):
        use_folder = self.format.currentIndex()==0 and bool(self.mp3_dir)
        self.auto_number.setVisible(use_folder)
        self.auto_number.setEnabled(use_folder)
        self.number_error = ''
        value = self.manual_first
        if use_folder and self.auto_number.isChecked():
            try:
                value = naming.next_mp3_number(self.mp3_dir)
                if value > self.first.maximum():
                    raise ValueError('Next track number exceeds the supported range.')
            except (OSError, ValueError) as exc:
                self.number_error = f'Cannot determine next track number • {exc}'
        self.first.blockSignals(True)
        self.first.setValue(value)
        self.first.blockSignals(False)

    def options(self):
        return dict(threshold=self.threshold.value(),gap=self.gap.value(),mode=self.mode.currentIndex(),tolerance=self.tolerance.value(),
                    output='wav' if self.format.currentIndex() else 'mp3',first_number=self.first.value(),
                    title_first=bool(self.order.currentIndex()),mp3_dir=self.mp3_dir)

    def preview_name(self):
        self.tolerance.setEnabled(self.mode.currentIndex()==audio.HYBRID)
        options = self.options()
        stem = naming.filename_stem(options['first_number'],'Track name','Artist',options['title_first'])
        self.preview.setText(self.number_error or f"Example   {stem}.{options['output']}")
        custom = options['output']=='mp3'
        self.choose.setEnabled(custom)
        self.reset_dir.setEnabled(custom and bool(self.mp3_dir))
        path = self.mp3_dir if custom and self.mp3_dir else 'New Tracks folder in session'
        self.path.setText(self.path.fontMetrics().elidedText(path,Qt.ElideMiddle,340))
        self.path.setToolTip(path)
        for name,(choice,launch) in self.routes.items():
            launch.setText(('Open ' if choice.currentIndex() else 'Route ')+name)

    def changed(self):
        self.preview_name()
        prefs = dict(self.options(),dark=self.dark,listen=bool(self.speaker),
                     first_number=self.manual_first,auto_number=self.auto_number.isChecked(),
                     speaker=self.speaker,speaker_label=self.speaker_name)
        for name,(box,_) in self.routes.items():
            prefs[name.lower()+'_mode'] = 'dedicated' if box.currentIndex() else 'existing'
        try:
            self.config.parent.mkdir(parents=True,exist_ok=True)
            temp = self.config.with_suffix('.tmp')
            temp.write_text(json.dumps(prefs))
            temp.replace(self.config)
        except OSError as exc:
            self.status.setText(f'Could not save settings • {exc}')

    def arm(self):
        self.armed = True
        self.poll()

    def pick_speaker(self):
        self.speaker = self.listener.currentData()
        self.speaker_name = self.listener.currentText().removesuffix(' (offline)')
        self.changed()
        self.arm()

    def poll(self,checked=False,select=None):
        if self.offline:
            return
        try:
            devices = audio.output_devices()
            if self.state=='idle' and not self.source.view().isVisible():
                previous = self.source.currentData()
                if previous not in devices and not select:
                    self.armed = False
                refill(self.source,[(label,serial) for serial,(_,label) in devices.items()],select or previous)
                self.record.setEnabled(bool(devices))
            source = self.source.currentData()
            targets = {listening.device_key(name):(serial,text) for serial,(name,text) in devices.items()}
            entries = [('Off',None)]+[(text,key) for key,(_,text) in targets.items()]
            if self.speaker and self.speaker not in targets:
                entries.append((self.speaker_name+' (offline)',self.speaker))
            if not self.listener.view().isVisible():
                refill(self.listener,entries,self.speaker)
            if self.armed and self.speaker:
                target,text = targets.get(self.speaker,(None,self.speaker_name))
                msg = self.monitor.update(source if source in devices else None,target,text)
            else:
                self.monitor.stop()
                msg = 'Listening off' if not self.speaker else 'Listening starts when a source is selected'
            self.listen_status.setText(msg)
            if (self.browser == 'Firefox' and self.browser_process is not None
                    and self.browser_process.poll() is not None):
                self.browser = self.browser_process = None
                self.browser_note.setText('Dedicated Firefox closed. Use Open Firefox to reopen it.')
                self.set_state(self.state)
            if self.browser and isinstance(self.profile,str):
                virtual.follow_browser(self.browser)
        except Exception as exc:
            self.listen_status.setText(f'Audio routing unavailable • {exc}')

    def route(self,name):
        if self.offline:
            return
        try:
            private_firefox = name=='Firefox' and self.routes[name][0].currentIndex()==1
            if private_firefox:
                if not hasattr(self,'firefox_sink'):
                    self.firefox_sink = virtual.private_sink()
                serial = self.outputs.start(self.firefox_sink)
            else:
                serial = self.outputs.start()
            self.armed = True
            self.poll(select=serial)
            if self.source.currentData()!=serial:
                raise RuntimeError('Virtual output unavailable. Refresh and retry.')
            if self.routes[name][0].currentIndex()==0:
                virtual.follow_browser(name)
                self.profile = 'existing-'+name.lower()
                text = f'All {name} tabs routed. Keep unrelated tabs silent.'
            elif name=='Firefox':
                self.profile = virtual.firefox_profile()
                self.browser_process = virtual.firefox(self.profile,sink=self.firefox_sink)
                text = 'Use the dedicated Firefox profile for playback.'
            else:
                self.profile = Path.home()/'.config'/'tracktape-chrome'
                self.browser_process = virtual.browser(self.profile)
                text = 'Use the dedicated Chrome profile for playback.'
            self.browser = name
            self.browser_note.setText(text+' Restart TrackTape to switch modes.')
            self.set_state('idle')
        except Exception as exc:
            self.status.setText(str(exc))

    def set_state(self,state):
        self.state = state
        idle,live = state=='idle',state=='live'
        self.state_label.setText(dict(idle='READY',live='● RECORDING',saving='PROCESSING')[state])
        self.record.setText(dict(idle='●   Start recording',live='■   Stop && split',saving='Processing…')[state])
        self.record.setEnabled(live or (idle and self.source.currentData() is not None))
        self.mark.setEnabled(live)
        for widget in (self.source,self.refresh,self.tabs.widget(1),self.tabs.widget(2)):
            widget.setEnabled(idle)
        for choice,launch in self.routes.values():
            choice.setEnabled(idle and not self.browser)
            launch.setEnabled(idle and not self.browser)
        self.retry.setEnabled(idle and bool(self.folder))
        self.open_session.setEnabled(bool(self.folder))
        self.open_dest.setEnabled(idle and bool(self.destination))
        self.bar.setVisible(state=='saving')
        if not live:
            self.warning.hide()
            self.meter.values = (-96,-96)
            self.meter.update()

    def toggle_record(self):
        if self.state=='live':
            self.set_state('saving')
            self.bar.setRange(0,0)
            self.status.setText('Finishing capture…')
            self.engine.stop()
            return
        if self.offline or self.state!='idle':
            return
        folder = self.root/datetime.now().strftime('%Y-%m-%d %H-%M-%S-%f')
        profile = self.profile if self.source.currentText()==virtual.LABEL else None
        try:
            self.engine.start(folder,self.source.currentData(),profile)
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.folder = folder
        self.destination = None
        self.metadata_key = None
        self.armed = True
        self.set_state('live')
        self.status.setText('Recording • '+self.source.currentText())
        self.tick()
        self.timer.start(100)

    def tick(self):
        secs = self.engine.count//(audio.RATE*audio.FRAME)
        self.clock.setText(f'{secs//3600:02}:{secs//60%60:02}:{secs%60:02}')
        self.meter.values = self.engine.level
        self.meter.update()
        self.warning.setVisible(time.monotonic()-self.engine.last_sound>=5)
        song = latest_song(self.folder)
        cover = self.folder/'covers'/f"{song.get('tick')}.jpg"
        key = (song,cover.exists())
        if key!=self.metadata_key:
            self.metadata_key = key
            self.song.setText(song.get('title') or 'Recording audio')
            self.artist.setText(song.get('artist') or self.source.currentText())
            self.album.setText(song.get('album',''))
            art = QPixmap(str(cover)) if key[1] else QPixmap()
            if art.isNull():
                self.cover.setText('♫')
            else:
                self.cover.setPixmap(art.scaled(78,78,Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def add_mark(self):
        try:
            with (self.folder/'marks.txt').open('a') as f:
                print(self.engine.position(),file=f)
            self.status.setText('Track marked at '+self.clock.text())
        except OSError as exc:
            self.status.setText(str(exc))

    def finished(self,error):
        self.timer.stop()
        if error:
            self.set_state('idle')
            self.status.setText(error)
        else:
            self.export()

    def export(self):
        # Recheck even if files were added during a long recording.
        self.refresh_number()
        self.preview_name()
        if self.number_error:
            self.set_state('idle')
            self.status.setText(self.number_error)
            return
        self.set_state('saving')
        self.bar.setRange(0,0)
        self.status.setText('Finding track boundaries…')
        self.engine.export(self.folder,self.options())

    def progress(self,index,total):
        self.bar.setRange(0,total)
        self.bar.setValue(index-1)
        self.status.setText(f'Exporting track {index} of {total}')

    def exported(self,path,count,error):
        self.refresh_number()
        self.preview_name()
        self.set_state('idle')
        self.history_refresh()
        if error:
            self.status.setText(error)
        else:
            self.destination = Path(path)
            self.open_dest.setEnabled(True)
            self.status.setText(f'Saved {count} tracks in {path}')


    def closeEvent(self,event):
        if self.state!="idle":
            self.status.setText("Stop recording and wait for export before closing.")
            event.ignore()
            return
        self.devices.stop()
        self.monitor.stop()
        self.outputs.close()
        event.accept()

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    lock = QLockFile(str(Path(QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation))/'tracktape-qt.lock'))
    if not lock.tryLock(0):
        QMessageBox.information(None,'TrackTape','TrackTape Qt is already running.')
        return
    studio = Studio()
    studio.show()
    app.exec()


if __name__=='__main__':
    main()
