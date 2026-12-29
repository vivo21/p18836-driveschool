# p18836 / message 6190：driveschool 题包独立复核（第二轮；执行方称第 3 轮修复后）

- **复核结论：pass（技术复核通过；两项发布前文档引用需关闭）。**
- **受审 main commit：`0a24adcc5329cf604ac7f2705a6a9130d37ca231`**
- **workspace HEAD：`ae1fd9ba746e97905a910ce72984a29c8fe0539e`**（根提交 `9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1` + wheelhouse 第二提交）
- 复核时间：2026-12-30T01:41:16+08:00
- 复核方式：匿名重新克隆（未使用上一轮任何克隆），六个答案分支分别全新检出，使用 Python 3.13.18 离线 venv 实跑；自建 4 线程并发场景；另建临时数据库复跑 seed/迁移；核对公开 refs、MANIFEST、补丁、workspace 与等价性证据。未参考执行方结论，未修改公开仓库，未 push。
- 本报告覆盖上一轮对 main `32c36b1…` 的 fail 报告。上一轮失败项（alt-ref 周上限并发、Python 3.13、离线 wheelhouse、Playwright 许可、两实现等价证据）均已独立复验为已修复。

---

## 0. 结论摘要

**技术交付通过。** 上轮阻断项已修复并有我自己的复跑证据：

1. **alt-ref 周上限并发**：新 alt-ref 在 `book_slot` 与 `confirm_offer` 中用 `pg_advisory_xact_lock(18836, student_id)` 串行化同一学员；新 solution-ref 在 `confirm_offer` 显式补 `Student.objects.select_for_update()`。我自建的 4 线程场景：旧 alt-ref `13380b8` 仍会突破上限（多次运行出现总 4 条或 6 条），新 solution-ref 与新 alt-ref **始终 3 条**；余额缓存 = 流水汇总 = 7，预约流水 3 条，**不丢账**。
2. **Python 3.13**：用 uv 的 **Python 3.13.18** 新建 venv，六分支实跑结果与来函一致：main 17F/7P；solution-ref/alt-ref 各 24P；evade-1 2F/22P（两条均周上限）；evade-2 1F/23P；evade-3 4F/20P。
3. **离线 wheelhouse**：answer main 与 workspace 均 14 个 wheel（含 cp310/cp313 psycopg-binary）；用 workspace 自带 wheelhouse 与 Python 3.13 新建 venv，`pip install --no-index --find-links wheelhouse -r requirements.txt` 成功；v1 冒烟 `Ran 4 tests`、`OK`；workspace 24 源文件、无答案路径。
4. **SOURCES.md**：已列 Playwright 1.66.1 Apache-2.0；安装与运行实际使用 Django 5.1.15 / psycopg 3.3.11 / pytest 8.3.5 / pytest-django 4.9.0，均可复现。
5. **两实现等价**：`scripts/equivalence_dump.py` 在 solution-ref 与 alt-ref 均输出 197 行；仓库内 `equivalence_solution.json` 与 `equivalence_alt.json` 的 SHA-256 均为 `6A7D318D7BFCC282AF5C37B13D43B8507589D5F973E5B4C906D5929142D1932C`；我自己的 3.13 复跑两分支 197 行输出彼此逐字节一致（无 BOM 的 stdout 哈希相同，见 §3.5）。
6. **历史记录**：新题包未混入 classdesk/64 例日志；旧 `review.json`/`review.md` 仍只覆盖 classdesk `ca798c5…`，没有被冒充为本次 driveschool 的复核；新 `EVIDENCE.md` 如实记录了第一轮 fail 与修复。

**剩余两项不是代码/功能阻断，但必须在最终回复/发布前关闭：**

- **D1（发布前必须）**：`EVIDENCE.md:135` 声称“修复后的独立复核结论与材料位置见 `REVIEW-ROUND3.md`（公开 `review-round3` 分支）”，但截至本次复核，公开仓库 refs **没有** `review-round3` 分支，`main` 树也没有 `REVIEW-ROUND3.md`。这是买方会点的公开链接，必须先创建并放入本报告，或删掉该引用；否则该句为不实自述。
- **D2（建议发布前修）**：workspace 的 `TASK.md:42` 新增“……安装验证依赖时可用 `--no-index --find-links wheelhouse -r requirements-verifier.txt`”，但 workspace **没有** `requirements-verifier.txt`（只有 `requirements.txt`）。这是解题者会读到的无效命令；应删除/改写该句，或同步放入相应用法。核心安装命令 `-r requirements.txt` 正常。

