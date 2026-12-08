"""Replay the current elaboration and map captured wires to its original IDs.

This prototype uses the existing structural exporter and its primitive models.
Only anonymous names are temporarily assigned; all original names and the
connectivity fingerprint must be restored before this function returns.
"""
import hashlib
import json
from pathlib import Path
import re

from najaeda import naja
from naja_schematic import SignalTrace


def design_id(design):
    return (design.getDB().getID(), design.getLibrary().getID(), design.getID())


def models(top):
    found = {}
    def walk(design):
        key = design_id(design)
        if key in found or design.isPrimitive() or design.isBlackBox():
            return
        found[key] = design
        for inst in design.getInstances():
            walk(inst.getModel())
    walk(top)
    return found


def bit_id(net):
    if net is None:
        return None
    return (net.getID(), net.getBit() if isinstance(net, naja.SNLBusNetBit) else None)


def fingerprint(top):
    rows = []
    for key, design in sorted(models(top).items()):
        rows.append((key, design.getName(),
            [(n.getID(), n.getName(), [(bit_id(b), b.getTypeAsString()) for b in n.getBits()])
             for n in design.getNets()],
            [(t.getID(), t.getName(), int(t.getDirection()), bit_id(t.getNet()))
             for t in design.getBitTerms()],
            [(i.getID(), i.getName(), design_id(i.getModel()),
              [(t.getBitTerm().getID(), t.getBitTerm().getBit() if isinstance(t.getBitTerm(), naja.SNLBusTermBit) else None,
                bit_id(t.getNet())) for t in i.getInstTerms()]) for i in design.getInstances()]))
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def free_name(prefix, occupied):
    name, suffix = prefix, 0
    while name in occupied:
        suffix += 1
        name = f'{prefix}_{suffix}'
    occupied.add(name)
    return name


def pin_for(net, ids):
    # The public API canonicalizes this explicit pin to the net's leaf driver.
    candidates = sorted(net.getInstTerms(), key=lambda t: (t.getDirection() != naja.SNLTerm.Direction.Output,
                                                          t.getInstance().getID(), t.getBitTerm().getID()))
    if candidates:
        term = candidates[0].getBitTerm()
        path = ids + [candidates[0].getInstance().getID()]
    else:
        terms = list(net.getBitTerms())
        if not terms:
            return None
        term, path = terms[0], ids
    result = dict(id_path=path, term_id=term.getID())
    if isinstance(term, naja.SNLBusTermBit):
        result['bit'] = term.getBit()
    return result


def constant_pins(net, ids):
    result = []
    for inst_term in net.getInstTerms():
        term = inst_term.getBitTerm()
        address = dict(id_path=ids + [inst_term.getInstance().getID()], term_id=term.getID())
        if isinstance(term, naja.SNLBusTermBit):
            address['bit'] = term.getBit()
        result.append(address)
    return result


