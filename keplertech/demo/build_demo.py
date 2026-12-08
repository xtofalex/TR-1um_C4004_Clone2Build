#!/usr/bin/env python3
"""Build a portable RTL counterexample demo from existing JSON and simulation.

No formal invocation: Icarus replays the reported reset and public inputs,
and naja-schematic renders both elaborations with the sampled RTL values.
"""
import argparse
import bisect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from render_cex_reports import load_report_design
from najaeda import naja
from naja_schematic import SignalTrace, protocol, render

SVG = '{http://www.w3.org/2000/svg}'
ET.register_namespace('', 'http://www.w3.org/2000/svg')


def command(args, cwd):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f'{args[0]} failed:\n{result.stdout}\n{result.stderr}')
    return result.stdout + result.stderr


def replay(report, folder, work, pristine):
    tb = ['`timescale 1ns/1ps', 'module replay_demo;',
          'reg clk=0,rst=0,test=0; reg [3:0] d_in=0; reg [7:0] public_cycle=255;']
    paths = []
    ports = ['clk', 'rst', 'test', 'd_in', 'bus_d', 'cm_ram', 'bus_oe', 'bus_hiz', 'sync', 'cm_rom']
    replay_designs = report['designs'] + [{**report['designs'][0], 'files': [{'path': str(pristine)}]}]
    for design, suffix in zip(replay_designs, ['A', 'B', 'R']):
        assert design['format'] == 'systemverilog' and not design['boundaries'], 'This demo requires complete RTL, without formal boundaries'
        source = (folder / design['files'][0]['path']).resolve().read_text()
        modules = re.findall(r'\bmodule\s+(\w+)', source)
        source = re.sub(r'\b(' + '|'.join(map(re.escape, modules)) + r')\b', lambda m: m[0] + '_' + suffix, source)
        path = work / f'design_{suffix}.v'
        path.write_text(source)
        paths.append(str(path))
        tb += [f'wire [3:0] bus_d_{suffix}, cm_ram_{suffix};',
               f'wire bus_oe_{suffix},bus_hiz_{suffix},sync_{suffix},cm_rom_{suffix};',
               f'{design["top"]}_{suffix} {suffix} (' + ','.join(
                   f'.{p}({p if p in ports[:4] else p+"_"+suffix})' for p in ports) + ');']
    tb += ['initial begin', '$dumpfile("replay.vcd"); $dumpvars(0,replay_demo);']
    for row in report['reset']['inputs']:
        tb += [assignments(row) + ' #5; clk=1; #5; clk=0;']
    for row in report['inputs']:
        cycle = row['cycle']
        tb += [f'public_cycle={cycle}; ' + assignments(row) + f' #1; $display("SAMPLE {cycle} %0t", $time);']
        # The demo compares matching implementations (pristine RTL03 / bug).
        # Independently check pristine RTL03 against the report's RTL01 side.
        for port in ports[4:]:
            for bit in range(4 if port in ('bus_d', 'cm_ram') else 1):
                select = f'[{bit}]' if port in ('bus_d', 'cm_ram') else ''
                a, r = f'{port}_A{select}', f'{port}_R{select}'
                tb += [f'if (({a} === 1\'b0 || {a} === 1\'b1) && {a} !== {r}) '
                       f'$fatal(1,"pristine/report reference differs: {port} bit {bit}, cycle {cycle}");']
        for mismatch in report['mismatches']:
            if mismatch['cycle'] != cycle:
                continue
            for suffix, role in [('A', 'reference'), ('R', 'reference'), ('B', 'candidate')]:
                port, bit = mismatch['port'], mismatch['bit']
                select = f'[{bit}]' if port in ('bus_d', 'cm_ram') else ''
                tb += [f'if ({port}_{suffix}{select} !== 1\'b{mismatch["values"][role]}) '
                       f'$fatal(1,"report/replay mismatch: {role} {port} at {cycle}");']
        tb += ['#4; clk=1; #5; clk=0;']
    tb += ['$display("REPORT_REPLAY_PASS"); $finish; end endmodule']
    (work / 'replay_demo.v').write_text('\n'.join(tb) + '\n')
    command(['iverilog', '-g2012', '-s', 'replay_demo', '-o', 'replay.vvp', 'replay_demo.v', *paths], work)
    log = command(['vvp', 'replay.vvp'], work)
    (work / 'replay.log').write_text(log)
    assert 'REPORT_REPLAY_PASS' in log
    samples = [(int(c), int(t)) for c, t in re.findall(r'SAMPLE (\d+) (\d+)', log)]
    assert [c for c, _ in samples] == list(range(len(report['inputs'])))
    signals = read_vcd(work / 'replay.vcd', [t for _, t in samples])
    # Preserve the formal reference capture for auditing; expose pristine as A
    # to the drawing adapter. No report metadata or witness is rewritten.
    for key, value in list(signals.items()):
        if key.startswith('replay_demo.A.'):
            signals[key.replace('replay_demo.A.', 'replay_demo.FORMAL_REFERENCE.', 1)] = value
    for key, value in list(signals.items()):
        if key.startswith('replay_demo.R.'):
            signals[key.replace('replay_demo.R.', 'replay_demo.A.', 1)] = value
    return signals, [time for _, time in samples]


