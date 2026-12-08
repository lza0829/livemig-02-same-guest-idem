#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/幂迁证半写灌.py —— 幂迁证「半写」事故注入与恢复演练。

完整走题目钉死的操作顺序：

  先开一次 → 同机再开应红 → 读证（机号/程号/幂迁世代/证号）
  → 灌半写（子进程把第二笔证写到半行、未提交第二笔程时被 SIGKILL）
  → 核验活程数退回一张、半截残行在 → 清掉半截
  → 废程后再开转绿（旧证同窗作废、幂迁世代 +1）
  → 撕证再开仍红（活程列回绑）→ 带走幂迁世代、打印导出四列
  → 另起一库注入「杀后仍挂第二张活程」最坏残态，核验页差帘红估与未废标记。

退出码：0 全部核验通过；1 有断言失败；2 脚本自身异常。

用法：
    python3 scripts/幂迁证半写灌.py
    python3 -I scripts/幂迁证半写灌.py
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.seed import 初始化库  # noqa: E402
from app.db import connect  # noqa: E402
from app import service  # noqa: E402
import same_guest_gate as gate  # noqa: E402
import idem_key_table as key_tab  # noqa: E402
import live_job_col as job_col  # noqa: E402
from app.modules.同机幂等开迁.same_guest_bags import same_guest_ok, 播种袋  # noqa: E402

半写工标记 = "--半写工"


def 打印证栏(title: str, con=None) -> list[dict]:
    own = con is None
    if own:
        con = connect()
    try:
        栏 = key_tab.导出证栏(con)
    finally:
        if own:
            con.close()
    print(f"  {title}（导出列：机号 | 程号 | 幂迁世代 | 证号）")
    for r in 栏:
        print(f"    {r['机号']:<4} | {r['程号']:<7} | 第{r['幂迁世代']}代 | {r['证号']}")
    return 栏


def 半写工人() -> None:
    """子进程角色：把第二笔幂迁证的半行落盘（证栏空、半写态），

    随后第二笔迁程只写了一半（事务未提交）就被自己 SIGKILL。
    父进程通过继承的 ``数据目录`` 环境变量指向同一个临时库。
    """
    初始化库()
    con = connect()
    con.execute("PRAGMA busy_timeout=10000")
    # 半行证：与第一笔同一个请求键（连点的第二笔），证号留空、态=半写、未绑程
    key_tab.灌半写残行(
        con,
        机号=same_guest_ok["机号"],
        请求键=same_guest_ok["请求键"],
        幂迁世代=int(same_guest_ok["幂迁世代"]) + 1,
    )
    con.commit()  # 半行已经落盘，模拟崩溃前刷出的半截证

    # 第二笔开程写到一半：起了事务、插了程行，但绝不 commit
    n = con.execute("SELECT COUNT(*) AS c FROM 迁程条").fetchone()["c"]
    con.execute(
        "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) "
        "VALUES (?,?,?,?,1,'预拷')",
        (f"程{int(n) + 1:03d}", same_guest_ok["机号"], "宿甲", "宿乙"),
    )
    sys.stdout.flush()
    sys.stderr.flush()
    os.kill(os.getpid(), signal.SIGKILL)  # 写到半行，进程被杀


