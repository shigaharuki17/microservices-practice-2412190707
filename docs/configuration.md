# Nacos Config 配置管理

个人项目：社区报修与上门维修服务平台。第十周将四个服务的非敏感运行参数接入 Nacos Config，沿用现有服务、网关、数据库和认证代码。

## 配置怎样进入服务

各服务加入由原 Spring Cloud Alibaba BOM 管理的 `spring-cloud-starter-alibaba-nacos-config`。主配置保留 Nacos 地址、环境变量和敏感配置的占位符；`application-dev.yml`、`application-test.yml`、`application-prod.yml` 使用 `spring.config.import` 加载两个 Data ID：公共配置和本服务配置。必需配置缺失时启动失败，避免把本地默认值误认为配置中心读取成功。

`APP_ENV` 选择 Spring Profile，`NACOS_CONFIG_NAMESPACE` 选择命名空间，两者必须对应。配置分组统一为 `PERSONAL_GROUP`。Nacos Config 与原有 Nacos Discovery 共用服务器，但配置隔离与注册发现隔离分别配置；现有开发业务仍在原 public 命名空间的 PERSONAL_GROUP 注册，独立测试实例在 community-repair-test 注册，不加入开发流量。

## 环境与 Data ID 清单

| 环境 | Namespace ID | Group | 状态与用途 |
| --- | --- | --- | --- |
| dev | community-repair-dev | PERSONAL_GROUP | 原社区报修开发部署，四种服务、两个住户实例 |
| test | community-repair-test | PERSONAL_GROUP | 独立维修人员服务和独立 MySQL，验证环境隔离 |
| prod | community-repair-prod | PERSONAL_GROUP | 已提供并导入配置模板；未部署生产服务 |

每个环境使用以下五个 Data ID，示例位于 `config/nacos/<环境>/`，三个环境合计十五个文件：

| Data ID | 内容 | 使用者 | 生效方式 |
| --- | --- | --- | --- |
| common.properties | 环境标记、来源标记、连接池上限 | 四个服务；网关忽略数据库参数 | 标记可刷新；连接池上限在应用启动时生效 |
| user-service.properties | 住户服务说明 | user-service 的两个实例 | 动态读取 |
| technician-service.properties | 维修人员服务说明 | technician-service | 动态读取 |
| repair-service.properties | 报修说明、接收新工单开关 | repair-service | 动态刷新并影响真实提交逻辑 |
| gateway-service.properties | 网关说明 | gateway-service | 动态读取 |

开发连接池上限为 3，测试为 2，生产模板为 5。配置查询同时返回 configuredPoolSize 和实际 Hikari actualPoolSize，避免只显示一个未被连接池使用的字符串。连接池对象不承诺动态重建，本次无需重启验证的对象是业务开关和服务说明。

## 动态配置如何影响业务

`RepairPolicy` 使用 `@RefreshScope`，从 `app.repair.submissions-enabled` 读取布尔值。Nacos 变更事件更新环境并使该对象重建。`RepairService.create` 在查询住户、写入本地工单之前检查开关：true 继续原逻辑，false 返回 HTTP 503 和明确的暂时关闭提示。审核、派单、接单和已有查询不受此开关限制。

管理员可通过网关查询白名单配置：`GET /api/admin/config/user`、`technician`、`repair`、`gateway`。这里仅返回环境、Data ID、分组、来源、业务开关和指定非敏感值，不开放 `/actuator/env`，不返回整个 Spring Environment。未登录返回 401，普通住户访问管理员配置接口返回 403；后端仍执行内部请求校验。

## 本地启动

1. 复制 `.env.example` 为 `.env`，填写已有数据库、Nacos、JWT 和内部调用凭据；保持现有数据卷。设置 `APP_ENV=dev`、`NACOS_CONFIG_NAMESPACE=community-repair-dev`、`NACOS_CONFIG_GROUP=PERSONAL_GROUP`。真实密码和密钥只保存在本地。
2. 执行 `docker compose up -d nacos`，按 README 完成首次 Nacos 管理员初始化。已有部署直接使用原管理员，不重置账号。
3. 执行 `python3 scripts/config_admin.py init`，创建命名空间并导入非敏感示例。此命令保留已存在的配置，不覆盖控制台修改。
4. 执行 `docker compose build user-service technician-service repair-service gateway-service`，再执行 `docker compose up -d`。
5. 测试环境先在 `.env` 设置随机的 `CONFIG_TEST_DB_PASSWORD`、`CONFIG_TEST_ROOT_PASSWORD`，执行 `docker compose -f compose.config-test.yaml up -d`。测试 MySQL 使用独立卷 config-test-data，不映射数据库端口。测试服务仅绑定宿主机回环 8096。若开发 Compose 项目改名，设置 `DEV_COMPOSE_NETWORK` 为实际 Nacos 所在网络。
6. 从仓库根目录执行 `bash scripts/config-test.sh`。需要 Docker CLI、Python 3，以及已有本地管理员测试密码。部署项目名默认沿用 community-repair-services；脚本核对实例 ID 和启动时间，不使用重启完成验证。

在实际 Ubuntu 上，开发网关为 `http://192.168.158.128:18081/`，Nacos 控制台为 `http://192.168.158.128:18088/`。Nacos 登录凭据不写入本文。

## 验证与恢复

脚本检查所有开发服务确实返回 nacos-dev 来源和正确命名空间；独立测试服务返回 nacos-test、实际连接池 2。接着只更新测试服务说明，检查开发服务的配置完全不变。然后关闭开发报修开关，确认真实提交请求返回 503、工单数不变，再恢复原配置并确认服务继续执行住户校验。

验证使用固定不存在的住户编号 999999999。开关恢复后返回 404，表示原住户校验已恢复，不把 404 当成“创建工单成功”。这种方式不插入演示工单。脚本在 finally 中恢复原始配置内容，检查容器 ID 和 StartedAt 一致，失败返回非零；恢复失败也会失败退出。请勿在验证期间并行编辑同一个练习配置。

执行记录保存至 `docs/homework/week-10/evidence/config-verification.json`，不含登录响应、JWT、密码、原数据库内容。`python3 scripts/check-config-security.py` 检查 Git 中未追踪 .env、忽略规则生效、配置示例只使用允许的非敏感键、.env.example 仅保留占位符。

当前 Ubuntu 运行目录为部署文件副本；若不含 .git，索引安全检查应指向实际 Git 仓库，例如 `python3 scripts/check-config-security.py /mnt/hgfs/VMshare/microservices-practice-2412190707`，不要跳过索引检查。

## 安全与当前限制

数据库密码、JWT 签名密钥、Nacos 密码、服务间调用密钥继续由本地环境变量提供，不上传 Nacos Config 示例或 Git。示例中的 namespace/group 并不是权限系统的替代品；当前本地管理工具使用既有 Nacos 管理员，仅对内网开放。生产部署仍需独立只读配置账号、网络访问限制及专门密钥管理，prod 目前只是模板，不声称已经上线。

配置中心与数据库仍是现有单实例部署，本次未实现高可用。动态刷新并非所有组件都会自动重建，因此数据库连接池参数明确要求重启生效，不能据此证明连接池热更新。

参考：[Spring Cloud Alibaba 2025.x 配置导入](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/)、[Nacos 3.2 配置和命名空间 API](https://nacos.io/en/docs/v3.2/manual/admin/admin-api/)。
