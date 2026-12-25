"""Persist test process results separately from assertion totals and console output."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from src.artifact_io import atomic_json

ROOT = Path(__file__).resolve().parents[1]


def run_suite(root=ROOT, python_only=False):
    out = root / 'outputs'
    out.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='test_suite_', dir=out))
    commands = [('python', [sys.executable, '-m', 'pytest', '-q', '-rs', '--tb=short', '-p', 'no:cacheprovider'])]
    if not python_only:
        commands.append(('javascript', ['node', '--test', 'tests/test_studio.mjs', 'tests/test_studio_editor.mjs']))
        if all((root/'outputs'/room/'scene_manifest.json').exists() for room in ('phase0','room_02')):
            commands.append(('saved_exports', [sys.executable, '-m', 'scripts.verify_manifest_exports', '--strict-resources']))
    report = {'started_utc':datetime.now(timezone.utc).isoformat(), 'status':'running', 'checks':[]}
    receipt = folder/'receipt.json'
    atomic_json(receipt, report)
    for name, command in commands:
        row = {'name':name, 'status':'running', 'exit_code':None, 'log':name+'.log'}
        report['checks'].append(row)
        atomic_json(receipt, report)
        start=time.perf_counter()
        try:
            with (folder/row['log']).open('wb') as stream:
                result=subprocess.run(command,cwd=root,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT)
            row.update(exit_code=result.returncode,status='passed' if result.returncode==0 else 'failed')
        except OSError as exc:
            row.update(status='launch_failed',error_type=type(exc).__name__)
        except BaseException:
            row['status']='interrupted'
            report['status']='interrupted'
            raise
        finally:
            row['seconds']=round(time.perf_counter()-start,3)
            atomic_json(receipt, report)
        print(name, row['status'], 'exit', row['exit_code'], flush=True)
    report['status']='passed' if all(r['status']=='passed' for r in report['checks']) else 'failed'
    report['completed_utc']=datetime.now(timezone.utc).isoformat()
    atomic_json(receipt,report)
    print(receipt,flush=True)
    return receipt, report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-only',action='store_true')
    args=parser.parse_args()
    _,report=run_suite(python_only=args.python_only)
    raise SystemExit(0 if report['status']=='passed' else 1)


if __name__=='__main__':
    main()