def assignments(row):
    return ' '.join(f"{key}={len(value)}'b{value};" for key, value in row['values'].items() if key != 'clk')


def read_vcd(path, sample_times):
    """Retain aliases and declared bit ranges; sample after all events at a time."""
    scope, signals, events = [], {}, {}
    now, header = 0, True
    for line in path.read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if header:
            if parts[0] == '$scope':
                scope.append(parts[2])
            elif parts[0] == '$upscope':
                scope.pop()
            elif parts[0] == '$var':
                width, code, name = int(parts[2]), parts[3], parts[4]
                bounds = re.search(r'\[(-?\d+):(-?\d+)\]', ' '.join(parts[5:]))
                left, right = map(int, bounds.groups()) if bounds else (width - 1, 0)
                signals['.'.join(scope + [name])] = dict(code=code, width=width, left=left, right=right)
                events.setdefault(code, [])
            elif parts[0] == '$enddefinitions':
                header = False
        elif line.startswith('#'):
            now = int(line[1:])
        elif line[0].lower() in '01xz':
            events.setdefault(line[1:], []).append((now, line[0].lower()))
        elif line[0].lower() == 'b':
            bits, code = line[1:].split()
            events.setdefault(code, []).append((now, bits.lower()))
    result = {}
    for name, signal in signals.items():
        history = events.get(signal['code'], [])
        changes = []
        for time, bits in history:
            fill = bits[0] if bits[0] in 'xz' else '0'
            value = bits.rjust(signal['width'], fill).upper()
            if changes and changes[-1][0] == time:
                changes[-1] = (time, value)  # settled value after all events at this tick
            else:
                changes.append((time, value))
        times = [t for t, _ in changes]
        values = []
        for time in sample_times:
            index = bisect.bisect_right(times, time) - 1
            values.append(changes[index][1] if index >= 0 else None)
        result[name] = {**signal, 'values': values, 'changes': changes}
    return result


def signal_value(signals, key, cycle, bit=None):
    signal = signals.get(key)
    if signal is None:
        return None
    value = signal['values'][cycle]
    if value is None:
        return None
    if bit is not None:
        index = signal['left'] - bit if signal['left'] >= signal['right'] else bit - signal['left']
        if not 0 <= index < len(value):
            return None
        value = value[index]
    return value.upper()


def named_pins(top, side, signals):
    """Map named RTL nets by exact hierarchy and bit; never guess anonymous nets."""
    records, visited = [], set()

    def add(net, ids, names, term, kind='net'):
        if net is None:
            return
        bit = net.getBit() if isinstance(net, naja.SNLBusNetBit) else None
        name = net.getName()
        key = '.'.join(['replay_demo', side, *names, name])
        if not name or key not in signals:
            return
        address = (tuple(ids), term.getID(), term.getBit() if isinstance(term, naja.SNLBusTermBit) else None)
        if address in visited:
            return
        visited.add(address)
        records.append(dict(kind=kind, id_path=ids, term_id=term.getID(), bit=address[2],
                            key=key, net_bit=bit, signal='.'.join([*names, name]),
                            label='.'.join([*names, name]) + (f'[{bit}]' if bit is not None else '')))

    def walk(design, ids, names):
        for term in design.getBitTerms():
            if not ids:
                add(term.getNet(), [], [], term)
        for inst in design.getInstances():
            model, child_ids = inst.getModel(), ids + [inst.getID()]
            for term in model.getBitTerms():
                if term.getDirection() == naja.SNLTerm.Direction.Output:
                    add(inst.getInstTerm(term).getNet(), child_ids, names, term)
            if inst.getName() and not model.isPrimitive():
                walk(model, child_ids, names + [inst.getName()])

    walk(top, [], [])
    return records


