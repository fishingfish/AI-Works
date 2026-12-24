"""Static checks. --cache adds ordered domain and literal-IP tests, not a device emulator."""
import argparse
import ipaddress
import json
import re
from pathlib import Path

from render import CONF, ROOT, TEMPLATE, render, custom_enabled

SOURCES = ROOT / 'maintenance/sources.json'
RAW = 'https://raw.githubusercontent.com/'
SELF = RAW + 'fishingfish/AI-Works/refs/heads/main/'
AD = '🛑 广告拦截'
AI = '🤖 AI 服务'
BUILTIN = {'PROXY', 'DIRECT', 'REJECT'}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def lines(body):
    return [s.strip() for s in body.splitlines() if s.strip() and not s.lstrip().startswith('#')]


def urls(src):
    require(re.fullmatch('[0-9a-f]{40}', src['pin']), '秋风必须锁定完整 SHA')
    require(re.fullmatch('[0-9a-f]{40}', src['baseline_lite']), 'blackmatrix7 revision')
    remote = RAW + 'blackmatrix7/ios_rule_script/' + src['baseline_lite'] + '/'
    items = [(remote if '/' in p else SELF) + p for p in src['paths']]
    items.append(RAW + 'TG-Twilight/AWAvenue-Ads-Rule/' + src['pin'] + '/' + src['filter'])
    return [u for u in items if custom_enabled() or not u.endswith("/Custom.list")]


def groups(section, cases, inventory=None):
    options, filters, prefs = {}, {}, {}
    for line in section:
        name, value = line.split(' = ', 1)
        mode, *parts = value.split(',')
        require(name not in options and mode == 'select', line)
        options[name] = []
        for item in parts:
            if item.startswith('policy-regex-filter='):
                filters[name] = re.compile(item.split('=', 1)[1])
            elif item.startswith('policy-select-name='):
                prefs[name] = item.split('=', 1)[1]
            else:
                options[name].append(item)
    require(len(options) == 21 + int(custom_enabled()) and len(filters) == 7 and '🔍 谷歌服务' not in options, '策略组数量或名称不符')
    for name, refs in options.items():
        require(bool(refs) != (name in filters), '空组或混用过滤条件 ' + name)
        require(set(refs) <= set(options) | BUILTIN, '未知策略 ' + name)
        if name in prefs:
            require(filters[name].search(prefs[name]) if name in filters else prefs[name] in refs,
                    '首选不属于本组 ' + name)
    def visit(name, path):
        require(name not in path, '策略循环 ' + name)
        for child in options.get(name, []):
            visit(child, path | {name})
    for name in options:
        visit(name, set())
    defaults = {'🍎 苹果推送':'DIRECT', '🍏 苹果服务':'DIRECT', AD:'REJECT', AI:'🇺🇸 美国节点', '🚀 节点选择':'🇸🇬 新加坡节点',
                '🔒 国内服务':'DIRECT', '📧 邮件服务':'PROXY', '🌍 非中国':'PROXY',
                '🐟 漏网之鱼':'PROXY', '🎬 流媒体':'🚀 节点选择'}
    for name, value in defaults.items():
        require(prefs.get(name) == value if name in prefs else options[name][0] == value, name)
    def matched(node):
        return [name for name, rx in filters.items() if rx.search(node)]
    for node, expected in cases['nodes'].items():
        got = [name.split()[1][:-2] for name in matched(node)]
        require(got == ([expected] if expected else []), f'{node}: {got}')
    if inventory is not None:
        for name in filters:
            if not any(filters[name].search(n) for n in inventory):
                print('空组', name)
            if name in prefs:
                require(prefs[name] in inventory, '缺少实际首选 ' + name)
        for i, node in enumerate(inventory, 1):
            if len(matched(node)) != 1 or not re.search(r'\d[xX]', node) or re.search(r'(?<![\d.])15[xX]', node):
                print('本地节点序号需复核', i, matched(node))
    return set(options) | BUILTIN


class Matcher:
    def __init__(self, records, domain_set=False):
        self.exact, self.suffix, self.words, self.nets = set(), set(), [], []
        for line in records:
            if domain_set:
                require(',' not in line and not re.search(r'[\s<>]', line), line[:70])
                (self.suffix if line.startswith('.') else self.exact).add(line.lstrip('.').lower())
                continue
            kind, value, *_ = line.split(',')
            if kind == 'DOMAIN':
                self.exact.add(value.lower())
            elif kind == 'DOMAIN-SUFFIX':
                self.suffix.add(value.lower())
            elif kind == 'DOMAIN-KEYWORD':
                self.words.append(value.lower())
            elif kind in ('IP-CIDR', 'IP-CIDR6'):
                self.nets.append(ipaddress.ip_network(value, strict=False))
            else:
                require(kind in {'IP-ASN', 'USER-AGENT', 'URL-REGEX', 'AND', 'GEOIP', 'FINAL'}, kind)

    def hit(self, host, addr):
        if addr:
            return any(addr in net for net in self.nets)
        labels = host.split('.')
        return (host in self.exact or any('.'.join(labels[i:]) in self.suffix for i in range(len(labels)))
                or any(word in host for word in self.words))