---

## 1. 复核对象与仓库核对

### 1.1 匿名重新克隆与 refs

```powershell
$env:GIT_TERMINAL_PROMPT='0'
git -c credential.helper= clone https://github.com/vivo21/p18836-driveschool.git
git -c credential.helper= clone https://github.com/vivo21/p18836-driveschool-workspace.git
git ls-remote https://github.com/vivo21/p18836-driveschool.git
```

实得 refs（与来函一致）：

| ref | SHA |
|---|---|
| `main` / `HEAD` / `candidate` | `0a24adcc5329cf604ac7f2705a6a9130d37ca231` |
| `solution-ref` | `cab73e0b2bd59663c5197aad49b63d01cb19adeb` |
| `alt-ref` | `dad4556b63655f9dd2cf75c4de6a3c8906980741` |
| `evade-1` | `d84cb6193caec74c44dcd8fe8cf6eb8baca26e71` |
| `evade-2` | `d85f9d45cf19c1a9dc6adf7ca5c0df3d2030854b` |
| `evade-3` | `da97cc74c9df6e9775e4d37f842ae88fb847ce6e` |
| workspace `workspace` | `ae1fd9ba746e97905a910ce72984a29c8fe0539e` |

**公开仓库没有 `review-round3` 分支**（`git ls-remote` 只列出上述 heads；主树与所有分支历史中均无 `REVIEW-ROUND3.md`）。这是 D1 的直接证据。

### 1.2 源文件与 workspace

- `main` 的 `driveschool/` 源文件 **24**；`solution-ref` **32**；`alt-ref` **31**（第二实现未承诺 32）；`evade-1/2/3` 各 **32**。
- workspace：`workspace` 单一分支；两提交：
  - 根提交 `9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1`；
  - 第二提交 `ae1fd9ba746e97905a910ce72984a29c8fe0539e`，父提交为根提交，只修改 `README.md`/`TASK.md` 并新增 14 个 `wheelhouse/*.whl`。
- workspace 跟踪文件 **48** 个（34 个原文件 + 14 wheels）；`driveschool/` 下 **24** 个源文件。
- workspace 排除 `wheelhouse/` 后无 `solution/`、`alt/`、`verifier/`、`evidence/`、`EVIDENCE.md`、`MANIFEST.sha256`、`*.patch`、`evade-*`、`trajectory.md`、`PACKAGING.md`、`SELF-CHECK*` 路径。`TASK.md`、两份 CR、`docs/API.md`、`docs/UI.md` 与 package main 逐字节一致（但 `TASK.md` 的 wheelhouse/requirements-verifier 句子见 D2）。

### 1.3 MANIFEST、补丁、仓库卫生

- `main:MANIFEST.sha256`：**106 entries，bad=0，missing=0**（逐文件重算）。
- `solution/fix.patch`：`git apply --check`=0、`apply`=0；应用后 `driveschool/` 树 `58be807189fce66e79841857081b54ef1c7757c3` 与 `solution-ref` 的 `driveschool/` 树完全相等。
- `alt/fix.patch`：`check`=0、`apply`=0；应用后 `driveschool/` 树 `841e76463d914e79c102dc9bcbcaeebf0bb7e809` 与 `alt-ref` 的 `driveschool/` 树完全相等。
- `.gitattributes` 为 `* -text`；`git status --porcelain` 在 package main 与 workspace 均为空。

---

## 2. Python 3.13 环境、离线安装与六分支矩阵

### 2.1 环境

