from metrics import average, growth, growth_series


def test_average_of_values() -> None:
    assert average([2, 4, 6]) == 4.0


def test_average_of_empty_sequence_is_zero() -> None:
    assert average([]) == 0.0


def test_growth_between_values() -> None:
    assert growth(10, 15) == 0.5


def test_growth_series() -> None:
    assert growth_series([10, 15]) == [0.5]


def test_growth_with_zero_baseline() -> None:
    assert growth(0, 10) == 0.0
