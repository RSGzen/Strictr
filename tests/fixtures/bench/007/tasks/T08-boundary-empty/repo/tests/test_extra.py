from metrics import average, growth, growth_series


def test_average_single_value() -> None:
    assert average([7]) == 7.0


def test_average_negative_values() -> None:
    assert average([-2, -4]) == -3.0


def test_growth_decline() -> None:
    assert growth(10, 5) == -0.5


def test_growth_series_empty() -> None:
    assert growth_series([]) == []


def test_growth_series_decline() -> None:
    assert growth_series([10, 5]) == [-0.5]


def test_growth_series_single() -> None:
    assert growth_series([10]) == []


def test_average_all_zeros() -> None:
    assert average([0, 0]) == 0.0


def test_growth_series_three_values() -> None:
    assert growth_series([10, 15, 30]) == [0.5, 1.0]
