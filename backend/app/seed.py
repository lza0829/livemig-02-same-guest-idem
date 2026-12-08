from __future__ import annotations

import os
import sqlite3
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("数据目录", "data-smoke"))


def connect() -> sqlite3.Connection:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(data_dir() / "livemig.db")
    con.row_factory = sqlite3.Row
    return con


def rows(con: sqlite3.Connection, sql: str, args=()) -> list[dict]:
    return [dict(r) for r in con.execute(sql, args).fetchall()]


DDL = """
CREATE TABLE IF NOT EXISTS 元(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS 客机档(
  机号 TEXT PRIMARY KEY, 名文 TEXT, 内存页估 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 迁程条(
  程号 TEXT PRIMARY KEY, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT, 世代 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 预拷流水(
  流水号 TEXT PRIMARY KEY, 程号 TEXT, 轮次 INTEGER, 页数 INTEGER, 字节估 INTEGER
);
CREATE TABLE IF NOT EXISTS 脏页环(
  环号 TEXT PRIMARY KEY, 程号 TEXT, 迭代 INTEGER, 脏页数 INTEGER, 收敛 TEXT
);
CREATE TABLE IF NOT EXISTS 切轨窗(
  窗号 TEXT PRIMARY KEY, 程号 TEXT, 停机毫秒 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 认领席(
  席号 TEXT PRIMARY KEY, 程号 TEXT, 对端卷号 TEXT, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 页差帘(
  帘号 TEXT PRIMARY KEY, 程号 TEXT, 源页账 INTEGER, 对端页账 INTEGER, 差数 INTEGER
);
CREATE TABLE IF NOT EXISTS 空桩名录(名 TEXT PRIMARY KEY);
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

# 旧库补列：新契约需要的未废标记与页差帘红估/机号/字节估列。
补列 = [
    ("客机档", "未废", "ALTER TABLE 客机档 ADD COLUMN 未废 INTEGER NOT NULL DEFAULT 1"),
    ("页差帘", "红估", "ALTER TABLE 页差帘 ADD COLUMN 红估 INTEGER NOT NULL DEFAULT 0"),
    ("页差帘", "机号", "ALTER TABLE 页差帘 ADD COLUMN 机号 TEXT DEFAULT ''"),
    ("页差帘", "估字节", "ALTER TABLE 页差帘 ADD COLUMN 估字节 INTEGER DEFAULT 0"),
]


def 预置目录() -> Path:
    return Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


def 初始化库() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(DDL)
    for 表, 列, ddl in 补列:
        现有 = {r[1] for r in con.execute(f"PRAGMA table_info({表})").fetchall()}
        if 列 not in 现有:
            con.execute(ddl)
    for name in [
        "预拷半截回滚", "同机幂等开迁", "双程争机互斥", "对端离线拒切", "跨宿架构禁迁",
        "迁程世代钉", "脏页顶格拒追", "追赶超时作废", "页账哈希核", "只读迁程禁改",
        "序轮空洞搁置", "忙点停机拒切", "邻机禁借页", "预拷半截收口", "维护冻迁写",
        "内存页容量钉", "封印拒开迁", "机迁卷位", "悬空对端收口", "预拷切轨热切",
        "入口宿钉闸", "同票迁核",
    ]:
        con.execute("INSERT OR IGNORE INTO 空桩名录(名) VALUES (?)", (name,))
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('迁面世代','0')")
    con.commit()
    con.close()
