"""Read public sources, validate the complete ruleset and stage a review, never push."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
import shutil
import tempfile
import time
import urllib.request
import urllib.error
import subprocess
from pathlib import Path

from inspect_rules import findings, overview, enforce
from render import TEMPLATE, render
from check import CONF, RAW, ROOT, SELF, SOURCES, check, lines, require, urls

LITE = 'blackmatrix7/ios_rule_script'
AWA = 'TG-Twilight/AWAvenue-Ads-Rule'
ORIGINAL = 'LingJingMaster/Shadowrocket-Rules'
FILTER = 'Filters/AWAvenue-Ads-Rule-Surge-RULE-SET-Only.Ads.list'
REPO = 'fishingfish/AI-Works'


def sha(value):
    require(re.fullmatch('[0-9a-f]{40}', value), 'invalid SHA')
    return value


def download(url):
    require(url.startswith((RAW, 'https://api.github.com/repos/')), 'host')
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'AI-Works-rule-check'})
            with urllib.request.urlopen(req, timeout=25) as response:
                require(response.url == url, 'redirect')
                data = response.read(8_000_001)
            require(0 < len(data) <= 8_000_000 and not data.lstrip().startswith(b'<'), 'invalid data')
            return data
        except OSError:
            if i == 2:
                raise
            time.sleep(2 ** i)


def head(repo, branch):
    require((repo, branch) in ((ORIGINAL, 'main'), (LITE, 'master'), (AWA, 'main')), 'unexpected branch')
    try:
        return sha(json.loads(download(f'https://api.github.com/repos/{repo}/commits/{branch}'))['sha'])
    except urllib.error.HTTPError as exc:
        if exc.code not in (403, 429):
            raise
    # Read a single public ref when the runner's anonymous API quota is exhausted.
    ref = 'refs/heads/'+branch
    print('API limited, checking public Git ref', repo, ref)
    row = subprocess.check_output(['git','-c','credential.helper=','-c','http.followRedirects=false',
                                   'ls-remote','--refs','--exit-code',f'https://github.com/{repo}.git',ref],
                                  text=True, timeout=30)
    fields = row.split()
    require(len(fields) == 2 and fields[1] == ref, 'unexpected ref response')
    return sha(fields[0])


def summary(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'lines':len(lines(data.decode()))}


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def validate_sources(src):
    require((src['owner'], src['lite'], src['awa'], src['original'], src['filter']) ==
            (REPO, LITE, AWA, ORIGINAL, FILTER), 'unexpected origin')
    sha(src['pin'])
    sha(src['baseline_lite'])
    sha(src['original_review_base'])
    expected = {Path(p).name for p in src['paths'] if '/' in p} | {Path(FILTER).name}
    require(set(src['baseline']) == expected, 'missing baseline digests')
    for path in src['paths']:
        require(re.fullmatch(r'(rule/Shadowrocket/[A-Za-z0-9_-]+/)?[A-Za-z0-9_-]+\.list',path), path)
    require(len(src['paths']) == len({Path(p).name for p in src['paths']}) == 50
            and len(expected) == 43, 'source paths')


def verify_format(name, body):
    data = lines(body)
    require(data and len(data) <= 100000, 'empty or excessive '+name)
    domain = name.endswith('_Domain.list')
    for row in data:
        require(len(row) <= 2048 and all(c.isprintable() for c in row), name)
        if domain:
            require(re.fullmatch(r'\.?[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*', row), name)
        else:
            require(re.fullmatch(r'(?:DOMAIN(?:-SUFFIX|-KEYWORD)?,[a-zA-Z0-9_.-]+|'
                                 r'IP-(?:CIDR6?|ASN),[0-9a-fA-F:./]+,no-resolve|'
                                 r'(?:USER-AGENT|URL-REGEX),[^,]+)', row), name)


def obtain(src, folder, lite, awa, old=None):
    def fetch(path):
        repo, ref, prior = ((AWA, awa, src['pin']) if path == FILTER else
                            (LITE, lite, src['baseline_lite']))
        name = Path(path).name
        if old and ref == prior:
            shutil.copyfile(old/name, folder/name)
        else:
            (folder/name).write_bytes(download(f'{RAW}{repo}/{sha(ref)}/{path}'))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, [p for p in src['paths'] if '/' in p] + [FILTER]))


def validate_cache(src, cache):
    for name, expected in src['baseline'].items():
        data = (cache/name).read_bytes()
        require(summary(data) == expected, 'pinned digest mismatch: '+name)
        verify_format(name, data.decode())


def candidate(src, old, new, lite, awa, existing, out, report):
    """Check both upstreams as one transaction. No working-tree writes here."""
    updated = dict(src, baseline=dict(src['baseline']))
    changes, blocked = {}, []
    for name, base in src['baseline'].items():
        data = (new/name).read_bytes()
        if summary(data) == base:
            continue
        verify_format(name, data.decode())
        before, after = lines((old/name).read_text()), lines(data.decode())
        if before == after:
            continue
        removed, added = set(before)-set(after), set(after)-set(before)
        changes[name] = [len(added), len(removed)]
        report.append(f'- {name} +{len(added)} -{len(removed)}')
        if max(len(added)+len(removed), abs(len(before)-len(after))) > len(before)*.2:
            blocked.append(name)
        key, ref = ('pin', awa) if name == Path(FILTER).name else ('baseline_lite', lite)
        require(sha(ref) != src[key], 'pinned source changed: '+name)
        updated[key] = ref
    require(not blocked, 'delta over 20%: '+','.join(blocked))
    if not changes:
        return None
    template = TEMPLATE.read_text()
    for key in ('baseline_lite','pin'):
        template = template.replace(src[key], updated[key])
    # A single revision covers all 42 files, including comment-only changes.
    for name in updated['baseline']:
        key = 'pin' if name == Path(FILTER).name else 'baseline_lite'
        if updated[key] == src[key]:
            shutil.copyfile(old/name, new/name)
        updated['baseline'][name] = summary((new/name).read_bytes())
    validate_cache(updated, new)
    text = render(template)
    proposed = findings(check(new, config=text, src=updated))
    added = proposed - existing
    save(out/'changes.json', dict(files=changes, added=sorted(added), removed=sorted(existing-proposed)))
    report.append('New review signals '+json.dumps(overview(added)))
    report.append('Significant items in changes.json require review even if regression samples pass.')
    enforce(proposed)
    # Bind the second job to both immutable revisions and every digest.
    token = hashlib.sha256(json.dumps(updated, sort_keys=True).encode()).hexdigest()[:40]
    return template, text, updated, dict(pin=token, lite=updated['baseline_lite'], awa=updated['pin'], files=changes)


def monitor(src, cache, existing, out, report, stage):
    lite, awa = head(LITE, 'master'), head(AWA, 'main')
    report.extend([f'https://github.com/{LITE}/compare/{src["baseline_lite"]}...{lite}',
                   f'https://github.com/{AWA}/compare/{src["pin"]}...{awa}'])
    if (lite, awa) == (src['baseline_lite'], src['pin']):
        return False
    with tempfile.TemporaryDirectory() as folder:
        new = Path(folder)
        obtain(src, new, lite, awa, cache)
        result = candidate(src, cache, new, lite, awa, existing, out, report)
        if result is None:
            return False
        template, text, updated, proposal = result
        report.append('Review changes.json from source-audit and test on iPhone before approving. '
                      'Use restore.conf from the audit for the previous version.')
        if stage:
            TEMPLATE.write_text(template)
            CONF.write_text(text)
            save(SOURCES, updated)
        save(out/'candidate.json', proposal)
        return True


def snapshot(src, cache, own, lite, out):
    """Capture hashes and stable references. No third-party list redistribution."""
    require(lite == src['baseline_lite'], 'unverified lite revision')
    text = CONF.read_text()
    locked = '\n'.join(l for l in text.splitlines() if not l.startswith('update-url')) + '\n'
    manifest = {}
    for url in urls(src):
        name = Path(url).name
        local = url.startswith(SELF)
        fixed = url.replace(SELF, RAW+REPO+'/'+sha(own)+'/')
        data = ((ROOT if local else cache) / name).read_bytes()
        manifest[name] = dict(summary(data), url=url, fixed=fixed)
        locked = locked.replace(url, fixed)
    require(len(manifest) == len(urls(src)) and '/master/' not in locked and '/refs/heads/' not in locked, 'snapshot')
    save(out/'manifest.json', {'commit':own, 'lite':lite, 'awa':src['pin'], 'files':manifest})
    (out/'restore.conf').write_text(locked)
    return manifest


def run(args):
    src = json.loads(SOURCES.read_text())
    validate_sources(src)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    for name in ('v24-test.conf','v24-drop-comparison.conf','signals.json','changes.json','candidate.json','restore.conf','manifest.json','state.json','preview.conf','report.md'):
        (out/name).unlink(missing_ok=True)
    check()
    now = dt.datetime.now(dt.timezone.utc).date()
    previous = json.loads(args.previous.read_text()) if args.previous and args.previous.exists() else {}
    last = dt.date.fromisoformat(previous['checked']) if previous else None
    monthly = not last or last.strftime('%Y-%m') != now.strftime('%Y-%m')
    report = ['# Rule audit', f'Checked {now} UTC / {args.commit}']
    if args.previous and (not last or (now-last).days > 10):
        report.append('Missing or stale (>10 days) run history. Check Actions schedules.')
    with tempfile.TemporaryDirectory() as temp:
        cache = args.cache or Path(temp)
        lite = sha(src['baseline_lite'])
        if args.cache:
            require(sha(args.lite_sha) == lite, 'wrong offline revision')
        else:
            obtain(src, cache, lite, src['pin'])
        validate_cache(src, cache)
        current = findings(check(cache))
        save(out/'signals.json', sorted(current))
        report.append('Static review signals, not confirmed errors: '+json.dumps(overview(current)))
        enforce(current)
        if args.integration:
            import os, sys
            subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],
                           check=True, env=dict(os.environ, RULE_CACHE=str(cache.resolve())))
        files = snapshot(src, cache, args.commit, lite, out)
        report += [f'Locked blackmatrix7 {lite}', f'Locked Only.Ads {src["pin"]}']
        upstream = src['original_review_base']
        if args.monitor:
            require(not args.cache, 'monitor requires live data')
            try:
                upstream = head(ORIGINAL, 'main')
                report.append(f'Original review due: {monthly or upstream != src["original_review_base"]}')
                report.append(f'https://github.com/{ORIGINAL}/compare/{src["original_review_base"]}...{upstream}')
                if not monitor(src, cache, current, out, report, args.stage):
                    report.append('No rule changes proposed.')
            except Exception as error:
                report.append('Blocked. Inspect log. '+type(error).__name__)
                (out/'report.md').write_text('\n\n'.join(report)+'\n')
                raise
        (out/'report.md').write_text('\n\n'.join(report)+'\n')
        save(out/'state.json', {'checked':str(now),'upstream':upstream,'files':files})
        if not args.monitor:
            preview = render(TEMPLATE.read_text(), preview=True, trials=args.trial)
            for record in files.values():
                preview = preview.replace(record['url'], record['fixed'])
            if not args.trial:
                require(preview == (out/'restore.conf').read_text(), 'preview drift')
                from mobile_trials import profile, drop_comparison
                test = profile(cache, files, preview)
                (out/'v24-test.conf').write_text(test)
                (out/'v24-drop-comparison.conf').write_text(drop_comparison(test))
            (out/'preview.conf').write_text(preview)
        print('\n'.join(report))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--cache', type=Path, help='offline verified rules')
    p.add_argument('--lite-sha')
    p.add_argument('--commit', required=True, type=sha, help='SHA containing current files')
    p.add_argument('--output', type=Path, default=Path('audit'))
    p.add_argument('--previous', type=Path)
    p.add_argument('--monitor', action='store_true')
    p.add_argument('--integration', action='store_true')
    p.add_argument('--stage', action='store_true', help='update working copy after successful review')
    p.add_argument('--trial', action='append', default=[], help='enable one commented test hostname in preview only')
    opts = p.parse_args()
    require(not opts.stage or opts.monitor, '--stage requires --monitor')
    run(opts)
