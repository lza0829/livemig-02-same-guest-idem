"""idem_key_table · 幂迁同键表（幂迁证台账）。

三只主件之一，专管「同键」：

- ``拼键(机号, 请求键)``：拿机号拼请求键生成同键检索键，邻机即使请求键相同也改不到本机证；
- 幂迁证的写入、按键检索、随程作废、撕证留残；
- 验收导出列固定为 ``机号、程号、幂迁世代、证号``（见 :func:`导出证栏`）；
- 半截证（半写态 / 证栏空 / 键空）的识别与清掉。

正确开迁路径里，证与迁程在同一个 ``BEGIN IMMEDIATE`` 写窗提交；
本模块只提供台账原语，事务边界由 ``same_guest_gate`` 把守。
"""
from __future__ import annotations

import sqlite3
from typing import Any

from app.db import rows

#: 错误前缀（题目钉死：错码同机双活，前缀幂迁）
前缀 = "幂迁"
#: 错码
错码_同机双活 = "同机双活"

# 幂迁证状态
态_有效 = "有效"
态_作废 = "作废"
态_半写 = "半写"
态_写中 = "写中"
态_撕残 = "撕残"

#: 机号与请求键的拼键分隔符（不会出现在机号/请求键料名里）
键分隔 = "||"


def 拼键(机号: str, 请求键: str) -> str:
    """机号拼请求键 → 同键表检索键。

    例：``拼键("机甲", "REQ-1") == "机甲||REQ-1"``。
    机号是键的一部分，所以 ``机乙`` 拿同一个请求键也检索不到 ``机甲`` 的证。
    """
    return f"{str(机号).strip()}{键分隔}{str(请求键).strip()}"


def 拆键(键: str) -> tuple[str, str]:
    机号, _, 请求键 = str(键).partition(键分隔)
    return 机号, 请求键


