"""Review tracked and staged public material. Do not print matching private strings."""
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
allowed={'SPEC.md','PLAN.md','README.md','AGENTS.md','.gitignore','install.sh','restore.sh',
         'bin/my-omarchy','components.json','bootstrap.sh'}
suffixes={'scripts':{'.py','.sh'},'schemas':{'.json'},'tests':{'.py','.json','.sh','.lua'},
          'docs':{'.md'},'catalog':{'.json'},'customizations':{'.json','.lua','.sh','.toml','.conf','.jsonc','.qml'}}
sensitive=re.compile(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[a-zA-Z0-9_]{30,}|https://[^/\s]+:[^/\s]+@|/hom[e]/[^/\s]+/')
def check(name,data):
    p=Path(name)
    if name not in allowed and name not in ('catalog/.gitkeep','customizations/.gitkeep'):
        if p.suffix not in suffixes.get(p.parts[0],set()):
            return False
    return b'\0' not in data and not sensitive.search(data)

def main():
    files=subprocess.check_output(['git','ls-files','--stage','-z'],cwd=ROOT).split(b'\0')
    bad=[]
    for line in filter(None,files):
        fields,name=line.split(b'\t',1)
        mode,sha,stage=fields.split()
        if mode not in (b'100644',b'100755') or stage!=b'0' or not check(name.decode(),subprocess.check_output(
            ['git','cat-file','blob',sha],cwd=ROOT)):
            bad.append(name.decode())
    if bad:
        sys.exit('Review blocked files: '+', '.join(bad))
    print('Index passed basic public-file checks. Review the diff manually before publishing.')
if __name__=='__main__':
    main()
