# 完工、返修与验收

本次继续完善个人社区报修项目，没有支付、收费或交易模块。

## 可以操作什么

1. 管理员登录工作台，新增住户及匹配技能的维修人员。
2. 新建报修、审核通过、派单、确认接单，状态进入“维修中”。
3. 在详情中点击“提交完工”，填写必填的维修处理说明，进入“待验收”。
4. 点击“退回返修”，填写原因，工单回到“维修中”。再次完工后可重新验收。
5. 点击“验收通过”，填写说明，工单进入“已关闭”。已关闭工单不能再次提交完工或验收。
6. 详情下方查看处理记录。历史工单没有补造日志，更新后的操作逐条记录。

列表支持新状态筛选，统计区展示维修中、待验收和已关闭数量。普通住户登录时隐藏管理按钮，新的写接口由网关和报修服务同时检查管理员角色。超时或连接中断不显示提交成功，并提示先核对再重试。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/repair-orders/{id}/complete` | ADMIN；`{"note":"更换接头并测试无渗漏"}`；仅 ACCEPTED → COMPLETED |
| POST | `/api/repair-orders/{id}/acceptance` | ADMIN；`{"approved":true,"note":"现场检查通过"}`；COMPLETED → CLOSED |
| POST | `/api/repair-orders/{id}/acceptance` | ADMIN；`{"approved":false,"note":"仍有渗漏，需返修"}`；COMPLETED → ACCEPTED |
| GET | `/api/repair-orders/{id}/history` | 沿用工单查询访问规则；返回按 ID 排序的处理记录 |

未登录 401，普通住户调用新管理接口 403，空说明／超长说明 400，不存在的工单 404，非法状态操作 409。前端按钮隐藏不能替代接口权限检查。

## 怎样实现

`RepairService.complete`、`acceptance` 执行状态检查，写入完工说明、完工时间、验收说明、关闭时间。验收退回保留上一轮完工信息用于参考；重新提交完工会更新本轮完工信息并清除上一轮验收结果，历次说明仍在处理记录表中。

新增 `RepairActivity`、`RepairActivityRepository`。创建、审核、派单、接单、完工、返修、关闭和删除时，操作记录与工单变更处于同一个本地数据库事务。记录通过网关认证后的身份头获取操作账号；后端内部请求凭据校验保持启用。工单原有 `@Version` 乐观锁继续处理并发更新冲突。

新增字段 `completionNote`、`acceptanceNote`、`completedAt`、`closedAt` 均可空，旧工单仍可读取。新表 `repair_activities` 无跨库外键，删除工单不会级联删除住户、维修人员或其他服务数据，处理记录保留在数据库中。当前工单删除后历史接口返回 404，保留记录供数据库侧排查，不提供独立审计管理界面。

## Ubuntu 代码位置

根目录 `/home/weifuwu/community-repair-week07`，Java 基础包路径 `src/main/java/com/zjgsu/hly`。

| 根目录下路径 | 内容 |
|---|---|
| `services/repair-service/src/main/java/com/zjgsu/hly/service/RepairService.java` | 状态流转及操作记录保存 |
| `services/repair-service/src/main/java/com/zjgsu/hly/controller/RepairController.java` | 新接口及下游角色检查 |
| `services/repair-service/src/main/java/com/zjgsu/hly/model/RepairOrder.java` | 完工／验收字段 |
| `services/repair-service/src/main/java/com/zjgsu/hly/model/RepairActivity.java` | 操作记录实体 |
| `services/repair-service/src/main/java/com/zjgsu/hly/repository/RepairActivityRepository.java` | 操作记录查询 |
| `services/repair-service/src/main/resources/static/` | 页面、交互和样式 |
| `services/gateway-service/src/main/java/com/zjgsu/hly/gateway/SecurityConfig.java` | 网关管理接口授权规则 |
| `scripts/lifecycle-test.sh` | Ubuntu 实机验证入口 |

## 验证与运行

```bash
cd /home/weifuwu/community-repair-week07
bash scripts/lifecycle-test.sh
```

脚本从本地 `.env` 读取既有测试密码，仅通过原网关发业务请求；创建带 LIFE 标记的演示数据，验证整个流程、一次返修、8条处理记录、账号留痕、401／403及409。任一断言失败返回非零退出码，不输出密码和 JWT，不自动重放创建请求。

本地构建测试：分别进入 `services/repair-service` 和 `services/gateway-service` 运行 `./mvnw test`；Windows 使用 `mvnw.cmd test`。

## 适用范围

这是课程项目的管理员代录流程。尚未实现住户与登录账号绑定、逐条工单的数据范围隔离、维修人员独立登录、附件、生产级审计或数据库高可用；验收由管理员登记，不能表述为住户独立验收。操作记录包含必要的业务说明，不应填写密码、密钥或其他无关敏感信息。

数据库仍沿用开发模式 JPA update。生产部署应改用版本化迁移并评估回退兼容性。部署前保留 SQL、配置和旧镜像备份；回退旧应用会停止提供新流程，新增数据和表不应因此删除。

## 本次验证结果（2026-12-14）

报修服务 32 项、网关 7 项测试通过。Node 检查实际 app.js 的完工／验收按钮、住户按钮隐藏、关闭状态筛选和说明文本转义通过；此项使用 DOM 替身，不代替完整浏览器视觉验收。

Ubuntu 完整链路演示工单为 #27，标识 LIFE-45409653。实际执行一次退回返修，再完工并验收关闭，8 条记录的操作账号均为 admin。原有 4 张业务表的原字段值逐条核对未变。证据见本目录 evidence 与 screenshots。
