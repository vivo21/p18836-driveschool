# 【#09823 B5 需求变更·Django + Postgres·中等】driveschool 驾校约车题包

本仓库是 ClawHunt #18836 的含答案交付包，对应中标投标 bid 178688 承诺的 **driveschool 驾校约车系统两轮需求变更**：每周 3 次上限、12 小时取消边界、爽约 2 次冻结 7 天、候补 FIFO、15 分钟确认窗与超时顺延、课时包扣减/返还与流水对平。

## 两个使用面

| 使用面 | 仓库/分支 | 内容 |
|---|---|---|
| 干净初始 workspace | `https://github.com/vivo21/p18836-driveschool-workspace`，`workspace` 分支（无答案历史） | 只含 v1 工程、解题者 TASK/README、两份变更单、API/UI 契约、requirements 与离线 wheelhouse；无答案、verifier、证据或答案分支 |
| 出题交付包 | 本仓库 `main` | v1 工程、TASK、trajectory、题面契约、24 例 verifier、两套参考实现补丁、三类规避补丁、证据与授权 |

**不要把本仓库交给解题模型。** 本仓库包含 `solution/`、`alt/`、`verifier/`、`evidence/`、`trajectory.md` 与 `PACKAGING.md`。

## 分支

| 分支 | 内容 |
|---|---|
| `main` | 初始 v1 工程（24 个源文件）+ 题包文档 + 24 例 verifier + 两套补丁 + 证据 |
| `solution-ref` | 参考实现（32 个源文件）：PostgreSQL 行锁串行化 |
| `alt-ref` | 第二正确实现：唯一约束 + 条件更新 |
| `evade-1` | 规避：后端跳过每周上限（仅前端限次） |
| `evade-2` | 规避：12 小时边界信任 `X-Client-Now` 客户端时间 |
| `evade-3` | 规避：取消后直接把名额给下一位，无 15 分钟确认窗 |

## 快速运行

```powershell
git clone https://github.com/vivo21/p18836-driveschool driveschool-package
cd driveschool-package
git checkout solution-ref
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements-verifier.txt
$env:DRIVESCHOOL_DB_PASSWORD = "<本机 PostgreSQL 密码>"
$env:DRIVESCHOOL_DB_NAME = "driveschool_check"
$env:DRIVESCHOOL_DB_USER = "postgres"
.\.venv\Scripts\python.exe verifier\run.py -q
```

完整原始运行记录、环境版本与基线/规避矩阵见 [EVIDENCE.md](EVIDENCE.md)；打包与分支维护说明见 [PACKAGING.md](PACKAGING.md)。

## 目录

```text
driveschool/                 初始 v1 Django 工程（24 个源文件）
changes/                     两份变更单 CR-01 / CR-02
docs/                        API 契约与页面说明
verifier/                    8 个文件、24 个用例
solution/fix.patch           main -> solution-ref 的应用代码补丁
alt/fix.patch                main -> alt-ref 的应用代码补丁
wheelhouse/                  Python 3.10/3.13 Windows 离线轮子
evidence/runs/               六分支原始 pytest 输出
evidence/evasion/            三份规避补丁
trajectory.md                选题、两轮变更与测试矩阵
SOURCES.md / LICENSE         来源、依赖许可与原创授权
```
