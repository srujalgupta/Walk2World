"""Create local, independently extractable review archives without publishing."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import tempfile
import zipfile

from tools.review_changes import SENSITIVE

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = {'src', 'viewer', 'unity', 'tools', 'scripts', 'tests', 'schemas', '.github'}
SOURCE_TYPES = {'.py', '.mjs', '.html', '.css', '.js', '.cs', '.asmdef', '.json', '.yml', '.yaml', '.txt', '.md'}
REPORT_NAMES = {'scene_manifest.json', 'scene_quality_report.json', 'opening_candidates.json',
                'playability_report.json', 'collision_diagnostics.json', 'detections.json', 'opening_diagnostics.json'}


def sanitize_report(text, is_json=False):
    """Redact complete personal paths, including escaped JSON string values."""
    def clean(value):
        if isinstance(value, dict):
            return {clean(k): clean(v) for k, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        if not isinstance(value, str):
            return value
        if re.search(r"(?i)(?:[A-Z]:[\\/]Users[\\/]|/home/)", value):
            return "[REDACTED_LOCAL_PATH]"
        return SENSITIVE.sub('[REDACTED]', value)
    if is_json:
        return json.dumps(clean(json.loads(text)), indent=2)
    return '\n'.join(clean(line) for line in text.split('\n'))


def write_parts(destination, label, members, limit):
    """Bound by uncompressed bytes; keep an oversized individual member intact."""
    records = []
    group, size = [], 0
    def flush():
        if not group:
            return
        path = destination / f'Walk2World_{label}_{len(records)+1:02d}.zip'
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in group:
                archive.writestr(name, data)
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError('Archive integrity failed')
        records.append({'filename': path.name, 'bytes': path.stat().st_size,
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'contents': [name for name, _ in group],
                        'oversized_members': [name for name, data in group if len(data) > limit]})
    for name, data in members:
        if group and size + len(data) > limit:
            flush()
            group, size = [], 0
        group.append((name, data))
        size += len(data)
    flush()
    return records


def package(root=ROOT, limit=20_000_000, results=None, experiments=None, screenshots=None):
    out = root / 'outputs'
    out.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix='review_', dir=out))
    groups = {name: [] for name in ('Source', 'Reports', 'Bedroom', 'Kitchen')}
    excluded = []
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                                    cwd=root, stdin=subprocess.DEVNULL).decode().split('\0')
    for rel in sorted(set(filter(None, paths))):
        p = root / rel
        if p.is_symlink() or not p.is_file():
            continue
        if p.suffix == '.md' and (len(p.relative_to(root).parts) == 1 or rel.startswith('docs/')):
            text = sanitize_report(p.read_text(encoding='utf-8-sig'), is_json=p.suffix=='.json')
            groups['Reports'].append((rel, text.encode()))
        elif (rel.split('/')[0] in SOURCE_DIRS and p.suffix in SOURCE_TYPES or
              len(p.relative_to(root).parts) == 1 and p.name.startswith('requirements') and p.suffix == '.txt'):
            text = p.read_text(encoding='utf-8-sig')
            if SENSITIVE.search(text):
                excluded.append({'path': rel, 'reason': 'sensitive pattern; review manually'})
            else:
                groups['Source'].append((rel, text.encode()))
    batch = Path(results).resolve() if results else root / 'outputs/colab/863d53d9252b46b2b3dd7be1331c8990/results'
    if not batch.resolve().is_relative_to(root.resolve()):
        raise ValueError('Results must be inside the repository for portable relative paths')
    for label, old, fresh in [('Bedroom', 'phase0', 'room_01'), ('Kitchen', 'room_02', 'room_02')]:
        folders = [root / 'outputs' / old, batch / fresh]
        if experiments:
            experiment_root = Path(experiments).resolve()
            matrix = json.loads((experiment_root / 'regression_matrix.json').read_text())
            variant = (experiment_root / matrix['rooms'][fresh]['calibration_variant']).resolve()
            if not variant.is_relative_to(root.resolve()):
                raise ValueError('Experiment must be inside the repository')
            folders.append(variant)
        for folder in folders:
            if not folder.is_dir():
                excluded.append({'path': folder.relative_to(root).as_posix(), 'reason': 'unavailable'})
                continue
            for p in sorted(folder.iterdir()):
                if not p.is_file() or p.is_symlink():
                    continue
                rel = p.relative_to(root).as_posix()
                if p.name in REPORT_NAMES:
                    data = sanitize_report(p.read_text(encoding='utf-8-sig'), is_json=p.suffix=='.json').encode()
                    json.loads(data)
                    groups['Reports'].append((rel, data))
                    if p.name == 'scene_manifest.json': groups[label].append((rel, data))
                elif p.suffix == '.glb' or p.name == 'floorplan_diagram.png':
                    groups[label].append((rel, p.read_bytes()))
    if experiments:
        for p in sorted(Path(experiments).resolve().glob('*.json')):
            if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
                raise ValueError('Experiment reports must be inside the repository')
            data = sanitize_report(p.read_text(encoding='utf-8-sig'), is_json=p.suffix=='.json').encode()
            json.loads(data)
            groups['Reports'].append((p.relative_to(root).as_posix(), data))
    if screenshots:
        for label, room in [('Bedroom', 'phase0'), ('Kitchen', 'room_02')]:
            for mode in ('Realistic','Stylized','Greybox'):
                p = (Path(screenshots) / (room+'_'+mode+'.png')).resolve()
                if not p.is_relative_to(root.resolve()):
                    raise ValueError('Screenshots must be inside the repository')
                if p.is_file():
                    groups[label].append((p.relative_to(root).as_posix(), p.read_bytes()))
    records = [record for label, members in groups.items() for record in write_parts(dest, label, members, limit)]
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, stdin=subprocess.DEVNULL, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, stdin=subprocess.DEVNULL))
    index = {'source_revision': revision, 'includes_uncommitted_work': dirty, 'target_bytes': limit,
             'archives': records, 'excluded': excluded,
             'excluded_classes': ['videos', 'weights', 'raw predictions', 'credentials', 'caches',
                                  'Git history', 'unselected outputs', 'screenshots not explicitly selected'],
             'privacy': 'Room archives contain private geometry. Local review only.'}
    (dest / 'package_index.json').write_text(json.dumps(index, indent=2), encoding='utf-8')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target-mb', type=float, default=20)
    parser.add_argument('--results', type=Path, help='Optional alternate results folder containing room_01 and room_02')
    parser.add_argument('--experiments', type=Path, help='Optional completed calibration experiment matrix folder')
    parser.add_argument('--screenshots', type=Path, help='Optional local verify_studio screenshot directory')
    args = parser.parse_args()
    if not 0 < args.target_mb <= 1000:
        parser.error('Target must be between 0 and 1000 MB')
    print(package(limit=int(args.target_mb * 1_000_000), results=args.results, experiments=args.experiments, screenshots=args.screenshots))
