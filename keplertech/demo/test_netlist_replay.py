"""Verify that exporting observable names never changes the loaded elaboration."""
from pathlib import Path
import tempfile
import os
import unittest

from najaeda import naja, netlist
from netlist_replay import export_mapped, fingerprint


class MappedExportTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.previous_cwd = Path.cwd()
        os.chdir(self.folder.name)
        path = Path(self.folder.name) / 'source.sv'
        path.write_text('module replay_test(input logic a,b, output logic y);\n'
                        'assign y=(a & b) | ~a; endmodule\n')
        netlist.reset()
        netlist.load_system_verilog([str(path)])
        self.top = naja.NLUniverse.get().getTopDesign()

    def tearDown(self):
        netlist.reset()
        os.chdir(self.previous_cwd)
        self.folder.cleanup()

    def test_explicit_mapping_and_export_preserve_ids_and_connectivity(self):
        before = fingerprint(self.top)
        mapping = export_mapped(self.top, Path(self.folder.name) / 'dump')
        self.assertEqual(before, fingerprint(self.top))
        self.assertEqual(mapping['elaboration'], before)
        anonymous = [n for n in mapping['nets'] if n['anonymous']]
        self.assertTrue(anonymous)
        self.assertTrue(all('__cex_net_' in n['waveform'] for n in anonymous))
        self.assertTrue(all(not self.top.getNetByID(n['net_id']).getName() for n in anonymous))
        self.assertIn('module replay_test', (Path(self.folder.name) / 'dump/candidate.v').read_text())

    def test_export_failure_also_restores_anonymous_names(self):
        before = fingerprint(self.top)
        top = self.top
        class FailingDump:
            def __getattr__(self, key):
                return getattr(top, key)
            def dumpGateLevelVerilog(self, *args):
                raise RuntimeError('injected export failure')
        with self.assertRaisesRegex(RuntimeError, 'injected export failure'):
            export_mapped(FailingDump(), Path(self.folder.name) / 'failed')
        self.assertEqual(before, fingerprint(self.top))


if __name__ == '__main__':
    unittest.main()
