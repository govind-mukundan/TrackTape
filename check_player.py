import threading
from tempfile import TemporaryDirectory
from pathlib import Path
from gi.repository import Gio, GLib
import detection, naming

bus = Gio.bus_get_sync(Gio.BusType.SESSION,None)
loop = GLib.MainLoop()
title = 'One'
def change():
    global title
    title = 'Two'
info = Gio.DBusNodeInfo.new_for_xml("""<node><interface name="org.mpris.MediaPlayer2.Player">
<property name="PlaybackStatus" type="s" access="read"/>
<property name="Metadata" type="a{sv}" access="read"/></interface></node>""")
def prop(*args):
    if args[-1]=='PlaybackStatus':
        return GLib.Variant('s','Playing')
    return GLib.Variant('a{sv}',{'xesam:title':GLib.Variant('s',title),'xesam:artist':GLib.Variant('as',['Example'])})
bus.register_object('/org/mpris/MediaPlayer2',info.interfaces[0],None,prop,None)
Gio.bus_own_name_on_connection(bus,'org.mpris.MediaPlayer2.TrackTapeTest',Gio.BusNameOwnerFlags.NONE,None,None)
with TemporaryDirectory() as tmp:
    stop = threading.Event()
    thread = threading.Thread(target=detection.watch,args=(Path(tmp),stop,lambda:0 if title=='One' else 1234))
    thread.start()
    GLib.timeout_add(1400,change)
    GLib.timeout_add(2600,loop.quit)
    loop.run()
    stop.set()
    thread.join()
    assert (Path(tmp)/'player.txt').read_text()=='1234\n'
    assert list(naming.filenames(Path(tmp),[(0,1200),(1234,2000)])) == ['001 - Example - One.wav','002 - Example - Two.wav']
