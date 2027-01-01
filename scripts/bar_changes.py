"""Local JSON bridge for the bar. Git paths come only from a fresh status scan."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import desktop
import change_diff
from registry import load, check_identity
from public_check import check

ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home()/'.local/state/my-omarchy'
ENV = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_LITERAL_PATHSPECS='1',
           GIT_OPTIONAL_LOCKS='0', GIT_SSH_COMMAND='ssh -o BatchMode=yes')


class Problem(Exception):
    pass


def git(*args, env=ENV):
    return subprocess.check_output(['git','-C',ROOT,*args], env=env, stderr=subprocess.PIPE,
                                   timeout=45 if args[0]=='push' else 10)


def rev(ref):
    return git('rev-parse','--verify',ref).decode().strip()


def hash_of(value):
    return hashlib.sha256(value).hexdigest()


def group(path):
    parts = path.split('/')
    if parts[0]=='customizations' and len(parts)>=4:
        return '/'.join(parts[:3])
    return path


def counts():
    # Match popup grouping without loading file contents or commit subjects.
    status=git('status','--porcelain=v1','-z','--untracked-files=all','--no-renames')
    groups={group(os.fsdecode(entry[3:])) for entry in status.split(b'\0') if entry}
    try:
        ahead=int(git('rev-list','--count','@{u}..HEAD'))
    except subprocess.CalledProcessError:
        ahead=0
    return dict(total=len(groups),ahead=ahead)


def watch():
    # Emit a constant marker only. QML coalesces Git's bursts of file events.
    os.chdir(ROOT)
    os.execlp('inotifywait','inotifywait','-qmr','--no-dereference',
              '-e','close_write,create,delete,move,attrib','--format','changed',
              '--exclude',r'(^|/)(__pycache__|[.]git/(objects|logs|hooks))(/|$)', '.')


def scan():
    head = rev('HEAD')
    branch = git('branch','--show-current').decode().strip()
    try:
        upstream = git('rev-parse','--symbolic-full-name','@{u}').decode().strip()
        base = rev(upstream)
        ahead, behind = map(int,git('rev-list','--left-right','--count',head+'...'+base).split())
        remote = git('remote','get-url','--push','--all','origin').decode().splitlines()
    except subprocess.CalledProcessError:
        upstream, base, ahead, behind, remote = '', '', 0, 0, []
    blocked = ''
    if not branch or upstream!='refs/remotes/origin/'+branch or len(remote)!=1:
        blocked = 'upstream'
    elif behind:
        blocked = 'behind'
    gitdir = Path(git('rev-parse','--absolute-git-dir').decode().strip())
    if any((gitdir/name).exists() for name in ('MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD',
                                               'rebase-merge','rebase-apply','index.lock')):
        raise Problem('busy')
    rows = {}
    raw = git('status','--porcelain=v1','-z','--untracked-files=all','--no-renames')
    for entry in filter(None,raw.split(b'\0')):
        status = entry[:2].decode()
        if status in ('DD','AU','UD','UA','DU','AA','UU'):
            raise Problem('busy')
        path = entry[3:].decode()
        key = group(path)
        row = rows.setdefault(key,dict(paths=[],label=key,kind='modified',locked=False,sign=[]))
        row['paths'].append(path)
        p = ROOT/path
        if not path.isprintable() or p.is_symlink() or p.resolve()!=p or (p.exists() and
                (not p.is_file() or p.stat().st_size>2_000_000)):
            row['locked']=True
            continue
        if status!='??' and ' ' not in status:
            row['locked']=True  # preserve partial staging
        if status in ('??','A '):
            row['kind']='added'
        if 'D' in status:
            row['kind']='deleted'
        sig = (hash_of(p.read_bytes()),p.stat().st_mode) if p.exists() else None
        row['sign'].append((status,path,sig))
    stamp = hash_of(json.dumps([head,base,branch,remote]).encode())
    result = {}
    for key,row in sorted(rows.items()):
        if len(set(row['paths']))!=len(row['paths']):
            row['locked']=True
        token=hash_of(json.dumps([stamp,row.pop('sign'),key]).encode())
        row['token']=token
        if key.startswith('customizations/') or key.startswith('catalog/'):
            record = ROOT/key
            if key.startswith('customizations/'):
                record /= 'record.json'
            try:
                if record.resolve()==record and record.stat().st_size<65536:
                    name=json.loads(record.read_text()).get('name')
                    if isinstance(name,str) and name.isprintable() and name:
                        row['label']=name
            except (ValueError,AttributeError,OSError):
                pass
        row['label']=row['label'][:100]
        row['path']=key[:150]
        result[token]=row
    return dict(head=head,stamp=stamp,branch=branch,base=base,blocked=blocked,
                ahead=ahead,rows=result)


def safe_tree(tree):
    for line in filter(None,git('ls-tree','-rlz',tree).split(b'\0')):
        desc,name=line.split(b'\t',1)
        mode,kind,sha,size=desc.split()
        if mode not in (b'100644',b'100755') or int(size)>2_000_000 or not check(
                name.decode(),git('cat-file','blob',sha.decode())):
            raise Problem('private')


def publish(info,head):
    if rev('HEAD')!=head or scan()['branch']!=info['branch']:
        raise Problem('stale')
    for commit in git('rev-list',info['base']+'..'+head).decode().splitlines():
        safe_tree(commit)
    try:
        git('push','--no-follow-tags','origin',head+':refs/heads/'+info['branch'])
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
        raise Problem('pending')


def save(info,token,paths):
    # Build the exact selected tree without staging anything in the user's index.
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(ENV,GIT_INDEX_FILE=tmp+'/index')
        git('read-tree',info['head'],env=env)
        git('add','-A','--',*paths,env=env)
        tree=git('write-tree',env=env).decode().strip()
        safe_tree(tree)
        git('checkout-index','-a','--prefix='+tmp+'/snapshot/',env=env)
        records,_=load(Path(tmp)/'snapshot')
        check_identity(ROOT,records)
        if token not in scan()['rows']:
            raise Problem('stale')
        subject='Save '+info['rows'][token]['path']
        # The alternate index contains exactly HEAD plus this row, including new files.
        # Keep unrelated staging in the real index intact.
        staged=git('ls-files','--stage','-z','--',*paths)
        git('commit','-m',subject,env=env)
        if staged!=git('ls-files','--stage','-z','--',*paths):
            raise Problem('pending')
        git('reset','-q','HEAD','--',*paths)
        head=rev('HEAD')
        if rev('HEAD^{tree}')!=tree or rev('HEAD^')!=info['head']:
            raise Problem('pending')
    publish(info,head)


def undo(info,token,paths):
    # Keep the exact working files outside Git for manual recovery.
    folder=Path(tempfile.mkdtemp(prefix='undo-',dir=STATE))
    originals={}
    tracked=set(git('ls-tree','-rz','--name-only',info['head'],'--',*paths).decode().split('\0'))
    for path in paths:
        target=ROOT/path
        if target.exists():
            backup=folder/path
            backup.parent.mkdir(parents=True,exist_ok=True)
            backup.write_bytes(target.read_bytes())
            backup.chmod(target.stat().st_mode & 0o777)
        originals[path]=target.exists()
    (folder/'.undo-manifest').write_text(json.dumps(originals))
    if token not in scan()['rows']:
        raise Problem('stale')
    staged=[p.decode() for p in git('diff','--cached','--name-only','-z','--',*paths).split(b'\0') if p]
    # Avoid applying unrelated, pending desktop changes while reversing this row.
    managed=any(p.startswith(('customizations/','catalog/')) for p in paths)
    if managed:
        try:
            previous=desktop.plan(*load(ROOT))
        except ValueError:
            previous={}
    changed=[]
    reset=False
    try:
        for path in paths:
            p=ROOT/path
            if path in tracked:
                git('restore','--source='+info['head'],'--worktree','--',path)
            else:
                p.unlink()
            changed.append(path)
        if staged:
            git('reset','-q',info['head'],'--',*staged)
            reset=True
        if managed:
            records,apps=load(ROOT)
            check_identity(ROOT,records)
            plan=desktop.plan(records,apps)
            desktop.transact({k:v for k,v in plan.items() if previous.get(k)!=v})
    except Exception:
        for path in changed:
            p=ROOT/path
            if originals[path]:
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((folder/path).read_bytes())
                p.chmod((folder/path).stat().st_mode & 0o777)
            else:
                p.unlink(missing_ok=True)
        if reset:
            git('add','-A','--',*staged)
        raise


def action(op,token):
    info=scan()
    if op=='push':
        if token!=info['stamp'] or not info['ahead']:
            raise Problem('stale')
        if info['blocked']:
            raise Problem(info['blocked'])
        publish(info,info['head'])
        return 'published'
    row=info['rows'].get(token)
    if not row or row['locked']:
        raise Problem('stale')
    if op=='save':
        if info['blocked']:
            raise Problem(info['blocked'])
        save(info,token,row['paths'])
        return 'saved'
    if op=='undo':
        undo(info,token,row['paths'])
        return 'undone'
    raise Problem('error')


def run(args):
    if args==['watch']:
        watch()
    if args==['count']:
        return counts()
    notice=''
    if args!=['list']:
        STATE.mkdir(parents=True,exist_ok=True)
        with (STATE/'bar.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:
                notice=action(*args)
            except Problem as exc:
                notice=str(exc)
            except ValueError:
                notice='invalid'
            except (OSError,subprocess.SubprocessError):
                notice='error'
    info=scan()
    rows=list(info['rows'].values())
    for row in rows:
        row['count']=len(row.pop('paths'))
    return dict(commits=change_diff.waiting(info,git),rows=rows[:200],total=len(rows),stamp=info['stamp'],ahead=info['ahead'],
                blocked=info['blocked'],notice=notice)


if __name__=='__main__':
    try:
        if sys.argv[1:2]==['diff']:
            try:
                change_diff.show(sys.argv[2],scan(),git,ROOT,ENV)
            except (Problem,ValueError,IndexError,OSError,subprocess.SubprocessError) as exc:
                print("Cannot display this change. Refresh My Omarchy and try again.",file=sys.stderr)
                if sys.stdin.isatty():
                    input("Press Enter to close.")
                sys.exit(1)
        else:
            print(json.dumps(run(sys.argv[1:])))
    except Problem as exc:
        print(json.dumps(dict(error=str(exc))))
    except Exception:
        print(json.dumps(dict(error='error')))
