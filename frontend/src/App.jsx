import React, { useCallback, useEffect, useMemo, useState } from "react";

const STAGES = [
  { id: "迁程眉", hint: "开程与客机入档 · 双活徽" },
  { id: "幂迁证", hint: "机号·程号·幂迁世代·证号" },
  { id: "客机档", hint: "源侧客机名册 · 未废灯" },
  { id: "预拷流水", hint: "首轮页流入轨" },
  { id: "脏页环", hint: "迭代追赶到收敛" },
  { id: "切轨窗", hint: "短窗停机切轨" },
  { id: "认领席", hint: "对端起卷认领" },
  { id: "页差帘", hint: "源对端页账 · 双活红估" },
  { id: "迁成核", hint: "四位同票核对" },
];

async function api(path, opts) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  return r.json();
}

function say(path, r) {
  if (!r) return { text: "无应答", bad: true };
  if (r.ok === false && r.err) return { text: r.err, bad: true };
  if (path === "/迁面卸净") return { text: `迁面已卸净 · 世代 ${r.迁面世代 ?? "—"}` };
  if (path === "/纳入客机") return { text: r.msg || `已纳入客机 ${r.纳入 ?? ""}`.trim() };
  if (path === "/开迁程") {
    if (r.ok === false && r.错码 === "同机双活") {
      return { text: `幂迁·同机双活：第二次开迁整拒（回指 ${r.既有程号 ?? ""} / ${r.证号 ?? ""}）`, bad: true };
    }
    return {
      text: `迁程 ${r.程号} 已开 · 预拷 ${r.流水号} · 幂迁证 ${r.证号 ?? "—"} · 第 ${r.幂迁世代 ?? "—"} 代`,
    };
  }
  if (path === "/废程") {
    return {
      text: r.ok
        ? `废程 ${r.程号} 已废 · 旧证作废 ${(r.作废证号 || []).join("、") || "无"} · 下一世代 ${r.下一缕幂迁世代 ?? "—"}`
        : (r.err || "废程失败"),
      bad: r.ok !== true,
    };
  }
  if (path === "/撕幂迁证") {
    return { text: r.ok ? `幂迁证 ${r.撕证号} 已撕（留撕残，活程列仍拦再开）` : (r.err || "撕证失败"), bad: r.ok !== true };
  }
  if (path === "/清半截证") {
    return { text: r.ok ? `半截证已清 ${(r.清掉证号 || []).length} 行` : (r.err || "清场失败"), bad: r.ok !== true };
  }
  if (path === "/追赶一轮") {
    return {
      text: `第 ${r.迭代} 轮 · 脏页 ${r.脏页数} · ${r.收敛 === "是" ? "已收敛" : "未收敛"}`,
    };
  }
  if (path === "/开窗切轨") return { text: `切轨窗 ${r.窗号} 已合 · 停机 ${r.停机毫秒} ms` };
  if (path === "/对端认领起卷") {
    const pass = r.迁成核?.通过;
    return {
      text: `认领 ${r.席号} · 卷 ${r.对端卷号} · ${pass ? "迁成核通过" : "迁成核未齐"}`,
      bad: !pass,
    };
  }
  if (path === "/零一主链") {
    const pass = r.迁成核?.通过;
    return {
      text: pass ? `主链跑通 · 程 ${r.迁成核?.程号 || r.开迁?.程号 || ""}` : (r.err || "主链未齐"),
      bad: !pass,
    };
  }
  return { text: "已完成", bad: false };
}

