import json
import shutil

from collector.collect import collect, slugify


def test_slugify():
    assert slugify("The Legend of Zelda: Breath of the Wild") == "the-legend-of-zelda-breath-of-the-wild"
    assert slugify("젤다의 전설") == "game"  # non-latin falls back to a stable stub


def test_collect_from_input_dir(synthetic_dir, tmp_path):
    manifest = collect(
        "Test Game",
        slug="test-game",
        cache_dir=tmp_path,
        input_dir=synthetic_dir,
        max_frames=8,
        min_frames=5,
        allow_synthetic=False,
    )
    assert manifest["count"] == 6
    assert manifest["providers"] == ["local"]
    assert manifest["synthetic_fallback"] is False
    assert all((tmp_path / "test-game" / f["file"]).exists() for f in manifest["frames"])
    assert all(f["normalized"]["width"] == 1280 for f in manifest["frames"])
    saved = json.loads((tmp_path / "test-game" / "manifest.json").read_text())
    assert saved["count"] == 6


def test_collect_deduplicates(synthetic_dir, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    files = sorted(synthetic_dir.glob("*.png"))[:3]
    for i, path in enumerate(files):
        shutil.copy(path, src / f"frame-{i}.png")
    # exact duplicate under another name must be dropped
    shutil.copy(files[0], src / "duplicate.png")
    manifest = collect(
        "Test Game",
        slug="dupe",
        cache_dir=tmp_path / "cache",
        input_dir=src,
        max_frames=8,
        min_frames=1,
        allow_synthetic=False,
    )
    assert manifest["count"] == 3
    assert manifest["duplicates_removed"] >= 1


def test_collect_synthetic_fallback(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    manifest = collect(
        "Nothing Here",
        slug="fallback",
        cache_dir=tmp_path / "cache",
        input_dir=empty,
        max_frames=8,
        min_frames=5,
        allow_synthetic=True,
    )
    assert manifest["synthetic_fallback"] is True
    assert manifest["count"] >= 5


def test_manifest_records_provenance(synthetic_dir, tmp_path):
    manifest = collect(
        "Test Game",
        slug="prov",
        cache_dir=tmp_path / "cache",
        input_dir=synthetic_dir,
        allow_synthetic=False,
    )
    frame = manifest["frames"][0]
    for key in ("provider", "license", "original", "normalized", "quality", "source_url"):
        assert key in frame
    assert "never be committed" in manifest["usage_policy"]
