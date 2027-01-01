"""Rehearse publication locally. Restrict all Git transports to filesystem paths."""
from pathlib import Path
import os
import tempfile
import subprocess

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as home:
    for name in ('my-omarchy','my-omarchy-dashboard','my-omarchy-tracker'):
        (Path(home)/(name+'.git')).symlink_to(root.parent/name,target_is_directory=True)
    env=dict(os.environ, HOME=home,GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_NOSYSTEM='1',
             GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='url.'+Path(home).as_uri()+'/.insteadOf',
             GIT_CONFIG_VALUE_0='https://github.com/fixture/',XDG_RUNTIME_DIR=home)
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    cmd=['bash',str(root/'bootstrap.sh'),'fixture',revision,'--stage']
    subprocess.run(cmd,cwd=home,env=env,check=True)
    checkout=Path(home)/'Work/my-omarchy'
    assert not (Path(home)/'.agents/AGENTS.md').exists()
    (checkout/'README.md').write_text('Simulated local edit')
    assert subprocess.run(cmd,cwd=home,env=env).returncode!=0
    assert (checkout/'README.md').read_text()=='Simulated local edit'
    print('Bootstrap rehearsal and divergent checkout protection passed.')