def register_styles(top, side, signals):
    styles, info = [], []

    def walk(design, ids, names):
        for inst in design.getInstances():
            model, child_ids = inst.getModel(), ids + [inst.getID()]
            for term in model.getBitTerms():
                if not model.isSequential() or term.getDirection() != naja.SNLTerm.Direction.Output:
                    continue
                net = inst.getInstTerm(term).getNet()
                if net is None or not net.getName():
                    continue
                name = net.getName()
                key = '.'.join(['replay_demo', side, *names, name])
                if key not in signals:
                    continue
                if any(r['id_path'] == child_ids for r in info):
                    continue
                styles.append(dict(kind='instance', id_path=child_ids, label=name))
                info.append(dict(id_path=child_ids, signal='.'.join([*names, name]), key=key, name=name))
            if inst.getName() and not model.isPrimitive():
                walk(model, child_ids, names + [inst.getName()])

    walk(top, [], [])
    return styles, info


def captured_signals(signals):
    """Convert replay captures to the public API without losing ranges or X/Z."""
    return {key: dict(width=s['width'], msb=s['left'], lsb=s['right'], changes=s['changes'])
            for key, s in signals.items()}


def bind_trace(signals, pins, side, sample_times):
    """Bind exact named pins; validate aliases before keeping one per canonical net."""
    captures = captured_signals(signals)
    bindings, resolved, aliases = [], {}, []
    for pin in pins:
        binding = dict(signal=pin['key'], label='' if pin.get('anonymous') else pin['label'],
                       id_path=pin['id_path'], term_id=pin['term_id'])
        if pin['bit'] is not None:
            binding['bit'] = pin['bit']
        if signals[pin['key']]['width'] > 1:
            binding['signal_bit'] = pin['net_bit']
        # Both panels use the pristine capture as their comparison reference.
        # In particular, "ref" in a reference-panel label never means the bug.
        peer = pin['key'].replace(f'replay_demo.{side}.', 'replay_demo.A.', 1)
        if peer in signals and not pin.get('anonymous', False):
            binding['reference'] = peer
        used = {binding['signal'], *([binding['reference']] if 'reference' in binding else [])}
        single = SignalTrace({key: captures[key] for key in used}, [binding])
        item, = single.response(sample_times[0])['items']
        address = (tuple(item['id_path']), item['term_id'], item.get('bit'))
        if address in resolved:
            previous = resolved[address]
            for time in sample_times:
                a, = single.response(time)['items']
                b, = previous['trace'].response(time)['items']
                if a['value'] != b['value'] or ('reference' in a and 'reference' in b and a['reference'] != b['reference']):
                    raise ValueError(f'Conflicting capture aliases: {pin["signal"]}, {previous["signal"]}')
            aliases.append(dict(signal=pin['signal'], canonicalSignal=previous['signal']))
            previous['pin_addresses'].append({k: pin[k] for k in ('id_path', 'term_id', 'bit') if pin.get(k) is not None})
            previous['constant'] = previous.get('constant', False) or pin.get('constant', False)
            continue
        bindings.append(binding)
        resolved[address] = dict(pin, trace=single, address=item,
                                 pin_addresses=[item, {k: pin[k] for k in ('id_path', 'term_id', 'bit') if pin.get(k) is not None}])
    return SignalTrace(captures, bindings), list(resolved.values()), aliases


def driver_key(item, top):
    """Match SVG driver metadata, independently of the visible value label."""
    path = protocol.get_path(top, item['id_path'])
    model = top if path.empty() else path.getModel()
    term = model.getTermByID(item['term_id'])
    name = term.getName() or f'<pin #{item["term_id"]}>'
    if 'bit' in item:
        name += f'[{item["bit"]}]'
    return ','.join(map(str, item['id_path'])), name


def address_key(item):
    return tuple(item['id_path']), item['term_id'], item.get('bit')


def value_label(item):
    prefix = f'{item["label"]} = ' if item['label'] else ''
    text = prefix + (item['value'] if item['value'] is not None else 'unavailable')
    if 'reference' in item:
        text += f' (ref {item["reference"] if item["reference"] is not None else "unavailable"})'
    return text


