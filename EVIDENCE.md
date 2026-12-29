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

PostgreSQL 17.6（`127.0.0.1:5433`，实测 `select version()`）；pytest-django 4.9.0。投标提到的 Python 3.13 在当前交付机不可用，实际在 Python 3.10.11 上执行全部测试；代码使用 Python 3.10+ 兼容语法。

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

verifier 共 8 个文件、24 个用例，使用真实 PostgreSQL 临时测试库；并发用例启动 2 个真实线程与数据库连接。原始输出全文在 `evidence/runs/<branch>.txt`。

## 3. 六分支矩阵

| 分支 | 分支 HEAD | 原始结果（`evidence/runs/<branch>.txt` 末尾） |
|---|---|---|
| `main` | 最终 main commit（见订单回复/`MANIFEST.sha256`） | `17 failed, 7 passed in 2.27s` |
| `solution-ref` | `f4374788bd50b32a85b46a40608c67cecb1d889c` | `24 passed in 2.73s` |
| `alt-ref` | `13380b8364623a55ea08d3a9851d7b50a21676b4` | `24 passed in 2.29s` |
| `evade-1` | `5e056312dd9df9fdd129025f2236ad324839bd50` | `1 failed, 23 passed in 2.48s` |
| `evade-2` | `32a2cab9d460e35e2fdc505e4b304ab7db6e0a90` | `1 failed, 23 passed in 2.51s` |
| `evade-3` | `c0ad1412e41242b7edfd6f55aba26b46c51f2a0a` | `4 failed, 20 passed in 2.78s` |

### 3.1 main 基线（7 passed / 17 failed）

- 回归 4/4 通过：教练发布时段、学员预约、我的预约、教练名单。
- CR-01 规则 1/6 通过：跨周重置通过；周上限 3、恰好 12 小时的免费取消、12 小时内爽约不返还、2 次爽约冻结 7 天、冻结精确到期边界均失败。
- CR-01 并发 1/3 通过：满员不产生第二条确认通过；双线程抢同一时段、同一学员重复预约失败。
- CR-02 候补 0/5 通过：FIFO、15 分钟邀约、确认、超时顺延、退出均失败。
- CR-02 课时 1/4 通过：余额不足拒绝通过；预约扣 1、免费取消返还、爽约不返还失败。
- 权限 0/2 通过：学员看他人预约、教练发布他人时段均未拒绝。

### 3.2 规避定向失败

- `evade-1` 仅失败 `test_round1_weekly_cap_three_bookings_then_rejected`（后端跳过周上限检查，直接预约第 4 个时段返回 201）。
- `evade-2` 仅失败 `test_round1_cancel_inside_12h_is_no_show_and_no_refund`（测试显式发送伪造的 `X-Client-Now`，规避代码信任该头并把爽约误判为免费取消）。
- `evade-3` 失败 `test_round2_cancel_offers_15min_window_to_earliest`、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`、`test_round2_offer_timeout_rolls_to_next`、`test_round2_waitlist_can_withdraw`（取消后直接确认下一位，没有 15 分钟 `offered` 窗口与顺延）。

## 4. 四项契约的实现、断言与复跑位置

| 买方点名 | 实现文件 | verifier 断言 | 复跑结果 |
|---|---|---|---|
| 周上限 | `solution-ref: driveschool/school/rules.py` 的 `WEEKLY_CAP=3`、`weekly_booking_count`；`services.py` 的 `book_slot` / `confirm_offer` | `test_round1_weekly_cap_three_bookings_then_rejected`、`test_round1_weekly_cap_resets_next_week` | 参考解与第二实现 2/2 通过；evade-1 仅首条失败 |
| 12 小时边界 | `rules.py` 的 `can_cancel_free`（`now <= starts_at - 12h`）；`services.py` 的 `cancel_booking` | `test_round1_cancel_at_least_12h_before_is_free_and_refunds`、`test_round1_cancel_inside_12h_is_no_show_and_no_refund`（含伪造 `X-Client-Now`） | 参考解与第二实现 2/2 通过；evade-2 仅第二条失败 |
| 15 分钟顺延 | `rules.py` 的 `OFFER_MINUTES=15`；`services.py` 的 `_offer_next_locked`、`confirm_offer`、`sweep_expired_offers` | `test_round2_cancel_offers_15min_window_to_earliest`（`offer_expires_at = now + 15m`）、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`（14:59 可确认）、`test_round2_offer_timeout_rolls_to_next`（恰好 15:00 过期并顺延）、`test_round2_waitlist_can_withdraw` | 参考解与第二实现 4/4 通过；evade-3 4 条均失败 |
| 余额对平 | `models.py` 的 `LessonLedger`；`rules.py` 的 `lesson_balance`；`services.py` 的扣减/返还/坏账不返还 | `test_round2_booking_deducts_one_lesson_and_ledger_matches_balance`、`test_round2_free_cancel_returns_one_lesson_and_ledger_matches`、`test_round2_no_show_consumes_lesson_and_no_return`、`test_round2_insufficient_lessons_rejected` | 参考解与第二实现 4/4 通过；`balance_mismatch=0`（见 §5） |

