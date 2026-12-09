import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from engine import Engine


class Memory:
    def __init__(self):
        self.values={'wallpaper':'original','icons':None}
        self.interrupt = None

    def validate(self,key,value):
        assert key in self.values and isinstance(value,str)

    def read(self,key):
        return self.values[key]

    def write(self,key,value):
        self.values[key]=value
        if self.interrupt:
            failure,self.interrupt=self.interrupt,None
            raise failure


class Transactions(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.backend=Memory()
        self.before=self.backend.values.copy()
        self.engine=Engine(temp.name,self.backend)

    def activate(self,name='one',verify=None):
        self.engine.activate(name,{'icons':name,'wallpaper':name},{},verify)

    def test_five_switch_and_restore_cycles(self):
        for i in range(5):
            self.activate()
            self.activate('two')
            self.engine.restore()
            self.assertEqual(self.before,self.backend.values)
        self.assertEqual(len(self.engine.history()),10)

    def test_rollback(self):
        self.backend.interrupt=RuntimeError('injected write failure')
        with self.assertRaises(RuntimeError): self.activate()
        self.assertEqual(self.before,self.backend.values)
        self.assertIsNone(self.engine.active())

    def test_shell_failed_to_render(self):
        def fail(profile): raise RuntimeError(profile)
        with self.assertRaises(RuntimeError): self.activate(verify=fail)
        self.assertEqual(self.before,self.backend.values)

    def test_process_interruption(self):
        self.backend.interrupt=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt): self.activate()
        self.assertEqual(self.engine.active()['status'],'applying')
        Engine(self.engine.store,self.backend).recover()
        self.assertEqual(self.before,self.backend.values)

    def test_interrupted_restore(self):
        self.activate()
        self.backend.interrupt=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt): self.engine.restore()
        self.engine.recover()
        self.assertEqual(self.before,self.backend.values)

    def test_user_conflict_keep(self):
        self.activate()
        self.backend.values['icons']='user'
        self.assertIn('icons',self.engine.restore())
        self.engine.restore('keep')
        self.assertEqual(self.backend.values,{'wallpaper':'original','icons':'user'})

    def test_user_conflict_restore(self):
        self.activate()
        self.backend.values['icons']='user'
        with self.assertRaises(ValueError): self.activate('two')
        self.engine.restore('original')
        self.assertEqual(self.before,self.backend.values)

    def test_lock(self):
        with self.engine.locked():
            with self.assertRaises(BlockingIOError): self.activate()

    def test_corrupt_journal(self):
        self.activate()
        next(self.engine.store.glob('*.json')).write_text('{}')
        with self.assertRaises(KeyError): self.engine.active()
        self.engine.recover()
        self.assertEqual(self.before,self.backend.values)

    def test_missing_journal(self):
        self.activate()
        next(self.engine.store.glob('*.json')).unlink()
        with self.assertRaises(ValueError): self.activate()
        self.engine.recover()
        self.assertEqual(self.before,self.backend.values)
