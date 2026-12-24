"""Synthetic cache failures; no network or model weights."""
import errno
import hashlib
from pathlib import Path

import pytest

from src import model_cache as cache


@pytest.fixture
def cached(tmp_path, monkeypatch):
    data = b'verified model' * 400
    digest = hashlib.sha256(data).hexdigest()
    monkeypatch.setitem(cache.FILES, 'dino', {'model.safetensors': digest})
    base = tmp_path / cache.FOLDERS['dino']
    repo = base / 'models--test--model'
    first = repo / 'blobs' / digest
    later = repo / 'snapshots' / cache.REVISIONS['dino'] / 'model.safetensors'
    first.parent.mkdir(parents=True)
    later.parent.mkdir(parents=True)
    dest = tmp_path / 'local'
    def run():
        return cache.cached_files(tmp_path, 'dino', 'test/model', cache.REVISIONS['dino'], dest)
    return data, first, later, dest, run


def test_wrong_first_candidate_then_valid_and_repeat(cached):
    data, first, later, dest, run = cached
    first.write_bytes(b'bad' * 2000)
    later.write_bytes(data)
    run()
    target = dest / 'model.safetensors'
    stamp = target.stat().st_mtime_ns
    first.unlink()
    later.unlink()
    run()
    assert target.read_bytes() == data
    assert target.stat().st_mtime_ns == stamp
    assert not list(dest.glob('*.partial'))


def test_truncated_destination_repaired(cached):
    data, first, _, dest, run = cached
    dest.mkdir()
    target = dest / 'model.safetensors'
    target.write_bytes(b'truncated')
    first.write_bytes(data)
    run()
    assert target.read_bytes() == data


def test_all_corrupt_preserves_existing_until_retry(cached):
    data, first, later, dest, run = cached
    dest.mkdir()
    target = dest / 'model.safetensors'
    target.write_bytes(b'old incomplete')
    first.write_bytes(b'bad' * 2000)
    later.write_bytes(b'also bad')
    with pytest.raises(ValueError, match='pinned'):
        run()
    assert target.read_bytes() == b'old incomplete'
    assert not list(dest.glob('*.partial'))
    later.write_bytes(data)
    run()
    assert target.read_bytes() == data


@pytest.mark.parametrize('failure', [KeyboardInterrupt, lambda: OSError(errno.ENOSPC, 'disk full')])
def test_failed_copy_cleans_temp_and_retries(cached, monkeypatch, failure):
    data, first, _, dest, run = cached
    first.write_bytes(data)
    original = cache._stream_digest
    def fail(reader, expected, writer=None):
        writer.write(b'partial')
        raise failure()
    with monkeypatch.context() as patch:
        patch.setattr(cache, '_stream_digest', fail)
        with pytest.raises((KeyboardInterrupt, OSError)):
            run()
    assert not list(dest.iterdir())
    assert cache._stream_digest is original
    run()
    assert (dest / 'model.safetensors').read_bytes() == data


def test_replace_failure_preserves_target(cached, monkeypatch):
    data, first, _, dest, run = cached
    first.write_bytes(data)
    dest.mkdir()
    target = dest / 'model.safetensors'
    target.write_bytes(b'old')
    def fail(*args):
        raise PermissionError('locked')
    with monkeypatch.context() as patch:
        patch.setattr(cache.os, 'replace', fail)
        with pytest.raises(PermissionError):
            run()
    assert target.read_bytes() == b'old'
    assert not list(dest.glob('*.partial'))
    run()
    assert target.read_bytes() == data
