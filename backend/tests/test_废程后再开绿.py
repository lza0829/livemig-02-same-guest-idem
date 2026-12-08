# -*- coding: utf-8 -*-
"""验收 2 · test_废程后再开绿.py

管「废后重开」：同一客机的未废迁程被废之后，再开必须转绿（新程、新证、
幂迁世代 +1），同时把旧证在同一写窗作废；客机档回到闲态但未废标记仍只一盏。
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


@pytest.fixture
def 库(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setenv("数据目录", str(d))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    初始化库()
    return d


def _纳机甲():
    from app import service

    assert service.纳入客机()["ok"] is True


def test_废程后再开转绿_旧证同窗作废_世代加一(库):
    _纳机甲()
    r1 = gate.同机开迁("机甲", 请求键="废后重开-同键")
    assert r1["ok"] is True
    p1, c1, g1 = r1["程号"], r1["证号"], r1["幂迁世代"]
    assert (p1, c1, g1) == ("程001", "证-0001", 1)

    废 = gate.废迁程(机号="机甲")
    assert 废["ok"] is True, 废
    assert 废["程号"] == p1
    assert 废["作废证号"] == [c1]
    assert 废["下一缕幂迁世代"] == 2

    con = connect()
    try:
        旧程 = con.execute("SELECT 态 FROM 迁程条 WHERE 程号=?", (p1,)).fetchone()
        assert 旧程["态"] == "废"
        旧证 = key_tab.取证(con, c1)
        assert 旧证["态"] == key_tab.态_作废
        客 = con.execute("SELECT 态, 未废 FROM 客机档 WHERE 机号='机甲'").fetchone()
        assert 客["态"] == "闲" and 客["未废"] == 1
        assert con.execute("SELECT COUNT(*) c FROM 客机档 WHERE 机号='机甲'").fetchone()["c"] == 1
    finally:
        con.close()

    # 同一个请求键（操作员废完直接重点）也必须放行：旧键对应的证已作废
    r2 = gate.同机开迁("机甲", 请求键="废后重开-同键")
    assert r2["ok"] is True, r2
    assert r2["程号"] != p1 and r2["程号"] == "程002"
    assert r2["证号"] != c1 and r2["证号"] == "证-0002"
    assert r2["幂迁世代"] == g1 + 1 == 2

    con = connect()
    try:
        assert job_col.活程数(con, "机甲") == 1
        新证 = key_tab.取证(con, r2["证号"])
        assert 新证["态"] == key_tab.态_有效 and 新证["程号"] == r2["程号"]
        assert key_tab.取证(con, c1)["态"] == key_tab.态_作废
        # 导出栏带走两代
        栏 = key_tab.导出证栏(con, "机甲")
        assert [(r["程号"], r["幂迁世代"], r["证号"]) for r in 栏] == [
            ("程001", 1, "证-0001"),
            ("程002", 2, "证-0002"),
        ]
        snap = job_col.同刻机态(con, "机甲")
        assert snap["活程数"] == 1 and snap["未废标记"] == 1 and snap["对得上"] is True
    finally:
        con.close()


def test_按程号废程_再开用新请求键也绿(库):
    _纳机甲()
    r1 = gate.同机开迁("机甲", 请求键="第一笔")
    废 = gate.废迁程(程号=r1["程号"])
    assert 废["ok"] is True
    r2 = gate.同机开迁("机甲", 请求键="第二笔新键")
    assert r2["ok"] is True, r2
    assert r2["幂迁世代"] == 2
    assert r2["程号"] == "程002"


def test_无活程可废时失败闭(库):
    _纳机甲()  # 机甲在档但一直闲，没有迁程
    out = gate.废迁程(机号="机甲")
    assert out["ok"] is False
    assert "无未废活程可废" in out["err"]
    con = connect()
    try:
        assert con.execute("SELECT COUNT(*) c FROM 迁程条").fetchone()["c"] == 0
        assert con.execute("SELECT COUNT(*) c FROM 幂迁证").fetchone()["c"] == 0
    finally:
        con.close()


def test_废程后再开_HTTP接口转绿且旧证作废可查(库):
    from fastapi.testclient import TestClient
    from app.main import app

    _纳机甲()
    c = TestClient(app)
    key = "http-废后重开"
    r1 = c.post("/api/开迁程", json={"机号": "机甲", "请求键": key}).json()
    assert r1["ok"] is True

    f = c.post("/api/废程", json={"机号": "机甲"})
    assert f.status_code == 200 and f.json()["ok"] is True
    assert f.json()["作废证号"] == [r1["证号"]]

    r2 = c.post("/api/开迁程", json={"机号": "机甲", "请求键": key}).json()
    assert r2["ok"] is True, r2
    assert r2["幂迁世代"] == 2 and r2["证号"] != r1["证号"]

    证栏 = c.get("/api/幂迁证", params={"机号": "机甲"}).json()["证栏"]
    assert [r["幂迁世代"] for r in 证栏] == [1, 2]
    assert all(set(r.keys()) == {"机号", "程号", "幂迁世代", "证号"} for r in 证栏)

    ov = c.get("/api/总览").json()
    机甲活 = [j for j in ov["迁程"] if j["机号"] == "机甲" and j["态"] not in ("成", "废")]
    assert len(机甲活) == 1 and 机甲活[0]["程号"] == r2["程号"]
