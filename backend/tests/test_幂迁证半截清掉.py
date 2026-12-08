# -*- coding: utf-8 -*-
"""验收 3 · test_幂迁证半截清掉.py

管「半截清掉」：第二笔幂迁证写到半行进程被杀后，残行（证栏空/半写态）
必须能被识别并清掉；活程数退回一张，禁止假双活；清掉后正证仍在、
同机再开依旧红。

另钉死末段巡检契约：若杀进程后迁程条上仍挂着第二张活程（最坏残态），
页差帘必须画出红估，字节估按机号页估干净折算（不与机号拧花），
客机档未废标记仍是一盏（一机一行，不多亮）。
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
from app.modules.同机幂等开迁.same_guest_bags import same_guest_ok, 播种袋  # noqa: E402


@pytest.fixture
def 库(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setenv("数据目录", str(d))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    初始化库()
    return d


def test_半写残行识别并清掉_活程退回一张(库):
    con = connect()
    try:
        播 = 播种袋(con, same_guest_ok)
        assert job_col.活程数(con, "机甲") == 1
        正证号 = 播["证"]["证号"]

        # 第二笔写到半行：证栏空、态=半写、未绑程
        key_tab.灌半写残行(con, 机号="机甲", 请求键="第二笔半写", 幂迁世代=2)
        con.commit()

        残 = key_tab.半截残行(con)
        assert len(残) == 1
        assert 残[0]["态"] == key_tab.态_半写
        assert (残[0]["证号"] is None) or (str(残[0]["证号"]).strip() == "")

        # 进程被杀后：活程数必须退回一张，没有假双活
        assert job_col.活程数(con, "机甲") == 1

        清掉 = key_tab.清半截证(con)
        con.commit()
        assert len(清掉) == 1
        assert key_tab.半截残行(con) == []
        # 正证与正程完好
        assert key_tab.取证(con, 正证号)["态"] == key_tab.态_有效
        assert job_col.活程数(con, "机甲") == 1
    finally:
        con.close()

    # 清掉半截后，用袋里的请求键再开仍是红（正证 + 活程双闸）
    r = gate.同机开迁("机甲", 请求键=same_guest_ok["请求键"])
    assert r["ok"] is False
    assert r["错码"] == "同机双活"
    assert r["既有程号"] == "程001"


def test_半写残行与正证同键也不顶掉有效证(库):
    con = connect()
    try:
        播种袋(con, same_guest_ok)
        # 半写残行复用袋里同一个键（模拟同一笔双击的崩溃残料）
        key_tab.灌半写残行(
            con, 机号="机甲", 请求键=same_guest_ok["请求键"], 幂迁世代=1
        )
        con.commit()
        有效 = key_tab.按键取有效证(con, "机甲", same_guest_ok["请求键"])
        assert 有效 is not None and 有效["证号"] == "证-0001"
        assert len(key_tab.半截残行(con)) == 1
        key_tab.清半截证(con)
        con.commit()
        assert key_tab.按键取有效证(con, "机甲", same_guest_ok["请求键"])["证号"] == "证-0001"
    finally:
        con.close()


def test_恢复清场入口清掉半截(库):
    con = connect()
    try:
        播种袋(con, same_guest_ok)
        key_tab.灌半写残行(con, 机号="机甲", 请求键="崩溃第二笔")
        con.commit()
    finally:
        con.close()

    out = gate.恢复清场()
    assert out["ok"] is True
    assert out["清掉证号"] == [""]  # 证栏空的半行

    con = connect()
    try:
        assert key_tab.半截残行(con) == []
        assert job_col.活程数(con, "机甲") == 1
    finally:
        con.close()


def test_无客机时开迁失败闭_不留证不留程(库):
    r = gate.同机开迁("幽灵机", 请求键="x")
    assert r["ok"] is False
    assert r["错码"] == "无此客机"
    con = connect()
    try:
        assert con.execute("SELECT COUNT(*) c FROM 幂迁证").fetchone()["c"] == 0
        assert con.execute("SELECT COUNT(*) c FROM 迁程条").fetchone()["c"] == 0
        assert con.execute("SELECT COUNT(*) c FROM 预拷流水").fetchone()["c"] == 0
    finally:
        con.close()


def test_杀进程后仍挂第二张活程_页差帘红估出现且机号不拧花_标记不多灯(库):
    from app import service

    con = connect()
    try:
        播种袋(con, same_guest_ok)  # 程001 + 有效证证-0001 + 4096 页
        # 最坏残态：杀掉灌写进程后，迁程条上仍挂着第二张活程（假双活）
        con.execute(
            "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) "
            "VALUES ('程002','机甲','宿甲','宿乙',1,'预拷')"
        )
        con.commit()
        assert job_col.活程数(con, "机甲") == 2

        报告 = job_col.巡检并画红估(con)
        项 = [x for x in 报告["巡检"] if x["机号"] == "机甲"][0]
        assert 项["双活"] is True and 项["红估"] is True and 项["活程数"] == 2
        assert 项["估字节"] == 4096 * 4096  # 页估 × 4096，干净整数

        红行 = con.execute(
            "SELECT * FROM 页差帘 WHERE 红估=1 ORDER BY 帘号 DESC LIMIT 1"
        ).fetchone()
        assert 红行 is not None
        assert 红行["机号"] == "机甲"          # 机号单列，不混进字节估
        assert int(红行["估字节"]) == 4096 * 4096
        assert int(红行["源页账"]) == 4096
        assert int(红行["差数"]) == 1          # 多出的一张活程
        # 字节估是纯数字，绝不能把机号拼进去拧花
        assert str(红行["估字节"]).isdigit()
        assert "机甲" not in str(红行["估字节"])

        # 客机档只有一行、未废标记一盏，不能自己多亮一盏
        assert con.execute(
            "SELECT COUNT(*) c FROM 客机档 WHERE 机号='机甲'"
        ).fetchone()["c"] == 1
        assert con.execute(
            "SELECT 未废 FROM 客机档 WHERE 机号='机甲'"
        ).fetchone()["未废"] == 1
    finally:
        con.close()

    # 总览层同样能看到红估与巡检红判
    ov = service.总览()
    红帘 = [r for r in ov["页差"] if r.get("红估") == 1]
    assert len(红帘) >= 1
    assert any(x["机号"] == "机甲" and x["红估"] for x in ov["双活巡检"])
    核 = ov["迁成核"]
    assert 核["机态同刻"]["机号"] == "机甲"
    assert 核["机态同刻"]["活程数"] == 2 and 核["机态同刻"]["双活"] is True
