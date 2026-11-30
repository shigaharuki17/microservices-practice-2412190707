package com.zjgsu.hly.messaging;
import java.util.concurrent.TimeUnit;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;
@Service
public class RepairEventPublisher {
 private final RabbitTemplate rabbit; private final JsonMapper json;
 public RepairEventPublisher(RabbitTemplate rabbit,JsonMapper json){this.rabbit=rabbit;this.json=json;}
 public void send(RepairCreated event) throws Exception {
  var correlation=new CorrelationData(event.eventId());
  rabbit.convertAndSend(RepairMessaging.EXCHANGE,RepairMessaging.KEY,json.writeValueAsString(event),message->{
   message.getMessageProperties().setContentType("application/json");
   message.getMessageProperties().setDeliveryMode(org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
   return message;
  },correlation);
  var confirm=correlation.getFuture().get(5,TimeUnit.SECONDS);
  if(!confirm.ack() || correlation.getReturned()!=null)throw new IllegalStateException("Publish not confirmed/routed");
  LoggerFactory.getLogger(getClass()).info("PUBLISHED eventId={} repairId={} brokerAck=true",event.eventId(),event.repairId());
 }
}
