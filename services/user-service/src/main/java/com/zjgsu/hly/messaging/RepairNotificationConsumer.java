package com.zjgsu.hly.messaging;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import tools.jackson.databind.json.JsonMapper;
@RestController
public class RepairNotificationConsumer {
 private final JdbcTemplate jdbc; private final JsonMapper json;
 public RepairNotificationConsumer(JdbcTemplate jdbc,JsonMapper json){this.jdbc=jdbc;this.json=json;}
 @RabbitListener(queues=RepairMessaging.QUEUE) @Transactional
 public void receive(String message){
  final RepairCreated event;
  try{event=json.readValue(message,RepairCreated.class);}
  catch(Exception invalid){throw new AmqpRejectAndDontRequeueException("Invalid repair event",invalid);}
  jdbc.update("INSERT INTO repair_notifications (event_id,repair_id,resident_id,occurred_at,processed_at,status) VALUES (?,?,?,?,?,?) ON DUPLICATE KEY UPDATE event_id=event_id",
   event.eventId(),event.repairId(),event.residentId(),event.occurredAt(),Instant.now().toString(),"PROCESSED");
  LoggerFactory.getLogger(getClass()).info("CONSUMED eventId={} repairId={} status=PROCESSED",event.eventId(),event.repairId());
 }
 @GetMapping("/api/residents/notifications")
 public List<Map<String,Object>> notifications(@RequestHeader(value="X-Authenticated-Role",defaultValue="")String role){
  if(!java.util.Arrays.asList(role.split(",")).contains("ADMIN"))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"Administrator required");
  return jdbc.queryForList("SELECT event_id AS eventId,repair_id AS repairId,resident_id AS residentId,status FROM repair_notifications ORDER BY processed_at DESC LIMIT 100");
 }
}