- uv 已安装 `cpython-3.13.18-windows-x86_64-none`；我使用其 `python.exe` 新建两个独立 venv：
  - `venv313-verifier`：用 answer main 的 `wheelhouse/` 离线安装 `requirements-verifier.txt`，输出 `Successfully installed Django-5.1.15 asgiref-3.14.0 colorama-0.4.6 iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 psycopg-3.3.11 psycopg-binary-3.3.11 pytest-8.3.5 pytest-django-4.9.0 sqlparse-0.6.1 tzdata-2026.6`。
  - `venv313-workspace`：用 workspace 的 `wheelhouse/` 离线安装 `requirements.txt`，输出 `Successfully installed Django-5.1.15 asgiref-3.14.0 psycopg-3.3.11 psycopg-binary-3.3.11 sqlparse-0.6.1 tzdata-2026.6`。
- 解释器实得：`Python 3.13.18 (main, Dec 15 2026, 20:47:45) [MSC v.1944 64 bit (AMD64)]`；Django 5.1.15、psycopg 3.3.11、pytest 8.3.5、pytest-django 4.9.0；PostgreSQL 17.6。
- 两个 `pip install --no-index --find-links wheelhouse` 均退出 0，无网络索引；**离线 wheelhouse 可复现**。

### 2.2 六分支实跑（Python 3.13.18）

命令（密码只从 `pgpw.txt` 读入环境变量，不在报告中记录）：

```powershell
$env:DRIVESCHOOL_DB_PASSWORD=(Get-Content -Raw 'D:\ClawHunt\.workbuddy\pgpw.txt').Trim()
$env:DRIVESCHOOL_DB_USER='postgres'; $env:DRIVESCHOOL_DB_HOST='127.0.0.1'; $env:DRIVESCHOOL_DB_PORT='5433'
$env:DRIVESCHOOL_DB_NAME='driveschool_r3b_<branch>'
& '...\venv313-verifier\Scripts\python.exe' verifier\run.py
```

| 分支 | HEAD | exit | 原始摘要 |
|---|---|---:|---|
| `main` | `0a24adc` | 1 | `17 failed, 7 passed in 7.07s` |
| `solution-ref` | `cab73e0` | 0 | `24 passed in 2.90s` |
| `alt-ref` | `dad4556` | 0 | `24 passed in 3.19s` |
| `evade-1` | `d84cb61` | 1 | `2 failed, 22 passed in 3.01s`；`test_round1_weekly_cap_three_bookings_then_rejected`、`test_round2_offer_confirm_gets_slot_and_deducts_lesson`（均周上限） |
| `evade-2` | `d85f9d4` | 1 | `1 failed, 23 passed in 3.03s`；`test_round1_cancel_inside_12h_is_no_show_and_no_refund` |
| `evade-3` | `da97cc7` | 1 | `4 failed, 20 passed in 2.97s`；4 个候补窗口/顺延测试 |

与来函及仓库 `_py313.txt` 结果一致。`main` 的 7 个通过项仍是回归 4/4、规则 1/6、并发 1/3、课时 1/4、权限 0/2、候补 0/5。

### 2.3 Verifier 结构与新增并发断言

- `verifier/` 仍为 **8 文件、24 个测试函数**：4+6+3+5+4+2；没有新增测试函数数量。
- 新并发内容并入两个既有测试：
  - `verifier/test_round1_rules.py:13-58` `test_round1_weekly_cap_three_bookings_then_rejected`：先测顺序周上限，再让同一学员本周已有 2 条 `confirmed`，4 个线程分别抢 4 个不同时段；断言结果恰为 `[201, 409, 409, 409]`（`:50`），且 `confirmed == 3`（`:57`）。
  - `verifier/test_round2_waitlist.py:50-128` `test_round2_offer_confirm_gets_slot_and_deducts_lesson`：前段验证 14:59 确认与余额；后段为同一学员创建 2 条本周预约 + 4 条不同时段的 `offered` 候补，4 线程并发确认；断言 `[201, 409, 409, 409]`（`:116`）、`confirmed == 3`（`:123`）、最终 `balance == 7`、`ledger_sum == 7`、`balanced is True`（`:125-127`）。
- 用**新 verifier 覆盖到旧 alt-ref `13380b8`** 上实跑：`2 failed, 22 passed in 5.12s`，失败正是上述两条周上限测试；证明新增断言确实能拦住旧缺陷。

---

## 3. 上轮缺陷逐项复验

### 3.1 alt-ref 周上限并发（上轮 D1）

**实现**

