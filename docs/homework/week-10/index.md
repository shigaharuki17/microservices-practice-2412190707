# 第十周：Nacos Config 配置中心

仓库：<https://github.com/shigaharuki17/microservices-practice-2412190707>

本周在原社区报修微服务工程中完成配置中心接入、多环境配置、动态业务开关验证和安全配置。配置清单、边界和复现步骤见 [configuration.md](../../configuration.md)。

## 1. 配置中心

四个服务引入 Nacos Config Starter，保留原 BOM 的版本管理。通过 `spring.config.import` 导入 `common.properties` 和本服务 `.properties`，把环境标记、服务说明、数据库连接池上限及报修开关放到 Nacos。连接串与真实凭据仍由本地环境变量提供。

启动顺序是先启动 Nacos、初始化本地管理员、执行 `python3 scripts/config_admin.py init`，再构建和启动业务服务。配置缺失时业务启动失败，不用默认值冒充远程读取成功。`/api/admin/config/{服务简称}` 返回白名单字段，验证配置来源确实为 nacos-dev。

![配置导入与实际读取](screenshots/01-ubuntu-config-center.png)

## 2. 多环境配置

分别使用 community-repair-dev、community-repair-test、community-repair-prod 三个命名空间，Group 都是 PERSONAL_GROUP，各有五个相同名称的 Data ID。开发环境继续运行原三个业务服务与网关；测试环境启动一个维修人员服务，使用独立 MySQL、独立卷和测试命名空间，不接入开发业务流量。prod 已提供并导入模板，尚未部署生产服务。

开发连接池上限为 3，测试上限为 2；验证同时比较配置值与真实 Hikari 连接池的值。只更新测试说明后，开发服务返回保持不变，证明相同 Data ID 不会跨环境覆盖。

![开发与测试的隔离验证](screenshots/02-ubuntu-environments.png)

## 3. 动态配置验证

报修服务增加 `RepairPolicy`，用 `@RefreshScope` 读取 `app.repair.submissions-enabled`。每次创建工单先检查此策略，再调用住户服务并保存数据。关闭开关后真实提交返回 503；恢复开关后再次执行原住户校验。验证用不存在的住户 ID，因此恢复后的 404 表示校验已恢复，不声称创建成功，也不插入演示工单。

执行：`bash scripts/config-test.sh`。脚本读取四类开发服务、独立测试服务，验证测试修改不会影响开发，再执行关停、拒绝、恢复。finally 恢复原配置，并核对容器 ID、启动时间和工单数不变；失败返回非零。实际记录见 [config-verification.json](evidence/config-verification.json)。

![无需重启的业务开关验证](screenshots/03-ubuntu-dynamic-config.png)

连接池配置在启动时应用，不承诺动态重建；本次热更新证据对应业务开关和服务说明。容器中通过 `-Duser.home=/tmp` 给非 root Nacos SDK 提供可写日志和缓存目录，避免配置刷新时触发日志初始化失败。

## 4. 安全配置

`.env` 被 Git 忽略；`.env.example` 只保留占位符。真实数据库密码、Nacos 密码、JWT 签名密钥、内部调用密钥均不放入公开配置示例或提交记录。配置接口限定管理员、后端保留内部调用校验，只返回指定非敏感属性，不开放完整 Environment 或 Actuator 环境端点。

执行 `python3 scripts/check-config-security.py` 检查 Git 索引、忽略规则、十五个配置示例和环境变量模板。另执行 `bash scripts/auth-test.sh` 验证原有登录、路由、401/403、伪造请求头和服务间认证。安全验证截图不显示真实 Token 或密码。

![配置安全和认证回归](screenshots/04-ubuntu-config-security.png)

## 测试与部署说明

四个服务的 Maven 测试共 47 项：住户 10、维修人员 4、报修 26、网关 7；新增两项测试检查开关刷新影响真实业务，以及白名单配置响应不会返回环境中的秘密。测试使用 H2 和模拟依赖，关闭真实 Nacos Config/Discovery。

Ubuntu 原部署更新前备份了三个数据库和应用配置，仅更新应用镜像，原数据库卷保留。独立测试数据库不复用原数据卷。部署备份、真实环境变量文件和数据库内容仅保存在本地，不进入 GitHub。

截图来自实际 Ubuntu Xterm；其中动态结果明确标注为本次真实验证记录的展示，原始请求结果保存在上述 JSON 中，不是拼接或绘制的终端图像。
