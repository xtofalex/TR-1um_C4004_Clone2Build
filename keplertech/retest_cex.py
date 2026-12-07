#!/usr/bin/env python3
"""Retest the five known C4004 counterexamples with structured reports."""
import json
import os
from pathlib import Path
import re
import subprocess
import time

HERE = Path(__file__).resolve().parent
KF = HERE / 'tools/kepler-formal/build/src/bin/kepler-formal'
SOURCES = HERE / 'tools/kepler-formal/regress/c4004_rtl'
OUT = HERE / 'results/cex_latest_1b6d3a5'
TRIAL = HERE.parent / 'TR-1um_C4004_10'


def main():
    OUT.mkdir(exist_ok=True)
    results = []
    for name in ['rtl_03_bug', 'rtl_02_bug', 'mutant_nand2_1', 'mutant_nand2_40', 'mutant_nand2_80']:
        work = OUT / name
        work.mkdir(exist_ok=True)
        args = [str(KF), '-v', 'sec', '--sec-engine', 'pdr', '-k', '400',
                '--sec-reset-cycles', '3', '--sec-reset-port', 'rst=1',
                '--cex-report', str(work / 'counterexample.json')]
        if name.startswith('rtl'):
            args += ['-sv', '--design1', str(HERE / 'cfg/rtl_01.v'),
                     '--design2', str(SOURCES / (name + '.v'))]
            if name == 'rtl_03_bug':
                args += ['--signal-correspondence-step', '8']
        else:
            nth = int(name.rsplit('_', 1)[1])
            count = 0
            lines = []
            for line in (TRIAL / 'openroad/c4004_core_syn.v').read_text().splitlines():
                if re.match(r'^\s*NAND2 ', line):
                    count += 1
                    if count == nth:
                        line = line.replace('NAND2', 'NOR2', 1)
                lines.append(line)
            mutant = work / 'candidate.v'
            mutant.write_text('\n'.join(lines) + '\n')
            args += ['-sv2v', '--design1', str(HERE / 'cfg/rtlbb_06.v'),
                     '--design2', str(mutant), '--set-as-boundary', 'u_sram', 'u_sram',
                     '--liberty', str(TRIAL / 'module/STDCELL/tr1um_typ_5v0_25c.lib'),
                     str(TRIAL / 'module/SRAM128/SRAM128.lib')]
        env = dict(os.environ, KEPLER_SEC_PDR_DUAL_RAIL_SINGLETON_DECISION_BUDGET='2000000000',
                   KEPLER_SEC_PDR_DUAL_RAIL_SINGLETON_CONFLICT_BUDGET='50000000',
                   KEPLER_SEC_PDR_DUAL_RAIL_SINGLETON_TICK_BUDGET='25000000000')
        (work / 'command.json').write_text(json.dumps(args, indent=2) + '\n')
        start = time.monotonic()
        with (work / 'run.log').open('w') as log:
            run = subprocess.run(args, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=1800)
        report = json.loads((work / 'counterexample.json').read_text())
        assert run.returncode == 3, run.returncode
        assert report['format'] == 'kepler-formal-cex'
        assert report['verdict'] == 'different'
        result = dict(name=name, exit=run.returncode, seconds=round(time.monotonic()-start, 2),
                      first_bad_cycle=report['first_bad_cycle'], mismatches=report['mismatches'],
                      candidate_items=len(report['items']), reference_items=len(report['reference_items']))
        results.append(result)
        (OUT / 'summary.json').write_text(json.dumps(results, indent=2) + '\n')
        print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