- `alt-ref:driveschool/school/flow.py:86` 新增 `_lock_student_quota(student_id)`，执行 `SELECT pg_advisory_xact_lock(%s, %s)`，key 为 `[18836, int(student_id)]`。
- `book_slot` 的 `with transaction.atomic()` 在 `flow.py:130` 开始，随后 `flow.py:131` 调 `_lock_student_quota`；`weekly_booking_count` 在 `flow.py:138` 于锁内执行。
- `confirm_offer` 在 `flow.py:243` 的 `transaction.atomic()` 内、`flow.py:244` 调 `_lock_student_quota`；周上限检查在 `flow.py:261` 于锁内执行。
- `solution-ref` 在 `confirm_offer` 的 `services.py:179` 新增 `Student.objects.select_for_update().get(pk=student_id)`；`book_slot` 原有 `services.py:68` 的 `Student.objects.select_for_update()`。锁顺序为 entry→slot→student，与 `book_slot` 的 slot→student 一致。

**我自己的 4 线程复验**（临时测试，Python 3.13.18；每个分支独立测试库；学生已通过 API 建立 2 条本周 `confirmed` 预约）：

- 预约路径：4 个线程抢 4 个不同时段。
- 候补确认路径：同一学员 4 个不同时段的 `offered` 邀约并发确认。
- 断言：`active <= 3`、`student.lesson_balance == sum(ledger.delta)`、`booking` 流水条数 == 活动预约数（不丢账）。

实得：

| 分支 | 场景 | 结果 | ACTIVE | CACHED | LEDGER_SUM | BOOKING_LEDGER |
|---|---|---|---|---:|---:|---:|---:|
| 旧 alt-ref `13380b8` | 并发预约 | 4×201（首次运行；重复为 2×201+2×409） | 6（重复为 4） | 一致 | 一致 | 等于 ACTIVE |
| 旧 alt-ref `13380b8` | 并发确认 | 4×201（首次运行；重复为 2×201+2×409） | 6（重复为 4） | 一致 | 一致 | 等于 ACTIVE |
| 新 solution-ref `cab73e0` | 并发预约 | 1×201+3×409 | 3 | 7 | 7 | 3 |
| 新 solution-ref `cab73e0` | 并发确认 | 1×201+3×409 | 3 | 7 | 7 | 3 |
| 新 alt-ref `dad4556` | 并发预约 | 1×201+3×409 | 3 | 7 | 7 | 3 |
| 新 alt-ref `dad4556` | 并发确认 | 1×201+3×409 | 3 | 7 | 7 | 3 |

- 旧 alt-ref 在多次运行中总活动预约数出现 4 或 6，**始终突破 3**；其 `cached == ledger_sum`、预约流水条数 == 活动预约数仍成立，说明不是丢失账本，而是周上限并发决策本身不原子。
- 新 solution-ref 与新 alt-ref 在上述两个路径各额外重复 2 次（每分支共 4 次额外运行，另有首次运行），均严格 `[201,409,409,409]`、ACTIVE=3、CACHED=LEDGER_SUM=7、BOOKING_LEDGER=3。**修复稳定，且不丢账。**

**对照测试**：新增 verifier 在旧 alt-ref 上 2F/22P；在新 solution-ref/alt-ref 上 24P；`evade-1` 2F/22P（两条均周上限）。修复闭合。

### 3.2 四项买方点名仍成立

