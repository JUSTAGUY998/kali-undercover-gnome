import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


class IsolatedInstall(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.env={**os.environ,'HOME':temp.name,'XDG_DATA_HOME':str(self.home/'data'),
                  'XDG_CONFIG_HOME':str(self.home/'config'),'XDG_STATE_HOME':str(self.home/'state'),
                  'GSETTINGS_BACKEND':'keyfile','PYTHONDONTWRITEBYTECODE':'1',
                  'XDG_CURRENT_DESKTOP':'','XDG_SESSION_TYPE':''}
        self.cli=self.home/'.local/bin/kali-undercover-gnome'

    def cmd(self,*args,ok=True):
        p=subprocess.run(args,env=self.env,capture_output=True,text=True,cwd=ROOT)
        if ok: self.assertEqual(p.returncode,0,p.stderr)
        return p

    def test_install_profiles_recovery_and_uninstall(self):
        files=[self.home/d for d in ('.bashrc','.zshrc','Desktop/item','Downloads/item','Documents/item','config/qterminal.org/qterminal.ini')]
        for f in files:
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_text(str(f))
        signature=lambda:[(f.read_bytes(),f.stat().st_mode,f.stat().st_mtime_ns) for f in files]
        original=signature()
        self.cmd('./install.py','--with-extension')
        self.assertNotEqual(self.cmd('./install.py','--with-extension',ok=False).returncode,0)
        self.assertNotEqual(self.cmd(str(self.cli),'--profile','windows10',ok=False).returncode,0)
        for name in ('windows10','windows11','backtrack','halloween','custom'):
            self.assertEqual(json.loads(self.cmd(str(self.cli),'--dry-run','--profile',name).stdout)['profile'],name)
        self.assertFalse((self.home/'state/kali-undercover-evolution').exists())
        script="""
import sys
sys.path.insert(0,'app')
from desktop import *
from engine import Engine
e=Engine(STORE,Settings())
before={k:e.backend.read(k) for k in KEYS}
for p in PROFILES:
    e.activate(p,plan(p),{'session':'isolated Gio backend'})
    assert all(e.backend.read(k)==v for k,v in plan(p).items())
    e.restore()
    assert {k:e.backend.read(k) for k in KEYS}==before
e.activate('windows10',plan('windows10'),{})
"""
        self.cmd('/usr/bin/python3','-c',script)
        self.assertEqual(json.loads(self.cmd(str(self.cli),'--status').stdout)['status'],'active')
        self.cmd(str(self.cli),'--recover')
        self.cmd('./uninstall.sh')
        self.assertEqual(original,signature())
        self.assertFalse(self.cli.exists())
        self.assertEqual(len(list((self.home/'state/kali-undercover-evolution').glob('*.json'))),6)

    def test_overlay_preserves_desktop_settings_while_active(self):
        self.cmd('./install.py','--with-extension')
        self.assertFalse((self.home/'data/icons/Evolution-Ten').exists())
        script = """
import sys
sys.path.insert(0,'app')
from desktop import Gio, STORE, Settings, PROFILES, plan
from engine import Engine
background=Gio.Settings.new('org.gnome.desktop.background')
interface=Gio.Settings.new('org.gnome.desktop.interface')
wm=Gio.Settings.new('org.gnome.desktop.wm.preferences')
watched=[(background,'picture-uri','file:///original.jpg'),
         (background,'picture-uri-dark','file:///night.jpg'),
         (interface,'gtk-theme','My GTK'),(interface,'icon-theme','My Icons'),
         (interface,'cursor-theme','My Cursor'),(interface,'color-scheme','prefer-dark'),
         (wm,'button-layout','close:')]
for obj,key,value in watched:
    assert obj.set_string(key,value)
Gio.Settings.sync()
e=Engine(STORE,Settings())
for profile in PROFILES:
    assert plan(profile)=={'profile':profile}
    e.activate(profile,plan(profile),{})
    assert all(obj.get_string(key)==value for obj,key,value in watched)
assert background.set_string('picture-uri','file:///my-new-choice.jpg')
e.restore()
assert background.get_string('picture-uri')=='file:///my-new-choice.jpg'
assert all(obj.get_string(key)==value for obj,key,value in watched[1:])"""
        self.cmd('/usr/bin/python3','-c',script)

    def test_windows_art_and_optional_folder_icons(self):
        self.cmd('./install.py','--with-extension')
        theme = self.home/'data/icons/Windows-10-Icons'
        theme.mkdir(parents=True)
        (theme/'index.theme').write_text('[Icon Theme]\nName=Windows-10-Icons\n')
        self.cmd('/usr/bin/python3','-c',"""
import sys
sys.path.insert(0,'app')
from desktop import *
from engine import Engine
from gi.repository import GdkPixbuf
e=Engine(STORE,Settings())
e.backend.write('icons','My-Original-Icons')
for profile in WINDOWS:
    source=Path.home()/(profile+'.jpg')
    pixels=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,False,8,12,8)
    pixels.fill(0x0099ffff)
    pixels.savev(str(source),'jpeg',[],[])
    import_wallpaper(profile,source)
    assert wallpaper_file(profile)==override_path(profile)
    assert wallpaper_file(profile).read_bytes().startswith(b'\\x89PNG')
    e.activate(profile,plan(profile,True),{})
    assert e.backend.read('icons')=='Windows-10-Icons'
    e.activate(profile,plan(profile),{})
    assert e.backend.read('icons')=='My-Original-Icons'
    e.restore()
e.activate('windows11',plan('windows11',True),{})
e.backend.write('icons','Newer')
assert 'icons' in e.restore()
e.restore('keep')
assert e.backend.read('icons')=='Newer'
""")

    def test_collision(self):
        self.cli.parent.mkdir(parents=True)
        self.cli.write_text('existing')
        self.assertNotEqual(self.cmd('./install.py',ok=False).returncode,0)
        self.assertEqual(self.cli.read_text(),'existing')