def annotate_svg(svg, pins, registers, top, snapshot):
    root = ET.fromstring(svg)
    by_driver = {driver_key(a, top): p for p in pins for a in p['pin_addresses']}
    by_address = {address_key(item): item for item in snapshot['items']}
    by_label = {value_label(by_address[address_key(p['address'])]): p for p in pins if not p.get('anonymous')}
    by_ids = {','.join(map(str, r['id_path'])): r for r in registers}
    for group in root.iter(SVG + 'g'):
        item = None
        if group.get('class') == 'net':
            driver = group.get('data-driver', '')
            terminal = (json.loads(group.get('data-driver-json'))['terminal']
                        if group.get('data-driver-json') else
                        driver.rsplit(':', 1)[-1] if 'data-driver-id-path' in group.attrib else driver)
            item = by_driver.get((group.get('data-driver-id-path', ''), terminal))
            # Bus bundles have a display range instead of a single pin. Match
            # their complete exported label metadata to the API snapshot;
            # never parse a rendered label back into a signal or address.
            if item is None:
                item = by_label.get(group.get('data-label'))
        elif group.get('class') == 'instance':
            item = by_ids.get(group.get('data-id-path'))
        if item:
            group.set('data-signal', item['signal'])
            group.set('data-origin', item.get('origin', 'RTL simulation'))
            group.set('tabindex', '0')
            group.set('role', 'button')
            group.set('aria-label', 'Inspect ' + item['signal'])
        elif group.get('class') == 'net' and group.get('data-constant'):
            # Structural source tags are supplied by the schematic protocol,
            # not by a guessed sampled value or a synthetic signal identity.
            group.set('data-origin', 'structural constant')
    return ET.tostring(root, encoding='unicode')


def validate_frame(svg, snapshot, pins, top):
    """Check the exported labels and known mismatch colors against API samples."""
    by_address = {address_key(item): item for item in snapshot['items']}
    by_driver = {driver_key(a, top): by_address[address_key(p['address'])] for p in pins for a in p['pin_addresses']}
    by_text = {value_label(item): item for item in snapshot['items'] if item['label']}
    count = 0
    for group in ET.fromstring(svg).iter(SVG + 'g'):
        if group.get('class') != 'net' or not group.get('data-signal'):
            continue
        driver = group.get('data-driver', '')
        terminal = (json.loads(group.get('data-driver-json'))['terminal']
                    if group.get('data-driver-json') else
                    driver.rsplit(':', 1)[-1] if 'data-driver-id-path' in group.attrib else driver)
        item = by_driver.get((group.get('data-driver-id-path', ''), terminal)) or by_text[group.get('data-label')]
        text = value_label(item)
        assert group.get('data-label') == text, (group.attrib, item)
        known = all(v is not None and not set(v) - set('01')
                    for v in (item['value'], item.get('reference')))
        if known and item['value'] != item['reference']:
            assert any(e.get('stroke') == 'rgb(230,60,60)' for e in group.iter()), item
        count += 1
    assert count, 'No captured API values reached the SVG'
    return count


