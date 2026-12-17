"""Produce local-only A/B profiles. Never follow the live configuration URL."""
import argparse
from pathlib import Path

from check import CONF, RAW, SELF, require
from check_upstreams import FILTER, LITE, REPO, download, sha

BASE = '7debebc2862d4374ee639624b20fd4ef031f1e9c'
LITE_BASE = '0b6897dc17e0c513d25449c935a9694818e32f0c'


def prepare(original, locked, out):
    before = '\n'.join(line for line in original.splitlines()
                       if not line.startswith('update-url')) + '\n'
    before = before.replace(SELF, RAW+REPO+'/'+BASE+'/').replace(
        RAW+LITE+'/master/', RAW+LITE+'/'+LITE_BASE+'/')
    awa, = [line for line in locked.splitlines() if FILTER in line]
    marker, = [line for line in before.splitlines() if 'AdvertisingLite_Domain.list' in line]
    plus = before.replace(marker, marker+'\n'+awa)
    for name, text, count in [('A-baseline',before,50), ('B-only-ads',plus,51)]:
        require('update-url' not in text and '/main/' not in text and '/master/' not in text, name)
        require(text.count(RAW)==count, name)
        (out/(name+'.conf')).write_text(text)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--baseline', type=Path, help='local copy of the original 7debebc configuration')
    p.add_argument('--output', type=Path, default=Path('audit'))
    args = p.parse_args()
    original = (args.baseline.read_text() if args.baseline else
                download(RAW+REPO+'/'+sha(BASE)+'/'+CONF.name).decode())
    prepare(original, (args.output/'restore.conf').read_text(), args.output)
