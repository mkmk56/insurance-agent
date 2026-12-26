# 安心保 FastAPI 服务

本目录是基于 FastAPI + SQLAlchemy Async + PostgreSQL 的保险业务接口服务。接口按
《保险业务接口文档》实现，统一前缀为 `/api/v1`，启动后可在
`http://127.0.0.1:8001/docs` 查看 OpenAPI 文档。

## 已实现接口

| 模块 | 路径 | 说明 |
| --- | --- | --- |
| 认证 | `/api/v1/auth/register`、`login`、`refresh`、`logout` | 注册、登录、Refresh Token Cookie 刷新与退出 |
| 产品 | `/api/v1/products`、`/{product_id}`、`/{product_id}/pricing-schema` | 列表、分页、候选产品、详情、试算模板 |
| 保费试算 | `POST /api/v1/premium/calculate` | 基于产品绑定与 mock_config 的教学试算，并持久化报价 |
| 保险方案 | `/api/v1/insurance-plans` | 方案列表、当前方案、保存、详情、标记已投保 |
| 保单 | `/api/v1/policies` | 保单列表（含状态筛选）与详情 |
| 理赔 | `/api/v1/claims`、`/api/v1/claim-guides` | 理赔列表、详情、申请表 PDF、理赔指引 |
| 订单 | `/api/v1/orders` | 订单列表、幂等创建、详情、取消 |
| 会话 | `/api/v1/chat-threads` | 原有智能客服会话管理接口 |

需要登录的业务接口使用 `Authorization: Bearer <access_token>`。登录、注册和刷新
会在 HttpOnly Cookie 中写入 Refresh Token；退出登录会清除该 Cookie。

## 本地启动

```bash
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
```

数据库连接沿用 `.env` 中的 `DB_HOST`、`DB_PORT`、`DB_NAME`、`DB_USER`、
`DB_PASSWORD`。JWT 与 Cookie 可选配置如下（均有开发环境默认值）：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `JWT_SECRET_KEY` | 开发用默认值 | 生产环境必须替换 |
| `JWT_ALGORITHM` | `HS256` | JWT 签名算法 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `120` | Access Token 有效期 |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `30` | Refresh Token 有效期 |
| `REFRESH_COOKIE_NAME` | `refresh_token` | Refresh Cookie 名称 |
| `REFRESH_COOKIE_SECURE` | `false` | HTTPS 部署时设为 `true` |

## 数据库初始化

先启动 `deploy/docker-compose.yml` 中的 PostgreSQL，或使用已有的业务数据库。
`deploy/postgres/init/01-init-biz-schema.sql` 包含全部业务表、产品/费率种子数据
以及本次新增的 `insurance_plans.budget_note`、`insurance_plans.version` 字段。

对已按旧脚本初始化过的数据库，服务启动时会通过
`app/infra/schema_compat.py` 幂等补齐上述两个字段，无需手工重跑脚本。

## 代码结构

```text
app/
  common/       统一异常、分页模型、通用序列化工具
  core/         配置与日志
  infra/        数据库连接与 schema 兼容升级
  modules/
    auth/             用户、JWT、登录注册
    product/          产品接口
    pricing/          试算模板与 mock 保费试算
    insurance_plan/   保险方案与教学保单生成
    policy/           保单查询
    claim/            理赔查询、PDF 与理赔指引
    order/            投保订单
    chat_thread/      客服会话
```

健康检查接口为 `GET /health`。接口契约与状态码均以 OpenAPI 与业务文档为准。
