# 报修创建事件与异步通知

## 业务边界

创建报修时，仍通过 OpenFeign 同步校验住户是否存在。只有有效工单才能保存。通知不是创建工单必须同步完成的操作，因此用 RabbitMQ 将“保存工单”和“生成通知记录”解耦。

生产者为 `repair-service`，消费者为 `user-service`。通知存入住户服务自己的 `user_db.repair_notifications`；报修服务只读写 `repair_db` 中的工单和 `repair_event_outbox`。不存在跨库外键，也没有直接访问对方 Repository。

| 项目 | 名称 |
| --- | --- |
| 事件 | REPAIR_CREATED |
| Exchange（direct、durable） | community.repair.events |
| Queue（durable） | community.resident.repair-notifications |
| Routing Key | repair.created |
| 死信 Exchange | community.repair.dead |
| 死信 Queue | community.resident.repair-notifications.dead |

JSON 格式如下（示例编号，不是真实账号或密钥）：

```json
{
  "eventId": "ec2d9633-92b8-4169-88c9-ce9faadbd658",
  "eventType": "REPAIR_CREATED",
  "repairId": 100,
  "residentId": 1,
  "occurredAt": "2026-11-30T06:00:00Z"
}
```

事件只携带关联 ID 和时间，不携带密码、电话号码或工单描述。`eventId` 是 UUID，同一事件重试时保持编号不变。

## 实现顺序

1. `RepairService.create` 校验动态开关、通过 Feign 查询住户，然后在同一个本地数据库事务中写工单与待发送事件。事务回滚时两者一起回滚。
2. `OutboxDispatcher` 默认每 3 秒读取最多 20 条待发送记录。由 `RepairEventPublisher` 发送持久消息并等待最多 5 秒的 publisher confirm，同时检查 mandatory return。
3. 确认成功后将事件标记为 published。超时、连接失败或无法路由时保留待发送状态，增加 attempts 并记录 `PUBLISH_RETRY`，下一轮继续尝试。确认超时可能已经送达，不能直接当成未发送。
4. 住户服务使用 `@RabbitListener` 接收 JSON。消费者方法的数据库事务提交后才返回，容器随后 ACK。通知表以 event_id 为主键，使用原子 INSERT ... ON DUPLICATE KEY UPDATE，不会因两个住户实例同时处理重复消息生成多条通知。
5. 两个住户实例竞争消费同一个队列，不是各保存一份。它们共用属于 user-service 的数据库，因此去重对两个实例都有效。
6. 消费处理异常最多尝试 3 次后拒绝且不重新入队，交给死信队列保留；错误日志与死信队列用于人工排查。非法 JSON 会被拒绝，不伪造业务成功。

## 访问和运行

在仓库根目录的本地 `.env` 设置 `RABBIT_USERNAME`、随机 `RABBIT_PASSWORD`，模板见 `.env.example`。密钥不进入 Nacos 非敏感配置、Git、截图或测试结果。执行：

```bash
docker compose up -d --build
bash scripts/message-test.sh
```

RabbitMQ 镜像为作业指定的 `rabbitmq:4.3.6-management`，数据保存在 `rabbit-data` 卷。AMQP 使用内部网络的 `rabbitmq:5672`，不发布主机 AMQP 端口。管理控制台绑定虚拟机本地 `127.0.0.1:15682`。可在 Ubuntu 浏览器访问该地址，账号密码从本地 `.env` 读取。

测试脚本通过网关 `POST /api/auth/login` 登录 admin，然后 `POST /api/repair-orders` 创建一条带 MQ-DEMO 标记的真实演示工单。轮询 `GET /api/residents/notifications` 并核对工单编号、消息编号、PUBLISHED/CONSUMED 日志和队列消费者。故障测试会轮询最多 60 秒等待失败日志，并等待 RabbitMQ 管理统计刷新，避免只按固定睡眠时间判定。失败返回非零；不会打印 JWT 或密码。每次运行新增一条演示工单，保留工单和通知便于核查，不会删除已有业务数据。

通知列表仅允许管理员；网关校验 JWT，转发可信身份头；下游校验内部 API key，覆盖伪造身份头的规则保持不变。普通住户访问通知管理接口返回 403。通知记录当前是后台结果，不代表发送了短信或邮件。

## 测试与限制

各服务执行 `mvn test`。测试关闭真实 Rabbit 监听、Nacos 和事件定时发送，使用 H2 与模拟发布器验证本地事务、重试和消费去重。`scripts/message-test.sh` 另行验证真实部署中的完整异步链路。

本实现提供至少一次发送的基础机制，不宣称 exactly-once。消息确认后、数据库标记 published 前发生崩溃可能导致重发，消费者靠持久化主键去重。RabbitMQ、通知表及 Outbox 都是单实例存储，持久卷不等于高可用。

当前部署只有一个 repair-service 发布工作进程。将来扩容发布者时，需要补充行锁/租约、分页清理、退避告警和重放管理。发送失败会持续重试，极端失败可能影响同批后续事件的时延；死信消息不会自动重放。事件和历史通知保留，删除工单不会级联删除另一个服务的历史通知。

参考：[RabbitMQ 确认机制](https://www.rabbitmq.com/docs/confirms)。Publisher confirm 证明 Broker 接收阶段，不能单独证明消费者业务已经成功；本次脚本同时核对通知记录和消费日志。
