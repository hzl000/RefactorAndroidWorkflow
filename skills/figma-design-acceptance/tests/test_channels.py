import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import client


class Channels(unittest.TestCase):
    def setUp(self):
        for target in ('mini_snapshot','official_snapshot'):
            mock=patch.object(client,target,return_value={'file':'A'})
            setattr(self,target,mock.start())
            self.addCleanup(mock.stop)
        env=patch.dict(os.environ,FIGMA_CHANNEL='auto')
        env.start()
        self.addCleanup(env.stop)

    def test_prefer_mini(self):
        self.assertEqual(client.snapshot('A')['channel'],'mini')
        self.official_snapshot.assert_not_called()

    def test_fallback(self):
        self.mini_snapshot.side_effect=RuntimeError('offline')
        self.assertEqual(client.snapshot('A')['channel'],'official')
        self.official_snapshot.assert_called_once_with('A')

    def test_no_fallback_on_wrong_file(self):
        self.mini_snapshot.side_effect=ValueError('文件身份不匹配')
        with self.assertRaises(ValueError):client.snapshot('A')
        self.official_snapshot.assert_not_called()

    def test_pinned_channels(self):
        os.environ['FIGMA_CHANNEL']='official'
        client.snapshot('A')
        self.mini_snapshot.assert_not_called()
        os.environ['FIGMA_CHANNEL']='mini'
        self.mini_snapshot.side_effect=RuntimeError('offline')
        with self.assertRaises(RuntimeError):client.snapshot('A')
        self.official_snapshot.assert_called_once_with('A')
