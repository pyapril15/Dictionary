"""Metaclasses shared across backend services and Qt widgets."""

from abc import ABCMeta
from threading import Lock
from typing import Dict

from PySide6.QtCore import QObject


class SingletonMeta(ABCMeta):
    """Thread-safe Singleton metaclass compatible with ABC."""

    __instances: Dict[type, object] = {}
    __lock: Lock = Lock()

    def __call__(cls, *args, **kwargs) -> object:
        with cls.__lock:
            if cls not in cls.__instances:
                instance = super().__call__(*args, **kwargs)
                cls.__instances[cls] = instance
        return cls.__instances[cls]

    @classmethod
    def reset_instance(mcs, target_class: type) -> None:
        """Remove a cached singleton instance (intended for isolated tests)."""
        with mcs.__lock:
            mcs.__instances.pop(target_class, None)

    @classmethod
    def get_cached_instances(mcs) -> Dict[type, object]:
        """Return a shallow copy of cached singleton instances."""
        with mcs.__lock:
            return dict(mcs.__instances)


class MetaQObjectABC(type(QObject), ABCMeta):
    """Resolve metaclass conflicts between PySide6 QObject and Python ABC."""
