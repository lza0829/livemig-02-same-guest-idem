# -*- coding: utf-8 -*-
"""验收 1 · test_二次开迁必须红.py

管「第二次开迁」：同一客机未废前，连点两次开迁，第二次必须整拒，
错码 ``同机双活``、前缀 ``幂迁``，并回指第一张程号与幂迁证号。

覆盖：
- 入口闸 same_guest_gate / 同键表 idem_key_table / 活程列 live_job_col 三只齐备且同一实现；
- 同键 = 机号拼请求键；邻机另打请求键改不动本机这张证；
- 读证导出列恰好是 机号、程号、幂迁世代、证号；
- HTTP 接口层与无请求键（前端按钮连点）路径同样整拒。
"""
from __future__ import annotations

import sys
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

# 题目点名的三只裸名主件必须可导入（backend/ 下有同名 re-export 桩）
import same_guest_gate as gate_shim  # noqa: E402
import idem_key_table as key_shim  # noqa: E402
import live_job_col as col_shim  # noqa: E402


@pytest.fixture
def 库(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setenv("数据目录", str(d))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    初始化库()
    return d


def test_三只主件文件齐备且裸名是同一实现():
    # 磁盘上三只点名文件缺一不可
    assert (BACKEND / "same_guest_gate.py").is_file()
    assert (BACKEND / "idem_key_table.py").is_file()
    assert (BACKEND / "live_job_col.py").is_file()
    特性目录 = BACKEND / "app" / "modules" / "同机幂等开迁"
    assert (特性目录 / "same_guest_gate.py").is_file()
    assert (特性目录 / "idem_key_table.py").is_file()
    assert (特性目录 / "live_job_col.py").is_file()
    # 裸名桩与规范实现是同一函数对象，不是两份皮
    assert gate_shim.同机开迁 is gate.同机开迁
    assert key_shim.拼键 is key_tab.拼键
    assert col_shim.活程列 is job_col.活程列


def test_先开一次同机再开必须整拒_错码同机双活(库):
    from app import service

    assert service.纳入客机()["ok"] is True

    r1 = gate.同机开迁("机甲", 请求键="双击同键-001")
    assert r1["ok"] is True, r1
    assert r1["程号"] and r1["证号"] and r1["幂迁世代"] == 1

    r2 = gate.同机开迁("机甲", 请求键="双击同键-001")
    assert r2["ok"] is False
    assert r2.get("拒绝") is True
    assert r2["错码"] == "同机双活"
    assert r2["前缀"] == "幂迁"
    assert r2["code"] == "幂迁-同机双活"
    assert "幂迁" in r2["err"] and "同机双活" in r2["err"]
    # 整拒必须回指既有程与既有证，而不是新开一笔
    assert r2["既有程号"] == r1["程号"]
    assert r2["证号"] == r1["证号"]

    con = connect()
    try:
        assert job_col.活程数(con, "机甲") == 1
        有效证 = key_tab.列证(con, "机甲", key_tab.态_有效)
        assert len(有效证) == 1
        assert 有效证[0]["程号"] == r1["程号"]
    finally:
        con.close()


def test_无请求键的前端连点第二次也红(库):
    from app import service

    service.纳入客机()
    r1 = service.开迁程("机甲")  # 前端「开迁程」按钮不带请求键
    assert r1["ok"] is True, r1
    r2 = service.开迁程("机甲")  # 值班连点第二次
    assert r2["ok"] is False
    assert r2["错码"] == "同机双活"
    assert r2["既有程号"] == r1["程号"]


def test_同键表拿机号拼请求键_邻机改不动本机这张证(库):
    assert key_tab.拼键("机甲", "K") == "机甲||K"
    assert key_tab.拼键("机乙", "K") == "机乙||K"
    assert key_tab.拼键("机甲", "K") != key_tab.拼键("机乙", "K")

    from app import service

    service.纳入客机()  # 预置客机含 机甲、机乙

    r甲 = gate.同机开迁("机甲", 请求键="SHARED-REQUEST-KEY")
    assert r甲["ok"] is True
    # 邻机另打同一个请求键串：拼键含机号，是另一张证、另一条活程
    r乙 = gate.同机开迁("机乙", 请求键="SHARED-REQUEST-KEY")
    assert r乙["ok"] is True, r乙
    # 证号是证表全局流水（机甲已占 证-0001）；幂迁世代按机号各自从 1 起
    assert r乙["机号"] == "机乙" and r乙["证号"] == "证-0002"
    assert r乙["幂迁世代"] == 1

    con = connect()
    try:
        # 本机这张证纹丝不动
        甲证 = key_tab.按键取有效证(con, "机甲", "SHARED-REQUEST-KEY")
        assert 甲证 is not None
        assert 甲证["证号"] == r甲["证号"] == "证-0001"
        assert 甲证["程号"] == r甲["程号"]
        # 用邻机键或邻机机号都检索不到本机证
        assert key_tab.按键取有效证(con, "机乙", "SHARED-REQUEST-KEY")["证号"] == "证-0002"
        assert key_tab.按键取有效证(con, "机甲", "机乙的别的键") is None
        assert job_col.活程数(con, "机甲") == 1
        assert job_col.活程数(con, "机乙") == 1
    finally:
        con.close()


def test_读证导出列恰为机号程号幂迁世代证号(库):
    from app import service

    service.纳入客机()
    r1 = gate.同机开迁("机甲", 请求键="读证键")
    con = connect()
    try:
        栏 = key_tab.导出证栏(con, "机甲")
        assert len(栏) == 1
        assert set(栏[0].keys()) == {"机号", "程号", "幂迁世代", "证号"}
        assert 栏[0] == {
            "机号": "机甲",
            "程号": r1["程号"],
            "幂迁世代": 1,
            "证号": r1["证号"],
        }
    finally:
        con.close()

    # HTTP 导出接口同列
    from fastapi.testclient import TestClient
    from app.main import app

    c = TestClient(app)
    resp = c.get("/api/幂迁证")
    assert resp.status_code == 200
    body = resp.json()
    assert body["导出列"] == ["机号", "程号", "幂迁世代", "证号"]
    assert body["证栏"][0]["证号"] == r1["证号"]


def test_接口层第二次开迁返回同机双活(库):
    from fastapi.testclient import TestClient
    from app.main import app
    from app import service

    service.纳入客机()
    c = TestClient(app)
    body = {"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙", "请求键": "http-双击"}
    r1 = c.post("/api/开迁程", json=body)
    assert r1.status_code == 200
    j1 = r1.json()
    assert j1["ok"] is True and j1["证号"]

    r2 = c.post("/api/开迁程", json=body)
    assert r2.status_code == 200
    j2 = r2.json()
    assert j2["ok"] is False
    assert j2["错码"] == "同机双活"
    assert j2["code"] == "幂迁-同机双活"
    assert j2["既有程号"] == j1["程号"]

    ov = c.get("/api/总览").json()
    assert len([j for j in ov["迁程"] if j["机号"] == "机甲" and j["态"] not in ("成", "废")]) == 1
