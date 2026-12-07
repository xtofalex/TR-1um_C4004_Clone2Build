C4004 counterexample debugging demo

Open the hosted demo:
  https://xtofalex.github.io/TR-1um_C4004_Clone2Build/

Open ../docs/cex-demo.html in a browser. It is self-contained and works offline.
From GitHub, open keplertech/docs/cex-demo.html, click "Download raw file",
then open the downloaded HTML in a browser. GitHub's file preview shows the
source rather than running the demo. No server, installed tools, or internet
connection is required to use the downloaded file.
The standalone HTML keeps the schematic/timeline available offline; its Surfer
button opens the hosted viewer. Download VCD works from the standalone file.

The fork's Pages workflow publishes the existing standalone HTML as index.html
when it changes on main. It checks the demo controls before deployment and
does not rebuild the designs or run the formal tool.

What it demonstrates
  - Two real schematics rendered by naja-schematic, for pristine RTL03 and
    its buggy variant; the views support zoom, pan and signal selection.
  - Previous/next cycle, playback, a cycle slider, first-mismatch jump,
    named register boxes, sampled RTL values, and a signal timeline.
  - Click a named wire or register to select its signal, inspect its values,
    and browse declarations and assignments in the embedded RTL source.
  - Values come from Icarus simulation; X/Z is preserved. Anonymous operator
    nets without a named RTL waveform mapping are deliberately left unvalued.

Suggested demo (about one minute)
  1. Start at cycle 8. bus_d is 0x1 in pristine RTL03, 0x0 in the bug.
  2. Click "Earlier state difference". At cycle 6 pc_init_n is 1 vs 0.
     Select "Focus signal" on either schematic to zoom around that register.
  3. In "Reference source", choose "Assignment · line 565". The pristine
     RTL invalidates the PC copy after reading an index register into buf_l.
     Switch to "Candidate source" at the same line: that assignment was
     replaced by the mutation comment. Source comparison keeps the line fixed.
  4. Step through cycles 6–8 and select u_core.cur_pc_l in the timeline.
     The failure is visible on the selected PC nibble and then on bus_d.
  5. Click "First mismatch" to return to the reported output failure.

Waveforms with Surfer
  Click "Open waveforms" on the hosted demo. The self-hosted Surfer WebAssembly
  viewer loads on demand (about 15 MB); no trace is uploaded to an external
  service. Reference/candidate signals are paired, with clk and public_cycle
  above them. The original RTL01 reference remains available in the VCD under
  original_reference for auditing, but is not in the default signal list.

  Cycle controls place the waveform cursor at the recorded sample time.
  Moving the cursor selects the nearest settled schematic snapshot; the status
  explicitly shows cursor time and snapshot time, which can differ. The
  schematic is not continuously simulated at arbitrary cursor times.
  Select a schematic signal to add both versions to Surfer. "Fit trace"
  restores the public replay range; Surfer's own zoom/pan can include reset.
  "Download VCD" exports the full replay for use in another viewer.

  The viewer's unmodified distributed JS/WASM, license, origin and checksums
  are in docs/surfer/. The small host adapter uses WCP version 0 for commands
  and a version-specific get_state() cursor query for feedback. check_surfer.mjs
  validates the binary exports/checksums, timestamp decoding, and bridge
  handshake and synchronization against a mock WCP endpoint. Browser/WebGL
  runtime verification remains unavailable in this session.

Provenance and validation
  Input: results/cex_latest_1b6d3a5/rtl_03_bug/counterexample.json, unchanged.
  The original formal comparison is RTL01 vs RTL03 bug. To avoid confusing
  intentional scheduling differences with a bug, the demo compares pristine
  RTL03 against the bug. During replay, pristine RTL03 is independently checked
  against every binary-defined RTL01 output bit at every sampled cycle. Both
  the original and pristine reference reproduce all reported mismatch values.
  This finite replay check does not create a new formal equivalence proof.

  All three designs receive the exact reset prefix and public input sequence
  from the existing report. Samples are taken after inputs settle, before the
  next rising edge. Signal mapping uses exact hierarchy, net name and bit;
  Naja source/elaboration matches the formal build (2296d334).

  See ../docs/cex-demo-validation.json for replay and SVG-link checks.
  test_demo.py checks VCD aliases, simultaneous changes, unknowns, and bus
  direction. check_controls.mjs exercises the generated control logic in Node
  with a minimal DOM harness; it does not validate browser layout or geometry.
  Browser inspection was blocked by unavailable browser access in this session.

Build from the repository root with the installed source builds:
  sh keplertech/demo/build_demo.sh

Requirements: Icarus (iverilog/vvp), Python 3.15 with the already built Naja
extension, and naja-schematic's Python source and headless renderer under
keplertech/tools/. The shell wrapper selects these exact existing builds.
No invocation or source modification of Kepler-Formal is needed. The schematic
tool is unchanged too; this adapter uses its existing rendering/style APIs.

Generated replay Verilog, VCD and logs live in ignored tools/cex-demo/.
Only the latest HTML and validation summary are generated under docs/.

Check the generated control logic:
  node keplertech/demo/check_controls.mjs
  node keplertech/demo/check_surfer.mjs

Scope
  This is a fixed-cone prototype with HTML controls around real schematic
  renders. It does not yet expand arbitrary logic or integrate a cycle toolbar
  into the native schematic application. It targets this RTL03 example;
  SRAM-boundary counterexamples are outside this first demo's scope.
