## 1. 任务与选题

#09823 要求交付一件完整的 Django + PostgreSQL「需求变更」全栈题：包含任务说明、初始 workspace、参考解、verifier 与来源授权。中标投标 bid 178688 明确约定题目为 **driveschool 驾校学员约车系统两轮需求变更**（每周上限与爽约冻结、候补 15 分钟确认递补、课时包扣减与返还），verifier 24 例，第二实现，三类规避，以及 300 学员 / 40 教练 / 800 时段 / 600 预约 / 400 条课时流水的全合成种子（SEED=20261227）。

## 2. 初始 v1

- 模型：`Student`（手工课时余额）、`Coach`、`Slot`、`Booking`（`confirmed` / `cancelled`）。
- 旧流程：浏览时段、学员预约、我的预约、教练发布时段、教练看名单、随时取消（不扣回、不冻结、无候补）。
- 初始 24 个源文件、4 个 v1 冒烟测试、确定性 seed。

## 3. 第一轮变更（CR-01）

- 同一学员同一自然周最多 3 个 `confirmed`/`no_show` 时段，按 `Asia/Shanghai` 周一切周。
- 取消边界：`now <= starts_at - 12h` 免费并返还 1 学时；晚于边界记 `no_show`、不返还。
- 累计 2 次 `no_show` 冻结 7 天；冻结块新预约和候补确认，`now >= ends_at` 恢复。
- 并发与重复：`Booking` 上增加“每时段最多一条 confirmed”“每学员每时段最多一条活动预约”唯一约束；参考解用 `select_for_update` 行锁串行化，第二实现依赖约束加条件更新。
- 新增 `Freeze`、`Booking.no_show`、0002 迁移。

## 4. 第二轮变更（CR-02）

- 满员或已有活动邀约时进入 `WaitlistEntry` FIFO 队列；取消释放时段后最早等待者获得 `offered`，写入 15 分钟确认窗。
- 确认窗内确认得到预约并扣 1 学时；到期或超时由 sweep/惰性检查/`expire_offers` 顺延下一位；候补可退出，退出 offered 立即顺延。
- 新增 `LessonLedger`：预约 -1、提前 12h 以上取消 +1、爽约不返还；期初余额创建 opening 流水，v1 已有余额由 0003 数据迁移回填；`balance == sum(delta)`。
- 新增 `WaitlistEntry`、`LessonLedger`、0003 迁移与 `expire_offers` 管理命令。
- 权限：学员只能看自己的预约；教练只能发布自己的时段、看自己的名单。

## 5. 24 例测试矩阵

| 文件 | 用例数 | 覆盖 |
|---|---:|---|
| `test_regression.py` | 4 | 教练发布时段、学员预约、我的预约、教练名单 |
| `test_round1_rules.py` | 6 | 周上限 3、跨周重置、恰好 12h 免费、12h 内爽约不返还、2 次爽约冻结 7 天、冻结精确到期边界 |
| `test_round1_concurrency.py` | 3 | 双线程抢同一时段仅 1 人确认、满员不产生第二条确认、同人同时段重复拒绝 |
| `test_round2_waitlist.py` | 5 | FIFO、15 分钟邀约、确认扣课时、超时顺延、候补退出 |
| `test_round2_lessons.py` | 4 | 预约扣 1、免费取消返还、爽约不返还、余额不足拒绝 |
| `test_permissions.py` | 2 | 学员不能看他人预约、教练只能发布自己的时段 |
| 合计 | 24 | |

## 6. 结果摘要

- 初始 main：4/4 回归通过；规则 1/6、并发 1/3、候补 0/5、课时 1/4、权限 0/2 通过（共 7/24 通过，17 失败）。
- solution-ref：24/24 通过。
- alt-ref：24/24 通过。
- evade-1：`test_round1_weekly_cap_three_bookings_then_rejected` 与 `test_round2_offer_confirm_gets_slot_and_deducts_lesson` 失败（22/24）：后端删掉周上限后，顺序第 4 个时段与同学生 4 个候补邀约并发确认都超限。
- evade-2：仅 `test_round1_cancel_inside_12h_is_no_show_and_no_refund` 失败（23/24），测试显式发送伪造的 `X-Client-Now`。
- evade-3：4 个候补窗口/顺延用例失败（20/24）。
- 原始输出见 `evidence/runs/`；版本与命令见 `EVIDENCE.md`。

## 7. 周上限并发修复（独立复核发现）

独立复核在修复前 `alt-ref`（`13380b8`）上发现：同一学员已有 2 条 `confirmed` 时，并发预约 4 个不同时段可得到 4×201（总 6 条）；并发确认 4 个不同候补邀约也可得到 4×201。修复后 `alt-ref` 用 PostgreSQL `pg_advisory_xact_lock(18836, student_id)` 串行化同一学员的周上限检查；`solution-ref` 在 `confirm_offer` 显式补 Student 行锁。verifier 不增加用例数（仍 24 例），把两个并发场景并入已有周上限/确认用例；修复前 alt-ref 在新 verifier 上失败 2 条（22 passed），修复后两套实现均 24/24。
