# 活迁 · livemig

预拷页入轨 → 脏页追赶 → 停机切轨 → 对端起卷认领 → 迁移账与页账对拍

- 前端 http://127.0.0.1:7950
- 接口 http://127.0.0.1:12950

## livemig 02 · 同机双开幂等（same-guest-idem）

值班连点两次「开迁」时，同一客机（机甲）未废前第二次开迁必须**整拒**：
错码 `同机双活`、前缀 `幂迁`（响应码 `幂迁-同机双活`），并回指第一张程号与幂迁证号。
幂等证导出列固定为 **机号、程号、幂迁世代、证号**；同键由「机号 + 请求键」拼出，
邻机另打请求键改不动本机这张证。

三只主件（缺一不可，规范实现位于 `backend/app/modules/同机幂等开迁/`，
`backend/` 下有同名裸名导入桩）：

- `same_guest_gate.py` — 入口闸：失败闭写窗，二次写入与证同窗事务；
- `idem_key_table.py` — 同键表：`机号||请求键`、有效证部分唯一索引、四列导出；
- `live_job_col.py` — 活程列：活程回绑、同刻机态（活程数与未废标记同一 SQL 快照）、双活巡检与页差帘红估。

两个袋（`same_guest_bags.py`，seed 只带请求键）：`same_guest_ok`（机甲未废活程 + 有效证）、
`same_guest_torn`（撕证残）。

### 验收命令

```bash
# 四个钉死的验收文件（在 backend/ 下或仓库根均可，测试自举 sys.path）
python -m pytest backend/tests/test_二次开迁必须红.py \
                 backend/tests/test_废程后再开绿.py \
                 backend/tests/test_幂迁证半截清掉.py \
                 backend/tests/test_撕幂迁证再开红.py -v

# 全量回归（含原有 smoke）
python -m pytest backend/tests -v

# 真双线程 Barrier 对撞（默认 6 轮，每轮一绿一红、撞后活程恒为 1）
python3 scripts/同机双开真撞.py

# 半写灌：真子进程写半行后 SIGKILL，活程退回一张；清半截→废后重开绿→撕证再开红
python3 scripts/幂迁证半写灌.py
```

两个脚本只用标准库 + 后端自有模块，系统 `python3` 可直接运行，也支持 `python3 -I`。

### 接口面

- `POST /api/开迁程`（body 可选 `请求键`；前端按钮不带键时由活程列回绑兜底）
- `GET  /api/幂迁证?机号=` → `{导出列:["机号","程号","幂迁世代","证号"], 证栏:[...]}`
- `GET  /api/双活巡检` → 每机活程数 / 未废标记 / `双活` / `红估` / `估字节=内存页估×4096`
- `POST /api/废程` `POST /api/撕幂迁证` `POST /api/清半截证`

前端 `frontend/` 新增「幂迁证」站（四列导出）、迁程眉双活徽条（仅巡检判双活才亮红，
无证单活不亮）、客机档未废灯、页差帘红估行（红估标签 + 机号 + 干净字节估）与废程/撕证/清场按钮。
