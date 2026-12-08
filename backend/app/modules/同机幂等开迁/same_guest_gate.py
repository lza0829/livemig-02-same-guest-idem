"""same_guest_gate · 同机幂等开迁入口闸（三只主件的总闸）。

守入口的判定顺序（同一张写窗、一次决策，绝不让「表拦一次、列又放行」）：

1. **活程列回绑**（:mod:`live_job_col`）：该机未废前已有活程 → 整拒，
   错码 ``同机双活``、前缀 ``幂迁``。撕证、证栏空、半写残都绕不过这一列。
2. **同键表拦二次**（:mod:`idem_key_table`）：机号拼请求键查到有效幂迁证
   → 回指既有证号/程号，整拒。
3. 两道都空 → 放行：在同一个 ``BEGIN IMMEDIATE`` 事务里写幂迁证、开迁程条、
   亮客机档未废标记、落首轮预拷流水，然后一次提交。证与第二笔写入同窗，
   任何异常整体回滚——失败闭，绝不留下假双活。

并发安全：SQLite 写锁 + ``BEGIN IMMEDIATE`` + 幂迁证活键部分唯一索引，
真双线程对撞时两张活程不能同时留下。
"""
from __future__ import annotations

import sqlite3
from typing import Any

from app.db import connect, rows
from app.modules.同机幂等开迁 import idem_key_table as key_tab
from app.modules.同机幂等开迁 import live_job_col as job_col

#: 题目钉死的错码与前缀
错码_同机双活 = key_tab.错码_同机双活  # "同机双活"
前缀 = key_tab.前缀  # "幂迁"

#: 调用方不带请求键时的稳定默认键（前端连点、旧调用方走这条）：
#: 同一客机的两次无键点击共用同一请求键，等价于同一次双击。
默认请求键 = "默认连点请求键"


def 红拒(
    机号: str,
    *,
    依据: str,
    既有程号: str | None = None,
    证: dict[str, Any] | None = None,
    请求键: str | None = None,
    详情: str = "",
) -> dict[str, Any]:
    """构造统一的「整拒」响应：ok=False + 错码同机双活 + 幂迁前缀。"""
    证号 = (证 or {}).get("证号")
    世代 = (证 or {}).get("幂迁世代")
    回指 = f"既有程 {既有程号}" if 既有程号 else "无回绑程"
    msg = (
        f"{前缀}·{错码_同机双活}：机号 {机号} 未废前已有活程"
        f"（{回指}，拦法={依据}），第二次开迁必须整拒"
    )
    if 详情:
        msg += f"；{详情}"
    return {
        "ok": False,
        "拒绝": True,
        "错码": 错码_同机双活,
        "code": f"{前缀}-{错码_同机双活}",
        "前缀": 前缀,
        "err": msg,
        "机号": 机号,
        "请求键": 请求键,
        "依据": 依据,  # 活程列回绑 / 同键表 / 同键唯一索引 / 写窗失败闭
        "既有程号": 既有程号,
        "证号": 证号,
        "幂迁世代": 世代,
    }


def _next_程号(con: sqlite3.Connection) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 迁程条").fetchone()["c"]
    # 与 app.service._next 的程号格式保持一致：程001、程002……
    return f"程{int(n) + 1:03d}"


def _next_流水号(con: sqlite3.Connection) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 预拷流水").fetchone()["c"]
    return f"流{int(n) + 1:03d}"


