from core.backups import compare_snapshots, snapshot_checksum


def test_snapshot_checksum_is_canonical() -> None:
    first = {"roles": [{"id": "1", "name": "Sécurité"}], "channels": []}
    reordered = {"channels": [], "roles": [{"name": "Sécurité", "id": "1"}]}

    assert snapshot_checksum(first) == snapshot_checksum(reordered)


def test_snapshot_diff_reports_additions_deletions_and_changes() -> None:
    saved = {
        "roles": [{"id": "1", "name": "Agent"}],
        "channels": [{"id": "2", "name": "general"}],
    }
    current = {
        "roles": [{"id": "1", "name": "Responsable"}, {"id": "3", "name": "Nouveau"}],
        "channels": [],
    }

    differences = compare_snapshots(saved, current)

    assert differences["roles"] == ["added:3", "changed:1"]
    assert differences["channels"] == ["missing:2"]
