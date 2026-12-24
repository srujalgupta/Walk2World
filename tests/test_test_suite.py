import json
from types import SimpleNamespace
import pytest
from tools import test_suite


def test_abnormal_exit_is_failure_and_other_checks_continue(tmp_path, monkeypatch):
    calls=[]
    def fake(command, **kwargs):
        calls.append(command)
        kwargs['stdout'].write(b'999 passed\n')
        return SimpleNamespace(returncode=1 if len(calls)==1 else 0)
    monkeypatch.setattr(test_suite.subprocess,'run',fake)
    path,report=test_suite.run_suite(tmp_path)
    assert report['status']=='failed'
    assert [c['exit_code'] for c in report['checks']]==[1,0]
    assert json.loads(path.read_text())==report


def test_interrupt_receipt_does_not_claim_success(tmp_path,monkeypatch):
    def interrupt(*a,**kw):raise KeyboardInterrupt
    monkeypatch.setattr(test_suite.subprocess,'run',interrupt)
    with pytest.raises(KeyboardInterrupt):test_suite.run_suite(tmp_path,python_only=True)
    receipt=json.loads(next((tmp_path/'outputs').glob('test_suite_*/receipt.json')).read_text())
    assert receipt['status']=='interrupted'
    assert receipt['checks'][0]['exit_code'] is None
