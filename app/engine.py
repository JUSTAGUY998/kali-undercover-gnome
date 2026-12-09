"""One durable write-ahead journal per activation, with per-key ownership."""
import fcntl
import hashlib
import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def load(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected symbolic link: {path}")
    envelope = json.loads(path.read_bytes())
    data = envelope['data']
    if hashlib.sha256(encoded(data)).hexdigest() != envelope['sha256'] or data['version'] != 1:
        raise ValueError(f"Invalid snapshot: {path}")
    return data


def save(path, data):
    envelope = {'data': data, 'sha256': hashlib.sha256(encoded(data)).hexdigest()}
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(encoded(envelope))
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Engine:
    def __init__(self, store, backend):
        self.store = Path(store)
        self.backend = backend

    @contextmanager
    def locked(self):
        self.store.mkdir(parents=True, mode=0o700, exist_ok=True)
        if self.store.is_symlink() or self.store.stat().st_uid != os.getuid():
            raise ValueError("Invalid state directory")
        fd = os.open(self.store / 'lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)

    def history(self):
        missing = [p for p in self.store.glob('*.mirror') if not p.with_suffix('.json').exists()]
        if missing:
            raise ValueError('Snapshot journal missing. Run --recover.')
        return [load(p) for p in sorted(self.store.glob('*.json'))]

    def active(self):
        items = [j for j in self.history() if j['status'] != 'restored']
        if len(items) > 1:
            raise ValueError("Multiple outstanding snapshots")
        return items[0] if items else None

    def persist(self, j):
        ident = str(uuid.UUID(j['id']))
        save(self.store / (ident + '.mirror'), j)
        save(self.store / (ident + '.json'), j)

    def recover(self, choice='ask'):
        with self.locked():
            for mirror in self.store.glob('*.mirror'):
                path = mirror.with_suffix('.json')
                try:
                    load(path)
                except (OSError, ValueError, KeyError, TypeError):
                    backup = load(mirror)
                    if str(uuid.UUID(backup['id'])) != path.stem:
                        raise ValueError('Snapshot identity mismatch')
                    if path.exists():
                        path.rename(path.with_suffix('.corrupt-' + str(uuid.uuid4())))
                    save(path, backup)
            active = self.active()
            return self._restore(active, choice) if active else {}

    def activate(self, profile, values, environment, verify=None):
        with self.locked():
            previous = self.active()
            if previous and previous['status'] != 'active':
                raise ValueError("Interrupted operation. Run --recover first.")
            if previous and set(previous['entries']) - (set(values) | {'icons'}):
                raise ValueError('Restore the earlier build using its original installer and CLI before switching.')
            for key, value in values.items():
                self.backend.validate(key, value)
            if previous:
                conflicts = self._restore(previous, 'ask')
                if conflicts:
                    raise ValueError(f"Resolve changes before switching: {conflicts}")
            entries = {k: {'before': self.backend.read(k), 'after': v, 'phase': 'new'}
                       for k, v in values.items()}
            j = dict(id=str(uuid.uuid4()), version=1, profile=profile, environment=environment,
                     time=datetime.now(timezone.utc).isoformat(), status='applying', entries=entries)
            self.persist(j)
            try:
                for key, entry in entries.items():
                    if self.backend.read(key) != entry['before']:
                        raise ValueError(f"{key} changed during activation")
                    entry['phase'] = 'intent'
                    self.persist(j)
                    self.backend.write(key, entry['after'])
                    entry['phase'] = 'applied'
                    self.persist(j)
                if verify:
                    verify(profile)
                j['status'] = 'active'
                self.persist(j)
            except Exception:
                self._restore(j, 'ask')
                raise
            return j

    def restore(self, choice='ask'):
        if choice not in ('ask', 'keep', 'original'):
            raise ValueError("Unknown conflict resolution")
        with self.locked():
            current = self.active()
            return self._restore(current, choice) if current else {}

    def _restore(self, j, choice):
        j['status'] = 'restoring'
        self.persist(j)
        conflicts = {}
        for key, entry in reversed(list(j['entries'].items())):
            if entry['phase'] in ('new', 'done', 'kept'):
                continue
            now = self.backend.read(key)
            if now != entry['before']:
                if now != entry['after']:
                    conflicts[key] = dict(current=now, original=entry['before'], applied=entry['after'])
                    if choice == 'ask':
                        continue
                    if choice == 'keep':
                        entry.update(phase='kept', kept=now)
                        self.persist(j)
                        continue
                self.backend.write(key, entry['before'])
            entry['phase'] = 'done'
            self.persist(j)
        if not conflicts or choice != 'ask':
            j['status'] = 'restored'
        self.persist(j)
        return conflicts if j['status'] != 'restored' else {}
