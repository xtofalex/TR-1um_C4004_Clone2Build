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
  - Values come from Icarus simulation, sampled and rendered through the
    reusable naja-schematic SignalTrace API. X/Z and unavailable are distinct.
    Candidate anonymous intermediates now come from ID-mapped structural
    replay; the reference panel still shows named RTL captures only.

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
  Select a schematic signal to add its captured versions to Surfer, focus
  the row and scroll it into view. Re-selecting an existing signal focuses
  it again. The waveform selection status reports success or a missing
  variable; constants explicitly have no separate waveform. "Fit trace"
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
  test_demo.py checks VCD aliases, simultaneous changes, X/Z, unavailable
  samples, declared bus direction and conversion into SignalTrace captures.
  All 18 frames are generated with signal_values_response snapshots; build
  validation checks every linked net label and known mismatch color against
  the snapshot. Candidate coverage is 60/60 drawn net groups at every cycle,
  including constants. The reference has 28/60 value groups, including structural constants. Alias
  values are checked at every recorded sample before canonical binding. check_controls.mjs exercises the generated control logic in Node
  with a minimal DOM harness; it does not validate browser layout or geometry.
  A fresh native browser inspection was attempted, but concurrent user activity
  caused automation to stop before the new page could be inspected. Browser
  layout and the actual WebGL viewer remain unverified in this update.

Build from the repository root with the installed source builds:
  sh keplertech/demo/build_demo.sh

