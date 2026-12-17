import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import check
import check_upstreams as audit
import propose


class Validation(unittest.TestCase):
    def setUp(self):
        self.conf = check.CONF.read_text()
        self.src = json.loads(check.SOURCES.read_text())

    def test_structure(self):
        check.check()

    def test_bad_configs(self):
        for a,b in [('🚀 节点选择 = select,PROXY','🚀 节点选择 = select,🎬 流媒体'),
                    ('Google.list,🚀 节点选择','Google.list,🔍 谷歌服务'),
                    ('policy-select-name=🇺🇸 美国-洛杉矶 02丨1X US','policy-select-name=missing'),
                    ('[Host]','[MITM]'), ('FINAL,🐟 漏网之鱼','FINAL,DIRECT'),
                    ('/main/Mail.list','/main/Gone.list')]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                check.check(config=self.conf.replace(a,b))

    def test_record_types(self):
        m=check.Matcher(['.example.com','host.example.org'], True)
        self.assertTrue(m.hit('sub.example.com',None))
        self.assertFalse(m.hit('badexample.com',None))
        self.assertFalse(m.hit('sub.host.example.org',None))

    def test_source_safety(self):
        audit.validate_sources(self.src)
        for update in [dict(pin='master'),dict(awa='other/other'),dict(paths=['../../passwd'])]:
            with self.assertRaises(ValueError):
                audit.validate_sources(dict(self.src,**update))

    def test_review(self):
        with tempfile.TemporaryDirectory() as folder:
            data=b''.join(f'DOMAIN,ad{i}.example.com\n'.encode() for i in range(20))
            path=Path(folder)
            (path/Path(audit.FILTER).name).write_bytes(data)
            rev='a'*40
            self.assertIsNone(audit.review_update(self.src,b'# comments\n'+data,rev,path))
            for bad in [b'',b'<html>',b'DOMAIN,other.net']:
                with self.assertRaises(ValueError):
                    audit.review_update(self.src,bad,rev,path)
            with patch.object(audit,'check') as guard:
                _,new,delta=audit.review_update(self.src,data+b'DOMAIN,new.example.com\n',rev,path)
                self.assertEqual(new['pin'],rev)
                self.assertEqual(len(delta['added']),1)
                guard.assert_called_once()

    def test_proposal_gate(self):
        base='b'*40
        rev='c'*40
        changed='Shadowrocket_fish.conf\nmaintenance/Shadowrocket_fish.conf.in\nmaintenance/sources.json'
        for scenario, replies in [
            ('moved',[base,changed,'d'*40]),
            ('pending',[base,changed,base,'[{"headRefName":"update/awavenue-old"}]']),
            ('exists',[base,changed,base,'[]','exists']),
            ('success',[base,changed,base,'[]','','','','','url'])]:
            with self.subTest(scenario=scenario), patch.dict(os.environ,GITHUB_REPOSITORY=audit.REPO,
                    GITHUB_REF='refs/heads/main'),patch.object(propose,'command',side_effect=replies) as cmd:
                propose.propose(base,rev)
                pushed=[call.args for call in cmd.call_args_list if call.args[:2]==('git','push')]
                self.assertEqual(len(pushed),int(scenario=='success'))
                if pushed:
                    self.assertEqual(pushed[0][-1],'HEAD:refs/heads/update/awavenue-'+rev[:12])
                    self.assertIn('--draft',cmd.call_args.args)

    @unittest.skipUnless(os.getenv('RULE_CACHE'),'set RULE_CACHE for offline integration')
    def test_real_rules_and_recovery(self):
        cache=Path(os.environ['RULE_CACHE'])
        check.check(cache)
        data=(cache/Path(audit.FILTER).name).read_bytes()
        for rule in ['DOMAIN,api.statsig.com','IP-CIDR,17.1.2.3/32,no-resolve','DOMAIN,evil.example,PROXY']:
            with self.subTest(rule=rule),self.assertRaises(ValueError):
                audit.review_update(self.src,data+b'\n'+rule.encode(), 'a'*40, cache)
        audit.review_update(self.src,data+b'\nDOMAIN,new-ad.example\n','a'*40,cache)
        with tempfile.TemporaryDirectory() as tmp:
            manifest=audit.snapshot(self.src,cache,'b'*40,'c'*40,Path(tmp))
            locked=(Path(tmp)/'restore.conf').read_text()
            self.assertEqual(len(manifest),len(check.urls(self.src)))
            self.assertNotIn('update-url',locked)
            self.assertTrue(all(v['fixed'] in locked for v in manifest.values()))

    def test_permissions(self):
        import subprocess
        with patch('builtins.print'), patch.object(propose, 'propose', side_effect=subprocess.CalledProcessError(1,['gh','pr','create'])):
            propose.guarded_proposal('b'*40, 'c'*40)
        with patch.dict(os.environ,GITHUB_REPOSITORY=audit.REPO,GITHUB_REF='refs/heads/update/fake'):
            with self.assertRaises(ValueError):
                propose.propose('b'*40, 'c'*40)

    @unittest.skipUnless(os.getenv('RULE_CACHE'),'requires cached lists')
    def test_weekly_dry_run(self):
        from argparse import Namespace
        cache=Path(os.environ['RULE_CACHE'])
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            args=Namespace(output=out,previous=None,commit='b'*40,cache=None,
                           monitor=True,stage=False,integration=False,trial=[])
            src=self.src
            def revision(repo, branch):
                return {audit.LITE:src['baseline_lite'],audit.ORIGINAL:src['original_review_base'],
                        audit.AWA:src['pin']}[repo]
            def contents(url):
                return (cache/Path(url).name).read_bytes()
            with patch.object(audit,'head',revision),patch.object(audit,'download',contents):
                audit.run(args)
            self.assertTrue((out/'state.json').exists())
            self.assertFalse((out/'candidate.json').exists())
            self.assertEqual(check.CONF.read_text(),self.conf)
            def broken(url):
                return b'<html>error</html>' if url.endswith('/YouTube.list') else contents(url)
            with patch.object(audit,'head',revision),patch.object(audit,'download',broken):
                with self.assertRaises(ValueError):
                    audit.run(args)
            self.assertFalse((out/'candidate.json').exists())

    def test_mobile_render(self):
        from render import render, TEMPLATE
        template = TEMPLATE.read_text()
        for enabled in (False, True):
            text = render(template, custom=enabled)
            self.assertEqual('/Custom.list,' in text, enabled)
            self.assertEqual('🧩 自定义规则 = ' in text, enabled)
            self.assertFalse(any(l.startswith('#') for l in text.splitlines()))
            self.assertNotIn('[Proxy]', text)
            self.assertIn('dns-query#proxy', text)
            self.assertIn('*.in-addr.arpa = server:system', text)
            self.assertNotIn('._dns-sd._udp.0.', text)
            self.assertEqual(render(text,custom=enabled),text)
        with self.assertRaises(ValueError):
            render(template.replace('[Proxy]', '[Proxy]\nprivate = fake'))
        test=render(template,preview=True,trials=['portal.azure.cn'])
        self.assertNotIn('update-url',test)
        self.assertIn('DOMAIN,portal.azure.cn,',test)
        self.assertNotIn('dm.wo.com.cn',test)

    def test_apns_scope(self):
        route = '🍎 苹果推送 = select,DIRECT,🚀 节点选择,PROXY,REJECT,policy-select-name=DIRECT'
        self.assertIn(route, self.conf)
        with self.assertRaises(ValueError):
            check.check(config=self.conf.replace(route, route.replace('name=DIRECT','name=PROXY')))
        for port in (5223, 443):
            with self.subTest(port=port), self.assertRaises(ValueError):
                check.check(config=self.conf.replace('[Rule]', f'[Rule]\nAND,((PROTOCOL,TCP),(DST-PORT,{port})),🍎 苹果推送'))

    def test_no_redundant_local_domains(self):
        for source in check.ROOT.glob('*.list'):
            hosts = [line for line in check.lines(source.read_text())
                     if line.startswith(('DOMAIN,','DOMAIN-SUFFIX,'))]
            self.assertEqual(len(set(hosts)),len(hosts),source)
            suffixes = {line.split(',')[1] for line in hosts if line.startswith('DOMAIN-SUFFIX,')}
            for line in hosts:
                kind, host = line.split(',')[:2]
                parts = host.split('.')
                covered = any('.'.join(parts[i:]) in suffixes for i in range(int(kind=='DOMAIN-SUFFIX'),len(parts)))
                self.assertFalse(covered, f'{source.name}: {line}')
