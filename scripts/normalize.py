"""Remove only provable duplicates in a single, single-policy rule list."""
import re
from collections import Counter


def ancestors(host):
    labels = host.split('.')
    for i in range(len(labels)):
        yield '.'.join(labels[i:])


def clean(text):
    rows = text.splitlines(keepends=True)
    suffix = {s.strip().split(',')[1].lower() for s in rows
              if re.fullmatch(r'DOMAIN-SUFFIX,[a-zA-Z0-9_.-]+', s.strip())}
    seen, kept = set(), []
    counts = Counter()
    for row in rows:
        value = row.strip()
        if not value or value.startswith('#'):
            kept.append(row)
            continue
        fields = value.split(',')
        key = value
        if len(fields) == 2 and fields[0] in ('DOMAIN', 'DOMAIN-SUFFIX'):
            kind, host = fields[0], fields[1].lower()
            key = kind, host
            if any(a in suffix and (a != host or kind == 'DOMAIN') for a in ancestors(host)):
                continue
        if key not in seen:
            seen.add(key)
            counts[fields[0]] += 1
            counts['TOTAL'] += 1
            kept.append(row)
    if len(kept) == len(rows):
        return text
    return re.sub(r'^# (DOMAIN(?:-SUFFIX|-KEYWORD)?|IP-CIDR6?|IP-ASN|USER-AGENT|TOTAL): \d+',
                  lambda m: '# '+m[1]+': '+str(counts[m[1]]), ''.join(kept), flags=re.M)


def normalize(root, *, verify):
    for path in sorted(root.glob('*.list')):
        old = path.read_text()
        new = clean(old)
        if new != old:
            if verify:
                raise ValueError('Run python3 scripts/render.py to deduplicate '+path.name)
            path.write_text(new)
