import os
from pathlib import Path
import json
import subprocess
import time

NAME = 'tracktape_music'
LABEL = 'TrackTape Virtual Output'


def sinks():
    result = {}
    for obj in json.loads(subprocess.check_output(['pw-dump'])):
        p = (obj.get('info') or {}).get('props', {})
        if p.get('media.class') == 'Audio/Sink':
            result[p['node.name']] = str(p['object.serial'])
    return result


def private_sink():
    # Never reuse a previously remembered all-tabs target for a private profile.
    return f'{NAME}_private_{os.urandom(8).hex()}'


class Outputs:
    def __init__(self):
        self.clients = []

    def create(self, name, label, priority):
        proc = subprocess.Popen(['pw-cli'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True)
        self.clients.append(proc)
        proc.stdin.write('create-node adapter { factory.name=support.null-audio-sink '
                         f'node.name={name} node.description="{label}" priority.session={priority} '
                         'media.class=Audio/Sink node.virtual=true audio.position=[ FL FR ] }\n')
        proc.stdin.flush()
        for _ in range(20):
            time.sleep(.08)
            if name in sinks():
                return
        raise RuntimeError('Could not create '+label)

    def start(self, name=NAME):
        current = sinks()
        if name not in current:
            if not set(current)-{"auto_null","tracktape_other"} and "tracktape_other" not in current:
                self.create('tracktape_other','Other Apps (silent)',500)
            self.create(name,LABEL,1)
        return sinks()[name]

    def close(self):
        for proc in reversed(self.clients):
            proc.terminate()
            proc.wait(timeout=3)
            proc.stdin.close()
        self.clients.clear()


def browser(profile, url='about:blank'):
    return subprocess.Popen(['google-chrome', '--user-data-dir='+str(profile),
                             '--no-first-run','--no-default-browser-check', '--new-window',url],
                            env=dict(os.environ,PULSE_SINK=NAME),
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def firefox_profile():
    if Path('/snap/bin/firefox').exists():
        return Path.home()/'snap/firefox/common/tracktape-profile'
    return Path.home()/'.config'/'tracktape-firefox'


def firefox(profile, url='about:blank', sink=NAME):
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    executable = '/snap/bin/firefox' if Path('/snap/bin/firefox').exists() else 'firefox'
    return subprocess.Popen([executable, '-no-remote', '-new-instance', '-profile',
                             str(profile), url],
                            env=dict(os.environ, PULSE_SINK=sink),
                            stdout=subprocess.DEVNULL)


def owns_profile(pid, profile):
    """Verify a media player belongs to the explicitly launched browser profile."""
    try:
        args = Path(f'/proc/{int(pid)}/cmdline').read_bytes().split(b'\0')
    except (OSError, TypeError, ValueError):
        return False
    path = os.fsencode(profile)
    chrome_arg = b'--user-data-dir='+path
    if chrome_arg in args:
        return True
    # Chrome rewrites argv into a single process title on some Linux builds.
    # Only match our complete launcher prefix, including the option after the
    # profile. Paths may contain spaces and similar directory names.
    if args and os.path.basename(args[0].split(b' ',1)[0]) in (b'chrome',b'google-chrome'):
        if args[0].partition(b' ')[2].startswith(chrome_arg+b' --no-first-run '):
            return True
    return any(flag in (b'-profile', b'--profile') and value == path
               for flag, value in zip(args,args[1:]))


def matches_browser(props, browser_name):
    app = props.get('application.name','').casefold()
    binary = os.path.basename(props.get('application.process.binary','')).casefold()
    if browser_name == 'Firefox':
        return app == 'firefox' or binary == 'firefox'
    if browser_name == 'Chrome':
        return (app in ('google chrome','chrome','google-chrome') or
                binary in ('chrome','google-chrome','google-chrome-stable'))
    return False


def follow_browser(browser_name):
    nodes = json.loads(subprocess.check_output(['pw-dump']))
    destinations = set()
    streams = set()
    links = set()
    for node in nodes:
        info = node.get('info') or {}
        props = info.get('props', {})
        if props.get('node.name') == NAME and props.get('media.class') == 'Audio/Sink':
            destinations.add(node['id'])
        if props.get('media.class') == 'Stream/Output/Audio' and matches_browser(props,browser_name):
            streams.add(node['id'])
        if 'output-node-id' in info:
            links.add((info['output-node-id'], info['input-node-id']))
    if not destinations:
        raise RuntimeError(f'Virtual speaker unavailable. Click Route {browser_name} again.')
    for stream in streams:
        if not any((stream, dest) in links for dest in destinations):
            subprocess.run(['pw-metadata','-n','default',str(stream),'target.object',NAME,'Spa:String'],
                           check=True,stdout=subprocess.DEVNULL,timeout=2)
    return len(streams)
