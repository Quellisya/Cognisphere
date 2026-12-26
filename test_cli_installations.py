from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi import HTTPException
import cli_installations as di
import cli_host,s10_grants
from test_cli_domain import DomainFixture


class DiscoveryTest(TestCase):
    def rows(self):
        return [dict(provider='codex',path=str(Path.cwd()/'codex.exe'),version='fixture',kind='store-package',publisherId='2p2nqsd0c76g0',signature='Valid',signer='CN="OpenAI OpCo, LLC"'),dict(provider='claude',kind='unsupported-wrapper')]

    def test_wrapper_and_forged_signature_fail_closed(self):
        rows=self.rows();good=di.classify(rows)
        self.assertTrue(good[0]['trusted']);self.assertIsNotNone(good[0]['installId'])
        self.assertFalse(good[0]['canStart']);self.assertIsNone(good[0]['actualMcp'])
        self.assertEqual(good[1]['status'],'unsupported-wrapper')
        for bad in (dict(signature='UnknownError'),dict(publisherId='fake'),dict(signer='Other Signer'),dict(path='codex.exe')):
            rows=self.rows();rows[0].update(bad)
            self.assertFalse(di.classify(rows)[0]['trusted'])

    def test_select_rechecks_trusted_install_and_does_not_enable(self):
        with DomainFixture() as f:
            grants=s10_grants.Service(f.domains.home,f.domains.active,f.domains.db,lambda:1)
            f.tools.maps.analysis.maps=f.tools.maps
            host=cli_host.Service(grants,f.domains,f.tools.maps.analysis)
            with patch.object(di,'_read',return_value=self.rows()):
                rows=host.discover(str(f.root));uid=rows[0]['installId'];self.assertFalse(rows[0]['selected'])
                selected=host.select_installation(str(f.root),'codex',uid)
                self.assertTrue(selected['selected']);self.assertFalse(selected['ready'])
                self.assertTrue(host.discover(str(f.root))[0]['selected'])
                self.assertFalse(host.ready(str(f.root))[0]['enabled'])
            with patch.object(di,'_read',return_value=[]):
                with self.assertRaises(HTTPException):host.select_installation(str(f.root),'codex',uid)
