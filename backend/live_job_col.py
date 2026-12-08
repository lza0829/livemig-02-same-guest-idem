"""裸名入口 · live_job_col.py（活程列）。

规范实现位于 ``app/modules/同机幂等开迁/live_job_col.py``；
本文件只做 re-export，保证 ``import live_job_col`` 拿到同一份实现。
"""
from app.modules.同机幂等开迁.live_job_col import *  # noqa: F401,F403
from app.modules.同机幂等开迁 import live_job_col as _impl  # noqa: F401

__all__ = getattr(_impl, "__all__", None) or [
    "活程排除态",
    "活程列",
    "活程数",
    "回绑既有程",
    "同刻机态",
    "双活巡检",
    "下一帘号",
    "画红估帘",
    "巡检并画红估",
]
