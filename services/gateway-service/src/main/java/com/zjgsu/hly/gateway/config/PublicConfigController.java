package com.zjgsu.hly.gateway.config;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.*;

@RestController
public class PublicConfigController {
    private final Environment env;
    public PublicConfigController(Environment env) { this.env = env; }
    @GetMapping("/api/admin/config/gateway")
    public Map<String, Object> read() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("service", env.getProperty("spring.application.name"));
        result.put("environment", env.getProperty("app.environment", "local"));
        result.put("configSource", env.getProperty("app.config-source", "not-loaded"));
        result.put("namespace", env.getProperty("spring.cloud.nacos.config.namespace", "disabled"));
        result.put("group", env.getProperty("spring.cloud.nacos.config.group", "PERSONAL_GROUP"));
        result.put("dataIds", java.util.List.of("common.properties", "gateway-service.properties"));
        result.put("notice", env.getProperty("app.service-notice", "not-loaded"));
        return result;
    }
}
