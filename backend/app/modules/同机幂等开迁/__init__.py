"""同机幂等开迁 · livemig 02 主件包。

三只缺一不可：

- ``same_guest_gate``：入口闸，守「同机未废前第二次开迁整拒」；
- ``idem_key_table``：同键表，机号拼请求键检索幂迁证；
- ``live_job_col``：活程列，回绑既有程 + 同刻机态 + 双活红估。

验收袋 ``same_guest_bags`` 提供 ``same_guest_ok`` / ``same_guest_torn``。
历史空桩说明保留：本模块曾是邻题扩展空桩，本题已按契约落实现。
"""
from __future__ import annotations

from . import idem_key_table, live_job_col, same_guest_gate
from .idem_key_table import (
    前缀,
    错码_同机双活,
    导出证栏,
    拼键,
    清半截证,
    按键取有效证,
    写证,
)
from .live_job_col import (
    同刻机态,
    双活巡检,
    巡检并画红估,
    活程列,
    活程数,
    回绑既有程,
    画红估帘,
)
from .same_guest_gate import (
    恢复清场,
    废迁程,
    撕幂迁证,
    同机开迁,
)
from .same_guest_bags import same_guest_ok, same_guest_torn, 播种袋

__all__ = [
    "idem_key_table",
    "live_job_col",
    "same_guest_gate",
    "same_guest_bags",
    "same_guest_ok",
    "same_guest_torn",
    "播种袋",
    "同机开迁",
    "废迁程",
    "撕幂迁证",
    "恢复清场",
    "拼键",
    "写证",
    "按键取有效证",
    "导出证栏",
    "清半截证",
    "活程列",
    "活程数",
    "回绑既有程",
    "同刻机态",
    "双活巡检",
    "巡检并画红估",
    "画红估帘",
    "错码_同机双活",
    "前缀",
]
