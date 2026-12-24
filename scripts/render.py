"""Build the iOS file from the annotated source without embedding maintenance notes."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'maintenance/Shadowrocket_fish.conf.in'
CONF = ROOT / 'Shadowrocket_fish.conf'
CUSTOM = '🧩 自定义规则'


def custom_enabled():
    return any(line.strip() and not line.lstrip().startswith('#')
               for line in (ROOT / 'Custom.list').read_text().splitlines())


def render(text, *, preview=False, trials=(), custom=None):
    enabled = custom_enabled() if custom is None else custom
    remaining = set(trials)
    out = []
    section = ''
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('# DOMAIN,') and line.split(',')[1] in remaining:
            remaining.remove(line.split(',')[1])
            line = line[2:]
        if not line or line.startswith('#'):
            continue
        if line.startswith('['):
            section = line
        if line == '[Proxy]':
            continue
        if section == '[Proxy]':
            raise ValueError('Do not embed nodes in the public template')
        if preview and line.startswith('update-url'):
            continue
        if not enabled and (line.startswith(CUSTOM+' = ') or
                            (line.startswith('RULE-SET,') and '/Custom.list,' in line)):
            continue
        if (re.fullmatch(r'\*\._dns-sd\._udp\.(?:[0-9]+\.)+in-addr\.arpa = server:system',line)
                and '*.in-addr.arpa = server:system' in text.splitlines()):
            continue
        if line.startswith('[') and out:
            out.append('')
        out.append(line)
    if remaining:
        raise ValueError('unknown trial host: '+str(sorted(remaining)))
    return '\n'.join(out)+'\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    from normalize import normalize
    normalize(ROOT, verify=args.check)
    mobile = render(TEMPLATE.read_text())
    if args.check:
        if CONF.read_text() != mobile:
            raise SystemExit('Stale iOS file: run python3 scripts/render.py')
    else:
        CONF.write_text(mobile)