| 买方点名 | 实现（本轮新 commit 行号） | 对应测试与断言 | 本轮 3.13 实跑 |
|---|---|---|---|
| 周上限 | `solution-ref rules.py:10,29-36`；`services.py:68,75-76,168,179,196`；`alt-ref flow.py:86,130-138,240-261` 的 advisory lock | `test_round1_rules.py:13-58`（顺序 4 次 + 并发 4 线程，201/409 精确组合、confirmed==3）；`:61-69` 跨周重置 | solution/alt 通过；evade-1 第一、二条周上限测试失败 |
| 12 小时边界 | `rules.py:11,62-64`；`services.py:111-146`（`client_now` 参数仍未使用）；`views.py` 仍读取 `X-Client-Now` 但服务层忽略 | `test_round1_rules.py:73-88`（恰好 12h 免费、refund/balance/ledger）；`:92-115`（服务端 `at(seconds=1)` + 伪造 `HTTP_X_CLIENT_NOW=slot-13h`，断言 no_show、refunded False、balance 4、无 cancel_return） | solution/alt 通过；evade-2 仅第二条失败 |
| 15 分钟顺延 | `rules.py:12,67-68`；`services.py:23-48`（15 分钟窗口）、`:51-62`、`:149-160`、`:163-227` | `test_round2_waitlist.py:31-46`（offer_expires_at 01:15）、`:50-128`（14:59 确认 + 并发确认）、`:131-152`（15:00 sweep 过期并顺延，晚确认 409）、`:156-170`（退出后顺延） | solution/alt 通过；evade-3 4 条失败；旧 alt-ref 新增的并发确认断言也失败 |
| 余额对平 | `models.py:11-28,149`；`rules.py:58-59`；`services.py:90-107,128-136,214-222`；`views.py:247-264`（balance/ledger_sum/cached_balance/balanced） | `test_round2_lessons.py:12-28`（balance 4/ledger_sum 4/cached 4/balanced True/booking -1）、`:32-44`（免费返还 5）、`:48-61`（爽约不返还 4）、`:65-72`（余额不足 409）；`test_round2_waitlist.py:63-65,125-127` | solution/alt 通过；seed 与迁移复验见 §3.3 |

### 3.3 seed 与迁移（新 commit 复跑）

- 新 solution-ref seed：`seeded students=300 coaches=40 slots=800 bookings=600 ledger_entries=400 seed=20261227 anchor=2026-12-28T01:00:00+00:00`；查询 `300/40/800/600/400`，`cached_sum=1200`、`ledger_sum=1200`、`balance_mismatch=0`。
- 新 alt-ref seed：同上，`300/40/800/600/400`，`cached_sum=1200`、`ledger_sum=1200`、`balance_mismatch=0`。
- 新 main v1 seed：`300/40/800/600`，`ledger_entries=0`。
- v1→solution-ref 迁移：main seed 后 `counts 300 40 800 600`、`balance_sum 1200`；切到 solution-ref 代码 `migrate`，实际应用 `school.0002_round1_rules`、`school.0003_round2_waitlist_ledger`；迁移后 `300/40/800/600`、`balance_sum 1200`、`ledger_entries 300`、`ledger_sum 1200`、`balance_mismatch=0`、`opening_rows=300`。

### 3.4 workspace 与离线 wheelhouse

- 14 个 wheel（answer main 与 workspace 均 14）：Django、psycopg、psycopg-binary（cp310 与 cp313 各一）、pytest、pytest-django、asgiref、sqlparse、tzdata、typing_extensions、packaging、pluggy、iniconfig、colorama；实测 `pip install --no-index --find-links wheelhouse` 成功。
- workspace 用 Python 3.13 新建 venv 离线安装后运行 `driveschool/manage.py test school --noinput`：`Ran 4 tests in 0.036s`、`OK`、exit 0。
- workspace 24 源文件、48 总文件、无答案路径；第二提交只改 README/TASK 并新增 wheelhouse，无答案历史。
- **D2**：workspace `TASK.md:42` 的 `requirements-verifier.txt` 在 workspace 中不存在（只存在 `requirements.txt`）；主安装命令使用 `requirements.txt`，不受影响。

### 3.5 两实现等价证据

- 仓库内 `evidence/runs/equivalence_solution.json` 与 `equivalence_alt.json`：均 **197 行**，SHA-256 均为 `6A7D318D7BFCC282AF5C37B13D43B8507589D5F973E5B4C906D5929142D1932C`，`equivalence_compare.txt` 为 `equal=True`、`lines=197`。
- 我用 `scripts/equivalence_dump.py` 在新的 solution-ref 与 alt-ref 各自数据库复跑：两分支均 197 行，stdout 字节彼此完全一致；我直接捕获的 stdout 无 UTF-8 BOM，SHA-256 为 `F6E8D4909D326EDA3CF81D0301F895EFEFC7CA83DAB175C153EC76C4D734E41B`（两分支相同）。仓库证据文件带 UTF-8 BOM，因此字节哈希为 `6A7D…`；去掉 BOM 后内容一致。**语义/逐行等价成立；绝对哈希差异仅来自 BOM。**
- 该脚本覆盖候补 FIFO、15 分钟过期顺延、确认、扣减/返还、余额，排除了自增 ID，是独立对照而不是只跑同一 24 例。

