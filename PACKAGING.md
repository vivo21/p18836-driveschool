# 打包、分支与复跑说明

## 1. 仓库隔离

- 含答案交付包：`https://github.com/vivo21/p18836-driveschool`（`main`、`solution-ref`、`alt-ref`、`evade-1/2/3`）。
- 干净初始 workspace：`https://github.com/vivo21/p18836-driveschool-workspace`，仅 `workspace` 分支（两个无答案提交：v1 工程 + 离线 wheelhouse），只含 v1 工程、解题者 TASK/README、两份变更单、API/UI 契约、requirements、迁移与确定性 seed；无答案/verifier/证据路径或答案分支。
- 给解题模型只提供独立 workspace 仓库；不提供本仓库或任何答案分支。

## 2. 分支内容

- `main`：v1 应用代码（24 个源文件）+ 题面/契约/verifier/证据/补丁。
- `solution-ref`：v1 + 8 个新增源文件（`services.py`、`rules.py`、0002/0003 迁移、`expire_offers.py`、3 个页面模板），共 32 个 `driveschool/` 源文件。
- `alt-ref`：不复制 `services.py`/`rules.py`，以 `flow.py` 实现唯一约束 + 条件更新；同一份 verifier 24/24。
- `evade-1/2/3`：各在参考实现上注入一条定向缺陷，用于证明 verifier 的区分度。

## 3. 补丁边界

`solution/fix.patch` 与 `alt/fix.patch` 只覆盖 `driveschool/` 应用代码与迁移，不包含 verifier、证据、文档与 `MANIFEST.sha256`。在 `main` 上应用后，应用代码目录与对应参考分支一致；需要重算清单时运行 `python scripts/update_manifest.py`。

```powershell
git apply --check solution/fix.patch
git apply solution/fix.patch
```

## 4. 验证入口

```powershell
$env:DRIVESCHOOL_DB_PASSWORD = "<本机 PostgreSQL 密码>"
$env:DRIVESCHOOL_DB_NAME = "driveschool_verify"
$env:DRIVESCHOOL_DB_USER = "postgres"
$env:DRIVESCHOOL_DB_HOST = "127.0.0.1"
$env:DRIVESCHOOL_DB_PORT = "5433"
.\.venv\Scripts\python.exe verifier\run.py -q
```

测试使用真实 PostgreSQL 17.6 的临时数据库并在结束后销毁；不使用 SQLite，不依赖本机缓存或任务目录。并发用例使用 2 个真实线程与数据库连接。

两仓库均提供 `wheelhouse/`（Python 3.10 与 3.13 Windows x64 轮子），离线安装命令：`.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements-verifier.txt`（workspace 只有 `requirements.txt`）。

## 5. 清单

在目标分支工作树运行 `python scripts/update_manifest.py` 生成 `MANIFEST.sha256`；`main` 的清单记录本分支文件。补丁应用后清单需要重算，不要拿 main 清单校验参考分支。
