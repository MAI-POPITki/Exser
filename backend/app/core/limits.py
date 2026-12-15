from collections import OrderedDict
from threading import Lock
from time import monotonic

from fastapi import Request

from app.core.exceptions import AppException

_windows: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()
_lock = Lock()


def rate_limit(request: Request):
    if not request.client:
        return
    key = request.client.host, request.url.path
    with _lock:
        now = monotonic()
        start, count = _windows.pop(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        _windows[key] = start, count + 1
        if len(_windows) > 10000:
            _windows.popitem(last=False)
        if count >= 30:
            raise AppException("Слишком много запросов. Повторите через минуту.", "RATE_LIMIT", 429)
