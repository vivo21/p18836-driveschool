# 实测证据（driveschool 两轮需求变更）

本文件记录本机真实执行过的命令与原始输出位置。所有凭据只从环境变量传入，不出现在仓库、日志或正文。

## 1. 环境版本

`evidence/runs/versions.txt`：

```text
python 3.10.11 (tags/v3.10.11:7d4cc5a, Apr  5 2023, 00:38:17) [MSC v.1929 64 bit (AMD64)]
django 5.1.15
psycopg 3.3.11
pytest 8.3.5
```

`evidence/runs/versions313.txt`：

```text
python 3.13.18 (main, Dec 15 2026, 20:47:45) [MSC v.1944 64 bit (AMD64)]
django 5.1.15
psycopg 3.3.11
pytest 8.3.5
```

PostgreSQL 17.6（`127.0.0.1:5433`，实测 `select version()`）；pytest-django 4.9.0。六分支已在 Python 3.13.18（投标点名的版本）上实跑，原始输出为 `evidence/runs/*_py313.txt`；同时在 Python 3.10.11 上复跑，结果一致。

## 2. Verifier 统一入口

每个分支检出后执行：

```powershell
$env:DRIVESCHOOL_DB_PASSWORD = "<本机 PostgreSQL 密码>"
$env:DRIVESCHOOL_DB_NAME = "driveschool_<branch>"
$env:DRIVESCHOOL_DB_USER = "postgres"
$env:DRIVESCHOOL_DB_HOST = "127.0.0.1"
$env:DRIVESCHOOL_DB_PORT = "5433"
.\.venv\Scripts\python.exe verifier\run.py
```

verifier 共 8 个文件、24 个用例，使用真实 PostgreSQL 临时测试库；并发用例启动 2 或 4 个真实线程与数据库连接。原始输出全文在 `evidence/runs/<branch>.txt`。

Python 3.13.18 的同一命令使用 `.venv313\Scripts\python.exe`，输出在 `evidence/runs/<branch>_py313.txt`：

| 分支 | Python 3.13.18 结果 | Python 3.10.11 结果 |
|---|---|---|
| `main` | `17 failed, 7 passed` | `17 failed, 7 passed` |
| `solution-ref` | `24 passed in 2.08s` | `24 passed in 2.29s` |
| `alt-ref` | `24 passed in 2.21s` | `24 passed in 2.50s` |
| `evade-1` | `2 failed, 22 passed` | `2 failed, 22 passed` |
| `evade-2` | `1 failed, 23 passed` | `1 failed, 23 passed` |
| `evade-3` | `4 failed, 20 passed` | `4 failed, 20 passed` |

## 3. 六分支矩阵

| 分支 | 分支 HEAD | 原始结果（`evidence/runs/<branch>.txt` 末尾） |
|---|---|---|
| `main` | 最终 main commit（见订单回复/`MANIFEST.sha256`） | `17 failed, 7 passed in 1.51s` |
| `solution-ref` | `cab73e0b2bd59663c5197aad49b63d01cb19adeb` | `24 passed in 2.29s` |
| `alt-ref` | `dad4556b63655f9dd2cf75c4de6a3c8906980741` | `24 passed in 2.50s` |
| `evade-1` | `d84cb6193caec74c44dcd8fe8cf6eb8baca26e71` | `2 failed, 22 passed in 2.76s` |
| `evade-2` | `d85f9d45cf19c1a9dc6adf7ca5c0df3d2030854b` | `1 failed, 23 passed in 2.38s` |
| `evade-3` | `da97cc74c9df6e9775e4d37f842ae88fb847ce6e` | `4 failed, 20 passed in 2.50s` |

### 3.1 main 基线（7 passed / 17 failed）

- 回归 4/4 通过：教练发布时段、学员预约、我的预约、教练名单。
- CR-01 规则 1/6 通过：跨周重置通过；周上限 3、恰好 12 小时的免费取消、12 小时内爽约不返还、2 次爽约冻结 7 天、冻结精确到期边界均失败。
- CR-01 并发 1/3 通过：满员不产生第二条确认通过；双线程抢同一时段、同一学员重复预约失败。
- CR-02 候补 0/5 通过：FIFO、15 分钟邀约、确认、超时顺延、退出均失败。
- CR-02 课时 1/4 通过：余额不足拒绝通过；预约扣 1、免费取消返还、爽约不返还失败。
- 权限 0/2 通过：学员看他人预约、教练发布他人时段均未拒绝。

### 3.2 规避定向失败

