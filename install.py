#!/usr/bin/python3
"""User-local install, explicit extension opt-in, file-by-file verified removal."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from gi.repository import GLib

SOURCE = Path(__file__).resolve().parent
DATA = Path(GLib.get_user_data_dir())
BASE = DATA/'kali-undercover-evolution'
EXT = DATA/'gnome-shell/extensions/evolution@kali-undercover.local'
BIN = Path.home()/'.local/bin/kali-undercover-gnome'
THEME = DATA/"icons/Evolution-Ten"
ENTRY = DATA/'applications/kali-undercover-evolution.desktop'
MANIFEST = BASE/'installation.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_path(path):
    if not path.is_absolute() or not path.is_relative_to(Path.home()) or '..' in path.parts:
        raise ValueError(f'Expected path inside your home: {path}')
    for p in [path,*path.parents]:
        if p.is_symlink():
            raise ValueError(f'Symbolic link in install destination: {p}')


def destinations(extension):
    result={BASE/name:SOURCE/name for name in ['kali-undercover-gnome','install.py','uninstall.sh','LICENSE','README.md']}
    for folder in ('app','assets','docs','extension'):
        for f in (SOURCE/folder).rglob('*'):
            if f.is_file() and '__pycache__' not in f.parts and f.suffix not in ('.pyc','.compiled'):
                result[BASE/f.relative_to(SOURCE)]=f
                if f.is_relative_to(SOURCE/'assets/Evolution-Ten'):
                    result[THEME/f.relative_to(SOURCE/'assets/Evolution-Ten')]=f
                if extension and folder=='extension':
                    result[EXT/f.relative_to(SOURCE/folder)]=f
    return result


def install(extension):
    for path in (BASE,BIN,ENTRY,EXT,THEME):
        validate_path(path)
    targets=[BASE,BIN,ENTRY,THEME]+([EXT] if extension else [])
    if any(p.exists() for p in targets):
        raise ValueError('An installation target already exists. Inspect it before installing.')
    if extension and not shutil.which('glib-compile-schemas'):
        raise ValueError('Missing glib-compile-schemas')
    files=destinations(extension)
    created=[]
    created_dirs=set()
    def put(path,data):
        for parent in reversed(path.parents):
            if not parent.exists():
                parent.mkdir()
                created_dirs.add(parent)
        with path.open('xb') as f:
            created.append(path)
            f.write(data)
    try:
        BASE.parent.mkdir(parents=True,exist_ok=True)
        BASE.mkdir(exist_ok=False)
        created_dirs.add(BASE)
        if extension:
            EXT.parent.mkdir(parents=True,exist_ok=True)
            EXT.mkdir(exist_ok=False)
            created_dirs.add(EXT)
        for dst,src in files.items():
            put(dst,src.read_bytes())
        (BASE/'kali-undercover-gnome').chmod(0o755)
        if extension:
            subprocess.run(['glib-compile-schemas','--strict',str(EXT/'schemas')],check=True)
            created.append(EXT/'schemas/gschemas.compiled')
        import shlex
        put(BIN, ('#!/bin/sh\nexec '+shlex.quote(str(BASE/'kali-undercover-gnome'))+' "$@"\n').encode())
        BIN.chmod(0o755)
        # Desktop Exec has two escaping layers. Reject unusual home paths.
        import re
        if not re.fullmatch(r'[/a-zA-Z0-9._ -]+',str(BIN)):
            raise ValueError('Unsupported characters in desktop launcher path')
        put(ENTRY,('[Desktop Entry]\nType=Application\nName=Kali Undercover Evolution\nIcon=preferences-desktop-theme\n'
                   'Categories=Settings;DesktopSettings;\nExec="'+str(BIN)+'" --gui\n').encode())
        put(MANIFEST,json.dumps({str(p):digest(p) for p in created},indent=2).encode())
    except Exception:
        for p in reversed(created):
            p.unlink(missing_ok=True)
        prune(created_dirs)
        raise
    print(f'Installed {BIN}. Enable the extension separately in GNOME Extensions.')


def prune(directories):
    for path in sorted(directories,key=lambda p:len(p.parts),reverse=True):
        try: path.rmdir()
        except OSError: pass


def uninstall():
    validate_path(MANIFEST)
    records=json.loads(MANIFEST.read_text())
    allowed=set(destinations(True))|{BIN,ENTRY,EXT/'schemas/gschemas.compiled'}
    for key,value in records.items():
        p=Path(key)
        validate_path(p)
        if p not in allowed or (p.exists() and digest(p)!=value):
            raise ValueError(f'Unrecognized or modified installed file: {p}')
    subprocess.run([str(BASE/'kali-undercover-gnome'),'--restore-original'],check=True)
    if str(EXT/'extension.js') in records and shutil.which('gnome-extensions'):
        enabled=subprocess.run(['gnome-extensions','list','--enabled'],capture_output=True,text=True,check=True)
        if EXT.name in enabled.stdout.splitlines():
            subprocess.run(['gnome-extensions','disable',EXT.name],check=True)
    for key in records:
        Path(key).unlink(missing_ok=True)
    MANIFEST.unlink()
    parents = {parent for f in records for parent in Path(f).parents
               if parent.is_relative_to(BASE) or parent.is_relative_to(EXT) or parent.is_relative_to(THEME)}
    prune(parents)
    print('Removed installed files. Snapshot history is retained.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--with-extension',action='store_true')
    parser.add_argument('--uninstall',action='store_true')
    args=parser.parse_args()
    try:
        if os.getuid()==0: raise ValueError('Install as your desktop user.')
        uninstall() if args.uninstall else install(args.with_extension)
    except Exception as exc:
        sys.exit(str(exc))
