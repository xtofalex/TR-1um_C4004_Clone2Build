#!/usr/bin/env python3
"""Validate report addresses and render their mismatch cones with naja-schematic."""
import json
import os
import subprocess
from pathlib import Path
import sys

from najaeda import naja, netlist
import naja_schematic
from naja_schematic import protocol, render, server, session


def load_report_design(folder, design):
    netlist.reset()
    args = []
    if design['liberty']:
        args += ['--liberty'] + [str((folder / lib['path']).resolve()) for lib in design['liberty']]
    flag = '--sv' if design['format'] == 'systemverilog' else '--verilog'
    args += [flag] + [str((folder / f['path']).resolve()) for f in design['files']]
    if flag == '--sv':
        args += ['--top', design['top']]
    server.load_design(server.build_arg_parser().parse_args(args))
    return args


def check_items(items):
    top = naja.NLUniverse.get().getTopDesign()
    for item in items:
        assert session.ids_to_names(item['id_path']) == item['path'], item
        path = protocol.get_path(top, item['id_path'])
        model = path.getModel() if not path.empty() else top
        term = model.getTermByID(item['term_id'])
        assert term is not None and term.getName() == item['terminal'], item
        if isinstance(term, naja.SNLBusTerm):
            assert term.getBusTermBit(item['bit']) is not None, item
        bit = item['bit'] if isinstance(term, naja.SNLBusTerm) else None
        assert protocol.resolve_start_point(top, item['id_path'], item['term_id'], bit) is not None, item


def main():
    root = Path(sys.argv[1]).resolve()
    validations = []
    for report_path in sorted(root.glob('*/counterexample.json')):
        report = json.loads(report_path.read_text())
        folder = report_path.parent
        os.chdir(folder)
        assert protocol.server_info()['naja_git'] == report['tool']['naja']['hash'], 'Use the exact Naja build recorded in the report'
        for design, key in zip(report['designs'], ['reference_items', 'items']):
            cli_args = load_report_design(folder, design)
            items = report[key]
            check_items(items)
            if key != 'items':
                continue
            diagnosis = naja_schematic.diagnosis_response(report)
            assert diagnosis['items'] == items
            command = [sys.executable, '-m', 'naja_schematic', *cli_args,
                       '--diagnosis', str(report_path), '--stdio']
            cli = subprocess.run(command, input='{"request":"load_root"}\n',
                                 text=True, capture_output=True, timeout=60, check=True)
            messages = [json.loads(line) for line in cli.stdout.splitlines()]
            assert any(m.get('response') == 'diagnosis_response' and m['items'] == items for m in messages)
            (folder / 'viewer-command.json').write_text(json.dumps(command, indent=2) + '\n')
            (folder / 'viewer-stdio.jsonl').write_text(cli.stdout)
            errors = [i for i in items if i['severity'] == 'error']
            pins = []
            for item in errors:
                top = naja.NLUniverse.get().getTopDesign()
                path = protocol.get_path(top, item['id_path'])
                model = path.getModel() if not path.empty() else top
                term = model.getTermByID(item['term_id'])
                pins.append((item['id_path'], term.getName(), item['bit']) if isinstance(term, naja.SNLBusTerm)
                            else (item['id_path'], term.getName()))
            options = dict(title=f'{folder.name}: counterexample at cycle {report["first_bad_cycle"]}',
                           caption='Mismatch from the structured report; fan-in traced to registers and inputs.',
                           hide_ui_glyphs=True)
            pushes = render.drawing_pushes(traces=pins, view_options=options, png_scale=1.5)
            # Feed the unmodified report through the renderer's real diagnosis protocol.
            pushes.insert(2, diagnosis)
            with render.Renderer() as renderer:
                raw = renderer.render_outputs(pushes)
            (folder / 'diagnosis.svg').write_text(raw['svg'])
            with render.Renderer() as renderer:
                plain = renderer.render_outputs([p for p in pushes if p.get('response') != 'diagnosis_response'])
            diagnosis_changes_drawing = raw['svg'] != plain['svg']
            # Current upstream hides diagnosis highlighting. Use its public style
            # protocol to make the exported mismatch visible, without changing it.
            style = [dict(kind='net', id_path=i['id_path'], term_id=i['term_id'],
                          bit=i['bit'], color='#d62728', width=3, label=i['message'])
                     for i in errors]
            pushes.insert(3, session.style_response(style))
            with render.Renderer() as renderer:
                visible = renderer.render_outputs(pushes)
            (folder / 'counterexample.svg').write_text(visible['svg'])
            (folder / 'counterexample.png').write_bytes(visible['png'])
            (folder / 'mismatch-style.json').write_text(json.dumps({'items': style}, indent=2) + '\n')
        validations.append(dict(name=folder.name, candidate_items=len(report['items']),
                                reference_items=len(report['reference_items']),
                                all_addresses_resolved=True, diagnosis_accepted=True,
                                diagnosis_cli_accepted=True,
                                diagnosis_changes_drawing=diagnosis_changes_drawing))
        print(json.dumps(validations[-1]), flush=True)
    (root / 'viewer-validation.json').write_text(json.dumps(dict(viewer=protocol.server_info(),
        checks=validations), indent=2) + '\n')


if __name__ == '__main__':
    main()
