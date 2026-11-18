import pytest

from visa_ir.text import normalize


@pytest.mark.parametrize("raw,expected", [
    ("F-1 student", "f1 student"), ("f-1 opt", "f1 opt"), ("H-1B cap gap", "h1b cap gap"),
    ("Form I-20", "Form i20"), ("I 20 signature", "i20 signature"), ("DS-2019", "ds2019"),
    ("I-765 and I-983", "i765 and i983"), ("8 C.F.R. 214.2(f)(10)(ii)(A)", "8cfr 214.2 f10iia"),
    ("(c)(3)(C) STEM", "c3c STEM"), ("I am 20 years old", "I am 20 years old"),
])
def test_identifier_normalization(raw, expected):
    assert normalize(raw) == expected
