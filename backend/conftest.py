"""pytest 根级引导：把 backend/ 放进 sys.path。

这样无论用 ``pytest`` 还是 ``python -m pytest`` 从任意目录收集
``tests/test_*.py``，题目点名的三只裸名主件
（same_guest_gate / idem_key_table / live_job_col）都可直接导入，
``app.*`` 包也一致可导入。
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
