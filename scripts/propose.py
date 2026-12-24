"""Called only from the protected default branch. Never merge or force-push."""
import json
import os
import subprocess
from pathlib import Path
from check_upstreams import REPO, sha
from check import require


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def propose(base, revision):
    sha(base)
    branch = 'update/rules-' + sha(revision)[:12]
    require(os.environ.get('GITHUB_REPOSITORY') == REPO and
            os.environ.get('GITHUB_REF') == 'refs/heads/main', 'untrusted context')
    require(command('git','rev-parse','HEAD') == base, 'wrong checkout')
    changed = set(command('git','diff','--name-only').splitlines())
    require(changed == {'Shadowrocket_fish.conf','maintenance/Shadowrocket_fish.conf.in','maintenance/sources.json'}, 'unexpected changed paths')
    if command('git','ls-remote','origin','refs/heads/main').split()[0] != base:
        print('main moved, rerun review')
        return
    prs = json.loads(command('gh','pr','list','--repo',REPO,'--state','open','--json','headRefName,url','--limit','100'))
    if any(pr['headRefName'].startswith(('update/rules-', 'update/awavenue-')) for pr in prs):
        print('Review the existing candidate first. No overwrite.')
        return
    if command('git','ls-remote','origin','refs/heads/'+branch):
        print('Branch exists. Check PR permissions or existing manual work.')
        return
    command('git','add','--',*sorted(changed))
    command('git','-c','user.name=github-actions[bot]','-c','user.email=41898282+github-actions[bot]@users.noreply.github.com',
            'commit','-m','Review locked rules '+revision)
    command('git','push','origin','HEAD:refs/heads/'+branch)
    print(command('gh','pr','create','--repo',REPO,'--base','main','--head',branch,'--draft',
                  '--title','Review locked rules '+revision[:12], '--body-file','audit/report.md'))


def guarded_proposal(base, pin):
    try:
        propose(base, pin)
    except subprocess.CalledProcessError as error:
        if error.cmd[0] != 'gh' and error.cmd[:2] != ('git', 'push'):
            raise
        print('::warning::Automatic proposal unavailable. See audit report and check branch/PR permissions.')


if __name__ == '__main__':
    data = json.loads(Path('audit/candidate.json').read_text())
    guarded_proposal(os.environ['GITHUB_SHA'], data['pin'])