def 同机开迁(
    机号: str = "机甲",
    请求键: str | None = None,
    源宿: str = "宿甲",
    对端宿: str = "宿乙",
    *,
    con: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """同机幂等开迁唯一入口。

    成功返回 ``ok=True`` 与新程号/证号/幂迁世代；
    同机未废前的第二次（含同键双击、撕证后再开、并发对撞）返回
    ``ok=False`` 且 ``错码="同机双活"`` 的整拒响应。
    """
    own = con is None
    if own:
        con = connect()
        con.execute("PRAGMA busy_timeout=20000")
    请求键 = str(请求键 or 默认请求键).strip()
    try:
        con.execute("BEGIN IMMEDIATE")
        g = con.execute("SELECT * FROM 客机档 WHERE 机号=?", (机号,)).fetchone()
        if g is None:
            con.execute("ROLLBACK")
            return {"ok": False, "err": f"无此客机：{机号}", "错码": "无此客机", "机号": 机号}

        # 第一道闸：活程列回绑。只要该机还有未废活程，任何键/证状态都整拒。
        活 = job_col.回绑既有程(con, 机号)
        if 活 is not None:
            证 = key_tab.取程的有效证(con, 活["程号"])
            if 证 is None:
                证 = key_tab.按键取有效证(con, 机号, 请求键)
            con.execute("COMMIT")  # 本分支只读，释放写锁
            依据 = "同键表+活程列" if 证 is not None else "活程列回绑（证已撕/缺失）"
            return 红拒(
                机号, 依据=依据, 既有程号=活["程号"], 证=证, 请求键=请求键
            )

        # 第二道闸：活程列空，但同键表仍有有效证 → 证程脱节，失败闭，不放新程。
        证 = key_tab.按键取有效证(con, 机号, 请求键)
        if 证 is not None:
            con.execute("COMMIT")
            return 红拒(
                机号,
                依据="同键表",
                既有程号=证.get("程号"),
                证=证,
                请求键=请求键,
                详情="有效证未回绑到活程，证程脱节，按整笔错失败闭",
            )

        # 放行：证 + 程 + 机态未废标记 + 首轮预拷，同一写窗一次提交。
        世代 = key_tab.下一代(con, 机号)
        程号 = _next_程号(con)
        证 = key_tab.写证(
            con, 机号=机号, 请求键=请求键, 程号=程号, 幂迁世代=世代
        )
        页 = int(g["内存页估"] or 0)
        con.execute(
            "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) "
            "VALUES (?,?,?,?,1,'预拷')",
            (程号, 机号, 源宿, 对端宿),
        )
        con.execute("UPDATE 客机档 SET 态='迁中', 未废=1 WHERE 机号=?", (机号,))
        流水号 = _next_流水号(con)
        con.execute(
            "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估) VALUES (?,?,?,?,?)",
            (流水号, 程号, 1, 页, 页 * 4096),
        )
        con.execute("COMMIT")
        return {
            "ok": True,
            "程号": 程号,
            "流水号": 流水号,
            "证号": 证["证号"],
            "幂迁世代": 世代,
            "机号": 机号,
            "请求键": 请求键,
            "键": key_tab.拼键(机号, 请求键),
            "证": 证,
        }
    except sqlite3.IntegrityError as e:
        # 活键部分唯一索引撞车：并发下已有同键有效证落库 → 按双活整拒（失败闭）。
        _回滚(con)
        return 红拒(机号, 依据="同键唯一索引", 请求键=请求键, 详情=f"并发写撞唯一键：{e}")
    except sqlite3.OperationalError as e:
        _回滚(con)
        return 红拒(机号, 依据="写窗失败闭", 请求键=请求键, 详情=f"数据库写窗失败：{e}")
    finally:
        if own:
            con.close()


def _回滚(con: sqlite3.Connection) -> None:
    try:
        con.execute("ROLLBACK")
    except sqlite3.Error:
        pass


def 废迁程(
    程号: str | None = None,
    机号: str | None = None,
    *,
    con: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """废程：把一张未废活程置 ``废``，同一写窗把它的有效旧证全部作废。

    废完之后同机再开转绿，并拿到下一个幂迁世代；旧证保留为 ``作废`` 行可翻阅。
    """
    own = con is None
    if own:
        con = connect()
        con.execute("PRAGMA busy_timeout=20000")
    try:
        con.execute("BEGIN IMMEDIATE")
        if 程号:
            程rs = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
        elif 机号:
            程rs = job_col.活程列(con, 机号)
        else:
            程rs = rows(
                con,
                "SELECT * FROM 迁程条 WHERE 态 NOT IN ('成','废') "
                "ORDER BY 程号 DESC LIMIT 1",
            )
        if not 程rs:
            con.execute("ROLLBACK")
            return {"ok": False, "err": "无未废活程可废", "程号": 程号, "机号": 机号}
        程 = 程rs[0]
        if 程["态"] in ("成", "废"):
            con.execute("ROLLBACK")
            return {"ok": False, "err": f"迁程 {程['程号']} 已是 {程['态']}，不可废"}
        con.execute(
            "UPDATE 迁程条 SET 态='废' WHERE 程号=? AND 态 NOT IN ('成','废')",
            (程["程号"],),
        )
        作废证号 = key_tab.作废随程(con, 程["程号"])
        # 客机档回到闲态；未废标记仍亮（客机本身在档，废的是这张迁程）。
        con.execute("UPDATE 客机档 SET 态='闲', 未废=1 WHERE 机号=?", (程["机号"],))
        下一世代 = key_tab.下一代(con, 程["机号"])
        con.execute("COMMIT")
        return {
            "ok": True,
            "程号": 程["程号"],
            "机号": 程["机号"],
            "作废证号": 作废证号,
            "下一缕幂迁世代": 下一世代,
            "msg": f"程 {程['程号']} 已废，旧证 {','.join(作废证号) or '无'} 同窗作废",
        }
    except sqlite3.Error as e:
        _回滚(con)
        return {"ok": False, "err": f"废程失败闭：{e}"}
    finally:
        if own:
            con.close()


def 撕幂迁证(
    机号: str | None = None,
    证号: str | None = None,
    *,
    con: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """撕证：把指定/该机最新一张有效证撕成 ``撕残`` 痕。

    撕证后同机若仍有未废活程，``同机开迁`` 会经活程列回绑继续整拒。
    """
    own = con is None
    if own:
        con = connect()
        con.execute("PRAGMA busy_timeout=20000")
    try:
        con.execute("BEGIN IMMEDIATE")
        if 证号:
            证 = key_tab.取证(con, 证号)
        elif 机号:
            rs = rows(
                con,
                "SELECT * FROM 幂迁证 WHERE 机号=? AND 态=? "
                "ORDER BY 幂迁世代 DESC, 证号 DESC LIMIT 1",
                (机号, key_tab.态_有效),
            )
            证 = rs[0] if rs else None
        else:
            证 = None
        if 证 is None:
            con.execute("ROLLBACK")
            return {"ok": False, "err": "无有效幂迁证可撕", "机号": 机号, "证号": 证号}
        残 = key_tab.撕证留残(con, 证["证号"])
        con.execute("COMMIT")
        return {"ok": True, "撕证号": 证["证号"], "机号": 证["机号"], "残": 残}
    except sqlite3.Error as e:
        _回滚(con)
        return {"ok": False, "err": f"撕证失败闭：{e}"}
    finally:
        if own:
            con.close()


def 恢复清场(*, con: sqlite3.Connection | None = None) -> dict[str, Any]:
    """崩溃恢复：清掉半截证残行，返回被清证号。活程列不动（真活程保留一张）。"""
    own = con is None
    if own:
        con = connect()
        con.execute("PRAGMA busy_timeout=20000")
    try:
        con.execute("BEGIN IMMEDIATE")
        残 = key_tab.清半截证(con)
        con.execute("COMMIT")
        return {"ok": True, "清掉证号": [r["证号"] for r in 残], "残行": 残}
    except sqlite3.Error as e:
        _回滚(con)
        return {"ok": False, "err": f"清场失败闭：{e}"}
    finally:
        if own:
            con.close()
