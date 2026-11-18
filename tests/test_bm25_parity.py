import pytest

from visa_ir.index.inverted import INDEX_PATH
from visa_ir.index.lucene import LUCENE_DIR

pytestmark = pytest.mark.skipif(not (INDEX_PATH.exists() and LUCENE_DIR.exists()),
                                reason="indexes not built (run `make index`)")


def test_bm25_ranking_parity_with_lucene():
    from visa_ir.eval.parity import eval_queries, parity
    result = parity(eval_queries(20))
    assert result["overlap@10"] >= 0.8, result
