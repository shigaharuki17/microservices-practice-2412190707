package com.zjgsu.hly.config;
import com.zjgsu.hly.error.BusinessException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class RepairPolicy {
    private final boolean enabled;
    public RepairPolicy(@Value("${app.repair.submissions-enabled:true}") boolean enabled) {
        this.enabled = enabled;
    }
    public void requireNewOrders() {
        if (!enabled) throw new BusinessException(503, "新报修提交暂时关闭，请稍后重试");
    }
}
