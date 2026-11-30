import pytest

from visa_ir import freeze
from visa_ir.config import PASSAGES

pytestmark = pytest.mark.skipif(not (freeze.FROZEN.exists() and PASSAGES.exists()),
                                reason="no freeze record or passages")


def test_checkout_matches_freeze_record():
    assert freeze.check() == []
    rec = freeze.load()
    assert rec["n_passages"] == len(PASSAGES.read_text().splitlines())
