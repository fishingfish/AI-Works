"""Offline counters for fixed public targets. No raw URLs, timestamps or node data in output."""
import argparse
import datetime as dt
from collections import defaultdict
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

WATCH = ('ac.dun.163yun.com', 'miniapp.bilibili.com', 'cm.bilibili.com', 'd.meituan.net',
         '119.29.29.98', '119.28.28.98', '119.28.28.96', '202.90.108.13', '202.90.110.46',
         'log-hl.snssdk.com', 'lf-leads-fe-scm.bytecdn.com')


def measures(rows):
    counts = defaultdict(lambda: [0, 0, 0])
    last = {}
    start = end = None
    for url, action, created in rows:
        stamp = dt.datetime.fromisoformat(created)
        start = start or stamp
        end = stamp
        try:
            u = urlsplit(url if '://' in url else '//'+url)
            host, port = (u.hostname or '').rstrip('.'), u.port
        except ValueError:
            continue
        target = 'd.meituan.net' if host.endswith('.d.meituan.net') else host
        if target not in WATCH:
            continue
        label = action if action in ('PROXY', 'REJECT', 'DIRECT') else 'OTHER'
        entry = counts[target, label]
        entry[0] += 1
        key = host, port, label
        if key in last:
            gap = (stamp-last[key]).total_seconds()
            entry[1] += gap == 0
            entry[2] += 0 < gap <= 5
        last[key] = stamp
    return (int((end-start).total_seconds()) if start else 0), counts


def read(path):
    uri = path.resolve().as_uri()+'?mode=ro&immutable=1'
    db = sqlite3.connect(uri, uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        return measures(db.execute('SELECT c0url,c3type,c4created FROM logging_content ORDER BY c4created,docid'))
    finally:
        db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Read closed Shadowrocket exports locally only')
    parser.add_argument('snapshots', nargs='+', type=Path)
    for i, path in enumerate(parser.parse_args().snapshots, 1):
        seconds, counts = read(path)
        print('Sample', i, 'span_seconds', seconds)
        print('target policy total same_second next_1_to_5s')
        for key, values in sorted(counts.items()):
            print(*key, *values)