def check(cache=None, inventory=None, config=None, src=None):
    text = config if config is not None else CONF.read_text()
    if config is None:
        from normalize import normalize
        normalize(ROOT, verify=True)
        require(text == render(TEMPLATE.read_text()), '运行 python3 scripts/render.py 重新生成')
    src = src or json.loads(SOURCES.read_text())
    cases = json.loads((ROOT / 'tests/route_cases.json').read_text())
    require(not re.search(r'<<<<<<<|>>>>>>>|\[MITM\]|\[URL Rewrite\]', text, re.I), '非法配置段或冲突')
    sec = {}
    for line in lines(text):
        if line.startswith('['):
            require(line not in sec, line)
            current = sec[line] = []
        else:
            current.append(line)
    require(set(sec) == {'[General]', '[Proxy Group]', '[Rule]', '[Host]'} and '[Proxy]' not in sec, '配置段异常')
    require([s for s in sec['[General]'] if s.startswith('update-url')] ==
            ['update-url = ' + SELF + CONF.name], '更新入口异常')
    require(not any('DST-PORT,5223' in row or 'DST-PORT,443' in row for row in sec['[Rule]']),
            'APNs must not claim other services by port')
    allowed = groups(sec['[Proxy Group]'], cases, inventory)
    expected = urls(src)
    order, table, byfile = [], [], {}
    for line in sec['[Rule]']:
        parts = line.split(',')
        policy = parts[-2] if parts[-1] == 'no-resolve' else parts[-1]
        require(policy in allowed, '策略引用失效 ' + line)
        name, records = line, [line]
        if parts[0] in ('RULE-SET', 'DOMAIN-SET'):
            url = parts[1]
            name = url.split('/')[-1]
            require(url in expected and name not in byfile and len(parts) == 3, url)
            require((parts[0] == 'DOMAIN-SET') == name.endswith('_Domain.list'), name)
            order.append(url)
            byfile[name] = policy
            if not cache and not url.startswith(SELF):
                continue
            path = (ROOT if url.startswith(SELF) else Path(cache)) / name
            body = path.read_text()
            records = lines(body)
            require((records or name == 'Custom.list') and '<html' not in body.lower(), name)
            if name == 'ApplePush.list':
                require(records == ['DOMAIN-SUFFIX,push.apple.com',
                                    'DOMAIN,courier-push-apple.com.akadns.net',
                                    'DOMAIN,push-apple.com.akadns.net'], 'unexpected APNs scope')
            if name == Path(src['filter']).name:
                for record in records:
                    require(re.fullmatch(r'(DOMAIN(?:-SUFFIX|-KEYWORD)?,[a-zA-Z0-9_.-]+|IP-CIDR6?,[0-9a-fA-F:./]+,no-resolve)', record), record[:90])
        table.append((name, policy, Matcher(records, parts[0] == 'DOMAIN-SET')))
    require(len(order) == len(expected) and set(order) == set(expected), '规则源不完整')
    require(all(byfile[n] == '🚀 节点选择' for n in ('Google.list','GitHub.list','GitLab.list')), '节点选择目标')
    require(all(byfile[n] == AD for n in ('AdvertisingLite.list','AdvertisingLite_Domain.list',Path(src['filter']).name)), '广告策略')
    require([Path(u).name for u in order[:7 + int(custom_enabled())]] == ['BlockHttpDNS.list','AdvertisingLite.list',
            'AdvertisingLite_Domain.list',Path(src['filter']).name, *(['Custom.list'] if custom_enabled() else []), 'Mail.list','ApplePush.list','Google.list'], '前置顺序')
    require(sec['[Rule]'][-2:] == ['GEOIP,CN,🔒 国内服务','FINAL,🐟 漏网之鱼'], '兜底顺序')
    if cache:
        def lookup(host):
            try:
                addr = ipaddress.ip_address(host)
            except ValueError:
                addr = None
            return next(((name, group) for name, group, m in table if m.hit(host, addr)),
                        ('FINAL', '🐟 漏网之鱼'))
        for group, samples in cases['routes'].items():
            for host in samples:
                source, result = lookup(host)
                require(result == group, f'{host}: {source} -> {result}, expected {group}')
        for host in cases['guard']:
            require(not any(m.hit(host, None) for _, g, m in table if g == AD), '广告冲突 '+host)
        nets = [(n, g, net) for n, g, m in table for net in m.nets]
        for n, g, net in nets:
            if n == Path(src['filter']).name:
                for other, target, subnet in nets:
                    if target != g and net.overlaps(subnet):
                        require((str(net),other,str(subnet)) == ('182.254.116.116/32','China.list','182.254.116.0/24'),
                                f'新增 IP 冲突 {net} {other} {subnet}')
        print('路由样本', sum(map(len, cases['routes'].values())), '广告保护样本', len(cases['guard']))
    print('OK: 无引用错误', '含离线规则匹配' if cache else '仅结构和自有规则')
    return table


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--nodes', type=Path, help='本地脱敏节点名，每行一个，禁止上传')
    args = parser.parse_args()
    check(args.cache, lines(args.nodes.read_text()) if args.nodes else None)
