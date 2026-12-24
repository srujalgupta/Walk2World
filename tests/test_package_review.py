import zipfile
from tools.package_review import write_parts


def test_review_parts_are_independent_and_preserve_large_files(tmp_path):
    members = [('src/a.py', b'a'*8), ('src/b.py', b'b'*8), ('room.glb', b'c'*21)]
    records = write_parts(tmp_path, 'Test', members, 10)
    assert len(records) == 3
    assert records[-1]['oversized_members'] == ['room.glb']
    recovered = []
    for record in records:
        with zipfile.ZipFile(tmp_path / record['filename']) as archive:
            assert archive.testzip() is None
            recovered.extend((name, archive.read(name)) for name in archive.namelist())
    assert recovered == members


def test_json_personal_paths_are_redacted_after_decoding():
    import json
    from tools.package_review import sanitize_report
    # Construct a synthetic personal path without embedding a real user's data.
    path = "C:" + chr(92) + "Users" + chr(92) + "Example" + chr(92) + "private.mp4"
    output = sanitize_report(json.dumps({"path": path, "nested": [path], "count": 3}), is_json=True)
    assert "Example" not in output and "private.mp4" not in output
    assert json.loads(output)["count"] == 3
    assert "Example" not in sanitize_report("See " + path)
