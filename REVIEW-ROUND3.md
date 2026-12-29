# p18836 / message 6190：driveschool 发布前最终闭环复核

- **最终结论：pass。D1、D2、E1 全部关闭，defects=[]，可以放行。**
- **受审 main commit：`ababa7b675a55573a71196d08da2d12085650674`**
- **复核分支：`review-round3`（当前分支 commit `b1e034a21fae8a6aa1c69f4f8523143cd2f00bbf`；待发布方用本最终报告覆盖后再更新该分支）**
- **workspace HEAD：`fa5470416a544edb4fe85d9ca8a2a50b5edf0582`**
- 复核时间：2026-12-30T01:57:38+08:00
- 复核方式：匿名 `git ls-remote`、对 main 新 commit 匿名 fetch/worktree 回读、逐文件实算 MANIFEST；D1/D2 的匿名回读与 Python 3.13 离线安装/v1 冒烟沿用上一轮已完成的独立实跑（代码分支 SHA 未变）。未修改公开仓库。

---

## 0. 最终闭环结论

### E1 关闭：MANIFEST 实算 107 项、bad=0、missing=0

`git ls-remote` 确认：

- `main` / `HEAD` / `candidate` = `ababa7b675a55573a71196d08da2d12085650674`；
- `solution-ref` = `cab73e0b2bd59663c5197aad49b63d01cb19adeb`（未变）；
- `alt-ref` = `dad4556b63655f9dd2cf75c4de6a3c8906980741`（未变）；
- `evade-1` = `d84cb6193caec74c44dcd8fe8cf6eb8baca26e71`（未变）；
- `evade-2` = `d85f9d45cf19c1a9dc6adf7ca5c0df3d2030854b`（未变）；
- `evade-3` = `da97cc74c9df6e9775e4d37f842ae88fb847ce6e`（未变）；
- `review-round3` = `b1e034a21fae8a6aa1c69f4f8523143cd2f00bbf`。

对 `ababa7b` 的匿名回读：

```text
manifest entries 107 bad 0 missing 0
```

- `evidence/runs/workspace_public_offline.txt` 的实际 SHA-256 为 `230520d8c53df7564568879eaf217f558b82d80d0de6d60fe2b068a42bfbda7a`，与 `MANIFEST.sha256:76` 完全一致。
- 文件内容已更新为：
  - `head: fa5470416a544edb4fe85d9ca8a2a50b5edf0582`；
  - `log: fa54704 docs(workspace): remove unavailable requirements-verifier reference from solver TASK`、`bbfc436 docs: document runserver bind 0.0.0.0:8212`、`ae1fd9b workspace: add offline wheelhouse and offline install instructions`、`9ec98b2 driveschool v1 initial workspace`；
  - `root_commits: 9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1`；
  - `source_files: 24`、`wheelhouse_files: 14`、`answer_paths:` 为空、`verifier_ref_in_TASK:` 为空；
  - `offline_install_exit=0`、`smoke_exit=0`、`OK`。
- 实际 diff 核对：`c0272f6cf35fd7a65f9cc65195e9afeadd81bf8b..ababa7b675a55573a71196d08da2d12085650674` **只修改了 `evidence/runs/workspace_public_offline.txt`**；`MANIFEST.sha256` 在本区间没有 diff，因为新证据文件的哈希正好等于 `c0272f6` 清单中已经写入的 `230520d8…`。结果正确，E1 关闭。

### D1 关闭（复查记录）

- 公开分支 `review-round3@b1e034a21fae8a6aa1c69f4f8523143cd2f00bbf` 存在；
- 含 `REVIEW-ROUND3.md`、`REVIEW-ROUND3.json`、`REVIEW-CLASSDESK-ROUND3.md`、`REVIEW-CLASSDESK-ROUND3.json`；
- 四个文件匿名 raw 与 GitHub blob 回读均 `HTTP 200`；classdesk 历史文件已明确标注 `ca798c5…`，不会与本次 driveschool 混淆。

### D2 关闭（复查记录）

