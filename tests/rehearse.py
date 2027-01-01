"""Exercise a complete installation in a temp home without touching the active session."""
import argparse
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def rehearse(tracker):
    with tempfile.TemporaryDirectory(prefix='my-omarchy-') as temp:
        home = Path(temp)
        repo = home/'Work/my-omarchy'
        for name in ['AGENTS.md','restore.sh','bin','scripts']:
            src = ROOT/name
            dest = repo/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            if src.is_dir():
                shutil.copytree(src,dest)
            else:
                shutil.copy(src,dest)
        local = home/'.local/bin'
        local.mkdir(parents=True)
        env = dict(HOME=temp,PATH=f'{local}:/usr/bin:/bin',XDG_RUNTIME_DIR=temp,
                   MY_OMARCHY_TEST='1',QT_QPA_PLATFORM='offscreen')
        def call(*args):
            return subprocess.check_output(args,env=env,text=True,cwd=repo,timeout=20)
        def stub(name,body):
            dest=local/name
            dest.write_text('#!/bin/sh\n'+body+'\n')
            dest.chmod(0o755)
        stub('omarchy','echo "SUPER + E → Other"')
        stub('hyprctl','exit 0')
        stub('demo', 'echo launched >> "$HOME/launches"')
        state = home/'stats'
        agent = tracker.resolve()/'bin/my-omarchy-tracker'
        stub('my-omarchy-tracker', 'exec '+shlex.join([str(agent),'--state',str(state)])+' "$@"')
        demo = json.loads((ROOT/'tests/fixtures/app.json').read_text())
        demo['executable']='demo'
        (repo/'catalog').mkdir()
        (repo/'catalog/demo-app.json').write_text(json.dumps(demo))
        folder=repo/'customizations/keybinding/demo-open'
        folder.mkdir(parents=True)
        shutil.copy(ROOT/'tests/fixtures/shortcut.json',folder/'record.json')
        (folder/'binding.lua').write_text(
            'o.bind("SUPER + SHIFT + F12", "Test", "my-omarchy run demo-open -- my-omarchy run demo-app -- demo")\n')
        config=home/'.config/hypr'
        defaults=Path('/usr/share/omarchy/config/hypr')
        if defaults.is_dir():
            shutil.copytree(defaults,config)
        call('./restore.sh','--preview')
        assert not (local/'my-omarchy').exists()
        call('./restore.sh','--apply')
        assert 'Desktop is current' in call('./restore.sh','--apply')
        assert json.loads(call('my-omarchy','drift'))==[]
        if defaults.is_dir() and shutil.which('Hyprland'):
            out=call('Hyprland','--verify-config','-c',config/'hyprland.lua')
            assert 'config ok' in out, out
            print('Hyprland configuration parsed successfully.')
        eligible=home/'.local/state/my-omarchy/eligible.json'
        daemon=subprocess.Popen(['my-omarchy-tracker','serve','--registry',eligible],env=env)
        def launch():
            call('my-omarchy','run','demo-open','--','my-omarchy','run','demo-app','--','demo')
        try:
            for _ in range(100):
                if (state/'query').exists():
                    break
                time.sleep(.02)
            launch()
            for _ in range(40):
                data=json.loads(call('my-omarchy','report'))
                if all(row['usage'] and row['usage']['count']==1 for row in data['records']):
                    break
                time.sleep(.04)
            assert [r['usage']['count'] for r in data['records']]==[1,1],data
            assert all(r['usage']['eligible_days']==0 for r in data['records'])
        finally:
            daemon.terminate()
            daemon.wait(timeout=5)
        launch()
        for _ in range(30):
            if (home/'launches').read_text().count('launched')==2:
                break
            time.sleep(.05)
        assert (home/'launches').read_text().count('launched')==2
        assert all(row['usage'] is None for row in json.loads(call('my-omarchy','report'))['records'])
        # Simulate midnight in the disposable writer only, then restore twice.
        call('python3','-c',
             'import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); '
             'from tracker import store; db=store.connect(Path(sys.argv[2])); '
             'store.close_days(db,"9999-12-31"); db.commit(); db.close()',
             str(tracker.resolve()),str(state))
        exported=home/'closed-days'
        call('my-omarchy-tracker','export',exported)
        fresh=home/'restored-stats'
        admin=[agent,'--state',fresh]
        for _ in range(2):
            call(*admin,'recover',exported)
        call(*admin,'verify')
        restored=json.loads(call('python3','-c',
             'import sys,json; from pathlib import Path; sys.path.insert(0,sys.argv[1]); '
             'from tracker import store; db=store.connect(Path(sys.argv[2])); '
             'print(json.dumps(store.query(db)))',str(tracker.resolve()),str(fresh)))
        assert len(restored['machines'])==2
        assert {k:v['count'] for k,v in restored['records'].items()}=={'demo-open':1,'demo-app':1}
        print('Passed recovery into a new machine identity and repeated import.')
        row=json.loads((folder/'record.json').read_text())
        row['state']='retired'
        (folder/'record.json').write_text(json.dumps(row))
        call('./restore.sh','--apply')
        assert 'demo-open' not in json.loads(eligible.read_text())
        print('Passed restore twice, action and launch counted once, tracker outage, retirement.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('tracker',type=Path)
    rehearse(parser.parse_args().tracker)
