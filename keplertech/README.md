# C4004 Clone2Build — formal check of the 10 trials (status: in progress)

This folder holds an independent check of the ten C4004 trials
(`TR-1um_C4004_01` … `_10`), done without modifying any trial file. It uses
open-source tools from KeplerTech:

* [**Kepler-Formal**](https://github.com/keplertech/kepler-formal): sequential
  equivalence (SEC), output by output, cycle by cycle, for every input sequence.
* [**naja-schematic**](https://github.com/keplertech/naja-schematic):
  schematic viewer for naja netlists (desktop, browser, notebook), used here
  to draw each counterexample.
* Icarus Verilog: replay and lockstep random simulation.

Two questions:

1. Do the RTL versions of the trials behave the same as trial 01?
2. Is each trial's netlist the same machine as its RTL?
   - `openroad/c4004_core_syn.v` vs the RTL;
   - `raw_syn` (Yosys) vs `syn` (after `scripts/insert_high_fo_buffers.py`).

## Status

Only the latest result for each check is retained. The equivalence proofs
use Kepler-Formal `3f1648b`; the counterexamples and trial-10 control use
`1b6d3a5`. All use PDR and 3 reset cycles on `rst`.

| Check | Result | Log |
|---|---|---|
| Inventory | Same ports in all 10 trials. RTL 07–10 byte-identical to 06 | `results/inventory.txt` |
| RTL 05 vs 04, 06 vs 05 | **proved equal**, ≤ 1 s each | `results/rtl_04vs05_*_kf3f1648b`, `rtl_05vs06_*_kf3f1648b` |
| RTL 02 vs 01 | **proved equal**, all 12 outputs, 157 s with step 8 | `results/rtl_01vs02_*_kf3f1648b` |
| RTL 03 vs 01, `--signal-correspondence-step 8` | **proved equal**, all 12 outputs, 155 s | `results/rtl_01vs03_pdr_k400_budx50_step8_kf3f1648b` |
| RTL 04 vs 01, `--signal-correspondence-step 8` | **proved equal**, all 12 outputs, 157 s | `results/rtl_01vs04_pdr_k400_budx50_step8_kf3f1648b` |
| **Netlist vs RTL**, all 10 trials | **proved equal**, all 23 outputs, ≤ 1 s each | `results/gate_*_pdr_k400_budx50_kf3f1648b` (01–09), `results/cex_latest_1b6d3a5/equivalent_control` (10) |
| **raw_syn vs syn**, all 10 trials | **proved equal**, all 23 outputs, ≤ 1 s each | `results/edit_*_pdr_k400_budx50_kf3f1648b` |
| Sanity: RTL with a bug (upstream `rtl_02_bug.v`, `rtl_03_bug.v`) | counterexample found, cycles 16 and 8 | `results/cex_latest_1b6d3a5/rtl_0[23]_bug` |
| Sanity: trial 10 netlist with one NAND2 replaced by a NOR2 (3 cells) | counterexample found, cycles 6, 5, 14 (mutants 1, 40, 80) | `results/cex_latest_1b6d3a5/mutant_nand2_*` |
| Lockstep random simulation, RTL 02/03/04 vs 01 | **0 mismatches** in 10 × 10⁶ cycles each | `results/random_sim_rtl_*.log` |
| Lockstep random simulation, netlist vs RTL, all 10 trials | **0 mismatches** in 10 × 10⁶ cycles each, pins and SRAM interface | `results/random_sim_gate_*.log` |

**How to read the table:**
- "Proved" means proved for every reachable state.
- Random simulation is evidence, not proof.
- The trials do not clear the SRAM after reset. Words never written are unknown (X), and SEC compares only binary-defined outputs.

## Counterexample diagrams (preview)

**Interactive replay demo:** [open the demo](https://xtofalex.github.io/TR-1um_C4004_Clone2Build/)
or [download the standalone HTML](https://github.com/xtofalex/TR-1um_C4004_Clone2Build/raw/refs/heads/main/keplertech/docs/cex-demo.html)
and open it locally. It includes both schematics, cycle controls,
captured signal values, a timeline, RTL source inspection, and an expandable
Surfer waveform viewer with a linked cursor. Values and reference mismatch colors now use
the reusable `SignalTrace` API in naja-schematic. The shared time-selection
adapter also accepts other waveform viewers. The candidate now uses ID-mapped
structural replay, with values on all 60 displayed net groups, including
anonymous intermediates and constants. The reference retains RTL captures. The downloaded schematic/timeline
works offline; the Surfer panel is available on the hosted demo. No viewer
installation is needed. GitHub's HTML file preview shows the source;
use **Download raw file**. See [demo instructions](demo/README.txt).

**2026-12-07 retest:** Kepler-Formal `1b6d3a5` exports all five known
counterexamples with `--cex-report`; naja-schematic `e501370` (0.5.0) accepts
each report through `--diagnosis`. All 1,308 reference/candidate diagnosis
items resolve with the shared Naja build `2296d334`. Both RTL traces also
replay successfully in Icarus; the unmodified trial-10 netlist remains
equivalent and produces no counterexample report.

The latest viewer currently hides diagnosis highlighting. The new diagrams
use supported styling to make the reported mismatch visible. Raw reports,
SVG/PNG diagrams, logs, compatibility notes, and exact commands are in
[`results/cex_latest_1b6d3a5/README.txt`](results/cex_latest_1b6d3a5/README.txt).
Run `sh keplertech/retest_cex.sh` from the repository root to repeat the
checks with the installed source builds.

The diagrams show the fan-in of each reported mismatch, with the mismatch
net marked in red. The raw JSON retains the input sequence and the values
from both designs.

![RTL 03 bug: bus_d bit 0 differs at cycle 8](results/cex_latest_1b6d3a5/rtl_03_bug/counterexample.png)

![Trial 10 mutant 80: SRAM input mismatch at cycle 14](results/cex_latest_1b6d3a5/mutant_nand2_80/counterexample.png)

Regenerate the current diagrams with `sh keplertech/retest_cex.sh --render-only`
from the repository root.

## Why RTL 03 and 04 need step 8

Trial 02 keeps a copy of the program counter in registers beside the SRAM.
Trial 03 also reads the index register one cycle early and writes the stack one
cycle late for register instructions, so its memories agree with trial 01's at
the end of every instruction (8 clock cycles), not in every cycle. With `--signal-correspondence-step 8` one induction step spans one
instruction; any step is sound, a wrong one only proves less. The retained step-8 runs prove both comparisons for all outputs.

The reproducer `repro/shadow_nib.v` (12-bit PC as three nibbles, equivalent by
construction) is proved in 10 s (array) and 13 s (SRAM), and its `-DBUG`
variant is found at k = 18 (`results/repro_*_kf3f1648b`).

Reported upstream in [kepler-formal#317](https://github.com/keplertech/kepler-formal/issues/317);
RTL 01–04 are now in Kepler-Formal's regression (`regress/c4004_rtl/`).

## Still to do

- Netlist of trial N vs RTL 01, now that all RTL versions are proved equal.
- Part 2: how the trials were explored, edited and checked, and where the tools would have helped.
- `DETAILS.md` with methods and exact commands.

## Layout and reproduction

| Path | Content |
|---|---|
| `inventory.py` | hashes, groups and port check of the 10 trials |
| `gen_cfg.sh`, `cfg/` | preprocessed SEC inputs (common wrapper `sec/wrap_c4004.v`) |
| `run_sec.sh <rtl\|gate\|edit\|cross> <NN> <engine> <k> [tag]` | one Kepler-Formal run (`SC_STEP=<n>` adds `--signal-correspondence-step <n>`); writes `results/<name>/run.log` and `status.txt` (command, tool version, exit code, wall and CPU time, peak memory) |
| `replay.sh`, `sim/` | counterexample replay and lockstep simulation benches |
| `random_sim.sh` | lockstep random simulation, 5 seeds × 10⁶ cycles × 2 stimulus edges |
| `sim_provenance.sh` | which sources the stored simulation logs and binaries of each trial came from |
| `retest_cex.sh`, `retest_cex.py`, `render_cex_reports.py` | structured counterexample export, viewer handoff, and current diagrams |
| `repro/` | reproducers `shadow.v`, `shadow_nib.v` (`run.sh`, `tb_nib.v`) |

Example, RTL 03 vs 01:

```sh
KEPLER_SEC_DIAG=1 CAP=3600 SC_STEP=8 REF=01 ./run_sec.sh rtl 03 pdr 400 budx50_step8_kf3f1648b
```

The runs also set the `KEPLER_SEC_PDR_DUAL_RAIL_SINGLETON_*_BUDGET` variables
recorded in each `status.txt`.

**Tools:** The latest counterexample run uses Kepler-Formal `1b6d3a5`,
naja-schematic `e501370` (0.5.0), and the shared Naja build `2296d334`
(0.8.4). Source builds are in uncommitted `tools/`; Icarus replays the RTL
traces. The retained equivalence proofs record their tool versions in
`status.txt`.

**Compressed logs:** large `run.log` files are stored as `run.log.xz`.
