# -*- coding: utf-8 -*-
"""验收 4 · test_撕幂迁证再开红.py

管「撕证再开」：幂迁证被撕（留撕证残或物理删除）后，同机未废活程还在，
再开必须仍是红——由活程列回绑既有程拦死，不依赖证栏。

并发交错：撕证与再开用真线程同时对撞，尘埃落定后两张活程不能同时留下，
所有再开请求都必须拿到 ``同机双活`` 整拒。
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
ROOT = BACKEND.parent

from app.db import connect  # noqa: E402
from app.seed import 初始化库  # noqa: E402
from app.modules.同机幂等开迁 import same_guest_gate as gate  # noqa: E402
from app.modules.同机幂等开迁 import idem_key_table as key_tab  # noqa: E402
from app.modules.同机幂等开迁 import live_job_col as job_col  # noqa: E402
from app.modules.同机幂等开迁.same_guest_bags import (  # noqa: E402
    same_guest_ok,
    same_guest_torn,
    播种袋,
)


@pytest.fixture
def 库(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setenv("数据目录", str(d))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    初始化库()
    return d


def test_same_guest_torn袋_撕证残在_再开仍红由活程列回绑(库):
    con = connect()
    try:
        播 = 播种袋(con, same_guest_torn)
        assert 播["证"]["态"] == key_tab.态_撕残
        assert key_tab.按键取有效证(con, "机甲", same_guest_torn["请求键"]) is None
    finally:
        con.close()

    r = gate.同机开迁("机甲", 请求键=same_guest_torn["请求键"])
    assert r["ok"] is False
    assert r["错码"] == "同机双活"
    assert "活程列" in r["依据"]
    assert r["既有程号"] == 播["程号"]

    con = connect()
    try:
        assert job_col.活程数(con, "机甲") == 1
        assert con.execute(
            "SELECT COUNT(*) c FROM 迁程条 WHERE 机号='机甲'"
        ).fetchone()["c"] == 1
        assert con.execute(
            "SELECT COUNT(*) c FROM 幂迁证 WHERE 机号='机甲' AND 态='有效'"
        ).fetchone()["c"] == 0
        # 撕证残仍在，四列可翻阅
        栏 = key_tab.导出证栏(con, "机甲")
        assert 栏[0]["证号"] == same_guest_torn["残证号"]
    finally:
        con.close()


def test_撕有效证留残后再开仍红(库):
    con = connect()
    try:
        播 = 播种袋(con, same_guest_ok)
        程号, 证号 = 播["程号"], 播["证"]["证号"]
    finally:
        con.close()

    t = gate.撕幂迁证(机号="机甲")
    assert t["ok"] is True, t
    assert t["撕证号"] == 证号

    con = connect()
    try:
        assert key_tab.取证(con, 证号)["态"] == key_tab.态_撕残
        assert key_tab.按键取有效证(con, "机甲", same_guest_ok["请求键"]) is None
        assert job_col.活程数(con, "机甲") == 1
    finally:
        con.close()

    r = gate.同机开迁("机甲", 请求键=same_guest_ok["请求键"])
    assert r["ok"] is False
    assert r["错码"] == "同机双活"
    assert r["既有程号"] == 程号
    assert "活程列" in r["依据"]

    con = connect()
    try:
        assert con.execute(
            "SELECT COUNT(*) c FROM 迁程条 WHERE 机号='机甲'"
        ).fetchone()["c"] == 1
    finally:
        con.close()


def test_物理删掉幂迁证后再开仍红(库):
    con = connect()
    try:
        播 = 播种袋(con, same_guest_ok)
        con.execute("DELETE FROM 幂迁证")
        con.commit()
        assert key_tab.列证(con) == []
    finally:
        con.close()

    r = gate.同机开迁("机甲", 请求键="证都没了的键")
    assert r["ok"] is False
    assert r["错码"] == "同机双活"
    assert r["既有程号"] == 播["程号"]

    con = connect()
    try:
        assert job_col.活程数(con, "机甲") == 1
        assert con.execute(
            "SELECT COUNT(*) c FROM 迁程条 WHERE 机号='机甲'"
        ).fetchone()["c"] == 1
        assert job_col.双活巡检(con)[0]["红估"] is False
    finally:
        con.close()


def test_撕证与再开真线程交错_仍红且无双活(库):
    con = connect()
    try:
        播种袋(con, same_guest_ok)  # 一张未废活程 + 一张有效证
    finally:
        con.close()

    结果: list[dict] = []
    锁 = threading.Lock()
    屏障 = threading.Barrier(6)  # 1 个撕证线程 + 5 个再开线程

    def 撕证工人():
        屏障.wait()
        # 撕第一次生效；交错中重复撕返回无有效证，不影响判定
        gate.撕幂迁证(机号="机甲")

    def 再开工人(i: int):
        屏障.wait()
        r = gate.同机开迁("机甲", 请求键=f"交错再开键-{i}")
        with 锁:
            结果.append(r)

    线程 = [threading.Thread(target=撕证工人, name="撕证")]
    线程 += [threading.Thread(target=再开工人, args=(i,), name=f"再开{i}") for i in range(5)]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join(timeout=30)
    assert all(not t.is_alive() for t in 线程), "线程对撞超时"

    assert len(结果) == 5
    assert all(r["ok"] is False for r in 结果), 结果
    assert all(r.get("错码") == "同机双活" for r in 结果), 结果

    con = connect()
    try:
        程数 = con.execute(
            "SELECT COUNT(*) c FROM 迁程条 WHERE 机号='机甲'"
        ).fetchone()["c"]
        活数 = job_col.活程数(con, "机甲")
        有效证数 = con.execute(
            "SELECT COUNT(*) c FROM 幂迁证 WHERE 机号='机甲' AND 态='有效'"
        ).fetchone()["c"]
        assert 程数 == 1 and 活数 == 1 and 有效证数 == 0
        巡 = [x for x in job_col.双活巡检(con) if x["机号"] == "机甲"][0]
        assert 巡["双活"] is False and 巡["红估"] is False
    finally:
        con.close()


def test_撕残之后废程再开可绿_世代续上(库):
    # torn 袋：活程在、证已撕残。先废程（无有效证可作废），再开应转绿。
    con = connect()
    try:
        播 = 播种袋(con, same_guest_torn)
    finally:
        con.close()

    f = gate.废迁程(程号=播["程号"])
    assert f["ok"] is True
    assert f["作废证号"] == []

    r = gate.同机开迁("机甲", 请求键=same_guest_torn["请求键"])
    assert r["ok"] is True, r
    assert r["幂迁世代"] == 2
    assert r["程号"] == "程002"
    con = connect()
    try:
        assert job_col.活程数(con, "机甲") == 1
        assert key_tab.按键取有效证(con, "机甲", same_guest_torn["请求键"])["证号"] == r["证号"]
    finally:
        con.close()
