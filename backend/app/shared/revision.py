"""Пам'ять для важких розрахунків, чинна до першого запису в базу.

Екран кроку збирає факти з усіх модулів, це пів секунди роботи. Дані між двома відкриттями зазвичай ті самі,
тому результат тримаємо, доки ніхто нічого не записав. Рахуємо зміни в цьому процесі й, для SQLite, час зміни файлу:
так видно записи інших процесів, наприклад `app.walk`. З PostgreSQL кілька процесів одного застосунку побачать
чужий запис щонайбільше за десять хвилин, тому там він працює одним процесом.
"""
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from copy import deepcopy
from functools import wraps

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.shared.db import engine

KEPT = 200
FRESH = 600  # секунд: деякі факти залежать від часу, наприклад «історія пережила ніч»
_READS = ("SELECT", "PRAGMA", "WITH", "EXPLAIN")
_lock = threading.RLock()
_kept: OrderedDict = OrderedDict()
_writes = 0


def _bump() -> None:
    global _writes
    with _lock:
        _writes += 1


@event.listens_for(engine, "after_cursor_execute")
def _wrote(conn, cursor, statement, parameters, context, executemany):
    if not statement.lstrip().upper().startswith(_READS):
        conn.info["wrote"] = True
        _bump()


def _ended(conn):
    # запис видно іншим сесіям лише після commit, тому номер змінюється ще раз
    if conn.info.pop("wrote", False):
        _bump()


event.listen(engine, "commit", _ended)
event.listen(engine, "rollback", _ended)


def revision() -> tuple:
    if engine.url.get_backend_name() != "sqlite" or not engine.url.database or engine.url.database == ":memory:":
        return (_writes,)
    try:
        st = os.stat(engine.url.database)
    except OSError:
        return (_writes,)
    return _writes, st.st_mtime_ns, st.st_size


def until_written(fn: Callable) -> Callable:
    """Для функцій виду f(s, project_id, …), які лише читають і повертають звичайні словники та списки."""
    @wraps(fn)
    def wrapper(s: Session, *args, **kw):
        s.flush()  # незбережене в сесії теж зміна
        key = (fn.__module__, fn.__qualname__, args, tuple(sorted(kw.items())))
        with _lock:
            now = (revision(), int(time.time() // FRESH))
            if key in _kept and _kept[key][0] == now:
                _kept.move_to_end(key)
                return deepcopy(_kept[key][1])
            out = fn(s, *args, **kw)
            _kept[key] = (now, deepcopy(out))
            _kept.move_to_end(key)
            while len(_kept) > KEPT:
                _kept.popitem(last=False)
            return out
    return wrapper