- workspace 重新匿名 clone，HEAD `fa5470416a544edb4fe85d9ca8a2a50b5edf0582`；
- `TASK.md` 已改为 `pip install --no-index --find-links wheelhouse -r requirements.txt`，不再引用 workspace 不存在的 `requirements-verifier.txt`；
- 48 个文件（24 个 `driveschool/` 源文件、14 个 wheel），无 `solution/alt/verifier/evidence/MANIFEST/*.patch/evade-*/trajectory/PACKAGING/SELF-CHECK` 路径；
- Python 3.13.18 新建 venv 离线安装 `requirements.txt` 成功，退出码 0；`driveschool/manage.py test school --noinput` 为 `Ran 4 tests in 0.036s`、`OK`、退出码 0。

### 技术交付状态

- `0a24adc..c0272f6` 除 MANIFEST 外只改 `EVIDENCE.md`；`c0272f6..ababa7b` 只改 `evidence/runs/workspace_public_offline.txt`。应用代码、verifier 与五个答案分支 SHA 均未变。
- 上一轮独立实跑的 Python 3.13.18 六分支矩阵继续有效：main 17F/7P；solution-ref/alt-ref 各 24P；evade-1 2F/22P（两条均周上限）；evade-2 1F/23P；evade-3 4F/20P。verifier 8 文件 24 例。
- 自建 4 线程场景：旧 alt-ref `13380b8` 突破周上限（总 4/6 条）；新 solution-ref `cab73e0` 与新 alt-ref `dad4556` 均为 1×201+3×409、ACTIVE=3，`CACHED=LEDGER_SUM=7`、`BOOKING_LEDGER=3`，不丢账。
- 离线 wheelhouse、seed/迁移、补丁树、等价性 197 行、SOURCES Playwright 许可、历史 classdesk 记录均已独立复验（详见上一轮报告内容与本轮文件）。

---

## 1. 本轮命令与原始摘要

```text
git ls-remote https://github.com/vivo21/p18836-driveschool.git
  main/candidate ababa7b; review-round3 b1e034a;
  solution-ref cab73e0; alt-ref dad4556; evade-1 d84cb61; evade-2 d85f9d4; evade-3 da97cc7

git fetch origin main -> FETCH_HEAD ababa7b675a55573a71196d08da2d12085650674
git worktree add --detach <final> ababa7b675a55573a71196d08da2d12085650674
git rev-parse HEAD -> ababa7b675a55573a71196d08da2d12085650674

git diff --stat c0272f6..ababa7b
  evidence/runs/workspace_public_offline.txt | 15 +++++++++++----
  1 file changed, 11 insertions(+), 4 deletions(-)
git diff --name-status c0272f6..ababa7b
  M evidence/runs/workspace_public_offline.txt

cat evidence/runs/workspace_public_offline.txt
  head: fa5470416a544edb4fe85d9ca8a2a50b5edf0582
  log: fa54704 ...; bbfc436 ...; ae1fd9b ...; 9ec98b2 ...
  root_commits: 9ec98b24c4dbcf01124ed09ff9f603fdc2cafdd1
  source_files: 24; wheelhouse_files: 14; answer_paths: (empty)
  verifier_ref_in_TASK: (empty)
  offline_install_exit=0; smoke_exit=0; OK

MANIFEST recomputation
  entries 107; bad 0; missing 0
  evidence/runs/workspace_public_offline.txt actual SHA-256
  230520d8c53df7564568879eaf217f558b82d80d0de6d60fe2b068a42bfbda7a
  == MANIFEST.sha256:76
```

---

## 2. 最终放行

**最终 verdict：pass。** D1、D2、E1 全部 closed，defects 为空，无剩余发布前条件。

发布方可以：

1. 将本最终 `independent-review-round3.md` / `.json` 覆盖到 `review-round3` 分支（会生成该分支的新 commit）；
2. 推送后匿名回读确认分支新 commit 与四个文件可达；
3. 按既有订单回复发送最终材料。

不需要再改应用代码或 verifier，也不需要重跑六分支矩阵。

**对执行方的简明结论：** E1 已关闭：匿名回读 main `ababa7b675a55573a71196d08da2d12085650674`，MANIFEST 实算 **107 项、bad=0、missing=0**，`workspace_public_offline.txt` 已更新为 `fa54704…` 并含 TASK 修正/离线安装 exit 0/v1 冒烟 OK；`c0272f6..ababa7b` 实际只改该证据文件（MANIFEST 未变，因新文件哈希已匹配清单中的 230520d8…）。D1/D2/E1 全部关闭，最终 **pass**，defects=[]。报告已覆盖写至 `independent-review-round3.md/.json`。
