# Architecture / 系统架构

## 1. 总体数据流与信任边界

```mermaid
flowchart LR
    subgraph Collect["采集与合规打包（本地）"]
        C1["crawler-core + adapters"] --> P1["site-pack-v1 (manifest + SHA-256)"]
        P1 --> ING["galleryedge_ingest (许可/去重校验)"]
    end

    subgraph Storage["索引与对象存储"]
        ING --> DB["Turso / libSQL / SQLite (主索引 + FTS5)"]
        ING --> SR["storage-router (R2 / S3 / 本地冷热分层)"]
    end

    subgraph Edge["公开检索边缘层"]
        DB -->|Hrana v2 HTTP Pipeline| EW["edge-worker (Cloudflare Worker / WSGI 参考实现)"]
        SR --> EW
        EW --> USER["只读访客 / API 密钥配额"]
    end

    subgraph Ops["运维控制面（严格仅 127.0.0.1）"]
        PANEL["galleryedge_panel (FastAPI + Web UI)"] --> VAULT["AES-256-GCM 密库 (scrypt KDF)"]
        PANEL --> DB
        PANEL --> BAK["备份 / 恢复 / 健康巡检 / 审计日志"]
    end
```

## 2. 模块职责（Monorepo 分层）

| 包路径 | 模块 | 核心职责 |
| --- | --- | --- |
| `packages/db-turso` | `galleryedge_db` | 统一 DB 抽象：`HranaClient`（纯 Python Hrana v2 `/v2/pipeline` 事务批处理）与 `SqliteClient` 同构接口，配合 `FTS5Dialect` / `TursoFTSDialect` 双检索方言 |
| `packages/panel` | `galleryedge_ops` / `galleryedge_panel` | 127.0.0.1 图形化运维控制面：AES-256-GCM 凭据密库（明文不落盘/不进日志）、TOTP/角色鉴权、配置 Schema 校验、备份与回滚、CF 发布与健康告警 |
| `packages/pack-format` | `galleryedge_pack` | 标准化 `site-pack-v1` 导入导出契约与内容校验 |
| `packages/crawler-core` & `crawler-adapters` | `galleryedge_crawl` | 并发限速抓取核心 + 许可边界过滤（仅收可再分发许可） |
| `packages/storage-router` | `galleryedge_storage` | 对象存储路由（R2 / S3 / 本地热冷层切换） |
| `packages/edge-worker` | `galleryedge_edge` & `worker/` | 公开只读站点与 JSON API（带 API Key 哈希校验与配额限流） |
| `packages/demo-data` | `galleryedge_demo` | 确定性合成演示数据集生成器（零真实账号依赖，支撑全部 CI 与压测） |

## 3. 关键架构决策（ADR 摘要）

1. **主索引选用 Turso/libSQL + 本地 SQLite 同构接口**：本地开发、回归测试（211+ 用例）与单机部署零外部依赖，线上切 Turso 仅改连接串，无需重写 SQL 或 ORM。
2. **控制面与数据面物理隔离**：运维面板默认仅绑定 `127.0.0.1`，敏感凭据经 `scrypt` 派生密钥 + `AES-256-GCM` 密文落盘，并向日志脱敏器注册掩码。
3. **测试全量合成化**：所有自动化测试与性能基准（见 [BENCHMARKS.md](BENCHMARKS.md)）均基于 `galleryedge_demo` 确定性合成数据，杜绝测试依赖真实第三方站点或密钥。
