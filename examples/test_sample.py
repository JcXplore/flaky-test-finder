import random
import pytest


def test_stable():
    assert True


def test_flaky():
    assert random.random() > 0.3


@pytest.mark.parametrize("n", [1, 2])
def test_param(n):
    assert n == 1 or random.random() > 0.5


def test_always_broken():
    assert False


@pytest.mark.skip
def test_skipped():
    pass


@pytest.mark.xfail
def test_expected_fail():
    assert False


@pytest.fixture
def shaky_cleanup():
    yield
    assert random.random() > 0.3


def test_cleanup_flaky(shaky_cleanup):
    pass


class TestGroup:
    def test_in_class(self):
        assert random.random() > 0.3