def 主流程() -> int:
    失败: list[str] = []

    def 核验(name: str, ok: bool, 详情: str = "") -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" —— {详情}" if 详情 else ""))
        if not ok:
            失败.append(f"{name}：{详情}")

    print("=" * 72)
    print("幂迁证半写灌 · 半截清掉 / 撕证再开 / 废后重开 全顺序演练")
    print("=" * 72)

    # ---------- 阶段 A：题目操作顺序主库 ----------
    主库 = Path(tempfile.mkdtemp(prefix="livemig-半写-主-"))
    os.environ["数据目录"] = str(主库)
    os.environ["预置目录"] = str(ROOT / "fixtures")
    初始化库()
    纳 = service.纳入客机()
    核验("纳入预置客机（机甲+机乙）", 纳.get("ok") and 纳.get("纳入") == 2, str(纳))

    键 = same_guest_ok["请求键"]
    机 = same_guest_ok["机号"]

    # 1) 先开一次
    r1 = gate.同机开迁(机, 请求键=键)
    核验("第一步 先开一次转绿", r1.get("ok") is True, str({k: r1.get(k) for k in ("程号", "证号", "幂迁世代")}))
    p1, c1, g1 = r1.get("程号"), r1.get("证号"), r1.get("幂迁世代")

    # 2) 同机再开应红
    r2 = gate.同机开迁(机, 请求键=键)
    核验(
        "第二步 同机再开整拒（幂迁·同机双活）",
        (not r2.get("ok")) and r2.get("错码") == "同机双活" and r2.get("前缀") == "幂迁"
        and r2.get("既有程号") == p1 and r2.get("证号") == c1,
        r2.get("err", ""),
    )

    # 3) 读证
    print("  第三步 读证：")
    栏 = 打印证栏("当前幂迁证")
    核验("读证四列齐备且指向首程", len(栏) == 1 and 栏[0]["机号"] == 机
         and 栏[0]["程号"] == p1 and 栏[0]["幂迁世代"] == g1 and 栏[0]["证号"] == c1,
         str(栏))

    # 4) 造半写：真子进程 + 真 SIGKILL
    脚本 = Path(__file__).resolve()
    proc = subprocess.Popen(
        [sys.executable, str(脚本), 半写工标记],
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _out, err = proc.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        核验("半写子进程在 30s 内被杀", False, "超时")
        err = b""
    killed = proc.returncode == -int(signal.SIGKILL) or proc.returncode == 9
    核验("第四步 半写子进程写到半行被 SIGKILL", killed, f"returncode={proc.returncode}")
    if not killed and err:
        print("    子进程 stderr:", err.decode("utf-8", "replace")[-500:])

    # 5) 杀后核验：活程数退回一张、半写残行在、没有第二张活程
    con = connect()
    try:
        活数 = job_col.活程数(con, 机)
        程总数 = con.execute("SELECT COUNT(*) AS c FROM 迁程条 WHERE 机号=?", (机,)).fetchone()["c"]
        残 = key_tab.半截残行(con)
        半证 = con.execute("SELECT 证号,态 FROM 幂迁证 WHERE 态=? OR TRIM(证号)=''",
                           (key_tab.态_半写,)).fetchall()
    finally:
        con.close()
    核验("杀后活程数退回一张（禁止假双活）", 活数 == 1, f"活程数={活数}")
    核验("杀后迁程条仍只有首程一张", 程总数 == 1, f"程行数={程总数}")
    核验("半截证残行已留下（证栏空/半写态）",
         len(残) == 1 and 残[0]["态"] == "半写" and str(残[0]["证号"]).strip() == "",
         f"残行={[(r['证号'], r['态']) for r in 残]}；半写查询={[dict(x) for x in 半证]}")

    # 6) 清掉半截
    清 = gate.恢复清场()
    核验("第五步 半截清掉", 清.get("ok") and 清.get("清掉证号") == [""], str(清.get("清掉证号")))
    con = connect()
    try:
        残后 = key_tab.半截残行(con)
        正证在 = key_tab.取证(con, c1)
        活数2 = job_col.活程数(con, 机)
    finally:
        con.close()
    核验("清后无残行、正证完好、活程仍一张",
         残后 == [] and 正证在 is not None and 正证在["态"] == "有效" and 活数2 == 1)

    # 7) 废后再开转绿，旧证同窗作废
    f = gate.废迁程(机号=机)
    核验("第六步 废程成功且旧证同窗作废",
         f.get("ok") and f.get("程号") == p1 and f.get("作废证号") == [c1], str(f))
    r3 = gate.同机开迁(机, 请求键=键)
    核验("第六步 废后再开转绿（新程新证、世代+1）",
         r3.get("ok") is True and r3.get("程号") != p1 and r3.get("证号") != c1
         and r3.get("幂迁世代") == g1 + 1 == 2,
         str({k: r3.get(k) for k in ("ok", "程号", "证号", "幂迁世代", "err")}))
    p2, c2, g2 = r3.get("程号"), r3.get("证号"), r3.get("幂迁世代")

    # 8) 撕证再开仍红
    t = gate.撕幂迁证(机号=机)
    核验("第七步 撕掉新证留撕残", t.get("ok") and t.get("撕证号") == c2, str(t))
    r4 = gate.同机开迁(机, 请求键=键)
    核验("第七步 撕证再开仍红（活程列回绑）",
         (not r4.get("ok")) and r4.get("错码") == "同机双活"
         and "活程列" in str(r4.get("依据")) and r4.get("既有程号") == p2,
         r4.get("err", ""))
    con = connect()
    try:
        终活 = job_col.活程数(con, 机)
        终程数 = con.execute("SELECT COUNT(*) AS c FROM 迁程条 WHERE 机号=?", (机,)).fetchone()["c"]
        终栏 = key_tab.导出证栏(con)
        最大世代 = max(int(r["幂迁世代"]) for r in 终栏)
    finally:
        con.close()
    核验("终态活程仍只有一张", 终活 == 1 and 终程数 == 2, f"活={终活} 程行={终程数}")
    print("  第八步 带走幂迁世代，终态证栏：")
    for r in 终栏:
        print(f"    {r['机号']:<4} | {r['程号']:<7} | 第{r['幂迁世代']}代 | {r['证号']}")
    核验("带走幂迁世代=2（旧证作废、新证撕残均留痕）", 最大世代 == 2 and g2 == 2,
         f"最大世代={最大世代}")

    # ---------- 阶段 B：最坏残态 → 页差帘红估 ----------
    红库 = Path(tempfile.mkdtemp(prefix="livemig-半写-红估-"))
    os.environ["数据目录"] = str(红库)
    初始化库()
    con = connect()
    try:
        播 = 播种袋(con, same_guest_ok)  # 机甲 + 程001 + 有效证
        # 人为制造「杀进程后第二张活程仍挂着」的整笔错
        con.execute(
            "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) "
            "VALUES ('程002','机甲','宿甲','宿乙',1,'预拷')"
        )
        con.commit()
        rep = job_col.巡检并画红估(con)
        项 = next(x for x in rep["巡检"] if x["机号"] == "机甲")
        红行 = con.execute(
            "SELECT * FROM 页差帘 WHERE 红估=1 ORDER BY 帘号 DESC LIMIT 1"
        ).fetchone()
        客机行数 = con.execute("SELECT COUNT(*) AS c FROM 客机档 WHERE 机号='机甲'").fetchone()["c"]
        未废 = con.execute("SELECT 未废 FROM 客机档 WHERE 机号='机甲'").fetchone()["未废"]
    finally:
        con.close()
    核验("最坏残态巡检判红估（双活=2）", 项["红估"] is True and 项["活程数"] == 2)
    核验("页差帘红估行出现且机号/字节估不拧花",
         红行 is not None and 红行["机号"] == "机甲"
         and int(红行["估字节"]) == 4096 * 4096 and str(红行["估字节"]).isdigit(),
         f"红行={dict(红行) if 红行 else None}")
    核验("客机档未废标记仍只一盏（一机一行）", 客机行数 == 1 and 未废 == 1,
         f"客机行数={客机行数} 未废={未废}")

    print("-" * 72)
    if 失败:
        print(f"[FAIL] 幂迁证半写灌演练未通过：{len(失败)} 处")
        for x in 失败:
            print("  -", x)
        return 1
    print("[PASS] 幂迁证半写灌：半写可清、杀后无假双活、废后重开转绿且旧证作废、")
    print("       撕证再开仍红、世代带走；双活残态页差帘红估必现、未废标记不多灯。")
    return 0


if __name__ == "__main__":
    if 半写工标记 in sys.argv:
        半写工人()
        sys.exit(0)
    try:
        sys.exit(主流程())
    except Exception:
        traceback.print_exc()
        print("[FAIL] 脚本异常退出")
        sys.exit(2)
