import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from registry import load,active,check_identity,git
from report import report,insights
from public_check import check


class TestRegistry(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        git(self.root,'init','-b','main')
        for k,v in [('user.name','Fixture'),('user.email','test@localhost'),('commit.gpgsign','false')]:
            git(self.root,'config',k,v)
        self.assertFalse(report(self.root,inventory=True)['records'])
        fixture=ROOT/'tests/fixtures'
        (self.root/'catalog').mkdir()
        shutil.copy(fixture/'app.json',self.root/'catalog/demo-app.json')
        self.row=json.loads((fixture/'shortcut.json').read_text())
        self.folder=self.root/'customizations/keybinding/demo-open'
        self.folder.mkdir(parents=True)
        (self.folder/'binding.lua').write_text('-- fixture')
        self.write()

    def write(self,**changes):
        self.row.update(changes)
        (self.folder/'record.json').write_text(json.dumps(self.row))

    def commit(self,subject):
        git(self.root,'add','customizations','catalog')
        git(self.root,'commit','--only','-m',subject,'--','customizations','catalog')

    def test_lifecycle(self):
        (self.root/'other').write_text('unrelated')
        git(self.root,'add','other')
        self.commit('Add')
        self.write(name='New label')
        self.commit('Rename')
        for state in ['disabled','retired','enabled']:
            self.write(state=state)
            check_identity(self.root,load(self.root)[0])
            self.commit(state)
        self.assertEqual(git(self.root,'diff','--cached','--name-only').strip(),'other')
        rows=report(self.root,inventory=True)['records']
        self.assertEqual(len(rows[1]['history']),5)
        self.assertEqual(rows[1]['effective'],'dormant')
        with patch('shutil.which',return_value='/mock'):
            self.assertEqual(active(*load(self.root)),{'demo-open'})
        self.write(created='2027-01-01')
        with self.assertRaises(ValueError):
            check_identity(self.root,load(self.root)[0])
        shutil.rmtree(self.folder)
        with self.assertRaises(ValueError):
            check_identity(self.root,load(self.root)[0])

    def test_invalid(self):
        for changes in [dict(schema_version=2),dict(depends_on=['missing']),dict(depends_on=['demo-open']),
                        dict(files=['../x']),dict(files=['/etc/passwd']),dict(id='demo-app'),dict(state='other')]:
            with self.subTest(changes=changes):
                old=self.row.copy()
                self.write(**changes)
                with self.assertRaises(ValueError):
                    load(self.root)
                self.row=old
        self.write()
        (self.folder/'binding.lua').unlink()
        (self.folder/'binding.lua').symlink_to(self.root/'catalog/demo-app.json')
        with self.assertRaises(ValueError):
            load(self.root)

    def test_threshold(self):
        self.row.update(effective='active')
        for days,expected in [(89,False),(90,True),(0,False)]:
            self.row.update(usage={'eligible_days':days,'gap_days':150})
            self.assertEqual(bool(insights(self.row,{})),expected)
        self.row.update(usage=None)
        self.assertFalse(insights(self.row,{}))
        self.row.update(usage={'eligible_days':365},measurement='always-on')
        self.assertFalse(insights(self.row,{}))

    def test_public(self):
        self.assertFalse(check('stats/2026.json',b'{}'))
        self.assertFalse(check('docs/private.md',b'ghp_'+b'b'*36))
        self.assertTrue(check('README.md',b'Example'))

    def test_no_tracker(self):
        for result in ('true','false'):
            proc=subprocess.run([ROOT/'bin/my-omarchy','run','unknown','--','/usr/bin/'+result],
                                env={'PATH':'/usr/bin'})
            self.assertEqual(proc.returncode,int(result=='false'))