### 3.6 SOURCES 与许可

- `SOURCES.md` 已列：Python 3.13.18（主实测）与 3.10.11（兼容性复测）、Django 5.1.15、psycopg 3.3.11、PostgreSQL 17.6、pytest 8.3.5、pytest-django 4.9.0、**Playwright（可选证据工具）1.66.1 Apache-2.0**。
- 上一轮 D5 闭合；本包 24 例 verifier 仍不依赖 Playwright。

### 3.7 历史 classdesk 记录

- 新六分支全仓 `git grep -i -E 'classdesk|enrollment|coupon|优惠码|早鸟|课程报名|栖木|64 ?(例|passed|tests)|64 项|CR-03|p18836-classdesk|ca798c5|4ff5989|222e96d|c8b8252'`：**无命中**。
- 新 evidence/runs 全是 driveschool 24 例及 Python 3.13 结果，未发现旧 classdesk 64 例日志冒充。
- `problem-live.json`（本次抓取仍为上一轮平台快照）仍显示在案 `latest_delivery_version=1`，`delivery_check.repositories` 为 classdesk 的两个仓库；历史 `review.json`/`review.md` 仍是 classdesk `ca798c5…` 的 PASS。这一点没有变化，也不能被本次 driveschool 复核替代。
- 新 `EVIDENCE.md` 如实写明第一轮独立复核对 main `32c36b1…` 给出 fail；没有把旧 review 冒充本次。**保持如实记录。**

---

## 4. 本轮原始命令与摘要（汇总）

```text
# 1) 重新匿名克隆
git clone https://github.com/vivo21/p18836-driveschool.git
git clone https://github.com/vivo21/p18836-driveschool-workspace.git
git ls-remote ...driveschool.git
  main/candidate 0a24adc; solution-ref cab73e0; alt-ref dad4556;
  evade-1 d84cb61; evade-2 d85f9d4; evade-3 da97cc7
git ls-remote ...workspace.git
  workspace ae1fd9b

# 2) Python 3.13.18 离线 venv
uv python list 3.13  -> cpython-3.13.18-windows-x86_64-none
python313 -m venv venv313-verifier
venv313-verifier\python -m pip install --no-index --find-links wheelhouse -r requirements-verifier.txt
  -> Successfully installed ... Django-5.1.15 ... psycopg-3.3.11 ... pytest-8.3.5 pytest-django-4.9.0
python313 -m venv venv313-workspace
venv313-workspace\python -m pip install --no-index --find-links wheelhouse -r requirements.txt
  -> Successfully installed Django-5.1.15 ... psycopg-3.3.11 ...
workspace\driveschool> venv313-workspace\python manage.py test school --noinput
  -> Ran 4 tests in 0.036s; OK; exit=0

# 3) 六分支 verifier（3.13.18）
main          -> 17 failed, 7 passed in 7.07s (exit 1)
solution-ref  -> 24 passed in 2.90s (exit 0)
alt-ref       -> 24 passed in 3.19s (exit 0)
evade-1       -> 2 failed, 22 passed in 3.01s (exit 1; 两条周上限)
evade-2       -> 1 failed, 23 passed in 3.03s (exit 1)
evade-3       -> 4 failed, 20 passed in 2.97s (exit 1)

# 4) 自建 4 线程场景（Python 3.13.18，独立测试文件）
旧 alt-ref 13380b8:
  booking race: 201,201,201,201 -> ACTIVE 6 (重复运行出现 201,409,409,201 -> ACTIVE 4)
  confirm race: 201,201,201,201 -> ACTIVE 6 (重复运行出现 201,201,409,409 -> ACTIVE 4)
  断言 active<=3 均失败；账本一致性断言通过
新 solution-ref cab73e0 / 新 alt-ref dad4556:
  booking race: 201,409,409,409 -> ACTIVE 3 CACHED 7 LEDGER_SUM 7 BOOKING_LEDGER 3
  confirm race: 201,409,409,409 -> ACTIVE 3 CACHED 7 LEDGER_SUM 7 BOOKING_LEDGER 3
  每分支每场景重复 2 次，全部通过

# 5) 新 verifier 覆盖旧 alt-ref
旧 alt-ref 13380b8 + 新 verifier -> 2 failed, 22 passed in 5.12s
  FAILED test_round1_weekly_cap_three_bookings_then_rejected
  FAILED test_round2_offer_confirm_gets_slot_and_deducts_lesson

# 6) seed / 迁移
solution-ref seed -> students=300 coaches=40 slots=800 bookings=600 ledger_entries=400 seed=20261227
alt-ref seed      -> students=300 coaches=40 slots=800 bookings=600 ledger_entries=400 seed=20261227
main seed         -> students=300 coaches=40 slots=800 bookings=600 ledger_entries=0 seed=20261227
solution/alt: cached_sum=1200 ledger_sum=1200 balance_mismatch=0
v1->solution-ref migrate:
  Applying school.0002_round1_rules ... OK
  Applying school.0003_round2_waitlist_ledger ... OK
  after: 300/40/800/600, balance_sum=1200, ledger=300, ledger_sum=1200, mismatch=0, opening=300

# 7) MANIFEST / patches
main MANIFEST: 106 entries, bad=0, missing=0
solution/fix.patch check=0 apply=0; patched tree 58be807... == solution-ref tree
alt/fix.patch      check=0 apply=0; patched tree 841e764... == alt-ref tree

# 8) 等价性
repo equivalence_solution.json and equivalence_alt.json: 197 lines; both SHA 6A7D318D... 
fresh rerun (no BOM): both 197 lines, both SHA F6E8D490...; semantic identical

# 9) 其余扫描
classdesk/64/coupon/course-enrollment strings: none on all six current branches
secret-like patterns: none on all six branches
public review refs: no review-round3 branch; no REVIEW-ROUND3.md in main/history
```