def ensure_table(con: sqlite3.Connection) -> None:
    """供脚本/独立库幂等建表（seed.初始化库 的 DDL 已含同结构）。"""
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS 幂迁证(
          证号 TEXT PRIMARY KEY,
          机号 TEXT NOT NULL,
          请求键 TEXT NOT NULL,
          键 TEXT NOT NULL,
          程号 TEXT,
          幂迁世代 INTEGER NOT NULL DEFAULT 1,
          态 TEXT NOT NULL DEFAULT '有效',
          备注 TEXT NOT NULL DEFAULT ''
        );
        CREATE UNIQUE INDEX IF NOT EXISTS 幂迁证_活键唯一
          ON 幂迁证(键) WHERE 态='有效';
        CREATE INDEX IF NOT EXISTS 幂迁证_机号世代
          ON 幂迁证(机号, 幂迁世代);
        """
    )


def 新证号(con: sqlite3.Connection) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 幂迁证").fetchone()["c"]
    return f"证-{int(n) + 1:04d}"


def 下一代(con: sqlite3.Connection, 机号: str) -> int:
    """该机号的幂迁世代单调递增：首次为 1，废程后重开拿到下一世代。"""
    r = con.execute(
        "SELECT COALESCE(MAX(幂迁世代), 0) AS g FROM 幂迁证 WHERE 机号=?",
        (机号,),
    ).fetchone()
    return int(r["g"]) + 1


def 写证(
    con: sqlite3.Connection,
    *,
    机号: str,
    请求键: str,
    程号: str,
    幂迁世代: int,
    证号: str | None = None,
    态: str = 态_有效,
    备注: str = "",
) -> dict[str, Any]:
    """写入一张幂迁证并回读整行。调用方负责事务提交。"""
    请求键 = str(请求键).strip()
    键 = 拼键(机号, 请求键)
    证号 = 证号 or 新证号(con)
    con.execute(
        "INSERT INTO 幂迁证(证号,机号,请求键,键,程号,幂迁世代,态,备注) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (证号, 机号, 请求键, 键, 程号, int(幂迁世代), 态, 备注),
    )
    return 取证(con, 证号)  # type: ignore[return-value]


def 取证(con: sqlite3.Connection, 证号: str) -> dict[str, Any] | None:
    rs = rows(con, "SELECT * FROM 幂迁证 WHERE 证号=?", (证号,))
    return rs[0] if rs else None


def 按键取有效证(con: sqlite3.Connection, 机号: str, 请求键: str) -> dict[str, Any] | None:
    """同键表检索：机号拼请求键，只认有效证（作废/撕残/半写都不算）。"""
    键 = 拼键(机号, 请求键)
    rs = rows(
        con,
        "SELECT * FROM 幂迁证 WHERE 键=? AND 态=? "
        "ORDER BY 幂迁世代 DESC, 证号 DESC LIMIT 1",
        (键, 态_有效),
    )
    return rs[0] if rs else None


def 取程的有效证(con: sqlite3.Connection, 程号: str) -> dict[str, Any] | None:
    rs = rows(
        con,
        "SELECT * FROM 幂迁证 WHERE 程号=? AND 态=? "
        "ORDER BY 幂迁世代 DESC LIMIT 1",
        (程号, 态_有效),
    )
    return rs[0] if rs else None


def 列证(con: sqlite3.Connection, 机号: str | None = None, 态: str | None = None) -> list[dict]:
    sql = "SELECT * FROM 幂迁证 WHERE 1=1"
    args: list[Any] = []
    if 机号 is not None:
        sql += " AND 机号=?"
        args.append(机号)
    if 态 is not None:
        sql += " AND 态=?"
        args.append(态)
    sql += " ORDER BY 机号, 幂迁世代, 证号"
    return rows(con, sql, args)


def 导出证栏(con: sqlite3.Connection, 机号: str | None = None) -> list[dict]:
    """验收导出列：机号、程号、幂迁世代、证号（键序固定，恰好四列）。"""
    return [
        {
            "机号": r["机号"],
            "程号": r["程号"] or "",
            "幂迁世代": int(r["幂迁世代"]),
            "证号": r["证号"],
        }
        for r in 列证(con, 机号=机号)
    ]


def 作废随程(con: sqlite3.Connection, 程号: str) -> list[str]:
    """废程同一写窗把该程名下的有效旧证全部作废，返回作废证号列表。"""
    旧 = rows(
        con,
        "SELECT 证号 FROM 幂迁证 WHERE 程号=? AND 态=?",
        (程号, 态_有效),
    )
    con.execute(
        "UPDATE 幂迁证 SET 态=? WHERE 程号=? AND 态=?",
        (态_作废, 程号, 态_有效),
    )
    return [r["证号"] for r in 旧]


def 撕证留残(con: sqlite3.Connection, 证号: str) -> dict[str, Any] | None:
    """撕证：有效证改为 ``撕残`` 痕（不再是有效幂等证，但四列仍可翻阅）。"""
    证 = 取证(con, 证号)
    if not 证:
        return None
    旧备注 = 证.get("备注") or ""
    con.execute(
        "UPDATE 幂迁证 SET 态=?, 备注=? WHERE 证号=?",
        (态_撕残, f"{旧备注}｜已撕".strip("｜"), 证号),
    )
    return 取证(con, 证号)


def 灌半写残行(
    con: sqlite3.Connection,
    *,
    机号: str,
    请求键: str,
    幂迁世代: int = 1,
    证号: str = "",
) -> dict[str, Any]:
    """注入「第二笔证写到半行进程被杀」留下的残行。

    残料特征：证栏（证号）空、态=半写、尚未绑定程号。
    正确开迁路径不会产生这种行（证与程同事务，要么全成要么全滚）；
    本函数专供 ``scripts/幂迁证半写灌.py`` 与 ``test_幂迁证半截清掉.py`` 造事故料。
    """
    键 = 拼键(机号, 请求键)
    con.execute(
        "INSERT INTO 幂迁证(证号,机号,请求键,键,程号,幂迁世代,态,备注) "
        "VALUES (?,?,?,?,NULL,?,?,'半行：第二笔写到一半进程被杀')",
        (证号, 机号, str(请求键).strip(), 键, int(幂迁世代), 态_半写),
    )
    return {"证号": 证号, "键": 键, "态": 态_半写}


def 半截残行(con: sqlite3.Connection) -> list[dict]:
    """识别半截证：半写/写中态，或证号/键为空的残行。"""
    return rows(
        con,
        """
        SELECT * FROM 幂迁证
        WHERE 态 IN (?, ?)
           OR 证号 IS NULL OR TRIM(证号) = ''
           OR 键 IS NULL OR TRIM(键) = ''
        ORDER BY 机号, 幂迁世代, 证号
        """,
        (态_半写, 态_写中),
    )


def 清半截证(con: sqlite3.Connection) -> list[dict]:
    """清掉半截证残行并返回被清行（不提交，事务由调用方/闸口统一收口）。"""
    残 = 半截残行(con)
    for r in 残:
        con.execute("DELETE FROM 幂迁证 WHERE 证号=?", (r["证号"],))
    return 残
