# 邻里修 · 社区报修与上门维修平台

住户提交报修后，管理员审核工单、匹配维修人员、登记维修结果。验收时如果水管仍在渗漏，管理员可以写明原因，让同一张工单回到维修中。再次完工并通过验收后，工单才关闭。工单详情保留每次操作的时间、账号、状态变化和说明。

**快速入口**　[首次部署](#首次部署) · [验证一张工单](#验证一张工单) · [排查问题](#排查问题) · [终端操作手册](docs/微服务大作业架构与终端操作手册.md)

## 一张工单经过哪些服务

```mermaid
flowchart TB
    C[浏览器或 curl] -->|18081| G[Gateway]
    G -.查询服务实例.-> N[Nacos]
    G -->|登录、住户、通知| U[user-service × 2]
    G -->|维修人员| T[technician-service]
    G -->|工作台、工单| R[repair-service]
    R -->|Feign 核实住户| U
    R -->|Feign 核实技能与接单状态| T
    U --> UD[(user_db)]
    T --> TD[(technician_db)]
    R --> RD[(repair_db 与 Outbox)]
    R -->|发送建单事件| MQ[RabbitMQ]
    MQ -->|消费并保存通知| U
```

默认部署包含 4 个服务工程、5 个应用容器、3 个 MySQL 容器、Nacos 和 RabbitMQ。两个住户实例共用一个 user_db，读取相同的账号、住户和通知。增加应用实例会增加连接池数量，数据库仍是单实例。

| 服务与源码 | 经网关访问的入口 | 关键实现 |
| --- | --- | --- |
| [gateway-service](services/gateway-service/src/main/resources/application.yml) | 宿主机 18081 → 容器 8080 | 按服务名转发，校验 JWT 和角色，[重写身份请求头](services/gateway-service/src/main/java/com/zjgsu/hly/gateway/TrustedIdentityFilter.java) |
| [user-service](services/user-service/src/main/java/com/zjgsu/hly/auth) | `/api/auth/login`、`/api/residents` | BCrypt 校验密码、签发 JWT、管理住户、消费通知 |
| [technician-service](services/technician-service/src/main/java/com/zjgsu/hly) | `/api/technicians` | 管理维修人员档案、技能及可接单状态 |
| [repair-service](services/repair-service/src/main/java/com/zjgsu/hly/service/RepairService.java) | `/`、`/api/portal/**`、`/api/repair-orders` | 提供[工作台页面](services/repair-service/src/main/resources/static)、聚合档案、执行工单规则、保存操作历史 |

管理员 `admin`（ADMIN）负责档案维护、审核、派单，并代录接单、完工和验收。住户 `resident`（RESIDENT）可发起报修、查询工单。当前没有独立维修人员登录、支付或完整的逐户数据隔离，演示请使用虚构资料。[权限与路由说明](docs/security.md)

## 首次部署

以下命令在 Ubuntu 的同一个 Bash 终端执行。准备 Git、Python 3、curl、Docker Engine 和支持 `--wait` 的 Compose 插件，当前用户需能运行 Docker。首次构建需要访问镜像仓库和 Maven 依赖仓库。

[Compose](compose.yaml) 使用 MySQL 8.4.11、RabbitMQ 4.3.6-management 和带[控制台修复](docs/nacos-console-fix.md)的 Nacos 3.2.4。应用在镜像中用 Java 25 构建，依赖版本见 [pom.xml](services/repair-service/pom.xml)（Spring Boot 4.0.8、Spring Cloud 2025.1.0、Spring Cloud Alibaba 2025.1.0.0）。

```bash
git clone https://github.com/shigaharuki17/microservices-practice-2412190707.git
cd microservices-practice-2412190707
docker compose version
```

已有 Ubuntu 工作目录可直接进入 `/home/weifuwu/microservices-practice-2412190707`。保留原有 .env 和卷，跳过下面的密钥生成。Compose 项目名为 `community-repair-services`，更改项目名可能使 Compose 选用另一组卷。

### 1. 生成本机配置

只在新环境执行一次。下面逐项替换 [.env.example](.env.example) 中的密码和密钥占位符，保留端口及分组。文件以独占模式创建，已存在时会停止，避免覆盖原配置。

```bash
(
umask 077
python3 - <<'PY'
from pathlib import Path
import base64, secrets
lines = []
for line in Path(".env.example").read_text().splitlines():
    key, _, value = line.partition("=")
    if value.startswith(("replace_", "replace-")):
        secret = secrets.token_hex(20)
        if key == "NACOS_AUTH_TOKEN":
            secret = base64.b64encode(secrets.token_bytes(48)).decode()
        line = key + "=" + secret
    lines.append(line)
with open(".env", "x") as f:
    print(*lines, sep="\n", file=f)
PY
) && docker compose config --quiet
```

请在本机私下查看 `DEMO_ADMIN_PASSWORD` 和 `DEMO_RESIDENT_PASSWORD`，分别用于上述两个账号。账号首次创建时读取这些值，修改 .env 不会重置已有账号或数据库密码。不要上传 .env 或包含凭据的终端输出。

### 2. 初始化 Nacos，再启动业务服务

```bash
docker compose up -d --build --wait nacos
python3 scripts/nacos_admin.py init
python3 scripts/config_admin.py init
docker compose up -d --build
docker compose ps
```

[第一个命令行工具](scripts/nacos_admin.py)初始化并验证 Nacos 管理员登录。[第二个工具](scripts/config_admin.py)为 dev、test、prod 创建配置命名空间，补齐缺失的 Data ID，保留已有值。服务发现默认使用 public，开发配置使用 `community-repair-dev`，两者分组均为 `PERSONAL_GROUP`。[配置清单](docs/configuration.md)

MySQL 容器首次启动时创建各自的库和账号，业务服务使用 JPA 的 `ddl-auto: update` 更新实体表。无需在宿主机另装 MySQL。三个库只在容器网络内使用 3306。

### 3. 检查入口

```bash
BASE=http://127.0.0.1:18081
curl --noproxy '*' -i "$BASE/actuator/health"
curl --noproxy '*' -i "$BASE/api/repair-orders"
```

健康检查应返回 200 和 `UP`。第二条未携带 JWT，应返回 401。网关已启动时，下游仍可能在注册，需等登录和业务查询都成功再开始演示。浏览器在 Ubuntu 打开 [工作台](http://127.0.0.1:18081/)，从宿主机访问时把 127.0.0.1 换成虚拟机 IP。如改用 18082，先执行 `export GATEWAY_PORT=18082`，再将 BASE 改为 `http://127.0.0.1:18082`。

## 验证一张工单

**手动验证**　用 admin 登录，新增一名住户和一名可接单的水管维修人员。选择这名住户，填写位置和漏水描述，报修类别与维修技能均选 `PLUMBING`。记下新工单 ID，后续都操作同一张工单。

| 操作 | 状态变化 | 核对内容 |
| --- | --- | --- |
| 提交、审核通过 | SUBMITTED → APPROVED | 建单返回 201，审核拒绝则进入 REJECTED |
| 派单、确认接单 | ASSIGNED → ACCEPTED | 指派人员与确认接单人员一致 |
| 登记完工、验收不通过 | COMPLETED → ACCEPTED | 填写“接头仍渗水”，历史中出现 REWORK |
| 再次完工、验收通过 | COMPLETED → CLOSED | 详情可查关闭时间，含返修共 8 条记录 |

**终端复现**　以下两项可以独立运行。每次都会新建并保留演示数据，请在开发环境执行。

```bash
bash scripts/manual-workflow.sh
python3 scripts/lifecycle-test.py
```

- [curl 演练](scripts/manual-workflow.sh)登录后依次 POST 到 `/api/portal/residents`、`/api/portal/technicians` 和 `/api/repair-orders`。用返回的 ID 调用 review、assign、accept、complete、acceptance，再查 history 和 `/api/residents/notifications`。最多轮询通知 15 次，找不到对应工单会以非零状态退出。
- [流程测试](scripts/lifecycle-test.py)另建一单，逐步断言状态、操作人和历史顺序。未登录完工应返回 401，住户越权返回 403，管理员跳步或关闭后重复完工返回 409。测试成功会更新[本地结果文件](docs/improvements/evidence/lifecycle-result.json)，其中的 ID 随运行变化。

**Ubuntu 演练记录（2026-12-20）**　住户 14、维修人员 22、工单 29。建单返回 201，跳步完工返回 409 后仍为 SUBMITTED。返修一次后状态为 CLOSED，历史依次为 `CREATE → APPROVE → ASSIGN → ACCEPT → COMPLETE → REWORK → COMPLETE → CLOSE`。该单 Outbox 的 published 为 1，住户库有 1 条 PROCESSED 通知。连续查询同一住户 8 次，响应头 X-Instance-ID 出现了两个实例。上述编号只用于说明这次运行，复现时以新返回的 ID 为准。

## 开发中解决的三个问题

### 派单时怎么避免选错人

拆分服务后，报修库只保存工单所需的住户快照和维修人员 ID。[DependencyClient](services/repair-service/src/main/java/com/zjgsu/hly/client/DependencyClient.java) 通过 OpenFeign 查询档案。建单前先确认住户存在，派单前先确认工单已审核、人员可接单且技能匹配。技能不匹配返回 409，依赖不可用时不会把校验失败当成成功。远程查询不属于报修库的本地事务。

### 工单已保存，消息没发出去怎么办

创建工单时，同一事务写入工单、CREATE 历史和 `repair_event_outbox`。[发送任务](services/repair-service/src/main/java/com/zjgsu/hly/messaging/OutboxDispatcher.java)默认每轮结束后等待 3 秒，再取最多 20 条待发事件。RabbitMQ 确认成功后标记已发布，失败则留待下一轮。

如果消息已发出但标记尚未提交，重试可能重复投递。两个住户实例竞争消费同一队列，[消费者](services/user-service/src/main/java/com/zjgsu/hly/messaging/RepairNotificationConsumer.java)按 event_id 去重。验证时要同时查看发布标记和通知记录，单看队列为空无法确认消费成功。[消息格式与队列](docs/messaging.md)

### 如何只暂停新报修

在 Nacos 开发命名空间的 `PERSONAL_GROUP` 中编辑 `repair-service.properties`，保留其他配置，把 `app.repair.submissions-enabled` 改为 `false` 并发布。刷新后[建单检查](services/repair-service/src/main/java/com/zjgsu/hly/config/RepairPolicy.java)返回 503，已有工单仍可查询。演示结束恢复原值并重新发布。

## 排查问题

| 现象 | 检查方法 |
| --- | --- |
| 网关可访问，业务请求仍失败 | 运行 `python3 scripts/nacos_admin.py snapshot manual` 核对健康实例，再查网关与目标服务日志 |
| 登录一直返回 401 | 核对账号、原始初始化密码与当前数据卷，重新登录获取有效 JWT |
| 工单已创建，暂时看不到通知 | 用同一 repairId 和 eventId 对照 PUBLISHED、PUBLISH_RETRY、CONSUMED 日志。RabbitMQ 管理端默认在本机 15682 |
| Nacos 初始化失败 | 检查本机 8849 的 API 和 18088 的控制台是否可用，核对已有凭据和绑定地址 |

```bash
docker compose logs --tail=80 gateway-service repair-service user-service user-service-2
```

日常暂停执行 `docker compose stop`，恢复执行 `docker compose start`，然后重新检查健康状态。修改源码后使用 `docker compose up -d --build`。请勿使用 `down -v` 清理需要保留的业务数据。

更多资料见[工单实现与测试](docs/improvements/lifecycle.md)、[双实例验证](docs/homework/week-08/index.md)、[维修人员服务扩缩容](docs/homework/week-12/index.md)和[各周记录](docs/homework/)。早期[单体工程](monolith/)及[历史部署说明](https://github.com/shigaharuki17/microservices-practice-2412190707/blob/17a9e4b/README.md)仅供对照。