Requirements: Icarus (iverilog/vvp), Python 3.15 with the already built Naja
extension, and naja-schematic's Python source and headless renderer under
keplertech/tools/. The shell wrapper selects these exact existing builds.
No invocation or source modification of Kepler-Formal is needed. This version
requires naja-schematic with the SignalTrace API (introduced at 70986cd in PR #119):
  https://github.com/keplertech/naja-schematic/pull/119
The Python source and headless renderer must both include this change; no
released package with the API is assumed. The wrapper uses the existing local
source checkout and renderer under tools/naja-schematic-latest/.

Generated replay Verilog, VCD and logs live in ignored tools/cex-demo/.
Only the latest HTML and validation summary are generated under docs/.

Check the generated control logic:
  node keplertech/demo/check_time_adapter.mjs
  node keplertech/demo/check_controls.mjs
  node keplertech/demo/check_surfer.mjs


Viewer-independent time selection
  time_adapter.js has no DOM, transport, or waveform-viewer dependency. It
  exposes set_time(timestamp), selectCycle(index), subscribe(callback), and
  the latest selection. The published page exposes it as window.cexReplay:

    window.cexReplay.set_time(94500);
    const unsubscribe = window.cexReplay.subscribe(selection => {
      console.log(selection.requestedTime, selection.sampleTime);
    });

  Times are nonnegative safe-integer picosecond ticks in this demo. Selection
  chooses the nearest recorded sample, ties going to the earlier one; times
  outside the range choose its nearest endpoint. Invalid and unsafe times
  are rejected. Duplicate selections do not send cursor feedback repeatedly.
  The sample label always shows the actual schematic sample and, when it
  differs, the requested cursor time. A different waveform viewer can use
  this same contract. check_time_adapter.mjs exercises it with two independent
  mock viewers; check_controls.mjs verifies it drives both schematic panels.

  To keep sharing as one offline HTML file, the build renders each settled
  sample using drawing_pushes(signal_trace=..., trace_time=...). It embeds
  the typed API snapshots beside the SVGs. Time selection in the downloaded
  page chooses those pre-rendered samples; it does not run a Python session
  or native schematic engine in the browser. A live host can instead subscribe
  and call its session.set_time(selection.sampleTime). Snapshot exports have
  no previous selection and therefore do not include [changed] markers.

  SVG click targets use canonical and alias driver metadata. Bus bundles
  also match complete label metadata against the API snapshot; rendered
  text is never parsed back into a signal ID. Host styles only set stable base colors, widths and
  register names; SignalTrace and the native snapshot renderer own sampled
  value text, unavailable/X/Z handling and reference-mismatch coloring. Both
  panels use pristine RTL03 captures as the comparison reference: ref in a
  net label always means the pristine value; known candidate differences are
  red. Unknown and unavailable samples never become known mismatches.


ID-mapped candidate netlist replay
  netlist_replay.py exports the exact candidate elaboration currently loaded
  for schematic. The existing Naja structural exporter emits the logic plus
  behavioral primitive models for registers and memory; no simulation model
  is invented or changed by this prototype.

  Anonymous nets and instances receive collision-safe names only during
  export. mapping.json records the original owner path IDs, design IDs, net
  ID, bus bit and pin addresses alongside each exported waveform path. A
  connectivity/name fingerprint must match before and after export, even
  when export raises an exception. Original names are restored before the
  schematic is drawn. IDs are valid for this exact elaboration only.

  The exported candidate runs in the same replay testbench as the original
  reference, pristine reference and candidate RTL. All 108 output bit-samples
  match candidate RTL in four states. Another 1,908 named internal bit-samples
  match exactly, including X/Z, before captured netlist values replace their
  RTL counterparts. This is validation of this finite witness, not a proof
  that structural export preserves every RTL behavior for arbitrary designs.

  Candidate generated signals appear as __naja_net_ID in their original
  hierarchy. Click one to see its captured values and origin, then add it to
  the waveform viewer: the adapter uses its explicit exported waveform path.
  There is no inferred correspondence to an anonymous reference net. The
  reference implementation has not yet been exported for this prototype.

  Eight declared constant nets use their Naja constant types as provenance,
  rather than claiming a simulation capture. Constant branches receive
  explicit pin aliases through the native snapshot protocol so their values
  reach partial cones. Disconnected nets omitted by the simulator have an
  explicit reason in the mapping; any missing connected capture fails the
  build. The candidate must have values on all drawn net groups at every
  sample before the demo is written.

  Latest mapping: ../docs/netlist-mapping.json (also published beside the demo).
  Simulation sources, primitive models, raw VCD and logs remain under ignored
  tools/cex-demo/netlist/. The manifest includes source SHA-256 hashes and the
  elaboration fingerprint. The downloadable VCD includes netlist_candidate
  with intermediate signals as well as all three original RTL captures.

  Additional tests (with the same PYTHONPATH as build_demo.sh):
    python3.15 -m unittest discover -s keplertech/demo -p 'test_*.py' -v

Scope
  This is a fixed-cone prototype with HTML controls around real schematic
  renders. It does not yet expand arbitrary logic or integrate a cycle toolbar
  into the native schematic application. It targets this RTL03 example;
  SRAM-boundary counterexamples are outside this first demo's scope.

Waveform selection fix
  The parent page, viewer adapter and VCD use a replay revision in their URLs
  to avoid mixing newly mapped signals with an older browser-cached trace.
  The adapter retains the real row IDs returned by add_variables, rejects
  missing variables, focuses the selected ID, obtains its visible index and
  sends ScrollToItem. It never uses an opaque row ID as a scroll position.
  Clicking a named wire records its pointer-down target; dragging only pans.
  Keyboard and accessibility activation select the same signal.

  A local Chrome run loaded the real viewer and confirmed selection feedback
  for u_core.__naja_net_124. The final screenshot attempt failed after the
  browser session expired; full visual row-position verification remains
  incomplete. The distributed viewer JS/WASM remain unmodified.

Anonymous wire labels show only their sampled value (0/1/X/Z), without generated
net names. Exact IDs and waveform paths remain in internal mapping metadata,
so wire selection and waveform focus continue to work. Named RTL wires retain
their names and reference values.

Structural constant-source update
  The demo is rendered with naja-schematic 5068621, including the constant
  driver fix from PR #120 (ccef043). The upstream protocol preserves constant
  provenance and the shared painter draws explicit 0/1/X/Z source tags.
  The obs_mask constant-zero source is now visibly connected to inverter #8,
  rather than appearing as an undriven wire between sink pins. Geometric
  checks confirmed source-to-inverter connectivity in all 18 frames. The
  upstream constant-source protocol/export tests and native core tests pass.
  These markers come from structural net types, independently of captured
  values; an ordinary wire sampled at zero never becomes a constant source.
