package com.zjgsu.hly;
import java.util.HashMap;
import java.util.Map;
import com.zjgsu.hly.client.DependencyClient;
import com.zjgsu.hly.client.DependencyClient.ResidentInfo;
import com.zjgsu.hly.config.PublicConfigController;
import com.zjgsu.hly.dto.RepairRequests.Create;
import com.zjgsu.hly.error.BusinessException;
import com.zjgsu.hly.repository.RepairOrderRepository;
import com.zjgsu.hly.service.RepairService;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.context.scope.refresh.RefreshScope;
import org.springframework.core.env.*;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.annotation.Transactional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@SpringBootTest @ActiveProfiles("test") @Transactional
class ConfigRefreshTests {
    @Autowired RepairService service;
    @Autowired RepairOrderRepository orders;
    @Autowired ConfigurableEnvironment env;
    @Autowired RefreshScope scope;
    @Autowired PublicConfigController view;
    @MockitoBean DependencyClient dependency;
    final Map<String,Object> changes = new HashMap<>();
    @BeforeEach void before() { env.getPropertySources().addFirst(new MapPropertySource("config-refresh-test",changes)); }
    @AfterEach void after() { env.getPropertySources().remove("config-refresh-test"); scope.refreshAll(); }
    @Test void closingAndReopeningSwitchChangesBusinessBehavior() {
        changes.put("app.repair.submissions-enabled",false); scope.refreshAll();
        long count=orders.count();
        var request=new Create(1L,"1幢101","漏水","PLUMBING");
        assertEquals(503, assertThrows(BusinessException.class,()->service.create(request)).status);
        assertEquals(count,orders.count()); verifyNoInteractions(dependency);
        changes.put("app.repair.submissions-enabled",true); scope.refreshAll();
        when(dependency.resident(1L)).thenReturn(new ResidentInfo(1L,"测试住户","13900000101"));
        assertEquals("SUBMITTED", service.create(request).status);
        assertEquals(count+1,orders.count());
    }
    @Test void configViewNeverReturnsSecretsFromEnvironment() {
        changes.put("JWT_SECRET","must-not-leak-test-jwt");
        changes.put("spring.cloud.nacos.config.password","must-not-leak-test-nacos");
        changes.put("DB_PASSWORD","must-not-leak-test-db");
        String shown=view.read().toString();
        assertFalse(shown.contains("must-not-leak"));
        assertFalse(view.read().containsKey("password"));
    }
}
