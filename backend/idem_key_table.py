"""裸名入口 · idem_key_table.py（同键表）。

规范实现位于 ``app/modules/同机幂等开迁/idem_key_table.py``；
本文件只做 re-export，保证 ``import idem_key_table`` 在
``backend/`` 于 sys.path 时拿到同一份实现（函数对象同一）。
"""
from app.modules.同机幂等开迁.idem_key_table import *  # noqa: F401,F403
from app.modules.同机幂等开迁 import idem_key_table as _impl  # noqa: F401

__all__ = getattr(_impl, "__all__", None) or [
    "前缀",
    "错码_同机双活",
    "键分隔",
    "态_有效",
    "态_作废",
    "态_半写",
    "态_写中",
    "态_撕残",
    "拼键",
    "拆键",
    "ensure_table",
    "新证号",
    "下一代",
    "写证",
    "取证",
    "按键取有效证",
    "取程的有效证",
    "列证",
    "导出证栏",
    "作废随程",
    "撕证留残",
    "灌半写残行",
    "半截残行",
    "清半截证",
]
