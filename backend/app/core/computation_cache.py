"""Bounded, thread-safe, short-lived computation cache."""

from collections import OrderedDict
from functools import wraps
from threading import RLock
from time import monotonic
from copy import deepcopy


def ttl_cache(seconds=60, maxsize=64):
    def decorate(fn):
        cache = OrderedDict()
        lock = RLock()
        stats = {"hits": 0, "misses": 0}

        @wraps(fn)
        def wrapped(*args, **kwargs):
            key = repr((args, sorted(kwargs.items())))

            with lock:
                now = monotonic()
                if key in cache:
                    expires, value = cache[key]
                    if expires > now:
                        cache.move_to_end(key)
                        stats["hits"] += 1
                        return deepcopy(value)
                    del cache[key]

                stats["misses"] += 1

            value = fn(*args, **kwargs)

            with lock:
                cache[key] = (
                    monotonic() + seconds,
                    deepcopy(value)
                )
                cache.move_to_end(key)

                while len(cache) > maxsize:
                    cache.popitem(last=False)

            return value

        def clear():
            with lock:
                cache.clear()
                stats.update(hits=0, misses=0)

        def info():
            with lock:
                return {**stats, "size": len(cache)}

        wrapped.cache_clear = clear
        wrapped.cache_info = info

        return wrapped

    return decorate