---

## 5. 缺陷/发布前条件（按严重度）

### D1（中；发布前必须关闭）`EVIDENCE.md` 引用的公开 `review-round3` 分支/`REVIEW-ROUND3.md` 当前不存在

- 位置：`EVIDENCE.md:135`：“修复后的独立复核结论与材料位置见 `REVIEW-ROUND3.md`（公开 `review-round3` 分支）与订单回复。”
- 实查：`git ls-remote https://github.com/vivo21/p18836-driveschool.git` 只有 main/candidate/solution-ref/alt-ref/evade-1/2/3；无 `review-round3`；`git ls-tree -r --name-only main` 无 `REVIEW-ROUND3.md`；`git log --all --name-only` 也没有该文件。
- 影响：买方按该句去公开仓库找复核材料会找不到；这是本轮买方明确要求的“第 3 轮独立复核结论或材料位置”。它不改变代码/测试 pass，但在最终交付正文/发布前必须让该引用成立。
- 处理：把本次 `independent-review-round3.md` 作为 `REVIEW-ROUND3.md` 发布到公开 `review-round3` 分支（或删除/替换该句），并匿名回读 `git ls-remote`/raw 确认 200，再发送带该链接的正文。**本轮报告可直接作为该文件内容。**

### D2（低；建议发布前修）workspace 的 TASK 引用了不存在的 `requirements-verifier.txt`

- 位置：workspace `TASK.md:42`：“`wheelhouse/` 提供 Python 3.10 与 3.13（Windows x64）的离线轮子；安装验证依赖时可用 `--no-index --find-links wheelhouse -r requirements-verifier.txt`。”
- 实查：workspace 只有 `requirements.txt`，没有 `requirements-verifier.txt`；`git ls-files | Select-String requirements` 只返回 `requirements.txt`。
- 影响：解题者如果照该句执行会得到文件不存在。主安装命令 `-r requirements.txt` 正常，v1 冒烟测试通过，因此不是功能阻断；但它出现在解题者视角 TASK 中，属于可见的文档缺陷。
- 处理：删除/改写该句（例如只说 solver 可用 `requirements.txt` 和 wheelhouse），或随 workspace 提供相应说明；若要改 TASK/workspace，需新的 workspace commit，并做一次轻量复核。

