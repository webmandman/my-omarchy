"""Run Git directly for a validated bar selection. No patch parsing."""
import sys
import subprocess


def waiting(info, git):
    if not info['ahead']:
        return []
    raw = git('log','--max-count=200','--format=%H%x00%s',info['base']+'..'+info['head'])
    result = []
    for entry in raw.split(b'\n'):
        if entry:
            oid,_,subject = entry.partition(b'\0')
            result.append(dict(id=oid.decode(),label=subject.decode('utf8','replace')[:160] or oid[:10].decode()))
    return result


def commands(key,info,git,root):
    if key not in info['rows']:
        if not any(entry['id']==key for entry in waiting(info,git)):
            raise ValueError('stale')
        yield '', ['show','--diff-merges=first-parent',key,'--']
        return
    paths=info['rows'][key]['paths']
    for path in paths:
        target=root/path
        if target.resolve()!=target or (target.exists() and not target.is_file()):
            raise ValueError('unsupported path')
    for section,flags in [('Staged',['--cached']),('Working tree',[])]:
        if git('diff','--name-only','-z',*flags,'--',*paths):
            yield section,['diff',*flags,'--',*paths]
    unknown=git('ls-files','--others','--exclude-standard','-z','--',*paths)
    for name in filter(None,unknown.split(b'\0')):
        path=name.decode()
        if path not in paths:
            raise ValueError('stale')
        yield 'New file',['diff','--no-index','--','/dev/null',path]


def show(key,info,git,root,env):
    jobs=list(commands(key,info,git,root))
    if not jobs:
        raise ValueError('stale')
    interactive=sys.stdout.isatty()
    pager=None
    if interactive:
        # Git pager settings can be shell commands. Never splice a filename,
        # revision or anything from the selected change into this command.
        viewer=git('var','GIT_PAGER').decode().strip()
        if viewer in ('','cat','less'):
            viewer='less -R -+F'
        pager=subprocess.Popen(viewer,shell=True,cwd=root,env=env,stdin=subprocess.PIPE)
    output=pager.stdin if pager else sys.stdout.buffer
    try:
        for heading,args in jobs:
            if heading:
                output.write(('\n  '+heading+'\n\n').encode())
                output.flush()
            command, *rest=args
            result=subprocess.run(['git','--no-pager',command,'--no-ext-diff','--no-textconv',
                                   '--color=always' if interactive else '--color=never',*rest],
                                  cwd=root,env=env,stdout=output)
            if result.returncode==-13:
                break
            if result.returncode and not ('--no-index' in args and result.returncode==1):
                raise ValueError('git failed')
    except BrokenPipeError:
        pass  # Pager closed before Git finished.
    finally:
        if pager:
            try:
                pager.stdin.close()
            except BrokenPipeError:
                pass
            pager.wait()
