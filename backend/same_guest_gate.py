"""裸名入口 · same_guest_gate.py（同机幂等开迁入口闸）。

规范实现位于 ``app/modules/同机幂等开迁/same_guest_gate.py``；
本文件只做 re-export，保证 ``import same_guest_gate`` 拿到同一份实现。
"""
from app.modules.同机幂等开迁.same_guest_gate import *  # noqa: F401,F403
from app.modules.同机幂等开迁 import same_guest_gate as _impl  # noqa: F401

__all__ = getattr(_impl, "__all__", None) or [
    "错码_同机双活",
    "前缀",
    "默认请求键",
    "红拒",
    "同机开迁",
    "废迁程",
    "撕幂迁证",
    "恢复清场",
]
