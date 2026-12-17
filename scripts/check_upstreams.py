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
from pathlib import Path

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
    return sha(json.loads(download(f'https://api.github.com/repos/{repo}/commits/{branch}'))['sha'])


def summary(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'lines':len(lines(data.decode()))}


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def validate_sources(src):
    require((src['owner'], src['lite'], src['awa'], src['original'], src['filter']) ==
            (REPO, LITE, AWA, ORIGINAL, FILTER), 'unexpected origin')
    sha(src['pin'])
    sha(src['original_review_base'])
    expected = {Path(p).name for p in src['paths'] if '/' in p} | {Path(FILTER).name}
    require(set(src['baseline']) == expected, 'missing baseline digests')
    for path in src['paths']:
        require(re.fullmatch(r'(rule/Shadowrocket/[A-Za-z0-9_-]+/)?[A-Za-z0-9_-]+\.list',path), path)
    require(len({Path(p).name for p in src['paths']}) == 50, 'source paths')


def review_update(src, data, revision, cache):
    old = (cache / Path(FILTER).name).read_bytes()
    if lines(old.decode()) == lines(data.decode()):
        return None
    require(revision != src['pin'], 'pinned file changed')
    original = set(lines(old.decode()))
    proposed = set(lines(data.decode()))
    require(len(original ^ proposed) <= len(original) * .20, 'large delta: manual review')
    updated = dict(src, pin=sha(revision), baseline=dict(src['baseline']))
    updated['baseline'][Path(FILTER).name] = summary(data)
    text = CONF.read_text().replace(src['pin'], revision)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'rules'
        shutil.copytree(cache, dest)
        (dest / Path(FILTER).name).write_bytes(data)
        check(dest, config=text, src=updated)
    return text, updated, {'added':sorted(proposed-original), 'removed':sorted(original-proposed)}


def snapshot(src, cache, own, lite, out):
    """Capture hashes and stable references. No third-party list redistribution."""
    text = CONF.read_text()
    locked = '\n'.join(l for l in text.splitlines() if not l.startswith('update-url')) + '\n'
    manifest = {}
    for url in urls(src):
        name = Path(url).name
        local = url.startswith(SELF)
        fixed = url.replace(SELF, RAW+REPO+'/'+sha(own)+'/').replace(
            RAW+LITE+'/master/', RAW+LITE+'/'+sha(lite)+'/')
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
    for name in ('candidate.json','restore.conf','manifest.json','state.json','preview.conf','report.md'):
        (out/name).unlink(missing_ok=True)
    check()
    now = dt.datetime.now(dt.timezone.utc).date()
    previous = json.loads(args.previous.read_text()) if args.previous and args.previous.exists() else {}
    last = dt.date.fromisoformat(previous['checked']) if previous else None
    monthly = not last or last.strftime('%Y-%m') != now.strftime('%Y-%m')
    report = ['# Rule audit', f'Checked {now} UTC / {args.commit}']
    if not last or (now-last).days > 10:
        report.append('Missing or stale (>10 days) run history. Check Actions schedules.')
    with tempfile.TemporaryDirectory() as temp:
        cache = args.cache or Path(temp)
        if args.cache:
            lite = sha(args.lite_sha)
            upstream = src['original_review_base']
        else:
            lite = head(LITE, 'master')
            upstream = head(ORIGINAL, 'main') if args.monitor else src['original_review_base']
            def fetch(path):
                link = RAW + (f'{AWA}/{src["pin"]}/' if path == FILTER else f'{LITE}/{lite}/') + path
                (cache / Path(path).name).write_bytes(download(link))
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                list(pool.map(fetch, [p for p in src['paths'] if '/' in p] + [FILTER]))
        check(cache)
        if args.integration:
            import subprocess, os, sys
            subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"], check=True, env=dict(os.environ, RULE_CACHE=str(cache.resolve())))
        files = snapshot(src, cache, args.commit, lite, out)
        warn = []
        for key, item in files.items():
            if key not in src['baseline']:
                continue
            base = src['baseline'][key]
            prev = previous.get('files',{}).get(key,base)
            if key == Path(FILTER).name:
                require(item['sha256'] == base['sha256'], 'pinned digest mismatch')
            if item['sha256'] != base['sha256'] or item['sha256'] != prev['sha256']:
                report.append(f"- {key}: baseline {base['lines']}, previous {prev['lines']}, now {item['lines']} ({item['sha256'][:12]})")
                if abs(item['lines'] - base['lines']) > base['lines'] * .2:
                    warn.append(key)
        report += [f'blackmatrix7 {lite}',
                   f'https://github.com/{LITE}/compare/{src["baseline_lite"]}...{lite}', f'Original review due: {monthly or upstream != src["original_review_base"]}',
                   f'https://github.com/{ORIGINAL}/compare/{src["original_review_base"]}...{upstream}']
        if warn:
            (out/'report.md').write_text('\n'.join(report))
            raise ValueError('manual review required: '+','.join(warn))
        candidate = None
        if args.monitor:
            require(not args.cache, 'monitor requires live data')
            latest = head(AWA, 'main')
            candidate = review_update(src, download(f'{RAW}{AWA}/{latest}/{FILTER}'), latest, cache)
            report.append(f'AWA checked {latest}, adopted {src["pin"]}')
            if candidate:
                text, updated, delta = candidate
                report.append('Impacts the shared ad group. Check AI, payment, push and media before approval. Roll back to ' + src['pin'])
                report.append(f'AWA candidate +{len(delta["added"])} -{len(delta["removed"])}. Device verification pending.')
                report.append(f'https://github.com/{AWA}/compare/{src["pin"]}...{latest}')
                if args.stage:
                    template = TEMPLATE.read_text().replace(src['pin'], latest)
                    require(render(template) == text, 'template mismatch')
                    TEMPLATE.write_text(template)
                    CONF.write_text(text)
                    save(SOURCES, updated)
                save(out/'candidate.json', dict(pin=latest, **delta))
        if not candidate:
            report.append('No automatic change proposed.')
        (out/'report.md').write_text('\n\n'.join(report)+'\n')
        save(out/'state.json', {'checked':str(now),'upstream':upstream,'files':files})
        if not args.monitor:
            preview = render(TEMPLATE.read_text(), preview=True, trials=args.trial)
            for record in files.values():
                preview = preview.replace(record['url'], record['fixed'])
            if not args.trial:
                require(preview == (out/'restore.conf').read_text(), 'preview drift')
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
