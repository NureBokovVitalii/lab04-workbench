import pytest

from eval.sus import sus_score


def test_sus_extremes_and_known_value():
    assert sus_score([5, 1] * 5) == 100.0
    assert sus_score([1, 5] * 5) == 0.0
    assert sus_score([4, 2] * 5) == 75.0          # контрольне питання МВ: 4, 2, 4, 2, ...


def test_sus_validation():
    with pytest.raises(ValueError):
        sus_score([3] * 9)
