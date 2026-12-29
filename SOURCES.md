# 来源、依赖许可与合成数据说明

## 1. 原创与合成

- `driveschool` 工程、TASK、两份变更单、API/UI 契约、verifier、参考解、第二实现、规避样本和全部证据均为本单原创编写，未复制任何第三方业务代码或真实驾校数据。
- 演示数据全部由 `seed_school` 以 `SEED=20261227` 生成：300 名学员、40 名教练、800 个时段、600 条预约；参考分支另有 400 条合成课时流水。姓名、邮箱域 `example.test`、车牌、时段与金额均为虚构，不含真实个人信息或有效凭证。
- 授权范围覆盖 AI 模型训练与评测，并允许为题目使用进行改写、补丁化与再分发。

## 2. 运行依赖

| 依赖 | 本机实测版本 | 许可 |
|---|---|---|
| Python | 3.13.18（主实测）与 3.10.11（兼容性复测） | PSF License |
| Django | 5.1.15 | BSD-3-Clause |
| psycopg / psycopg-binary | 3.3.11 | LGPL-3.0 |
| PostgreSQL | 17.6 | PostgreSQL License |
| pytest | 8.3.5 | MIT |
| pytest-django | 4.9.0 | BSD-3-Clause |
| Playwright（可选证据工具） | 1.66.1（未作为 24 例 verifier 的必需依赖） | Apache-2.0 |

投标提到的 Python 3.13 已通过本机 uv 安装的 3.13.18 实际执行六分支 verifier，同时保留 Python 3.10.11 兼容性复测；代码使用 Python 3.10+ 兼容语法。Playwright 为可选的证据工具，本包的 24 例 verifier 不依赖浏览器；其 Apache-2.0 许可证在此列明。

## 3. 许可证

本仓库原创内容采用 MIT License，见 `LICENSE`。依赖库遵循各自上游许可证，不在本仓库内再分发其源码。
