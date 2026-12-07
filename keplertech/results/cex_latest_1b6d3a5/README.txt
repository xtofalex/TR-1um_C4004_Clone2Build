C4004 counterexample export and schematic handoff retest — 2026-12-07

Versions checked against upstream HEAD:
  kepler-formal: 1b6d3a551d9de55991bde0cc967ead0185f2ee89
  naja-schematic: e501370f3b2e00a51534774a32bd37f1dd15c001 (0.5.0)
  Shared Naja build: 0.8.4, commit 2296d334
Both formal and schematic renderer were built from these source revisions.

All five known differences produced kepler-formal-cex version 1 JSON through
--cex-report and exited with status 3 (different):

Case                 Bad cycle  Seconds  Candidate/reference diagnosis items
rtl_03_bug                    8    32.26       119 / 119
rtl_02_bug                   16   103.01       121 / 121
mutant_nand2_1                6     7.21       125 / 112
mutant_nand2_40               5     1.20        73 / 129
mutant_nand2_80              14     3.76       252 / 137

These are the first bad cycles in the returned witnesses. PDR need not return
the same witness or cycle as an earlier tool revision.

Handoff checks:
  - All 1,308 exported reference/candidate items resolve by instance IDs,
    matching instance names, terminal ID/name, and bus bit in reloaded designs.
  - Unmodified reports pass through diagnosis_response and the headless renderer.
  - The actual CLI --diagnosis flag loads each unmodified report; after a
    load_root request, its stdio session returns the complete diagnosis array.
  - SVG/PNG fan-in diagrams are generated for every candidate mismatch.
  - Both RTL JSON traces were independently replayed in Icarus, including the
    report's reset input prefix. All reported mismatch values matched simulation.
    See rtl_*/replay_json.v and replay.log; these are finite replay checks.
  - The unmodified trial-10 netlist vs RTL is an equivalent negative control:
    exit 0 and no counterexample report. See equivalent_control/.

Limitations discovered:
  - Latest schematic source deliberately hides diagnosis UI/highlighting:
    src/DiagnosisStore.cpp has kDiagnosisUIHidden = true. In all five cases the
    rendered SVG with diagnosis is identical to the rendering without it.
    diagnosis.svg records the raw diagnosis handoff. counterexample.svg/png use
    the supported style protocol to highlight mismatch nets in red; the style
    is derived only from report items, with no log parsing or viewer source edits.
    mismatch-style.json records the workaround. No waveform/cycle UI was tested.
  - Naja commit alignment matters, not only its version number. Published
    najaeda 0.8.4 (34cb68e) does not match the formal pin (2296d334); a memory
    instance address/name check failed with that wheel. The successful run uses
    the Python extension built alongside kepler-formal, on Python 3.15.
  - Gate runs cut SRAM128 as a formal boundary, as in the previous tests;
    their counterexamples are relative to that abstraction. In mutant 40/80
    the reported artificial boundary outputs resolve to original SRAM pins.

Artifacts per case:
  counterexample.json: raw report with reset/inputs/mismatches and both designs
  command.json, run.log: exact formal invocation and output
  viewer-command.json, viewer-stdio.jsonl: actual --diagnosis CLI handoff
  diagnosis.svg: raw diagnosis, highlighting currently hidden upstream
  counterexample.svg/png, mismatch-style.json: visible mismatch fan-in drawing
summary.json and viewer-validation.json contain machine-readable results.

Reproduce from repository root with the installed source builds:
  sh keplertech/retest_cex.sh
Render/validate the existing reports only:
  sh keplertech/retest_cex.sh --render-only

The scripts set PYTHONPATH to the exact formal Naja build and latest schematic
Python source, plus NAJA_SCHEMATIC_RENDER to the latest source-built renderer.
The tools checkouts/build logs live under ignored keplertech/tools/.
Existing user edits to cex_diagrams.py were preserved.
