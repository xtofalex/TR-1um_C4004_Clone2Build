"""Check VCD sampling and bit addressing, where a replay overlay can go wrong."""
from pathlib import Path
import tempfile
import unittest

from build_demo import read_vcd, signal_value, captured_signals
from naja_schematic import SignalTrace


class WaveformTest(unittest.TestCase):
    def test_aliases_settling_unknowns_and_bus_direction(self):
        vcd = '''$timescale 1ps $end
$scope module tb $end
$var wire 4 ! descending [7:4] $end
$var wire 4 ! alias [3:0] $end
$var wire 4 " ascending [0:3] $end
$upscope $end
$enddefinitions $end
#0
bx !
b0101 "
#10
b0001 !
b1010 !
#20
bz !
'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.vcd'
            path.write_text(vcd)
            signals = read_vcd(path, [0, 9, 10, 19, 20])
        self.assertEqual(signals['tb.descending']['values'], ['XXXX', 'XXXX', '1010', '1010', 'ZZZZ'])
        self.assertEqual(signal_value(signals, 'tb.descending', 2, 7), '1')
        self.assertEqual(signal_value(signals, 'tb.descending', 2, 4), '0')
        self.assertEqual(signal_value(signals, 'tb.alias', 2, 3), '1')
        self.assertEqual(signal_value(signals, 'tb.ascending', 0, 0), '0')
        self.assertEqual(signal_value(signals, 'tb.ascending', 0, 3), '1')
        self.assertEqual(signal_value(signals, 'tb.descending', 4), 'ZZZZ')
        self.assertIsNone(signal_value(signals, 'tb.descending', 2, 0))
        self.assertIsNone(signal_value(signals, 'absent', 2))
        capture = SignalTrace(captured_signals(signals), [])
        self.assertEqual(capture.value_at('tb.descending', 10), '1010')
        self.assertEqual(capture.value_at('tb.ascending', 0, bit=3), '1')
        self.assertEqual(capture.value_at('tb.alias', 20), 'ZZZZ')

    def test_unavailable_is_distinct_from_unknown_and_zero(self):
        vcd = '''$timescale 1ps $end
$scope module tb $end
$var wire 1 ! q $end
$upscope $end
$enddefinitions $end
#5
x!
#10
0!
#15
z!
'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.vcd'
            path.write_text(vcd)
            signals = read_vcd(path, [0, 5, 10, 15])
        self.assertEqual(signals['tb.q']['values'], [None, 'X', '0', 'Z'])
        capture = SignalTrace(captured_signals(signals), [])
        self.assertEqual([capture.value_at('tb.q', t) for t in (0, 5, 10, 15)],
                         [None, 'X', '0', 'Z'])


if __name__ == '__main__':
    unittest.main()