def build(report_path, output, work):
    report_path, output, work = report_path.resolve(), output.resolve(), work.resolve()
    report = json.loads(report_path.read_text())
    assert report['format'] == 'kepler-formal-cex'
    work.mkdir(parents=True, exist_ok=True)
    candidate = (report_path.parent / report['designs'][1]['files'][0]['path']).resolve()
    pristine = candidate.with_name('rtl_03.v')
    assert candidate.name == 'rtl_03_bug.v' and pristine.is_file(), 'This prototype targets the RTL03 bug'
    signals, sample_times = replay(report, report_path.parent, work, pristine)
    vcd = (work / 'replay.vcd').read_text()
    for old, new in [('A', 'original_reference'), ('B', 'candidate'), ('R', 'reference')]:
        vcd = vcd.replace(f'$scope module {old} $end', f'$scope module {new} $end')
    cycles = len(report['inputs'])
    data = dict(title='C4004 · Counterexample replay', badCycle=report['first_bad_cycle'],
                cycles=cycles, inputs=report['inputs'], mismatches=report['mismatches'],
                versions=dict(formal=report['tool'], schematic=protocol.server_info()), sides=[],
                formalReference='RTL 01', demoReference='Pristine RTL 03',
                waveform=dict(vcd=vcd, sampleTimesPs=sample_times,
                              timescale='1 ps', resetCycles=report['reset']['cycles']))
    schematic_root = Path(render.__file__).resolve().parents[2]
    data['versions']['signalValues'] = dict(
        api='SignalTrace', snapshot='signal_values_response',
        revision=command(['git', 'rev-parse', 'HEAD'], schematic_root).strip())
    captured = SignalTrace(captured_signals(signals), unit='ps', bindings=[])
    demo_designs = [{**report['designs'][0], 'files': [{'path': str(pristine)}]}, report['designs'][1]]
    for index, (design, side) in enumerate(zip(demo_designs, ['A', 'B'])):
        os.chdir(work)
        load_report_design(report_path.parent, design)
        assert protocol.server_info()['naja_git'] == report['tool']['naja']['hash']
        top = naja.NLUniverse.get().getTopDesign()
        extra_pins, net_metadata = [], {}
        if index == 1:
            from netlist_replay import capture_candidate
            extra_pins, net_metadata, mapping, vcd = capture_candidate(top, report, work, signals, sample_times)
            for old, new in [('A', 'original_reference'), ('B', 'candidate'), ('R', 'reference')]:
                vcd = vcd.replace(f'$scope module {old} $end', f'$scope module {new} $end')
            data['waveform']['vcd'] = vcd
            data['netlistReplay'] = dict(mapping['validation'], elaboration=mapping['elaboration'],
                                         mappedNets=len(mapping['nets']), files=mapping['files'])
            captured = SignalTrace(captured_signals(signals), unit='ps', bindings=[])
        pins = named_pins(top, side, signals)
        addresses = {(tuple(p['id_path']), p['term_id'], p.get('bit')) for p in pins}
        pins += [p for p in extra_pins if (tuple(p['id_path']), p['term_id'], p.get('bit')) not in addresses]
        for pin in pins:
            pin['origin'] = net_metadata.get(pin['signal'], {}).get('origin', 'RTL simulation')
        labels, registers = register_styles(top, side, signals)
        if not pins or not registers:
            raise RuntimeError('No RTL signal/register mappings found')
        trace, bound_pins, aliases = bind_trace(signals, pins, side, sample_times)
        # Host styling gives a stable base; values and mismatch colors belong
        # to SignalTrace and the native snapshot renderer.
        style = labels + [dict(kind='net', color='#175cd3', width=2,
                               **{k: p['address'][k] for k in ('id_path', 'term_id', 'bit')
                                  if k in p['address']}) for p in bound_pins]
        source_path = (report_path.parent / design['files'][0]['path']).resolve()
        source = source_path.read_text().splitlines()
        traces = [( [], m['port'], m['bit']) for m in report['mismatches']]
        frames, snapshots, validated_nets, coverage = [], [], [], []
        with render.Renderer() as renderer:
            for cycle in range(cycles):
                options = dict(hide_ui_glyphs=True, instance_label='name')
                pushes = render.drawing_pushes(traces=traces, style=style, view_options=options,
                                               signal_trace=trace, trace_time=sample_times[cycle])
                snapshot, = [p for p in pushes if p.get('response') == 'signal_values_response']
                # Constants may be drawn as separate input branches, with the
                # canonical pin outside the cone. The native snapshot protocol
                # accepts explicit aliases; retain the API's sampled value and
                # attach it to each verified constant endpoint.
                occupied = {(tuple(i['id_path']), i['term_id'], i.get('bit')) for i in snapshot['items']}
                by_address = {address_key(i): i for i in snapshot['items']}
                for pin in bound_pins:
                    if not pin.get('constant'):
                        continue
                    for address in pin['pin_addresses']:
                        key = (tuple(address['id_path']), address['term_id'], address.get('bit'))
                        if key not in occupied:
                            snapshot['items'].append({**by_address[address_key(pin['address'])], **address})
                            occupied.add(key)
                snapshots.append(snapshot)
                svg = renderer.render(pushes)
                svg = annotate_svg(svg, bound_pins, registers, top, snapshot)
                validated_nets.append(validate_frame(svg, snapshot, bound_pins, top))
                groups = [g for g in ET.fromstring(svg).iter(SVG + 'g') if g.get('class') == 'net']
                coverage.append(dict(drawn=len(groups), valued=sum(bool(g.get('data-signal') or g.get('data-constant')) for g in groups),
                                     constants=sum(bool(g.get('data-constant')) for g in groups)))
                if index == 1:
                    assert coverage[-1]['drawn'] == coverage[-1]['valued'], 'Candidate contains an unvalued drawn net'
                frames.append(svg)
                print(f'{design["role"]}: rendered cycle {cycle}', flush=True)
        side_signals = {}
        prefix = f'replay_demo.{side}.'
        for key, entry in signals.items():
            if not key.startswith(prefix):
                continue
            name = key.removeprefix(prefix)
            leaf = name.rsplit('.', 1)[-1]
            owner = top
            for part in name.split('.')[:-1]:
                inst = owner.getInstance(part) if owner is not None else None
                owner = inst.getModel() if inst is not None else None
            start = next((i for i, line in enumerate(source)
                          if owner is not None and re.search(r'\bmodule\s+' + re.escape(owner.getName()) + r'\b', line)), None)
            end = next((i for i in range(start or 0, len(source)) if re.search(r'\bendmodule\b', source[i])), len(source))
            source_lines = list(enumerate(source[start:end], start)) if start is not None else []
            declaration = next((i + 1 for i, line in source_lines
                                if re.search(r'\b(?:reg|wire|input|output)\b[^;=]*\b' + re.escape(leaf) + r'\b', line)), None)
            writes = [i + 1 for i, line in source_lines
                      if re.search(r'\b' + re.escape(leaf) + r'\s*(?:\[[^\]]+\]\s*)?<=', line.split('//', 1)[0])]
            side_signals[name] = dict(values=[captured.value_at(key, time) for time in sample_times],
                                      width=entry['width'], msb=entry['left'], lsb=entry['right'],
                                      line=declaration, writes=writes, **net_metadata.get(name, {}))
        data['sides'].append(dict(role=design['role'], sourceName=source_path.name,
                                  source=source, signals=side_signals, frames=frames,
                                  snapshots=snapshots, boundNets=len(bound_pins), aliases=aliases,
                                  validatedNetsPerFrame=validated_nets,
                                  coverage=coverage,
                                  mappedPins=len(pins), mappedRegisters=len(registers)))
    for m in report['mismatches']:
        for side, role in zip(data['sides'], ['reference', 'candidate']):
            values = side['signals'][m['port']]['values']
            assert values[m['cycle']][-1-m['bit']] == m['values'][role]
    for side in data['sides']:
        for svg in side['frames']:
            for group in ET.fromstring(svg).iter(SVG + 'g'):
                if group.get('data-signal'):
                    assert group.get('data-signal') in side['signals'], group.get('data-signal')
    payload = json.dumps(data, separators=(',', ':')).replace('<', '\\u003c')
    template = (Path(__file__).parent / 'demo.html').read_text()
    adapter = (Path(__file__).parent / 'time_adapter.js').read_text()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_name('netlist-mapping.json').write_text(json.dumps(mapping, indent=2) + '\n')
    output.write_text(template.replace('/*DEMO_DATA*/null', payload).replace('/*TIME_ADAPTER*/', adapter))
    output.with_name('replay.vcd').write_text(vcd)
    audit = dict(report=str(report_path), replay='PASS: all formal mismatch values reproduced',
                 demo_reference=str(pristine), original_reference_replay='PASS: pristine RTL03 matches every binary-defined RTL01 output at each sampled cycle',
                 sample='After input settling, before the next rising edge; report reset prefix replayed first',
                 cycles=cycles, sides=[{k: s[k] for k in ('role','mappedPins','mappedRegisters','boundNets','validatedNetsPerFrame','coverage')} for s in data['sides']],
                 output=str(output), formal_modified=False,
                 value_api=data['versions']['signalValues'],
                 netlist_replay=data['netlistReplay'],
                 value_snapshots='PASS: every frame uses the public SignalTrace snapshot API',
                 exported_values='PASS: every linked net label and known mismatch color matches its API snapshot',
                 clickable_signal_links='PASS: every clickable SVG signal has captured waveform values')
    (work / 'validation.json').write_text(json.dumps(audit, indent=2) + '\n')
    output.with_name(output.stem + '-validation.json').write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=HERE / 'results/cex_latest_1b6d3a5/rtl_03_bug/counterexample.json')
    parser.add_argument('--output', type=Path, default=HERE / 'docs/cex-demo.html')
    parser.add_argument('--work', type=Path, default=HERE / 'tools/cex-demo')
    args = parser.parse_args()
    build(args.report, args.output, args.work)
