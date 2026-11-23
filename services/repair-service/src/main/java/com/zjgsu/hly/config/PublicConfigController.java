package com.zjgsu.hly.config;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.*;

@RestController
public class PublicConfigController {
    private final Environment env;
    private final javax.sql.DataSource dataSource;
    public PublicConfigController(Environment env, javax.sql.DataSource dataSource) {
        this.env = env; this.dataSource = dataSource;
    }
    @GetMapping("/api/admin/config/repair")
    public Map<String, Object> read() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("service", env.getProperty("spring.application.name"));
        result.put("environment", env.getProperty("app.environment", "local"));
        result.put("configSource", env.getProperty("app.config-source", "not-loaded"));
        result.put("namespace", env.getProperty("spring.cloud.nacos.config.namespace", "disabled"));
        result.put("group", env.getProperty("spring.cloud.nacos.config.group", "PERSONAL_GROUP"));
        result.put("dataIds", java.util.List.of("common.properties", "repair-service.properties"));
        result.put("notice", env.getProperty("app.service-notice", "not-loaded"));
        result.put("submissionsEnabled", env.getProperty("app.repair.submissions-enabled", Boolean.class, true));
        result.put("configuredPoolSize", env.getProperty("spring.datasource.hikari.maximum-pool-size", Integer.class, 3));
        result.put("actualPoolSize", dataSource instanceof com.zaxxer.hikari.HikariDataSource pool
            ? pool.getMaximumPoolSize() : -1);
        return result;
    }
}
