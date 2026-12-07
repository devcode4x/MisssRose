from pathlib import Path


def test_no_nested_sa_column_typo() -> None:
    migration = Path("migrations/versions/0006_remaining_modules.py").read_text()

    assert "sa.Column(sa.Column" not in migration
    assert 'sa.Column("created_at"' in migration


def test_every_migration_revision_has_down_revision() -> None:
    for path in Path("migrations/versions").glob("*.py"):
        text = path.read_text()
        assert "revision" in text, path
        assert "down_revision" in text, path
