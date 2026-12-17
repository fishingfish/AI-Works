import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import check
import check_upstreams as audit
from inspect_rules import enforce, findings, overview
from normalize import clean


class Maintenance(unittest.TestCase):
    def test_normalize(self):
        data = ('# TOTAL: 7\nDOMAIN,a.EXAMPLE.org\nDOMAIN-SUFFIX,sub.example.org\n'
                'DOMAIN-SUFFIX,example.org\nDOMAIN,notexample.org\nDOMAIN,NotExample.org\n'
                'IP-CIDR,1.1.1.0/24,no-resolve\nIP-CIDR,1.1.1.0/24,no-resolve\n')
        expected = ('# TOTAL: 3\nDOMAIN-SUFFIX,example.org\nDOMAIN,notexample.org\n'
                    'IP-CIDR,1.1.1.0/24,no-resolve\n')
        self.assertEqual(clean(data), expected)
        self.assertEqual(clean(expected), expected)

    def test_scope(self):
        table = [('first','PROXY',check.Matcher(['DOMAIN-KEYWORD,chatgpt','DOMAIN,blocked.push.apple.com',
                                                'IP-CIDR,10.0.0.8/32,no-resolve'])),
                 ('second','🔒 国内服务',check.Matcher(['.chatgpt.cn'], True)),
                 ('third','🔒 国内服务',check.Matcher(['IP-CIDR,10.0.0.0/8,no-resolve'])),
                 ('push','🍎 苹果推送',check.Matcher(['DOMAIN-SUFFIX,push.apple.com']))]
        rows = findings(table)
        self.assertEqual(overview(rows)['check-CN'],2)
        self.assertEqual(overview(rows)['AI-hint'],1)
        with self.assertRaises(ValueError):
            enforce(rows)

    def test_remote_data(self):
        for invalid in ['DOMAIN,x.com,PROXY','FINAL,DIRECT','DOMAIN-SUFFIX,','[MITM]','<html>']:
            with self.assertRaises(ValueError):
                audit.verify_format('test.list',invalid)
        with self.assertRaises(ValueError):
            audit.verify_format('test_Domain.list','DOMAIN,x.com')

    def test_no_live_third_party(self):
        self.assertNotIn('/master/',check.CONF.read_text())
        with self.assertRaises(ValueError):
            check.check(config=check.CONF.read_text().replace(json.loads(check.SOURCES.read_text())['baseline_lite'],'master'))


@unittest.skipUnless(os.getenv('RULE_CACHE'),'requires verified lists')
class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.old = Path(os.environ['RULE_CACHE'])
        self.new = self.out/'next'
        shutil.copytree(self.old,self.new)
        self.src = json.loads(check.SOURCES.read_text())
        self.ad = Path(audit.FILTER).name

    def candidate(self):
        return audit.candidate(self.src,self.old,self.new,'a'*40,'b'*40,set(),self.out,[])

    def test_combined_review(self):
        signals = findings(check.check(self.old))
        def data(url):
            original = (self.old/Path(url).name).read_bytes()
            if url.endswith('/Microsoft.list'):
                return original+b'\nDOMAIN,chatgpt-new.example.cn\n'
            if url.endswith('/'+self.ad):
                return original+b'\nDOMAIN,new-ad.example\n'
            return original
        # Both jobs must derive the same change ID. Stage only in a sandbox.
        with patch.object(audit,'head',side_effect=['a'*40,'b'*40]*2), patch.object(audit,'download',data):
            before = check.CONF.read_text()
            self.assertTrue(audit.monitor(self.src,self.old,signals,self.out,[],False))
            first = (self.out/'candidate.json').read_bytes()
            self.assertEqual(check.CONF.read_text(),before)
            with patch.object(audit,'TEMPLATE',self.out/'template'), patch.object(audit,'CONF',self.out/'conf'), \
                 patch.object(audit,'SOURCES',self.out/'sources'):
                audit.TEMPLATE.write_text(check.TEMPLATE.read_text())
                self.assertTrue(audit.monitor(self.src,self.old,signals,self.out,[],True))
                self.assertEqual((self.out/'candidate.json').read_bytes(),first)
                self.assertEqual(audit.CONF.read_text().count('/'+'a'*40+'/'),42)
                self.assertIn('/'+'b'*40+'/',audit.CONF.read_text())
                self.assertEqual(json.loads(audit.SOURCES.read_text())['baseline_lite'],'a'*40)
            tags = {r[0] for r in json.loads((self.out/'changes.json').read_text())['added']}
            self.assertTrue({'AI-hint','check-CN'} <= tags)

    def test_reject_bad_updates(self):
        for name, rule in [(self.ad,'DOMAIN,api.statsig.com'),(self.ad,'IP-CIDR,17.1.2.3/32,no-resolve'),
                           (self.ad,'DOMAIN,evil.example,PROXY'),('AdvertisingLite.list','DOMAIN,api.push.apple.com'),
                           ('YouTube.list','DOMAIN,www.taobao.com'),('YouTube.list','DOMAIN,bad.example\n'*500)]:
            with self.subTest(rule=rule[:32]), self.assertRaises(ValueError):
                (self.new/name).write_bytes((self.old/name).read_bytes()+b'\n'+rule.encode())
                self.candidate()
            shutil.copyfile(self.old/name,self.new/name)

    def test_comment_only_and_tampering(self):
        path = self.new/'YouTube.list'
        path.write_bytes(b'# new date\n'+path.read_bytes())
        self.assertIsNone(self.candidate())
        with self.assertRaises(ValueError):
            audit.validate_cache(self.src,self.new)

    def test_single_source(self):
        path = self.new/self.ad
        path.write_bytes(path.read_bytes()+b'\nDOMAIN,new-ad.example\n')
        other = self.new/'YouTube.list'
        other.write_bytes(b'# ignored\n'+other.read_bytes())
        _, _, src, info = self.candidate()
        self.assertEqual(src['baseline_lite'], self.src['baseline_lite'])
        self.assertEqual(src['pin'],'b'*40)
        self.assertEqual(info['files'],{self.ad:[1,0]})
        self.assertEqual(other.read_bytes(),(self.old/other.name).read_bytes())
