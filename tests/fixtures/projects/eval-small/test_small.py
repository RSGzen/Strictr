from mod_01 import add_01
from mod_02 import add_02
from mod_03 import add_03


def test_add_01() -> None:
    assert add_01(1, 2) == 3


def test_add_02() -> None:
    assert add_02(2, 3) == 5


def test_add_03() -> None:
    assert add_03(3, 4) == 7