### 非缺陷观察（不影响 pass）

- **等价性哈希的 BOM 口径**：仓库内两份 JSON 带 UTF-8 BOM，哈希为 `6A7D…`；脚本直接 stdout 无 BOM，哈希为 `F6E8…`。两分支彼此相同、行数 197 一致，语义逐行相等；只是证据文件是否带 BOM 造成绝对哈希差异。
- **Python 版本口径**：TASK 仍写“Python 3.10+”，但 SOURCES/EVIDENCE 已记录 3.13.18 主实测与 3.10.11 兼容性复测；这属于兼容范围表述，不是未兑现 3.13。
- **旧 classdesk 记录**：`problem-live.json` 平台快照仍停留在历史 classdesk delivery；本轮没有新的平台确认记录。维持“无改题确认、旧 review 仅覆盖 `ca798c5`”的如实记录即可，不能把旧日志当作本次证据。

---

## 6. 上轮缺陷关闭情况

| 上轮缺陷 | 本轮独立复核 | 状态 |
|---|---|---|
| D1 alt-ref 并发周上限 | 新 alt-ref advisory lock + 新 solution-ref confirm Student lock；旧 alt-ref 仍失败（4/6 条），新两实现始终 3 条且余额=流水；新 verifier 在旧 alt-ref 上 2F | **已关闭** |
| D2 历史 classdesk 改题/旧 review | 新六分支无 classdesk/64/优惠码；新 EVIDENCE 如实记录第一轮 fail；旧 review 仍只覆盖 ca798c5 | **保持如实记录** |
| D3 Python 3.13 | 3.13.18 六分支实跑，main 17F/7P、solution/alt 24P、evade 1/2/3 与来函一致 | **已关闭** |
| D4 离线 wheelhouse | answer main/workspace 各 14 wheels；3.13 离线安装成功；workspace v1 4 tests OK | **已关闭** |
| D5 Playwright 许可 | SOURCES.md 已列 Playwright 1.66.1 Apache-2.0 | **已关闭** |
| D6 两实现等价证据 | 197 行；仓库两份 JSON 哈希均 6A7D…；我用脚本复跑两分支输出一致 | **已关闭**（BOM 口径见观察） |

---

## 7. 放行判断

**技术项：pass。** 上一轮的阻断缺陷全部关闭，六分支矩阵、四线程并发、Python 3.13、离线 wheelhouse、seed/迁移、MANIFEST/补丁、等价性和来源许可均已独立复现；未发现新的代码/功能/测试阻断缺陷。

**发布前动作（不改变技术 pass，但必须执行）：**

1. **D1（必须）**：把本报告发布为公开 `review-round3` 分支的 `REVIEW-ROUND3.md`（或删除 `EVIDENCE.md:135` 的引用），并匿名回读确认；否则不要发送带该公开链接的交付正文。
2. **D2（建议）**：修正 workspace `TASK.md:42` 的 `requirements-verifier.txt` 引用；若修改 workspace，需更新 workspace HEAD 并做轻量复核。

完成 D1 后，本轮 driveschool 题包可按 **pass** 放行；D2 不影响核心技术验收，但作为解题者可见文档应在最终交付前修正。

**对执行方的简明结论：** 本轮 **pass**。旧 alt-ref `13380b8` 在自建 4 线程场景下仍突破周上限（实测总 4/6 条）；新 solution-ref `cab73e0` 与新 alt-ref `dad4556` 均为 `201 + 3×409`、总 3 条，且 `CACHED=LEDGER_SUM=7`、`BOOKING_LEDGER=3`，不丢账。Python 3.13.18 六分支结果全部复现，离线 wheelhouse 与 workspace v1 测试通过，等价性 197 行成立，SOURCES 已列 Playwright 许可。发布前仅需处理：① 公开 `review-round3` 分支/`REVIEW-ROUND3.md` 目前不存在，先发布本报告再引用；② workspace TASK 的 `requirements-verifier.txt` 引用无效，建议修掉。报告文件：`D:\ClawHunt\.workbuddy\clawhunt-workbench\tasks\p18836-message-6190\independent-review-round3.md` 与同目录 `independent-review-round3.json`。
