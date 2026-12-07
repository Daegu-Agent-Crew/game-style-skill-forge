import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def synthetic_dir(tmp_path_factory):
    """Six procedural 1280x720 frames, generated offline."""
    from collector import synthetic

    out = tmp_path_factory.mktemp("synthetic-frames")
    synthetic.generate(count=6, outdir=out)
    return out


@pytest.fixture(scope="session")
def analysis(synthetic_dir):
    from extractor.analyze import analyze
    from extractor.docs import build_docs

    paths = sorted(synthetic_dir.glob("*.png"))
    result = analyze(paths, "Test Game", "test-game")
    result["docs"] = build_docs(result)
    return result
