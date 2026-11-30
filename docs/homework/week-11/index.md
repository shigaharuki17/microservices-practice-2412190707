# 第 11 周：异步消息

项目：邻里修 · 社区报修平台。仓库：https://github.com/shigaharuki17/microservices-practice-2412190707

## 1. 设计领域事件

选择“工单创建后生成住户通知”作为异步场景。住户存在性校验仍通过 Feign 同步完成；通知通过 RabbitMQ 异步处理。报修服务在保存工单的同一事务中保存 Outbox 事件，住户服务消费后写入自己的通知表。双方只保留对方业务 ID，不共享 Repository，也不使用跨库外键。

事件为 `REPAIR_CREATED`。生产者 `repair-service`，消费者 `user-service`（两个实例竞争同一队列）。Exchange 为 `community.repair.events`，Queue 为 `community.resident.repair-notifications`，Routing Key 为 `repair.created`。完整 JSON 示例和边界说明见 [messaging.md](../../messaging.md)。

## 2. 集成 RabbitMQ

根目录 Compose 使用 `rabbitmq:4.3.6-management`，配置健康检查、持久数据卷和本地管理端口。生产者发送持久 JSON 消息，检查发布确认和 mandatory return。Outbox 发送失败保留记录并继续重试；消费者使用数据库主键处理重复消息，异常消息可进入死信队列。

运行命令：

```bash
docker compose up -d --build
bash scripts/message-test.sh
```

首次部署前在本地 `.env` 配置 RabbitMQ 账号和随机密码，不提交实际凭据。管理界面为 Ubuntu 本地 `http://127.0.0.1:15682`；应用通过内部 `rabbitmq:5672` 连接。升级前备份已有配置、源码和三个数据库，保留所有数据卷。

代码和配置截图：

![Ubuntu 消息代码](screenshots/01-Ubuntu-messaging-code.png)

## 3. 可观察证据

验证脚本使用真实网关接口创建带 MQ-DEMO 标记的工单，然后轮询管理员通知接口。脚本核对工单 ID、事件 ID、发送确认、消费日志及队列信息。终端中没有显示登录密码和 JWT。演示工单和通知会保留，便于老师现场核查。

结果文件：

- [正常消息链路](evidence/message-result.json)：HTTP 201、同一事件编号的 PUBLISHED/CONSUMED 和 PROCESSED 通知。
- [故障恢复链路](evidence/message-recovery.json)：中断 RabbitMQ 后的工单最终生成通知。
- [故障与恢复终端输出](evidence/recovery.txt)：PUBLISH_RETRY 与恢复后发送、消费结果。
- [原有数据保留检查](evidence/data-preservation.json)：逐行指纹核对原有业务数据。

![Ubuntu 正常异步链路](screenshots/02-Ubuntu-message-flow.png)

![Ubuntu 发送失败与恢复](screenshots/03-Ubuntu-retry-recovery.png)

## 4. 测试

本次修改的报修服务和住户服务共通过 41 个自动测试（分别 28 和 13 个），包含新增的本地事务回滚、发送失败后重试、持久化去重、非法消息拒绝、普通角色无权读取通知管理列表。测试使用 H2 与模拟依赖，不连接真实 Nacos 或 RabbitMQ。详情见 [测试摘要](evidence/unit-tests.txt)。

```bash
# 仓库根目录执行真实端到端验证
bash scripts/message-test.sh
# 可选：会短暂停止并恢复本项目的 RabbitMQ，验证待发送事件恢复
bash scripts/message-test.sh --outage
# 单元与服务层测试
(cd services/repair-service && mvn test)
(cd services/user-service && mvn test)
```

脚本断言不满足即返回非零，异常处理会尝试恢复 RabbitMQ。每次运行会新增一条演示工单。上方两张运行截图也作为本小题的脚本验证证据。

## 作业系统可填写说明

**设计领域事件（不少于 50 字）**：选择报修创建后生成住户通知的异步流程。报修服务在本地事务中同时保存工单和事件，再通过 RabbitMQ 发送；住户服务消费后保存通知，按事件编号去重，减少通知处理对工单创建流程的耦合。

**集成 RabbitMQ（不少于 20 字）**：已集成 RabbitMQ 4.3.6，完成持久消息发送与消费，支持发送确认、失败重试和消费异常死信处理，通过 Ubuntu 实际请求验证。

**可观察证据（不少于 20 字）**：已记录真实 API 请求、队列状态和发送消费日志，同一事件编号可对应到通知表的 PROCESSED 结果，并保存 Ubuntu 终端截图。

**测试（不少于 20 字）**：新增消息相关自动测试，并提供可从根目录运行的 message-test.sh，验证完整异步流程及 RabbitMQ 中断后恢复发送的结果。

## 实测数据核对

本次正常流程为工单 23；最终故障恢复验证为工单 26。调试与复测共新增 4 条 MQ-DEMO 演示工单，均保留其通知；原有 21 条工单、11 名住户、15 名维修人员和 2 个登录账号的逐行指纹未变。新增演示数据不是原有数据被覆盖。

最终核对：待发送事件为 0，持久化通知为 4；管理员读取通知返回 200，普通住户返回 403，未登录返回 401，五个应用健康接口均为 UP。详见 [访问检查](evidence/access-check.json) 和 [投递状态](evidence/delivery-state.json)。

截图是在真实 Ubuntu 环境中通过 Xterm 显示代码和执行结果后直接截取；使用独立 X 显示，不是浏览器工作台或生成的图片。

## 当前范围

通知是数据库中的后台处理记录，不代表短信或邮件已送出。单实例 RabbitMQ 和单个报修发布进程不等于高可用；至少一次投递可能重发，消费端以持久化事件主键去重。死信需人工排查重放。更多限制见 [消息设计说明](../../messaging.md)。
