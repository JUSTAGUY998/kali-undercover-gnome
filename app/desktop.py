import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
from pathlib import Path

from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parents[1]
UUID = 'evolution@kali-undercover.local'
SCHEMA = 'org.gnome.shell.extensions.undercover-evolution'
EXT = Path(GLib.get_user_data_dir()) / 'gnome-shell/extensions' / UUID
STORE = Path(GLib.get_user_state_dir()) / 'kali-undercover-evolution'
PROFILES = ('windows10', 'windows11', 'backtrack', 'halloween', 'custom')
KEYS = {
    'wallpaper': ('org.gnome.desktop.background', 'picture-uri'),
    'dark-wallpaper': ('org.gnome.desktop.background', 'picture-uri-dark'),
    'controls': ('org.gnome.desktop.wm.preferences', 'button-layout'),
    'icons': ('org.gnome.desktop.interface', 'icon-theme'),
    'cursor': ('org.gnome.desktop.interface', 'cursor-theme'),
    'scheme': ('org.gnome.desktop.interface', 'color-scheme'),
    'profile': (SCHEMA, 'profile'),
}


def output(*args):
    if shutil.which(args[0]):
        p = subprocess.run(args, capture_output=True, text=True, timeout=10,
                           env={**os.environ, 'LC_ALL': 'C'})
        if p.returncode == 0:
            return p.stdout.strip()
    return ''


def audit():
    folders = [Path(GLib.get_user_data_dir()), Path('/usr/share'), Path.home() / '.local/share']
    dm = Path('/etc/X11/default-display-manager')
    return dict(os=platform.freedesktop_os_release().get('PRETTY_NAME'), kernel=platform.release(),
                session=os.getenv('XDG_SESSION_TYPE'), desktop=os.getenv('XDG_CURRENT_DESKTOP'),
                shell=output('gnome-shell', '--version'), display_manager=dm.read_text().strip() if dm.exists() else None,
                packages={name: output('dpkg-query','-W','-f=${db:Status-Abbrev} ${Version}',name) or None
                          for name in ('libgtk-3-0t64','libgtk-4-1','libmutter-*','kali-undercover','sddm')},
                extensions=output('gnome-extensions','list').splitlines(),
                enabled=output('gnome-extensions','list','--enabled').splitlines(),
                themes=sorted({p.name for d in folders for p in (d/'themes').glob('*')}),
                icons=sorted({p.name for d in folders for p in (d/'icons').glob('*')}),
                cursors=sorted({p.parent.name for d in folders for p in (d/'icons').glob('*/cursors')}),
                tools={x:shutil.which(x) for x in ['gjs','gsettings','glib-compile-schemas','git','python3']})


def require_session(info):
    if os.getuid() == 0 or info['session'] not in ('x11','wayland') or 'GNOME' not in (info['desktop'] or '').upper():
        raise ValueError('Activate from a logged-in GNOME desktop as its normal user.')
    major = re.search(r'\b(\d+)\.', info['shell'])
    if not major or major[1] not in json.loads((ROOT/'extension/metadata.json').read_text())['shell-version']:
        raise ValueError('Shell version outside the declared development targets.')
    details = output('gnome-extensions','info',UUID)
    if not re.search(r'State:\s*(ACTIVE|ENABLED)\b', details):
        raise ValueError('Enable the supplied Shell extension first. Check --diagnostics.')


def ten_icons():
    for root in [GLib.get_user_data_dir(), *GLib.get_system_data_dirs()]:
        if (Path(root)/'icons/Windows-10-Icons/index.theme').is_file():
            return 'Windows-10-Icons'
    return 'Evolution-Ten'


def plan(profile):
    if profile not in PROFILES:
        raise ValueError('Unknown profile')
    wallpaper = ROOT / 'assets' / (profile+'.svg')
    hashes = json.loads((ROOT/'assets/checksums.json').read_text())
    if hashlib.sha256(wallpaper.read_bytes()).hexdigest() != hashes[profile]:
        raise ValueError('Wallpaper checksum mismatch')
    return {'wallpaper':wallpaper.as_uri(), 'dark-wallpaper':wallpaper.as_uri(),
            'controls':':minimize,maximize,close', 'icons':ten_icons() if profile=='windows10' else 'Adwaita', 'cursor':'Adwaita',
            'scheme':'prefer-dark' if profile in ('backtrack','halloween','custom') else 'default',
            'profile':profile}


class Settings:
    def __init__(self):
        self.cache = {}

    def setting(self, key):
        schema, name = KEYS[key]
        if schema not in self.cache:
            src = Gio.SettingsSchemaSource.get_default()
            if schema == SCHEMA:
                src = Gio.SettingsSchemaSource.new_from_directory(str(EXT/'schemas'), src, False)
            spec = src.lookup(schema, True)
            if not spec:
                raise ValueError(f'Missing schema {schema}')
            self.cache[schema] = Gio.Settings.new_full(spec,None,None)
        return self.cache[schema], name

    def read(self, key):
        setting, name = self.setting(key)
        value = setting.get_user_value(name)
        return None if value is None else value.unpack()

    def validate(self,key,value):
        setting,name = self.setting(key)
        if not setting.is_writable(name) or not setting.props.settings_schema.get_key(name).range_check(GLib.Variant('s',value)):
            raise ValueError(f'Unsupported or locked setting {key}')

    def write(self,key,value):
        setting,name = self.setting(key)
        if value is None:
            setting.reset(name)
        else:
            self.validate(key,value)
            if not setting.set_string(name,value):
                raise ValueError(f'Cannot set {key}')
        Gio.Settings.sync()
        if self.read(key) != value:
            raise ValueError(f'Write verification failed for {key}')

    def verify_render(self, profile):
        setting,_ = self.setting('profile')
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            context = GLib.MainContext.default()
            while context.pending():
                context.iteration(False)
            if setting.get_string('rendered') == profile:
                return
            time.sleep(0.05)
        raise ValueError('Shell did not acknowledge the taskbar. Rolling back.')
