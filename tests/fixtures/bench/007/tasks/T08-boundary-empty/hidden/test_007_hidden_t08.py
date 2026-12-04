import pytest

from metrics import average, growth, growth_series


def test_average_of_negative_values() -> None:
    assert average([-2, -4, -6]) == -4.0


def test_growth_from_zero_baseline_is_zero() -> None:
    assert growth(0, 5) == 0.0


def test_growth_rejects_negative_baseline() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        growth(-2, 4)


def test_growth_series_skips_zero_baseline() -> None:
    assert growth_series([0, 10, 20]) == [0.0, 1.0]


def test_growth_series_with_one_value_is_empty() -> None:
    assert growth_series([10]) == []