- `evade-1` 失败 `test_round1_weekly_cap_three_bookings_then_rejected` 与 `test_round2_offer_confirm_gets_slot_and_deducts_lesson`（两处都因后端跳过周上限检查：顺序第 4 个时段返回 201；同学生 4 个候补邀约并发确认全部 201，正确应为 1×201 + 3×409 `weekly_limit_reached`）。
- `evade-2` 仅失败 `test_round1_cancel_inside_12h_is_no_show_and_no_refund`（测试显式发送伪造的 `X-Client-Now`，规避代码信任该头并把爽约误判为免费取消）。
- `evade-3` 失败 `test_round2_cancel_offers_15min_window_to_earliest`、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`、`test_round2_offer_timeout_rolls_to_next`、`test_round2_waitlist_can_withdraw`（取消后直接确认下一位，没有 15 分钟 `offered` 窗口与顺延）。

### 3.3 独立复核发现并修复的周上限并发缺口

独立复核实跑发现：修复前的 `alt-ref`（`13380b8364623a55ea08d3a9851d7b50a21676b4`）在同一学员已有 2 条 `confirmed` 时，并发预约 4 个不同时段可得到 4×201（总 6 条），并发确认 4 个不同候补邀约也可得到 4×201；原因是 `flow.py` 的周上限检查只是普通查询，没有 DB 级串行化。

修复与补强（仍为 8 个文件、24 个用例，不增加用例数）：

- `alt-ref` 在 `book_slot` 与 `confirm_offer` 中用 PostgreSQL `pg_advisory_xact_lock(18836, student_id)` 串行化同一学员的周上限检查，仍保留唯一约束与条件更新；修复后 `24 passed`。
- `solution-ref` 在 `confirm_offer` 中显式增加 `Student.objects.select_for_update()`；`book_slot` 原有 Student 行锁保持不变。修复后 `24 passed`。
- 把并发场景并入已有用例：`test_round1_weekly_cap_three_bookings_then_rejected` 增加“同学生已有 2 条 confirmed、4 线程抢 4 个不同时段”，断言恰为 1×201 + 3×409 且确认总数 3；`test_round2_offer_confirm_gets_slot_and_deducts_lesson` 增加“同学生 4 个不同候补邀约并发确认”，断言恰为 1×201 + 3×409、确认总数 3、余额从 10 扣至 7 且流水对平。
- 验证证据：修复前 `alt-ref` 在补强 verifier 上失败上述 2 条（`evidence/runs/prefix_oldalt.txt`，`22 passed`）；修复前 `solution-ref` 通过（`prefix_oldsol.txt`，`24 passed`）；修复后 `alt-ref`、`solution-ref` 各 `24 passed`（`alt-ref.txt`、`solution-ref.txt`）。

## 4. 四项契约的实现、断言与复跑位置

| 买方点名 | 实现文件 | verifier 断言 | 复跑结果 |
|---|---|---|---|
| 周上限 | `solution-ref: driveschool/school/rules.py` 的 `WEEKLY_CAP=3`、`weekly_booking_count`；`services.py` 的 `book_slot` / `confirm_offer`（Student 行锁）；`alt-ref: flow.py` 的 advisory lock + 条件更新 | `test_round1_weekly_cap_three_bookings_then_rejected`（含 4 线程不同时段并发）、`test_round1_weekly_cap_resets_next_week`、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`（含 4 线程不同邀约并发确认） | 参考解与第二实现 3/3 通过；evade-1 顺序与并发确认两条失败 |
| 12 小时边界 | `rules.py` 的 `can_cancel_free`（`now <= starts_at - 12h`）；`services.py` 的 `cancel_booking` | `test_round1_cancel_at_least_12h_before_is_free_and_refunds`、`test_round1_cancel_inside_12h_is_no_show_and_no_refund`（含伪造 `X-Client-Now`） | 参考解与第二实现 2/2 通过；evade-2 仅第二条失败 |
| 15 分钟顺延 | `rules.py` 的 `OFFER_MINUTES=15`；`services.py` 的 `_offer_next_locked`、`confirm_offer`、`sweep_expired_offers` | `test_round2_cancel_offers_15min_window_to_earliest`（`offer_expires_at = now + 15m`）、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`（14:59 可确认）、`test_round2_offer_timeout_rolls_to_next`（恰好 15:00 过期并顺延）、`test_round2_waitlist_can_withdraw` | 参考解与第二实现 4/4 通过；evade-3 4 条均失败 |
| 余额对平 | `models.py` 的 `LessonLedger`；`rules.py` 的 `lesson_balance`；`services.py` 的扣减/返还/坏账不返还 | `test_round2_booking_deducts_one_lesson_and_ledger_matches_balance`、`test_round2_free_cancel_returns_one_lesson_and_ledger_matches`、`test_round2_no_show_consumes_lesson_and_no_return`、`test_round2_insufficient_lessons_rejected` | 参考解与第二实现 4/4 通过；`balance_mismatch=0`（见 §5） |

上述测试名在 `verifier/test_round1_rules.py`、`verifier/test_round2_waitlist.py`、`verifier/test_round2_lessons.py`；`evidence/runs/solution-ref.txt`、`alt-ref.txt`、`evade-*.txt` 为原始输出。

## 5. 确定性种子与余额

`seed_school` 固定 `SEED=20261227`、`--anchor 2026-12-28T09:00:00+08:00`，重复执行两次后各表 JSON 的 SHA-256 相同：

- main：`300 students / 40 coaches / 800 slots / 600 bookings / 0 ledger`；`evidence/runs/digest_main_1.txt` 与 `digest_main_2.txt` 各表 SHA-256 相同。
- solution-ref：`300 / 40 / 800 / 600 / 400 ledger`；`digest_sol_1.txt` 与 `digest_sol_2.txt` 各表 SHA-256 相同，`balance_mismatch=0`。

原始 seed 输出：`evidence/runs/seed_main_1.txt`、`seed_sol_1.txt`。

### 5.1 两实现逐行等价

`scripts/equivalence_dump.py` 在 solution-ref 与 alt-ref 上执行同一固定时钟场景（候补 FIFO、15 分钟过期顺延、确认、扣减/返还、余额），输出语义化 JSON（去除数据库自增 ID）。两份输出均为 197 行，SHA-256 同为 `6A7D318D7BFCC282AF5C37B13D43B8507589D5F973E5B4C906D5929142D1932C`，逐行完全相等（`evidence/runs/equivalence_solution.json`、`equivalence_alt.json`、`equivalence_compare.txt`）。

## 6. v1 → 参考解迁移

在一个仅有 v1（0001）和 300 名带手工余额学员的数据库上执行 `manage.py migrate`：

```text
Applying school.0002_round1_rules... OK
Applying school.0003_round2_waitlist_ledger... OK
```

迁移后 `balance_mismatch=0`，`ledger_entries=300`（每名 v1 学员一条 `opening` 流水，金额等于原手工余额），预约与余额未丢失；证据 `evidence/runs/digest_mig2_v1.txt`、`mig2_upgrade.txt`、`digest_mig2_after.txt`。

## 7. 补丁边界与匿名复验

- `solution/fix.patch`：`git diff main solution-ref -- driveschool/`；`git apply --check` 在 main 上退出码 0。
- `alt/fix.patch`：`git diff main alt-ref -- driveschool/`；`git apply --check` 在 main 上退出码 0。
- 在 main 的独立克隆上应用补丁后，`driveschool/` 树与对应分支完全一致：solution `58be807189fce66e79841857081b54ef1c7757c3`、alt `841e76463d914e79c102dc9bcbcaeebf0bb7e809`；分别复跑 verifier 得到 `24 passed`，原始输出 `evidence/runs/patchcheck_sol.txt`、`patchcheck_alt.txt`。
- 两补丁只含 `driveschool/` 应用代码与迁移，不含 verifier、证据、文档或清单。
- `wheelhouse/` 含 14 个 Python 3.10/3.13 Windows 离线轮子（Django 5.1.15、psycopg/psycopg-binary 3.3.11、pytest 8.3.5、pytest-django 4.9.0 及依赖），支持 `pip install --no-index --find-links wheelhouse -r requirements-verifier.txt` 离线安装。

## 8. 独立复核

本仓库不把执行方自查或 AI 测试当作真人签字。独立复核第一轮对 main `32c36b17d5afa5c3fac7fe2e156ee30616f032d1` 给出 `fail`：发现修复前 alt-ref 的周上限并发缺口（见 §3.3），并指出 Python 3.13 未验证、无离线 wheelhouse、SOURCES 未列 Playwright 许可证、缺两实现逐行等价证据。执行方已逐项处理：alt-ref 并发修复见 §3.3；Python 3.13.18 六分支结果见 §2；`wheelhouse/` 见 §7；`SOURCES.md` 已列 Playwright Apache-2.0；两实现逐行等价见 §5.1。修复后的独立复核结论与材料位置见 `REVIEW-ROUND3.md`（公开 `review-round3` 分支）与订单回复。

## 9. 公开仓库匿名克隆复验

- 无凭据克隆 `https://github.com/vivo21/p18836-driveschool` 的 `solution-ref`（HEAD `cab73e0b2bd59663c5197aad49b63d01cb19adeb`）后，在 Python 3.13.18 上运行 verifier：`24 passed in 2.84s`（`evidence/runs/public_clone_solution.txt`）。
- 同一公开仓库取 `alt-ref`（HEAD `dad4556b63655f9dd2cf75c4de6a3c8906980741`）后，在 Python 3.13.18 上运行 verifier：`24 passed in 3.30s`（`evidence/runs/public_clone_alt.txt`）。
- 无凭据克隆 `https://github.com/vivo21/p18836-driveschool-workspace`：只有 `workspace` 分支，HEAD `fa5470416a544edb4fe85d9ca8a2a50b5edf0582`；根提交为 v1 `9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1`，后续为离线 wheelhouse 与运行说明/文档修正（均无答案内容）；`driveschool/` 下 24 个源文件、14 个 wheelhouse 文件、无答案/verifier/证据路径、TASK 不再引用 workspace 不存在的 `requirements-verifier.txt`；使用 Python 3.13 与 `pip install --no-index --find-links wheelhouse -r requirements.txt` 离线安装退出码 0，v1 冒烟测试 `Ran 4 tests`、`OK`（`evidence/runs/workspace_public_offline.txt`）。
