"""Isolate device-only experiments from the subscription and recovery profile."""
from check import AD, check, require
from render import TEMPLATE, render

CN = '🔒 国内服务'
EXPERIMENT = {
    'ac.dun.163yun.com': CN,
    'miniapp.bilibili.com': CN,
    'log-hl.snssdk.com': AD,
    'lf-leads-fe-scm.bytecdn.com': AD,
}
DROP_HOSTS = ('cm.bilibili.com', 'data-sdk-uuid-log.d.meituan.net')


def profile(cache, files, control):
    # Recheck the exact variant as well as the ordinary release regression suite.
    text = render(TEMPLATE.read_text(), trials=EXPERIMENT)
    table = check(cache, config=text)
    for host, expected in EXPERIMENT.items():
        rule, policy = next((name, group) for name, group, match in table if match.hit(host, None))
        require((rule, policy) == ('DOMAIN,'+host+','+expected, expected), 'trial shadowed '+host)
    for record in files.values():
        text = text.replace(record['url'], record['fixed'])
    text = '\n'.join(row for row in text.splitlines() if not row.startswith('update-url'))+'\n'
    plain = text
    for host, group in EXPERIMENT.items():
        row = f'DOMAIN,{host},{group}\n'
        require(plain.count(row) == 1, 'missing or duplicate '+host)
        plain = plain.replace(row, '')
    require(plain == control, 'unexpected changes in mobile preview')
    return text


def drop_comparison(text):
    # Deliberately separate: packet drops can increase timeouts and ignore group selection.
    marker, = [s for s in text.splitlines() if s.endswith('/AdvertisingLite.list,'+AD)]
    rows = ''.join(f'DOMAIN,{host},REJECT-DROP\n' for host in DROP_HOSTS)
    require('REJECT-DROP' not in text and 'update-url' not in text, 'expected plain fixed preview')
    return text.replace(marker, rows+marker)
