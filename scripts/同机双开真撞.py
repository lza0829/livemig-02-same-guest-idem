#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/同机双开真撞.py —— 同机双开「真撞」演练。

值班连点两次开迁的真实并发复现：用**真双线程 + Barrier 齐发**，
对同一架「机甲」、同一个请求键同时打进入口闸
``same_guest_gate.同机开迁``，连跑若干轮。

每轮钉死四条：
1. 两个调用恰好一个 ``ok=True``（开成一张程）、一个整拒；
2. 整拒响应 ``错码 == 同机双活``、``前缀 == 幂迁``，且回指开成的程号/证号；
3. 撞完活程列里该机恰好 **1** 张活程、同键有效证恰好 **1** 张
   （两张活程不能同时留下）；
4. 邻机「机乙」拿同一个请求键另开只动自己的证，机甲这张证改不动。

退出码：0 全部通过；1 出现假双活/断言失败；2 脚本自身异常。

用法：
    python3 scripts/同机双开真撞.py            # 默认 6 轮
    真撞轮数=20 python3 scripts/同机双开真撞.py
    python3 -I scripts/同机双开真撞.py         # 隔离模式也可（路径由脚本自举）
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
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

轮数 = max(1, int(os.environ.get("真撞轮数", "6")))


def 打印证栏(title: str) -> None:
    con = connect()
    try:
        栏 = key_tab.导出证栏(con)
    finally:
        con.close()
    print(f"  {title}（导出列：机号 | 程号 | 幂迁世代 | 证号）")
    for r in 栏:
        print(f"    {r['机号']:<4} | {r['程号']:<7} | 第{r['幂迁世代']}代 | {r['证号']}")


def 跑一轮(轮次: int) -> tuple[list[dict], Path, str]:
    d = Path(tempfile.mkdtemp(prefix=f"livemig-真撞-{轮次:02d}-"))
    os.environ["数据目录"] = str(d)
    os.environ["预置目录"] = str(ROOT / "fixtures")
    初始化库()
    纳 = service.纳入客机()
    assert 纳.get("ok") and 纳.get("纳入") == 2, f"纳入客机失败：{纳}"

    键 = f"真撞同键-轮{轮次:02d}"
    结果: list[dict] = []
    锁 = threading.Lock()
    齐发 = threading.Barrier(2)

    def 撞(序号: int) -> None:
        齐发.wait()  # 两个线程在同一刻冲进入口
        r = gate.同机开迁("机甲", 请求键=键)
        with 锁:
            结果.append(r)

    线程 = [threading.Thread(target=撞, args=(i,), name=f"双开-轮{轮次}-{i}") for i in range(2)]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join(timeout=30)
    assert all(not t.is_alive() for t in 线程), f"第 {轮次} 轮对撞线程超时"

    assert len(结果) == 2, f"第 {轮次} 轮应有两个结果，实得 {len(结果)}"
    绿 = [r for r in 结果 if r.get("ok")]
    红 = [r for r in 结果 if not r.get("ok")]
    assert len(绿) == 1, f"第 {轮次} 轮绿笔数={len(绿)}（必须恰好 1）：{结果}"
    assert len(红) == 1, f"第 {轮次} 轮红笔数={len(红)}（必须恰好 1）：{结果}"
    g, r = 绿[0], 红[0]
    assert r.get("错码") == "同机双活", f"红笔错码应为同机双活：{r}"
    assert r.get("前缀") == "幂迁", f"红笔前缀应为幂迁：{r}"
    assert g["程号"] and g["证号"] and g["幂迁世代"] == 1
    assert r.get("既有程号") == g["程号"], f"红笔未回指开成的程 {g['程号']}：{r}"
    assert r.get("证号") == g["证号"], f"红笔未回指开成的证 {g['证号']}：{r}"

    con = connect()
    try:
        活数 = job_col.活程数(con, "机甲")
        程总数 = con.execute(
            "SELECT COUNT(*) AS c FROM 迁程条 WHERE 机号='机甲'"
        ).fetchone()["c"]
        有效证数 = con.execute(
            "SELECT COUNT(*) AS c FROM 幂迁证 WHERE 机号='机甲' AND 态='有效'"
        ).fetchone()["c"]
        键证 = key_tab.按键取有效证(con, "机甲", 键)
        snap = job_col.同刻机态(con, "机甲")
    finally:
        con.close()
    assert 活数 == 1, f"第 {轮次} 轮撞后活程数={活数}，出现假双活！"
    assert 程总数 == 1, f"第 {轮次} 轮机甲迁程条行数={程总数}，应只有一张"
    assert 有效证数 == 1, f"第 {轮次} 轮有效证数={有效证数}"
    assert 键证 is not None and 键证["证号"] == g["证号"]
    assert snap["活程数"] == 1 and snap["未废标记"] == 1 and snap["对得上"]
    return 结果, d, 键


def main() -> int:
    print("=" * 72)
    print("同机双开真撞 · livemig 02 same-guest-idem")
    print(f"真双线程 Barrier 齐发 × {轮数} 轮；机号=机甲；同请求键每轮一新")
    print("=" * 72)

    失败: list[str] = []
    末轮键 = ""
    for i in range(1, 轮数 + 1):
        try:
            结果, _d, 键 = 跑一轮(i)
            末轮键 = 键
            g = next(r for r in 结果 if r.get("ok"))
            r = next(r for r in 结果 if not r.get("ok"))
            print(
                f"[PASS] 轮 {i:02d}：绿={g['程号']}/{g['证号']}（第{g['幂迁世代']}代）"
                f" 红={r['错码']}（回指 {r['既有程号']}） 撞后活程=1"
            )
        except Exception as e:  # 单轮失败记录后继续，便于看到全部撞点
            失败.append(f"轮 {i:02d}：{e}")
            print(f"[FAIL] 轮 {i:02d}：{e}")

    # 邻机隔离：在最后一轮的库里，机乙用同一个请求键另开
    if not 失败 and 末轮键:
        try:
            r乙 = gate.同机开迁("机乙", 请求键=末轮键)
            assert r乙.get("ok"), f"邻机机乙应能另开：{r乙}"
            con = connect()
            try:
                甲证 = key_tab.按键取有效证(con, "机甲", 末轮键)
                乙证 = key_tab.按键取有效证(con, "机乙", 末轮键)
                甲活 = job_col.活程数(con, "机甲")
            finally:
                con.close()
            assert 甲证 is not None and 甲证["机号"] == "机甲"
            assert 乙证 is not None and 乙证["机号"] == "机乙" and 乙证["证号"] != 甲证["证号"]
            assert 甲活 == 1
            print(
                f"[PASS] 邻机隔离：机乙另打请求键开成 {r乙['程号']}/{r乙['证号']}；"
                f"机甲本机证 {甲证['证号']} 未被改动，机甲活程仍=1"
            )
            打印证栏("末轮库证栏")
        except Exception as e:
            失败.append(f"邻机隔离：{e}")
            print(f"[FAIL] 邻机隔离：{e}")

    print("-" * 72)
    if 失败:
        print(f"[FAIL] 同机双开真撞未通过：{len(失败)} 处问题")
        for x in 失败:
            print("  -", x)
        return 1
    print(f"[PASS] 同机双开真撞：{轮数} 轮真双线程对撞全部一绿一红，"
          f"两张活程从未同时留下；撕证/无证路径另由 pytest 验收覆盖。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        print("[FAIL] 脚本异常退出")
        sys.exit(2)
