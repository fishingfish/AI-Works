"""Static overlap evidence. Never infer a new policy from a keyword alone."""
import re
from collections import defaultdict
from check import AD, require
from normalize import ancestors

CN = '🔒 国内服务'
PUSH = '🍎 苹果推送'
AI_HINT = re.compile(r'(^|[.-])(ai|llm|gpt\w*|chatgpt|openai|gemini|claude|anthropic|muse|'
                     r'robinfrontend|geminiweb|alkalimakersuite|makersuite|cloudcode|aicode|githubcopilot|copilot|'
                     r'antigravity|deepseek|grok|perplexity|notebooklm|aistudio|windsurf|codeium|cursor|kimi|qianwen)([.-]|$)')


def findings(table):
    exact, suffix = defaultdict(list), defaultdict(list)
    words, nets, result = [], [], set()
    for i, (_, _, matcher) in enumerate(table):
        for host in matcher.exact:
            exact[host].append(i)
        for host in matcher.suffix:
            suffix[host].append(i)
        words.extend((word, i) for word in matcher.words)
        nets.extend((net, i) for net in matcher.nets)

    def record(value, hits, domestic=False):
        ordered = sorted(set(hits))
        winner = table[ordered[0]][1]
        groups = {table[i][1] for i in ordered}
        route = ' > '.join(table[i][0]+' ['+table[i][1]+']' for i in ordered)
        if len(groups) > 1:
            result.add(('overlap', value, route))
            if AD in groups:
                result.add(('ads', value, route))
        if len(ordered) > len(groups):
            result.add(('same-policy', value, route))
        if (domestic or CN in groups) and winner not in (CN, 'DIRECT', AD, 'REJECT', '🧱 DNS 防泄露', '🍏 苹果服务', PUSH, '🏠 私有网络'):
            result.add(('check-CN', value, route))
        if AI_HINT.search(value):
            result.add(('AI-hint', value, route))
        if PUSH in groups and winner != PUSH:
            result.add(('push-shadow', value, route))

    for host in exact.keys() | suffix.keys():
        hits = list(exact.get(host, ()))
        for parent in ancestors(host):
            hits.extend(suffix.get(parent, ()))
        hits.extend(i for word, i in words if word in host)
        record(host, hits, host.endswith('.cn'))
    for n, (net, i) in enumerate(nets):
        for other, j in nets[:n]:
            if i != j and net.version == other.version and net.overlaps(other):
                record(str(max((net, other), key=lambda x: x.prefixlen)), [i, j])
    return result


def enforce(rows):
    require(not any(r[0] == 'push-shadow' for r in rows), 'APNs shadowed')


def overview(rows):
    return {tag: sum(r[0] == tag for r in rows) for tag in
            ('overlap','same-policy','check-CN','ads','AI-hint','push-shadow')}
