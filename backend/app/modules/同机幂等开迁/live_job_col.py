"""live_job_col · 活程列（迁程条中「未废未成」的活程）。

三只主件之一，专管「活程列」：

- 按机号读活程列、数活程、回绑既有程——幂迁证被撕/被半写清掉后，
  仍由这一列把第二次开迁整拒（撕证再开仍红）；
- ``同刻机态`` 用一条 SQL 同时读活程数列与客机档未废标记，保证同一时刻读到；
- ``双活巡检`` 发现同机 ≥2 张活程（或证栏空却有活程）即判红估，
  并由 :func:`巡检并画红估` 在页差帘画红估行：字节估按客机内存页估 ×4096
  干净折算，机号单列，绝不与字节估拧花。
"""
from __future__ import annotations

from typing import Any

from app.db import connect, rows

#: 活程态：预拷/追赶/切轨/认领都算活；成、废不算。
活程排除态 = ("成", "废")


def 活程列(con, 机号: str | None = None) -> list[dict]:
    """该机（或全表）所有未废未成的迁程，按程号排序。"""
    sql = "SELECT * FROM 迁程条 WHERE 态 NOT IN ('成','废')"
    args: list[Any] = []
    if 机号 is not None:
        sql += " AND 机号=?"
        args.append(机号)
    sql += " ORDER BY 程号"
    return rows(con, sql, args)


def 活程数(con, 机号: str) -> int:
    return int(
        con.execute(
            "SELECT COUNT(*) AS c FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废')",
            (机号,),
        ).fetchone()["c"]
    )


def 回绑既有程(con, 机号: str) -> dict[str, Any] | None:
    """活程列回绑：取该机最新一张未废活程，作为第二次开迁的回指对象。"""
    rs = rows(
        con,
        "SELECT * FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废') "
        "ORDER BY 程号 DESC LIMIT 1",
        (机号,),
    )
    return rs[0] if rs else None


def 同刻机态(con, 机号: str) -> dict[str, Any]:
    """同一条 SQL 同一快照读「活程数列 + 客机档未废标记」。

    题目要求迁成核时这两个量必须同一时刻读到，避免跨连接两次读造成的对不上。
    """
    r = con.execute(
        """
        SELECT g.机号 AS 机号,
               g.态 AS 客机态,
               COALESCE(g.未废, 1) AS 未废标记,
               (SELECT COUNT(*) FROM 迁程条 j
                 WHERE j.机号 = g.机号 AND j.态 NOT IN ('成','废')) AS 活程数
        FROM 客机档 g
        WHERE g.机号 = ?
        """,
        (机号,),
    ).fetchone()
    if not r:
        return {"机号": 机号, "在档": False, "活程数": 0, "未废标记": 0,
                "双活": False, "对得上": False}
    d = dict(r)
    d["在档"] = True
    d["双活"] = int(d["活程数"]) >= 2
    # 一台客机档只有一行、未废标记只有一盏；活程列至多一张才算程数与机态对得上。
    d["对得上"] = int(d["活程数"]) <= 1
    return d


def 双活巡检(con=None) -> list[dict[str, Any]]:
    """逐机核对活程数列 / 未废标记 / 证栏，输出红估判定与干净字节估。"""
    own = con is None
    if own:
        con = connect()
    try:
        客机 = rows(
            con,
            "SELECT 机号, 名文, 内存页估, 态, COALESCE(未废,1) AS 未废 "
            "FROM 客机档 ORDER BY 机号",
        )
        out: list[dict[str, Any]] = []
        for g in 客机:
            snap = 同刻机态(con, g["机号"])
            空证 = rows(
                con,
                "SELECT 证号 FROM 幂迁证 WHERE 机号=? "
                "AND (证号 IS NULL OR TRIM(证号) = '')",
                (g["机号"],),
            )
            证栏空 = len(空证) > 0
            # 双活，或「证栏空着却已双活」——整笔错，必须红估。
            红估 = bool(snap["双活"]) or (证栏空 and int(snap["活程数"]) >= 2)
            页 = int(g["内存页估"] or 0)
            out.append(
                {
                    "机号": g["机号"],
                    "名文": g["名文"],
                    "客机态": g["态"],
                    "未废标记": int(g["未废"]),
                    "活程数": int(snap["活程数"]),
                    "活程号": [j["程号"] for j in 活程列(con, g["机号"])],
                    "证栏空": 证栏空,
                    "双活": bool(snap["双活"]),
                    "整笔错": 红估,
                    "红估": 红估,
                    # 字节估只由页估折算，纯整数，绝不拼机号
                    "估字节": 页 * 4096,
                    "对得上": bool(snap["对得上"]),
                }
            )
        return out
    finally:
        if own:
            con.close()


def 下一帘号(con) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 页差帘").fetchone()["c"]
    return f"帘-{int(n) + 1:03d}"


def 画红估帘(con, 巡检项: dict[str, Any]) -> dict[str, Any] | None:
    """双活时在页差帘画一行红估；非红估项不画。"""
    if not 巡检项.get("红估"):
        return None
    活 = 活程列(con, 巡检项["机号"])
    if 活:
        程号 = 活[0]["程号"]
    elif 巡检项.get("活程号"):
        程号 = 巡检项["活程号"][0]
    else:
        程号 = ""
    帘号 = 下一帘号(con)
    估字节 = int(巡检项.get("估字节") or 0)
    源页账 = 估字节 // 4096
    # 差数记多出的活程数（双活 = 多一张），红估行自带机号与字节估两列，不拧花。
    差数 = max(0, int(巡检项.get("活程数", 1)) - 1)
    con.execute(
        "INSERT INTO 页差帘(帘号,程号,源页账,对端页账,差数,机号,红估,估字节) "
        "VALUES (?,?,?,?,?,?,1,?)",
        (帘号, 程号, 源页账, 源页账, 差数, 巡检项["机号"], 估字节),
    )
    return {"帘号": 帘号, "机号": 巡检项["机号"], "程号": 程号, "估字节": 估字节}


def 巡检并画红估(con=None, 提交: bool = True) -> dict[str, Any]:
    """巡检全部客机，对红估项落页差帘红行；返回巡检报告与红帘清单。"""
    own = con is None
    if own:
        con = connect()
    try:
        报告 = 双活巡检(con)
        红帘 = [
            帘 for x in 报告
            if (帘 := 画红估帘(con, x)) is not None
        ]
        if 提交:
            con.commit()
        return {"巡检": 报告, "红帘": 红帘}
    except Exception:
        if 提交:
            con.rollback()
        raise
    finally:
        if own:
            con.close()
