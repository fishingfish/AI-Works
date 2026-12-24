import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import check
import check_upstreams as audit
import mobile_trials as mobile
from repeat_report import measures
from render import TEMPLATE, render


class Mobile(unittest.TestCase):
    def test_exact_order_and_exclusions(self):
        body = check.CONF.read_text()
        for host in mobile.EXPERIMENT:
            self.assertNotIn(host, body)
        self.assertNotIn('REJECT-DROP', body)
        for host in ('snssdk.com','bytecdn.com','ecombdpage.com','pool.ntp.org','d.meituan.net'):
            self.assertNotIn('DOMAIN-SUFFIX,'+host+',',body)
        for host in ('ecomuser.snssdk.com','aweme.snssdk.com','render.ecombdpage.com',
                     'p26-item.ecombdimg.com','cn.pool.ntp.org'):
            marker = 'DOMAIN,'+host+','+mobile.CN
            self.assertLess(body.index('Only.Ads.list,'),body.index(marker))
            self.assertLess(body.index(marker),body.index('/TikTok.list,'))
        self.assertEqual([r for r in body.splitlines() if '119.28.28.' in r],
                         ['IP-CIDR,119.28.28.98/32,🧱 DNS 防泄露,no-resolve'])
        self.assertNotIn('DST-PORT,123', body)

    def test_isolate_experiments(self):
        source = TEMPLATE.read_text()
        plain = render(source, preview=True)
        for host, group in mobile.EXPERIMENT.items():
            one = render(source, preview=True, trials=[host])
            line = f'DOMAIN,{host},{group}\n'
            self.assertEqual(one.replace(line,''),plain)
            self.assertLess(one.index('/BlockHttpDNS.list,'),one.index(line))
            self.assertLess(one.index(line),one.index('/AdvertisingLite.list,'))

    def test_counts_do_not_mix_siblings_or_ports(self):
        entries = [('m1',443,0),('m1',443,0),('m2',443,1),('m1',80,1),('m1',443,5),
                   ('m1',443,11),('m2',443,12)]
        span, data = measures((f'{name}.d.meituan.net:{port}','REJECT',f'2020-01-01 00:00:{s:02d}')
                              for name,port,s in entries)
        self.assertEqual(span,12)
        self.assertEqual(data,{('d.meituan.net','REJECT'):[7,1,1]})
        self.assertEqual(measures([])[0],0)

    @unittest.skipUnless(os.getenv('RULE_CACHE'),'needs locked lists')
    def test_snapshot_scope(self):
        src = json.loads(check.SOURCES.read_text())
        cache = Path(os.environ['RULE_CACHE'])
        with tempfile.TemporaryDirectory() as tmp:
            files = audit.snapshot(src,cache,'a'*40,src['baseline_lite'],Path(tmp))
            control = (Path(tmp)/'restore.conf').read_text()
            trial = mobile.profile(cache,files,control)
            alt = mobile.drop_comparison(trial)
            self.assertEqual(alt.count('REJECT-DROP'),2)
            for h in mobile.DROP_HOSTS:
                line = f'DOMAIN,{h},REJECT-DROP\n'
                self.assertLess(alt.index(line),alt.index('/AdvertisingLite.list,'))
                alt = alt.replace(line,'')
            self.assertEqual(trial,alt)
            self.assertNotIn('update-url',trial)
            self.assertNotIn('/main/',trial)
            self.assertTrue(all(f['fixed'] in trial for f in files.values()))
            with self.assertRaises(ValueError):
                mobile.profile(cache,files,control+'# drift\n')

    @unittest.skipUnless(os.getenv('RULE_CACHE'),'needs locked lists')
    def test_negative_shared_domain(self):
        bad = check.CONF.read_text().replace('DOMAIN,aweme.snssdk.com,','DOMAIN-SUFFIX,snssdk.com,')
        with self.assertRaisesRegex(ValueError,'other.snssdk.com'):
            check.check(os.environ['RULE_CACHE'],config=bad)

    def test_rate_limit_fallback(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        expected = 'c'*40
        for code in (403,429):
            with patch.object(audit,'download',side_effect=HTTPError('url',code,'limited',{},None)), \
                 patch.object(audit.subprocess,'check_output',return_value=expected+'\trefs/heads/main\n') as git:
                self.assertEqual(audit.head(audit.ORIGINAL,'main'),expected)
                self.assertIn('ls-remote',git.call_args.args[0])
                git.return_value = expected+'\trefs/heads/other\n'
                with self.assertRaises(ValueError):
                    audit.head(audit.ORIGINAL,'main')
        with patch.object(audit,'download',side_effect=HTTPError('url',404,'missing',{},None)), \
             patch.object(audit.subprocess,'check_output') as git:
            with self.assertRaises(HTTPError):
                audit.head(audit.ORIGINAL,'main')
            git.assert_not_called()
