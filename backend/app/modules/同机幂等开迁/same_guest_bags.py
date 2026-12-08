"""验收袋 · same_guest_ok / same_guest_torn。

- ``same_guest_ok``：袋里放「机甲」一架在档客机 + 一张未废迁程 + 一张有效幂迁证；
- ``same_guest_torn``：袋里放「机甲」未废活程仍在、幂迁证已撕只剩撕证残。

约定：袋料只带机号与**请求键**（seed 只带请求键）；完整同键
``机号||请求键`` 由 :mod:`idem_key_table` 拿机号拼出来，袋里不预置键，
也不混入邻题「双程争机」的料名。
"""
from __future__ import annotations

from typing import Any

from app.modules.同机幂等开迁 import idem_key_table as key_tab

same_guest_ok: dict[str, Any] = {
    "袋名": "same_guest_ok",
    "机号": "机甲",
    "名文": "账库客机",
    "内存页估": 4096,
    "源宿": "宿甲",
    "对端宿": "宿乙",
    # seed 只带请求键；机号拼键由 idem_key_table 完成
    "请求键": "same-guest-ok-req-0001",
    "幂迁世代": 1,
    "证号": "证-0001",
    "情景": "机甲未废前已有一张活程和一张有效幂迁证，再开必须红",
}

same_guest_torn: dict[str, Any] = {
    "袋名": "same_guest_torn",
    "机号": "机甲",
    "名文": "账库客机",
    "内存页估": 4096,
    "源宿": "宿甲",
    "对端宿": "宿乙",
    "请求键": "same-guest-torn-req-0002",
    "幂迁世代": 1,
    "残证号": "证-0001-撕残",
    "情景": "机甲仍有未废活程，但幂迁证被撕，只剩撕证残；再开仍须红（活程列回绑）",
}


def 确保客机在档(con, 袋: dict[str, Any]) -> None:
    """袋料机入客机档；未废标记置 1（一盏，且一机一行）。"""
    con.execute(
        "INSERT OR IGNORE INTO 客机档(机号,名文,内存页估,态,未废) "
        "VALUES (?,?,?,?,1)",
        (袋["机号"], 袋["名文"], int(袋["内存页估"]), "迁中"),
    )
    con.execute(
        "UPDATE 客机档 SET 态='迁中', 未废=1 WHERE 机号=?",
        (袋["机号"],),
    )


def _next_程号(con) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 迁程条").fetchone()["c"]
    return f"程{int(n) + 1:03d}"


def _next_流水号(con) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 预拷流水").fetchone()["c"]
    return f"流{int(n) + 1:03d}"


def 播种袋(con, 袋: dict[str, Any]) -> dict[str, Any]:
    """把一只袋种进当前库（调用方负责连接；本函数末尾提交）。

    返回 ``{机号, 程号, 证, 键}``：ok 袋的 ``证`` 是有效证行；
    torn 袋的 ``证`` 是撕残行（态=撕残，不能作有效幂等证）。
    """
    key_tab.ensure_table(con)
    确保客机在档(con, 袋)
    机号 = 袋["机号"]
    请求键 = 袋["请求键"]
    页 = int(袋["内存页估"])

    程号 = _next_程号(con)
    con.execute(
        "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) "
        "VALUES (?,?,?,?,1,'预拷')",
        (程号, 机号, 袋.get("源宿", "宿甲"), 袋.get("对端宿", "宿乙")),
    )
    流水号 = _next_流水号(con)
    con.execute(
        "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估) VALUES (?,?,?,?,?)",
        (流水号, 程号, 1, 页, 页 * 4096),
    )

    if 袋["袋名"] == "same_guest_ok":
        证 = key_tab.写证(
            con,
            机号=机号,
            请求键=请求键,
            程号=程号,
            幂迁世代=int(袋.get("幂迁世代", 1)),
            证号=袋.get("证号"),
            态=key_tab.态_有效,
        )
    else:
        # 撕证残：一张态为「撕残」的旧证痕，不进有效键索引。
        证 = key_tab.写证(
            con,
            机号=机号,
            请求键=请求键,
            程号=程号,
            幂迁世代=int(袋.get("幂迁世代", 1)),
            证号=袋.get("残证号", "证-撕残"),
            态=key_tab.态_撕残,
            备注="撕证残：幂迁证已被撕毁",
        )
    con.commit()
    return {"机号": 机号, "程号": 程号, "流水号": 流水号, "证": 证,
            "键": key_tab.拼键(机号, 请求键)}