def export_mapped(top, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    before = fingerprint(top)
    restored, original_nets, original_instances = [], {}, {}
    records = []
    try:
        for key, design in models(top).items():
            occupied = {t.getName() for t in design.getTerms()} | {n.getName() for n in design.getNets()}
            for net in design.getNets():
                original_nets[(key, net.getID())] = net.getName()
                if not net.getName():
                    restored.append((net, ''))
                    net.setName(free_name(f'__cex_net_{net.getID()}', occupied))
            occupied = {i.getName() for i in design.getInstances()}
            for inst in design.getInstances():
                original_instances[(key, inst.getID())] = inst.getName()
                if not inst.getName():
                    restored.append((inst, ''))
                    inst.setName(free_name(f'__cex_inst_{inst.getID()}', occupied))

        def walk(design, ids, original_path, dump_path):
            key = design_id(design)
            ui_names = {original_nets[(key, net.getID())] for net in design.getNets()}
            for net in design.getNets():
                original = original_nets[(key, net.getID())]
                ui_name = original or free_name(f'__naja_net_{net.getID()}', ui_names)
                signal = '.'.join([*original_path, ui_name])
                pins, constants = [], []
                for bit in net.getBits():
                    address = pin_for(bit, ids)
                    bit_index = bit.getBit() if isinstance(bit, naja.SNLBusNetBit) else None
                    addresses = constant_pins(bit, ids) if bit.isConstant() else [address]
                    pins.extend(dict(address=a, net_bit=bit_index) for a in addresses or [address])
                    constants.append(next((v for v, method in [('0', bit.isConstant0), ('1', bit.isConstant1),
                                                               ('X', bit.isConstantX), ('Z', bit.isConstantZ)] if method()), None))
                records.append(dict(owner_id_path=list(ids), design_id=key, net_id=net.getID(),
                                    original_name=original, anonymous=not bool(original), signal=signal,
                                    waveform='.'.join(['replay_demo', 'netlist_candidate', *dump_path, net.getName()]),
                                    msb=net.getMSB() if isinstance(net, naja.SNLBusNet) else 0,
                                    lsb=net.getLSB() if isinstance(net, naja.SNLBusNet) else 0,
                                    pins=pins, constants=constants))
            for inst in design.getInstances():
                model = inst.getModel()
                if not model.isPrimitive() and not model.isBlackBox():
                    original = original_instances[(key, inst.getID())] or inst.getName()
                    walk(model, ids + [inst.getID()], original_path + [original], dump_path + [inst.getName()])
        walk(top, [], [], [])
        top.dumpGateLevelVerilog(str(folder), 'candidate.v')
    finally:
        for obj, name in reversed(restored):
            obj.setName(name)
        if fingerprint(top) != before:
            raise RuntimeError('Export did not restore the original elaboration')
    return dict(format='naja-id-replay-v1', elaboration=before, nets=records)


def capture_candidate(top, report, work, rtl_signals, sample_times):
    from build_demo import command, read_vcd, signal_value
    folder = work / 'netlist'
    manifest = export_mapped(top, folder)
    tb = (work / 'replay_demo.v').read_text()
    ports = {'bus_d': 4, 'cm_ram': 4, 'bus_oe': 1, 'bus_hiz': 1, 'sync': 1, 'cm_rom': 1}
    instance = [f'wire [{width-1}:0] {name}_N;' for name, width in ports.items()]
    instance += [top.getName() + ' netlist_candidate (' + ','.join(
        f'.{p}({p})' for p in ('clk', 'rst', 'test', 'd_in')) + ',' + ','.join(
        f'.{p}({p}_N)' for p in ports) + ');']
    tb = tb.replace('initial begin', '\n'.join(instance) + '\ninitial begin', 1)
    tb = tb.replace('$dumpfile("replay.vcd")', '$dumpfile("netlist.vcd")')
    for row in report['inputs']:
        cycle = row['cycle']
        marker = f'$display("SAMPLE {cycle} %0t", $time);'
        checks = [f'if ({p}_B !== {p}_N) $fatal(1,"netlist/RTL differs: {p} cycle {cycle}, RTL=%b netlist=%b",{p}_B,{p}_N);'
                  for p in ports]
        if tb.count(marker) != 1:
            raise ValueError(f'Missing unique replay sample {cycle}')
        tb = tb.replace(marker, marker + '\n' + '\n'.join(checks))
    (folder / 'replay_netlist.v').write_text(tb)
    sources = [folder / 'replay_netlist.v', folder / 'candidate.v', folder / 'naja_primitives.v',
               *[work / f'design_{side}.v' for side in ('A', 'B', 'R')]]
    command(['iverilog', '-g2012', '-s', 'replay_demo', '-o', 'netlist.vvp', *map(str, sources)], folder)
    log = command(['vvp', 'netlist.vvp'], folder)
    (folder / 'replay.log').write_text(log)
    observed_times = [int(t) for _, t in re.findall(r'SAMPLE (\d+) (\d+)', log)]
    if observed_times != sample_times or 'REPORT_REPLAY_PASS' not in log:
        raise ValueError('Netlist replay did not reproduce the validated samples')
    captures = read_vcd(folder / 'netlist.vcd', sample_times)
    extra_pins, unavailable, checked_bits = [], [], 0
    metadata = {}
    for record in manifest['nets']:
        key = 'replay_demo.B.' + record['signal']
        entry = captures.get(record['waveform'])
        if entry is None and all(c is not None for c in record['constants']):
            value = ''.join(record['constants'])
            entry = dict(width=len(value), left=record['msb'], right=record['lsb'],
                         changes=[(0, value)], values=[value] * len(sample_times))
            record['origin'] = 'netlist constant'
        elif entry is not None:
            record['origin'] = 'structural simulation'
        else:
            record['unavailable'] = ('unconnected net omitted by simulator'
                                     if not any(p['address'] is not None for p in record['pins'])
                                     else 'exported wire absent from waveform')
            if record['unavailable'] == 'exported wire absent from waveform':
                raise ValueError(f'Connected net has no capture: {record["signal"]}')
            unavailable.append(record['signal'])
            continue
        # Any named RTL signal that we replace must agree in all four states.
        previous = rtl_signals.get(key)
        if previous is not None:
            for cycle in range(len(sample_times)):
                for pin in record['pins']:
                    bit = pin['net_bit']
                    expected = signal_value(rtl_signals, key, cycle, bit)
                    observed = signal_value({key: entry}, key, cycle, bit)
                    if expected != observed:
                        raise ValueError(f'Named netlist/RTL differs: {record["signal"]}[{bit}], cycle {cycle}: {expected}/{observed}')
                    checked_bits += 1
        rtl_signals[key] = entry
        metadata[record['signal']] = dict(origin=record['origin'], anonymous=record['anonymous'],
                                         waveformPath=record['waveform'], netId=record['net_id'],
                                         ownerIdPath=record['owner_id_path'])
        for pin in record['pins']:
            if pin['address'] is None:
                continue
            binding = dict(signal=key, **pin['address'])
            if entry['width'] > 1:
                binding['signal_bit'] = pin['net_bit']
            try:
                SignalTrace({key: dict(width=entry['width'], msb=entry['left'], lsb=entry['right'],
                                       changes=entry['changes'])}, [binding]).response(sample_times[0])
            except ValueError as error:
                pin['unavailable'] = str(error)
                continue
            label = record['signal'] + (f'[{pin["net_bit"]}]' if pin['net_bit'] is not None else '')
            extra_pins.append(dict(kind='net', **{**pin['address'], 'bit': pin['address'].get('bit')},
                                   key=key, net_bit=pin['net_bit'], signal=record['signal'], label=label,
                                   constant=record['origin'] == 'netlist constant', anonymous=record['anonymous']))
    sources_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    manifest['files'] = sources_hashes
    manifest['validation'] = dict(output_checks=len(ports) * len(sample_times),
                                  output_bit_checks=sum(ports.values()) * len(sample_times),
                                  output_four_state_match=True, named_bit_samples_checked=checked_bits,
                                  original_elaboration_restored=True, missing_captures=unavailable)
    (folder / 'mapping.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return extra_pins, metadata, manifest, (folder / 'netlist.vcd').read_text()