上述测试名在 `verifier/test_round1_rules.py`、`verifier/test_round2_waitlist.py`、`verifier/test_round2_lessons.py`；`evidence/runs/solution-ref.txt`、`alt-ref.txt`、`evade-*.txt` 为原始输出。

## 5. 确定性种子与余额

`seed_school` 固定 `SEED=20261227`、`--anchor 2026-12-28T09:00:00+08:00`，重复执行两次后各表 JSON 的 SHA-256 相同：

- main：`300 students / 40 coaches / 800 slots / 600 bookings / 0 ledger`；`evidence/runs/digest_main_1.txt` 与 `digest_main_2.txt` 各表 SHA-256 相同。
- solution-ref：`300 / 40 / 800 / 600 / 400 ledger`；`digest_sol_1.txt` 与 `digest_sol_2.txt` 各表 SHA-256 相同，`balance_mismatch=0`。

原始 seed 输出：`evidence/runs/seed_main_1.txt`、`seed_sol_1.txt`。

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
- 在 main 的独立克隆上应用补丁后，`driveschool/` 树与对应分支完全一致：solution `1a5af9b70d3225437ef1f0b4f45016048a7ee9c8`、alt `516016096145ea7e1b49bd565823864c0648b72b`；分别复跑 verifier 得到 `24 passed`，原始输出 `evidence/runs/patchcheck_sol.txt`、`patchcheck_alt.txt`。
- 两补丁只含 `driveschool/` 应用代码与迁移，不含 verifier、证据、文档或清单。

## 8. 独立复核

本仓库不把执行方自查或 AI 测试当作真人签字；`review.json` 与独立审查材料在 ClawHunt 工作台订单任务目录与订单回复中单独给出。本次按竞标改正后的题包另做独立复核，结论与材料位置以订单回复为准。

## 9. 公开仓库匿名克隆复验

- 无凭据克隆 `https://github.com/vivo21/p18836-driveschool` 的 `solution-ref` 后运行 verifier：`24 passed in 2.03s`（`evidence/runs/public_clone_solution.txt`）。
- 同一公开克隆切换到 `alt-ref` 后运行 verifier：`24 passed in 1.63s`（`evidence/runs/public_clone_alt.txt`）。
- 无凭据克隆 `https://github.com/vivo21/p18836-driveschool-workspace`：只有 `workspace` 分支、单提交 `9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1`、父提交为空、`driveschool/` 下 24 个源文件、无答案/verifier/证据路径；v1 冒烟测试 `Ran 4 tests in 0.031s`、`OK`（`evidence/runs/workspace_public_check.txt`、`workspace_public_smoke.txt`）。
