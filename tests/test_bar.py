"""End-to-end bridge tests. Git transports are limited to temporary local remotes."""
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
WIDGET=Path("customizations/plugin/my-omarchy-bar/webmandman.my-omarchy")


class BarTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.root=self.home/'repo'
        self.remote=self.home/'public.git'
        self.root.mkdir()
        self.env=dict(HOME=tmp.name,PATH='/usr/bin:/bin',GIT_ALLOW_PROTOCOL='file',
                      GIT_CONFIG_NOSYSTEM='1',PYTHONDONTWRITEBYTECODE='1')
        self.git('init','-q','-b','main')
        self.git('config','user.name','Test')
        self.git('config','user.email','test@localhost')
        self.git('init','--bare','-q','-b','main',str(self.remote))
        self.git('remote','add','origin',str(self.remote))
        for path in ['bin','scripts']:
            shutil.copytree(BASE/path,self.root/path,ignore=shutil.ignore_patterns('__pycache__'))
        for path in ['README.md','PLAN.md','AGENTS.md']:
            (self.root/path).write_text('before')
        self.git('add','.')
        self.git('commit','-qm','Initial')
        self.git('push','-qu','origin','main')

    def git(self,*args):
        return subprocess.check_output(['git',*args],cwd=self.root,env=self.env,text=True).strip()

    def bridge(self,*args):
        return json.loads(subprocess.check_output(['bin/my-omarchy','changes',*args],
                                                  cwd=self.root,env=self.env,text=True,timeout=12))

    def row(self,path):
        return next(row for row in self.bridge('list')['rows'] if row['path']==path)

    def diff(self,token,code=0):
        proc=subprocess.run(['bin/my-omarchy','changes','diff',token],cwd=self.root,
                            env=self.env,capture_output=True,text=True,timeout=12)
        self.assertEqual(proc.returncode,code,proc.stderr)
        return proc.stdout

    def test_bar_count(self):
        self.assertEqual(self.bridge('count'),dict(total=0,ahead=0))
        (self.root/'README.md').write_text('edit')
        self.git('commit','-qam','Pending')
        folder=self.root/'customizations/appearance/example'
        folder.mkdir(parents=True)
        (folder/'a.lua').touch()
        (folder/'b.lua').touch()
        (self.root/'PLAN.md').write_text('staged')
        self.git('add','PLAN.md')
        self.assertEqual(self.bridge('count'),dict(total=2,ahead=1))
        self.assertEqual(len(self.bridge('list')['rows']),2)
        self.git('push','-q')
        self.assertEqual(self.bridge('count'),dict(total=2,ahead=0))

    def test_diff_working(self):
        p=self.root/'README.md'
        p.write_text('first edit\n')
        self.git('add','README.md')
        p.write_text('second edit\n')
        (self.root/'PLAN.md').write_text('other')
        before=self.git('status','--porcelain')
        token=self.row('README.md')['token']
        view=self.diff(token)
        self.assertIn('Staged',view)
        self.assertIn('Working tree',view)
        self.assertIn('+first edit',view)
        self.assertIn('+second edit',view)
        self.assertNotIn('PLAN.md',view)
        self.assertEqual(self.git('status','--porcelain'),before)
        p.write_text('third edit')
        self.diff(token,1)
        self.diff('--help',1)

    def test_diff_added_deleted(self):
        p=self.root/'notes $(touch UNEXPECTED).md'
        p.write_text('<b>literal</b>\n')
        view=self.diff(self.row(p.name)['token'])
        self.assertIn(p.name,view)
        self.assertIn('+<b>literal</b>',view)
        self.assertFalse((self.root/'UNEXPECTED').exists())
        (self.root/'PLAN.md').unlink()
        self.assertIn('-before',self.diff(self.row('PLAN.md')['token']))

    def test_diff_waiting(self):
        for path in ['README.md','PLAN.md']:
            (self.root/path).write_text('change')
            self.git('commit','-qm','Edit '+path,'--',path)
        data=self.bridge('list')
        self.assertEqual([c['label'] for c in data['commits']],['Edit PLAN.md','Edit README.md'])
        for entry in data['commits']:
            view=self.diff(entry['id'])
            self.assertIn('commit '+entry['id'],view)
            self.assertIn('diff --git a/'+entry['label'][5:],view)
            self.assertEqual(view.count('diff --git'),1)
        self.diff(self.git('rev-parse','origin/main'),1)
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_save_one(self):
        (self.root/'README.md').write_text('after')
        (self.root/'PLAN.md').write_text('different')
        self.git('add','PLAN.md')
        data=self.bridge('save',self.row('README.md')['token'])
        self.assertEqual(data['notice'],'saved',data)
        self.assertEqual(self.git('show','origin/main:README.md'),'after')
        self.assertEqual(self.git('show','origin/main:PLAN.md'),'before')
        self.assertEqual(self.git('diff','--cached','--name-only'),'PLAN.md')
        self.assertEqual(data['ahead'],0)

    def test_stale(self):
        p=self.root/'PLAN.md'
        p.write_text('mine')
        token=self.row('PLAN.md')['token']
        p.write_text('other edit')
        for op in ('save','undo'):
            self.assertEqual(self.bridge(op,token)['notice'],'stale')
        self.assertEqual(p.read_text(),'other edit')
        self.assertEqual(self.bridge('undo',self.row('PLAN.md')['token'])['notice'],'undone')
        self.assertEqual(p.read_text(),'before')
        copy=next(self.home.glob('.local/state/my-omarchy/undo-*/PLAN.md'))
        self.assertEqual(copy.read_text(),'other edit')

    def test_new_then_delete(self):
        p=self.root/'SPEC.md'
        p.write_text('example')
        self.assertEqual(self.bridge('save',self.row('SPEC.md')['token'])['notice'],'saved')
        self.assertEqual(self.git('show','origin/main:SPEC.md'),'example')
        self.assertEqual(self.git('status','--porcelain'),'')
        p.unlink()
        self.assertEqual(self.bridge('save',self.row('SPEC.md')['token'])['notice'],'saved')
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_undo_staged(self):
        (self.root/'PLAN.md').write_text('after')
        self.git('add','PLAN.md')
        self.assertEqual(self.bridge('undo',self.row('PLAN.md')['token'])['notice'],'undone')
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_retry(self):
        (self.root/'PLAN.md').write_text('mine')
        offline=self.home/'offline.git'
        self.remote.rename(offline)
        data=self.bridge('save',self.row('PLAN.md')['token'])
        self.assertEqual(data['notice'],'pending',data)
        self.assertEqual(data['ahead'],1)
        self.assertEqual(data['total'],0)
        offline.rename(self.remote)
        self.assertEqual(self.bridge('push',data['stamp'])['notice'],'published')
        self.assertEqual(self.git('rev-list','--count','HEAD'),'2')

    def test_partial_and_private(self):
        p=self.root/'README.md'
        p.write_text('ghp_'+'x'*36)
        self.assertEqual(self.bridge('save',self.row('README.md')['token'])['notice'],'private')
        self.git('add','README.md')
        p.write_text('not staged')
        self.assertTrue(self.row('README.md')['locked'])

    def test_group_undo(self):
        folder=self.root/'customizations/appearance/demo'
        folder.mkdir(parents=True)
        row=json.loads((BASE/'tests/fixtures/shortcut.json').read_text())
        row.update(id='demo',name='<img src="example">',category='appearance',depends_on=[],state='disabled')
        (folder/'record.json').write_text(json.dumps(row))
        (folder/'binding.lua').write_text('-- test')
        item=self.row('customizations/appearance/demo')
        self.assertEqual(item['count'],2)
        self.assertEqual(item['label'],row['name'])
        self.assertEqual(self.bridge('undo',item['token'])['notice'],'undone')
        self.assertEqual(self.git('status','--porcelain'),'')
        widget=(BASE/WIDGET/'BarWidget.qml').read_text()
        self.assertIn('textFormat: Text.PlainText',widget)
        self.assertIn('tooltipText: strings.t("tooltip")',widget)
        self.assertNotIn('Text.AutoText',widget)

    def test_plugin_restore(self):
        shutil.copytree(BASE/WIDGET.parent,self.root/WIDGET.parent)
        config=self.home/'.config/omarchy/shell.json'
        config.parent.mkdir(parents=True)
        config.write_text('{"bar":{"layout":{"right":[{"id":"existing"}]}}}')
        def desktop(cmd):
            return subprocess.check_output(['bin/my-omarchy',cmd],cwd=self.root,env=self.env,text=True)
        desktop('apply')
        self.assertEqual(json.loads(desktop('drift')),[])
        self.assertEqual(len(json.loads(config.read_text())['bar']['layout']['right']),2)
        self.assertIn('current',desktop('apply'))
        desktop('rollback')
        self.assertEqual(json.loads(config.read_text())['bar']['layout']['right'],[{'id':'existing'}])
