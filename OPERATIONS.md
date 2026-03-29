# 智能医疗数据处理系统 — 操作手册

> **Smart Medical IoT Data Processing System — Operations Guide**

---

## 目录

1. [系统概述](#1-系统概述)
2. [环境要求](#2-环境要求)
3. [快速部署](#3-快速部署)
4. [系统架构详解](#4-系统架构详解)
5. [服务端口总览](#5-服务端口总览)
6. [各服务详细说明](#6-各服务详细说明)
7. [前端仪表盘使用](#7-前端仪表盘使用)
8. [API 接口文档](#8-api-接口文档)
9. [数据流与消息链路](#9-数据流与消息链路)
10. [环境变量配置](#10-环境变量配置)
11. [常用运维操作](#11-常用运维操作)
12. [故障排查](#12-故障排查)
13. [扩展与二次开发](#13-扩展与二次开发)

---

## 1. 系统概述

本系统是一个 **三层边缘-云架构** 的智能医疗 IoT 数据处理平台，实现从可穿戴设备到云端的全链路数据采集、处理、分析与可视化。

### 核心能力

| 能力 | 说明 |
|------|------|
| 🏥 设备模拟 | 模拟多患者可穿戴设备，生成心率/血氧/血压/体温/步数等生理数据 |
| 📡 边缘计算 | 边缘网关实时订阅 MQTT 数据，执行异常检测与数据预处理 |
| ☁️ 云微服务 | 8 个独立微服务，覆盖用户、设备、数据、分析、报告、通知、ML 推理 |
| 📊 实时监控 | Web 仪表盘展示实时患者监测、趋势图表、告警记录 |
| 🚨 智能告警 | 阈值检测 + 统计异常检测，三级告警（YELLOW/ORANGE/RED） |
| 🤖 ML 推理 | 集成异常检测、健康评分、趋势预测等机器学习模型 |

### 技术栈

- **语言**: Python 3.11
- **Web 框架**: Flask + Flask-CORS + Flask-Sock
- **消息队列**: MQTT (Mosquitto) + Apache Kafka
- **数据库**: PostgreSQL (关系型) + TDengine (时序) + Redis (缓存)
- **搜索引擎**: Elasticsearch 8.11
- **对象存储**: MinIO (S3 兼容)
- **前端**: 原生 HTML/JS + Chart.js
- **部署**: Docker Compose

---

## 2. 环境要求

| 组件 | 最低版本 | 说明 |
|------|---------|------|
| Docker | 20.10+ | 容器运行时 |
| Docker Compose | v2.0+ | 服务编排 |
| 内存 | 8GB+ | 所有服务同时运行需要较多内存 |
| 磁盘 | 20GB+ | 镜像 + 数据卷 |
| CPU | 2 核+ | 建议 4 核以上 |
| 操作系统 | Linux / macOS / Windows (WSL2) | 推荐 Linux |

---

## 3. 快速部署

### 3.1 克隆项目

```bash
git clone https://github.com/Tiankaixuan/medical-system.git
cd medical-system
```

### 3.2 一键启动

```bash
cd deploy/docker-compose
docker-compose up -d
```

> 首次启动需要拉取镜像和构建服务，约需 5-10 分钟（取决于网络速度）。

### 3.3 验证服务状态

```bash
# 查看所有容器状态
docker-compose ps

# 查看日志
docker-compose logs -f --tail=50
```

### 3.4 启动设备模拟器

设备模拟器需要 MQTT broker 已运行。在 docker-compose 启动后：

```bash
# 方式一：作为容器运行（已包含在 docker-compose 中）
# 自动启动，无需额外操作

# 方式二：本地 Python 运行（开发调试用）
cd device-simulator
pip install -r requirements.txt
MQTT_BROKER=localhost MQTT_PORT=1883 NUM_PATIENTS=5 python device_simulator.py
```

### 3.5 访问仪表盘

打开浏览器访问：**http://localhost:8080**

使用以下演示账号登录：

| 用户名 | 密码 | 角色 |
|--------|------|------|
| `admin` | `admin123` | 管理员 |
| `doctor` | `doctor123` | 医生 |
| `patient` | `patient123` | 患者 |

> ⚠️ 如果后端 API 不可用，前端会自动进入 Demo 模式（本地模拟数据）。

### 3.6 停止服务

```bash
cd deploy/docker-compose
docker-compose down

# 停止并删除数据卷（完全重置）
docker-compose down -v
```

---

## 4. 系统架构详解

```
┌─────────────────────────────────────────────────────────────────┐
│                      前端展示层 (Frontend)                       │
│                   Dashboard (http://localhost:8080)              │
└───────────────────────────┬─────────────────────────────────────┘
                            │ REST API / WebSocket
┌───────────────────────────▼─────────────────────────────────────┐
│                    云服务层 (Cloud Services)                      │
│                                                                 │
│  ┌──────────┐ ┌─────────────┐ ┌──────────────┐ ┌────────────┐  │
│  │ API 网关  │ │ 用户服务    │ │ 设备服务     │ │ 数据接收   │  │
│  │ :5000    │ │ :5001       │ │ :5002        │ │ :5003      │  │
│  └──────────┘ └─────────────┘ └──────────────┘ └────────────┘  │
│  ┌──────────────┐ ┌────────────┐ ┌────────────────┐ ┌────────┐ │
│  │ 分析服务     │ │ 报告服务   │ │ 通知服务       │ │ ML推理 │ │
│  │ :5004        │ │ :5005      │ │ :5006          │ │ :5007  │ │
│  └──────────────┘ └────────────┘ └────────────────┘ └────────┘ │
│                                                                 │
│  ┌──────────┐ ┌─────┐ ┌──────────┐ ┌───────┐ ┌────┐ ┌───────┐ │
│  │PostgreSQL│ │Redis│ │ TDengine │ │ Kafka │ │ ES │ │ MinIO │ │
│  │ :5432    │ │:6379│ │ :6030    │ │ :9092 │ │9200│ │9000/1 │ │
│  └──────────┘ └─────┘ └──────────┘ └───────┘ └────┘ └───────┘ │
└─────────────────────────────────────────────────────────────────┘
                            │ MQTT
┌───────────────────────────▼─────────────────────────────────────┐
│                       边缘层 (Edge Layer)                        │
│  ┌──────────────┐  ┌─────────────────┐  ┌────────────────────┐  │
│  │ 边缘网关     │  │ 设备模拟器     │  │ MQTT Broker        │  │
│  │ (异常检测)   │  │ (5名患者)      │  │ (Mosquitto :1883)  │  │
│  └──────────────┘  └─────────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 数据流向

```
设备模拟器 → MQTT (medical/vitals/{patient_id})
         → 边缘网关 (订阅 medical/vitals/#，执行异常检测)
         → Kafka (raw-data / alerts 主题)
         → 数据接收服务 (存储到 PostgreSQL / TDengine)
         → 通知服务 (WebSocket 推送到前端)
         → 前端仪表盘 (实时渲染)
```

---

## 5. 服务端口总览

### 基础设施

| 服务 | 容器名 | 端口 | 说明 |
|------|--------|------|------|
| MQTT Broker | mosquitto | 1883 | IoT 消息代理 |
| Kafka | kafka | 9092 | 事件流（KRaft 模式，无 ZooKeeper） |
| PostgreSQL | postgres | 5432 | 关系数据库 |
| Redis | redis | 6379 | 缓存与会话 |
| TDengine | tdengine | 6030/6041 | 时序数据库 |
| Elasticsearch | elasticsearch | 9200 | 全文搜索 |
| MinIO | minio | 9000/9001 | 对象存储/管理面板 |

### 业务服务

| 服务 | 容器名 | 端口 | 说明 |
|------|--------|------|------|
| API 网关 | api-gateway | 5000 | 统一入口，路由 + JWT + 限流 |
| 用户服务 | user-service | 5001 | 认证与用户管理 |
| 设备服务 | device-service | 5002 | 设备注册与心跳 |
| 数据接收 | data-ingest | 5003 | 数据入库 + 告警存储 |
| 分析服务 | analysis-service | 5004 | 健康评分 + 趋势分析 |
| 报告服务 | report-service | 5005 | AI 辅助报告生成 |
| 通知服务 | notification-service | 5006 | WebSocket/SMS/邮件通知 |
| ML 推理 | ml-inference | 5007 | 模型服务与 A/B 测试 |
| 前端面板 | frontend | 8080 | Web 仪表盘 |

---

## 6. 各服务详细说明

### 6.1 设备模拟器 (device-simulator)

**功能**: 模拟多个患者的可穿戴设备，生成逼真的生理数据。

**模拟的生理指标**:

| 指标 | 正常范围 | 异常场景 |
|------|---------|---------|
| 心率 (HR) | 60-100 bpm | 心动过速 (>100)、心动过缓 (<60) |
| 血氧 (SpO₂) | 95-100% | 低血氧 (<90%) |
| 血压 (BP) | 90-140/60-90 mmHg | 高血压 (>140/90) |
| 体温 (Temp) | 36.0-37.5°C | 发热 (>38°C) |
| 步数 (Steps) | 按时间段累加 | — |

**特性**:
- 昼夜节律模拟（夜间心率降低）
- 5% 概率触发异常场景（可配置）
- 每个患者有独立的基础生理参数

**环境变量**:

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MQTT_BROKER` | localhost | MQTT 代理地址 |
| `MQTT_PORT` | 1883 | MQTT 端口 |
| `NUM_PATIENTS` | 5 | 模拟患者数量 |
| `SAMPLE_RATE_HZ` | 1 | 数据采样频率 |
| `ABNORMAL_PROBABILITY` | 0.05 | 异常触发概率 |

**MQTT 主题**: `medical/vitals/{patient_id}`

**数据格式示例**:
```json
{
  "patient_id": "P0001",
  "timestamp": "2026-03-29T07:15:30.123Z",
  "device_id": "DEV-P0001-001",
  "heart_rate": 72.3,
  "spo2": 98.1,
  "blood_pressure": {"systolic": 118.5, "diastolic": 76.2},
  "temperature": 36.5,
  "steps": 1247,
  "abnormal": false,
  "scenario": null
}
```

### 6.2 边缘网关 (edge-gateway)

**功能**: 订阅 MQTT 数据，执行实时异常检测，转发到云端。

**异常检测引擎**:
- **阈值检测**: 心率/血氧/血压/体温的上下限检查
- **统计检测**: 滑动窗口内的突变检测（心率突变 >30bpm）和趋势检测（SpO₂ 持续下降）
- **持续异常升级**: 连续 5 次以上异常读数自动升级告警级别

**告警级别**:

| 级别 | 颜色 | 触发条件 |
|------|------|---------|
| NORMAL | 🟢 | 所有指标正常 |
| YELLOW | 🟡 | 轻微超出警告阈值 |
| ORANGE | 🟠 | 明显异常或持续异常 |
| RED | 🔴 | 超出临界阈值，需立即处理 |

### 6.3 API 网关 (api-gateway)

**功能**: 统一 API 入口。

- JWT 认证过滤
- 100 次/分钟的请求限流
- 请求代理到后端微服务
- 聚合 Dashboard 数据

### 6.4 用户服务 (user-service)

**功能**: 用户认证与权限管理。

**预置用户**:

| 用户名 | 密码 | 角色 | 权限 |
|--------|------|------|------|
| admin | admin123 | admin | 全部权限 |
| doctor | doctor123 | doctor | 查看/报告/审核 |
| patient | patient123 | patient | 仅查看个人数据 |

### 6.5 数据接收服务 (data-ingest)

**功能**: 接收边缘网关转发的数据，持久化存储。

- 异常数据自动创建告警记录
- 正常数据写入 TDengine（时序存储）
- 告警统计查询

### 6.6 分析服务 (analysis-service)

**功能**: 深度数据分析。

- **健康评分**: 综合心血管/呼吸/活动/睡眠评分
- **趋势分析**: 指定指标的历史趋势与统计量
- **异常检测**: ML 模型驱动的异常识别

### 6.7 报告服务 (report-service)

**功能**: AI 辅助医疗报告生成。

- 支持日报/周报/事件报告
- 医生审核工作流（草稿 → 审核 → 批准）
- 报告内容包含生理摘要、异常事件、健康评估与建议

### 6.8 通知服务 (notification-service)

**功能**: 多通道实时通知。

- **WebSocket**: 实时推送到前端 (`/ws/alerts`)
- **SMS**: 短信通知（生产环境需集成短信网关）
- **Email**: 邮件通知（生产环境需集成邮件服务）

### 6.9 ML 推理服务 (ml-inference)

**功能**: 机器学习模型服务。

| 模型 | 类型 | 用途 |
|------|------|------|
| anomaly_detector | Isolation Forest | 异常检测 |
| health_scorer | Gradient Boosting | 健康评分 |
| trend_predictor | LSTM | 趋势预测 |

支持 A/B 测试配置。

---

## 7. 前端仪表盘使用

### 7.1 登录

访问 `http://localhost:8080`，使用演示账号登录。若后端未就绪，自动进入 Demo 模式。

### 7.2 主面板

登录后可见四大区域：

#### 📊 概览卡片（顶部）
- **监测患者数**: 当前在线监测的患者总数
- **活跃设备**: 正常运行的设备数
- **活跃告警**: 当前未处理的告警数
- **今日数据点**: 累计采集的数据条数

#### 👥 实时患者监测（中部）
- 每位患者一张卡片，显示实时心率/血氧/血压/体温/步数
- 异常指标以红色高亮
- 告警状态的卡片边框变色并闪烁

#### 📈 趋势图表
- 心率趋势折线图（最近 30 秒，5 名患者叠加）
- 血氧饱和度趋势折线图

#### 🚨 告警记录表
- 最新 20 条告警，含时间/患者/级别/类型/详情
- 支持告警确认操作

### 7.3 离开

点击右上角「退出」按钮返回登录页。

---

## 8. API 接口文档

所有业务 API 通过 API 网关（`:5000`）访问，需在 Header 中携带 JWT Token：

```
Authorization: Bearer <your_token>
```

### 8.1 认证

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/api/v1/auth/login` | 用户登录 | ❌ |
| POST | `/api/v1/auth/register` | 用户注册 | ❌ |

**登录请求**:
```bash
curl -X POST http://localhost:5000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'
```

**响应**:
```json
{
  "message": "Login successful",
  "user": {"id": 1, "username": "admin", "role": "admin", ...},
  "token": "eyJhbGciOi..."
}
```

### 8.2 设备管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/device/devices` | 设备列表 |
| POST | `/api/v1/device/register` | 注册设备 |
| GET | `/api/v1/device/devices/{device_id}` | 设备详情 |
| GET | `/api/v1/device/stats` | 设备统计 |

### 8.3 数据与告警

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/data/ingest` | 提交数据 |
| GET | `/api/v1/data/alerts` | 告警列表 |
| GET | `/api/v1/data/alerts/stats` | 告警统计 |
| POST | `/api/v1/data/alerts/{id}/acknowledge` | 确认告警 |

### 8.4 分析

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/analysis/health-score/{patient_id}` | 健康评分 |
| GET | `/api/v1/analysis/trend/{patient_id}?metric=heart_rate&hours=24` | 趋势分析 |
| GET | `/api/v1/analysis/anomaly-detection/{patient_id}` | 异常检测 |

### 8.5 报告

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/report/reports` | 报告列表 |
| POST | `/api/v1/report/reports/generate` | 生成报告 |
| POST | `/api/v1/report/reports/{id}/review` | 审核报告 |

### 8.6 ML 推理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/ml/models` | 模型列表 |
| POST | `/api/v1/ml/models/{name}/predict` | 运行推理 |

### 8.7 通知

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/notification/notify` | 发送通知 |
| WS | `ws://localhost:5006/ws/alerts` | WebSocket 实时告警 |

### 8.8 Dashboard

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/dashboard/overview` | 聚合概览数据 |

---

## 9. 数据流与消息链路

### 9.1 MQTT 主题

| 主题 | 生产者 | 消费者 | 说明 |
|------|--------|--------|------|
| `medical/vitals/#` | 设备模拟器 | 边缘网关 | 所有患者的生理数据 |

### 9.2 Kafka 主题

| 主题 | 生产者 | 消费者 | 说明 |
|------|--------|--------|------|
| `raw-data` | 边缘网关 | 数据接收服务 | 正常生理数据 |
| `alerts` | 边缘网关 | 数据接收/通知服务 | 异常告警数据 |

### 9.3 完整数据链路

```
1. 设备模拟器生成生理数据
2. 发布到 MQTT: medical/vitals/P0001
3. 边缘网关订阅并接收数据
4. 阈值检查 + 统计异常检测
5. 正常数据 → Kafka raw-data 主题
   异常数据 → Kafka alerts 主题 + 日志告警
6. 数据接收服务消费 Kafka 消息
7. 异常数据存储到 PostgreSQL (alerts 表)
   正常数据写入 TDengine (时序存储)
8. 通知服务广播 WebSocket 消息
9. 前端仪表盘实时渲染更新
```

---

## 10. 环境变量配置

配置文件位于 `deploy/docker-compose/.env`:

```bash
# ── Kafka ──
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# ── PostgreSQL ──
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=medical_iot
POSTGRES_USER=medical
POSTGRES_PASSWORD=medical123

# ── Redis ──
REDIS_HOST=redis
REDIS_PORT=6379

# ── TDengine ──
TDENGINE_HOST=tdengine
TDENGINE_PORT=6030

# ── MQTT ──
MQTT_BROKER=mosquitto
MQTT_PORT=1883

# ── Elasticsearch ──
ELASTICSEARCH_HOST=elasticsearch
ELASTICSEARCH_PORT=9200

# ── MinIO ──
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin123

# ── JWT ──
JWT_SECRET_KEY=medical-iot-jwt-secret-2026
```

> ⚠️ 生产环境务必修改所有默认密码和密钥！

---

## 11. 常用运维操作

### 11.1 服务管理

```bash
cd deploy/docker-compose

# 启动所有服务
docker-compose up -d

# 停止所有服务
docker-compose down

# 重启单个服务
docker-compose restart api-gateway

# 重新构建并启动（代码修改后）
docker-compose up -d --build

# 查看所有服务状态
docker-compose ps

# 查看资源使用
docker stats
```

### 11.2 日志查看

```bash
# 查看所有服务日志（最近 100 行）
docker-compose logs --tail=100

# 实时跟踪日志
docker-compose logs -f

# 查看单个服务日志
docker-compose logs -f device-simulator
docker-compose logs -f edge-gateway
docker-compose logs -f api-gateway

# 查看 MQTT 消息（调试用）
docker exec -it mosquitto mosquitto_sub -t "medical/vitals/#" -v
```

### 11.3 数据库操作

```bash
# 连接 PostgreSQL
docker exec -it postgres psql -U medical -d medical_iot

# 查看表
# \dt

# 查看告警数据
# SELECT * FROM alert ORDER BY created_at DESC LIMIT 10;

# 连接 Redis
docker exec -it redis redis-cli

# 连接 TDengine
docker exec -it tdengine taos
```

### 11.4 数据持久化与备份

数据通过 Docker Volume 持久化：

| Volume | 对应服务 | 数据内容 |
|--------|---------|---------|
| `postgres-data` | PostgreSQL | 用户、设备、告警、报告 |
| `redis-data` | Redis | 缓存 |
| `tdengine-data` | TDengine | 时序数据 |
| `kafka-data` | Kafka | 消息队列 |
| `elasticsearch-data` | Elasticsearch | 索引数据 |
| `minio-data` | MinIO | 对象文件 |
| `mosquitto-data` | Mosquitto | MQTT 持久化消息 |

```bash
# 备份 PostgreSQL
docker exec -t postgres pg_dump -U medical medical_iot > backup.sql

# 备份所有 Volume
docker run --rm -v medical-system_postgres-data:/data -v $(pwd):/backup alpine tar czf /backup/postgres-backup.tar.gz /data
```

### 11.5 扩缩容

```bash
# 扩展设备模拟器（多实例）
docker-compose up -d --scale device-simulator=3

# 扩展分析服务
docker-compose up -d --scale analysis-service=2
```

---

## 12. 故障排查

### 12.1 服务启动失败

```bash
# 查看失败容器的日志
docker-compose logs <service_name>

# 常见原因：
# - 端口被占用 → 修改 docker-compose.yml 中的端口映射
# - 内存不足 → 减少同时运行的服务数
# - 依赖服务未就绪 → 检查 depends_on 和 healthcheck
```

### 12.2 设备模拟器无法连接 MQTT

```bash
# 检查 Mosquitto 是否运行
docker-compose ps mosquitto

# 测试 MQTT 连接
docker exec -it mosquitto mosquitto_pub -t "test" -m "hello"

# 如果本地运行模拟器，确认 MQTT_BROKER 设置正确
MQTT_BROKER=127.0.0.1 python device_simulator.py
```

### 12.3 前端显示"离线"或无数据

1. 确认设备模拟器正在运行并发送数据
2. 检查边缘网关日志是否有告警输出
3. 确认 API 网关端口 5000 可访问
4. 检查浏览器控制台是否有 CORS 错误

### 12.4 Kafka 连接问题

```bash
# 检查 Kafka 状态
docker exec -it kafka kafka-broker-api-versions --bootstrap-server localhost:9092

# 查看 Kafka 主题列表
docker exec -it kafka kafka-topics --bootstrap-server localhost:9092 --list

# 如果 Kafka 启动慢，耐心等待（首次初始化需要 30s+）
```

### 12.5 磁盘空间不足

```bash
# 清理 Docker 资源
docker system prune -f

# 清理未使用的 Volume（谨慎！会删除数据）
docker volume prune -f

# 查看 Volume 大小
docker system df -v
```

---

## 13. 扩展与二次开发

### 13.1 添加新的生理指标

1. 修改 `device-simulator/device_simulator.py` 中的 `VitalSignGenerator` 类
2. 在 `edge-gateway/edge_gateway.py` 中的 `THRESHOLDS` 字典添加阈值
3. 更新前端 `index.html` 中的患者卡片渲染逻辑

### 13.2 接入真实设备

1. 设备需支持 MQTT 协议
2. 按照数据格式发布到 `medical/vitals/{patient_id}`
3. 修改 `docker-compose.yml` 中的 MQTT_BROKER 地址

### 13.3 集成真实 ML 模型

1. 在 `ml-inference/` 目录放置 ONNX 或 PyTorch 模型文件
2. 修改 `ml-inference/app.py` 中的 `predict` 方法加载真实模型
3. 更新 `requirements.txt` 添加 ML 依赖（torch, onnxruntime 等）

### 13.4 对接短信/邮件网关

1. 修改 `notification-service/app.py`
2. 添加短信 SDK 依赖（如阿里云短信、腾讯云短信）
3. 配置 API 密钥到环境变量

### 13.5 添加新的微服务

1. 在 `cloud-services/` 下创建新目录
2. 编写 `app.py`、`requirements.txt`、`Dockerfile`
3. 在 `docker-compose.yml` 中添加服务定义
4. 在 API 网关的 `SERVICES` 字典中注册

### 13.6 生产环境加固清单

- [ ] 修改所有默认密码（PostgreSQL, Redis, MinIO, JWT Secret）
- [ ] 启用 MQTT 认证（修改 `mosquitto.conf`，禁用 `allow_anonymous`）
- [ ] 启用 Elasticsearch 安全特性（`xpack.security.enabled=true`）
- [ ] 配置 HTTPS（Nginx 反向代理 + Let's Encrypt）
- [ ] 设置 Kafka 认证和 ACL
- [ ] 配置数据库备份策略
- [ ] 添加 Prometheus + Grafana 监控
- [ ] 配置日志收集（ELK / Loki）
- [ ] 设置资源限制（CPU/Memory limits in docker-compose）

---

## 附录：项目文件结构

```
medical-iot-system/
├── README.md                          # 项目说明
├── deploy/
│   └── docker-compose/
│       ├── docker-compose.yml         # 服务编排（18 个服务）
│       ├── .env                       # 环境变量配置
│       └── mosquitto/config/
│           └── mosquitto.conf         # MQTT 配置
├── device-simulator/
│   ├── device_simulator.py            # 设备模拟器主程序
│   ├── requirements.txt               # Python 依赖
│   └── Dockerfile                     # 容器镜像
├── edge-gateway/
│   ├── edge_gateway.py                # 边缘网关 + 异常检测
│   ├── requirements.txt
│   └── Dockerfile
├── cloud-services/
│   ├── shared/                        # 共享模块
│   │   ├── __init__.py
│   │   ├── config.py                  # 通用配置
│   │   ├── auth.py                    # JWT 认证
│   │   └── models.py                  # 数据库模型
│   ├── api-gateway/                   # API 网关 (:5000)
│   ├── user-service/                  # 用户服务 (:5001)
│   ├── device-service/                # 设备服务 (:5002)
│   ├── data-ingest/                   # 数据接收 (:5003)
│   ├── analysis-service/              # 分析服务 (:5004)
│   ├── report-service/                # 报告服务 (:5005)
│   ├── notification-service/          # 通知服务 (:5006)
│   └── ml-inference/                  # ML 推理 (:5007)
└── frontend-dashboard/
    ├── index.html                     # 前端仪表盘
    ├── nginx.conf                     # Nginx 配置
    └── Dockerfile                     # 容器镜像
```

---

> 📝 **文档版本**: v1.0 | **更新日期**: 2026-03-29 | **维护者**: Medical IoT Team
