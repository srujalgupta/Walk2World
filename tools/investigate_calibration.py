"""Offline, bounded calibration experiments on recovered inference artifacts."""
import argparse
import json
from pathlib import Path
import tempfile

from src.artifact_io import atomic_json
from src.pipeline_runner import run_project
from tools.benchmarks import measure, compare


def experiment(recovery, archived, destination):
    destination.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='matrix_', dir=destination))
    matrix = {'matrix_version': '1.0', 'kind': 'cached_CPU_experiment', 'rooms': {}}
    for room in ('room_01', 'room_02'):
        source = recovery / room / 'inference'
        _, baseline = run_project(source, reconstruct=True, playable=True,
                                  runs_dir=folder/room/'evidence', reconstruction_config={'room_id':room})
        rows = json.loads((baseline/'opening_candidates.json').read_text())
        excluded = sorted(r['candidate_id'] for r in rows if r.get('storage_conflicts') or
                          r.get('reason') in ('inside_storage','storage_conflict_review','storage_overlap','mirror'))
        _, variant = run_project(source, reconstruct=True, playable=True,
                                 runs_dir=folder/room/'calibration_variant',
                                 reconstruction_config={'room_id':room,'calibration_excluded_ids':excluded})
        original = measure(archived/room)
        data = {'excluded_scale_anchors':excluded, 'evidence_run':baseline.relative_to(folder).as_posix(),
                'calibration_variant':variant.relative_to(folder).as_posix(),
                'evidence_comparison':compare(original,measure(baseline)),
                'calibration_comparison':compare(original,measure(variant)),
                'adopted':False, 'physical_ground_truth':None}
        old = json.loads((archived/room/'scene_quality_report.json').read_text())
        new = json.loads((baseline/'scene_quality_report.json').read_text())
        identity = lambda row: (row['code'],tuple(row['affected_ids']))
        historical = {identity(row) for row in old['warnings']}
        current = {identity(row) for row in new['warnings']}
        data['diagnostics'] = dict(original_count=len(old['warnings']), current_count=len(new['warnings']),
                                   added=sorted(current-historical), resolved=sorted(historical-current))
        matrix['rooms'][room] = data
        atomic_json(folder/'regression_matrix.json',matrix)
    return folder


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recovery',type=Path)
    parser.add_argument('archived',type=Path)
    parser.add_argument('--out',type=Path,default=Path('outputs/calibration_experiments'))
    args=parser.parse_args()
    print(experiment(args.recovery,args.archived,args.out))
