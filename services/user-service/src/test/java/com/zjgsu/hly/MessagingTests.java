package com.zjgsu.hly;
import com.zjgsu.hly.messaging.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest @ActiveProfiles("test")
class MessagingTests {
 @Autowired RepairNotificationConsumer consumer; @Autowired JdbcTemplate jdbc; @Autowired JsonMapper json;
 @Test void duplicateEventHasOnePersistentNotification(){
  var event=new RepairCreated("test-dedup","REPAIR_CREATED",12,1,"2026-11-30T00:00:00Z");
  consumer.receive(json.writeValueAsString(event));consumer.receive(json.writeValueAsString(event));
  assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM repair_notifications WHERE event_id='test-dedup'",Integer.class));
 }
 @Test void invalidMessageIsRejected(){assertThrows(AmqpRejectAndDontRequeueException.class,()->consumer.receive("not json"));}
 @Test void nonAdminCannotListNotifications(){assertThrows(org.springframework.web.server.ResponseStatusException.class,()->consumer.notifications("RESIDENT"));}
}