function Sheet({ rows, cols }) {
  if (!rows?.length) return <p className="empty">这一站还没有行</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 双活徽条({ 巡检 }) {
  if (!巡检?.length) return <div className="idem-badges"><span className="double-badge idle">双活徽 · 暂无巡检数据</span></div>;
  return (
    <div className="idem-badges" aria-label="迁程眉双活徽">
      {巡检.map((x) => {
        const red = !!x.双活;
        return (
          <span
            key={x.机号}
            className={`double-badge ${red ? "red" : "ok"}`}
            title={red
              ? `机号 ${x.机号} 活程 ${x.活程数} 张，双活！页差帘红估已画`
              : `机号 ${x.机号} 活程 ${x.活程数} 张，客机档未废标记 ${x.未废标记} 盏`}
          >
            {red
              ? `双活徽亮红 · ${x.机号} 活程×${x.活程数} · 红估 ${x.估字节}B`
              : `单活徽 · ${x.机号} 活程×${x.活程数} · 未废灯×${x.未废标记}`}
          </span>
        );
      })}
    </div>
  );
}

function 客机档表({ rows }) {
  if (!rows?.length) return <p className="empty">这一站还没有行</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr><th>机号</th><th>名文</th><th>内存页估</th><th>态</th><th>未废标记</th></tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td>{r.机号}</td>
              <td>{r.名文}</td>
              <td>{String(r.内存页估 ?? "")}</td>
              <td>{String(r.态 ?? "")}</td>
              <td>
                <span className={`lamp ${Number(r.未废 ?? 1) === 1 ? "on" : "off"}`} aria-label="未废标记" />
                {Number(r.未废 ?? 1) === 1 ? " 未废（一盏）" : " 已废"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 页差帘表({ rows }) {
  if (!rows?.length) return <p className="empty">这一站还没有行</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr><th>帘号</th><th>程号</th><th>机号</th><th>源页账</th><th>对端页账</th><th>差数</th><th>估字节</th><th>红估</th></tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={Number(r.红估) === 1 ? "red-row" : ""}>
              <td>{r.帘号}</td>
              <td>{r.程号}</td>
              <td>{r.机号 || ""}</td>
              <td>{String(r.源页账 ?? "")}</td>
              <td>{String(r.对端页账 ?? "")}</td>
              <td>{String(r.差数 ?? "")}</td>
              <td>{r.估字节 ? String(r.估字节) : ""}</td>
              <td>{Number(r.红估) === 1 ? <span className="red-tag">红估</span> : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function App() {
  const [stage, setStage] = useState("迁程眉");
  const [data, setData] = useState(null);
  const [flash, setFlash] = useState({ text: "", bad: false });

  const load = useCallback(async () => {
    const d = await api("/总览");
    setData(d);
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (path, body) => {
    const r = await api(path, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
    setFlash(say(path, r));
    await load();
  };

  const 核 = data?.迁成核;
  const 巡检 = data?.双活巡检 ?? [];
  const 双活数 = 巡检.filter((x) => x.双活).length;

  const panel = useMemo(() => {
    if (!data) return <p className="empty">加载中…</p>;
    if (stage === "迁程眉") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/迁面卸净")}>迁面卸净</button>
            <button onClick={() => act("/纳入客机")}>纳入客机</button>
            <button onClick={() => act("/开迁程", { 机号: "机甲", 源宿: "宿甲", 对端宿: "宿乙" })}>开迁程（机甲）</button>
            <button className="danger" onClick={() => act("/废程", { 机号: "机甲" })}>废程（机甲）</button>
            <button onClick={() => act("/撕幂迁证", { 机号: "机甲" })}>撕幂迁证</button>
            <button onClick={() => act("/清半截证")}>清半截证</button>
            <button onClick={() => act("/零一主链")}>一键主链</button>
          </div>
          <双活徽条 巡检={巡检} />
          {双活数 > 0 && (
            <p className="verdict fail">检测到 {双活数} 架客机双活：第二次开迁已整拒，页差帘红估已画，请先废程。</p>
          )}
          <Sheet rows={data.迁程} cols={["程号", "机号", "源宿", "对端宿", "世代", "态"]} />
        </>
      );
    }
    if (stage === "幂迁证") {
      return (
        <>
          <p className="cert-note">
            幂等证按 <strong>机号、程号、幂迁世代、证号</strong> 翻阅；同键由「机号 + 请求键」拼出，
            邻机另打请求键改不动本机这张证。同机未废前第二次开迁一律整拒（幂迁·同机双活）。
          </p>
          <h3 className="sheet-title">导出栏（机号 / 程号 / 幂迁世代 / 证号）</h3>
          <Sheet rows={data.幂迁证} cols={["机号", "程号", "幂迁世代", "证号"]} />
          <h3 className="sheet-title">台账全态</h3>
          <Sheet rows={data.幂迁证} cols={["证号", "机号", "请求键", "程号", "幂迁世代", "态"]} />
        </>
      );
    }
    if (stage === "客机档") {
      return <客机档表 rows={data.客机} />;
    }
    if (stage === "预拷流水") {
      return <Sheet rows={data.预拷} cols={["流水号", "程号", "轮次", "页数", "字节估"]} />;
    }
    if (stage === "脏页环") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/追赶一轮", {})}>追赶一轮</button>
          </div>
          <Sheet rows={data.脏页} cols={["环号", "程号", "迭代", "脏页数", "收敛"]} />
        </>
      );
    }
    if (stage === "切轨窗") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/开窗切轨", {})}>开窗切轨</button>
          </div>
          <Sheet rows={data.切轨} cols={["窗号", "程号", "停机毫秒", "态"]} />
        </>
      );
    }
    if (stage === "认领席") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/对端认领起卷", {})}>对端认领起卷</button>
          </div>
          <Sheet rows={data.认领} cols={["席号", "程号", "对端卷号", "态"]} />
        </>
      );
    }
    if (stage === "页差帘") {
      return <页差帘表 rows={data.页差} />;
    }
    if (stage === "迁成核") {
      const 同刻 = 核?.机态同刻;
      return (
        <>
          <p className={`verdict ${核?.通过 ? "pass" : "fail"}`}>
            {核?.通过 ? "核对通过" : `未通过 · ${核?.原因 || "迁程未齐"}`}
          </p>
          {同刻 && (
            <p className={`verdict ${同刻.对得上 ? "pass" : "fail"}`}>
              同刻机态：{同刻.机号} · 活程数列 {同刻.活程数} · 客机档未废标记 {同刻.未废标记}
              {同刻.双活 ? " · 双活！" : " · 对得上"}
            </p>
          )}
          <div className="meter">
            {[
              ["预拷已入", 核?.预拷已入],
              ["追赶收敛", 核?.追赶收敛],
              ["切轨已合", 核?.切轨已合],
              ["对端已起", 核?.对端已起],
            ].map(([k, v]) => (
              <div className="cell" key={k}>
                <strong>{k}</strong>
                <span className={v ? "pass" : "fail"}>{v ? "是" : "否"}</span>
              </div>
            ))}
          </div>
        </>
      );
    }
    return null;
  }, [stage, data, 核, 巡检, 双活数]);

  return (
    <div className="app">
      <aside className="hero">
        <h1 className="brand">活迁</h1>
        <p className="lead">预拷入轨，脏页追赶，短窗切轨，对端起卷。迁程与页账同票可核；同机幂等，双活整拒。</p>
        <nav className="spine" aria-label="迁程站点">
          {STAGES.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === stage ? "active" : ""}
              onClick={() => setStage(s.id)}
            >
              {s.id}
              <span className="hint">{s.hint}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="work">
        <div className="work-head">
          <h2>{stage}</h2>
        </div>
        {flash.text ? (
          <p className={`flash${flash.bad ? " bad" : ""}`}>{flash.text}</p>
        ) : (
          <p className="flash" />
        )}
        {panel}
      </main>
    </div>
  );
}
