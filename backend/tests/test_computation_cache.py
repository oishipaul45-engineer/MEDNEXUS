from app.core.computation_cache import ttl_cache
from time import sleep


def test_cache_hits():
    calls = []

    @ttl_cache(seconds=60, maxsize=2)
    def calculate(x):
        calls.append(x)
        return {"value": x}

    calculate(1)
    calculate(1)

    assert len(calls) == 1
    assert calculate.cache_info()["hits"] == 1


def test_cache_isolation():
    @ttl_cache()
    def calculate(x):
        return {"value": x}

    result = calculate(5)
    result["value"] = 999

    assert calculate(5)["value"] == 5


def test_cache_limit():
    @ttl_cache(maxsize=2)
    def calculate(x):
        return x

    for i in range(10):
        calculate(i)

    assert calculate.cache_info()["size"] == 2


def test_cache_expiration():
    calls = []

    @ttl_cache(seconds=0.01)
    def calculate(x):
        calls.append(x)
        return x

    calculate(1)
    sleep(0.03)
    calculate(1)

    assert len(calls) == 2
