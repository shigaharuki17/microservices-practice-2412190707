package com.zjgsu.hly.messaging;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.*;
import org.springframework.transaction.annotation.Transactional;
@Configuration @EnableScheduling
@ConditionalOnProperty(name="messaging.publish-enabled",havingValue="true",matchIfMissing=true)
public class OutboxDispatcher {
 private final RepairOutboxRepository outbox; private final RepairEventPublisher publisher;
 public OutboxDispatcher(RepairOutboxRepository outbox,RepairEventPublisher publisher){this.outbox=outbox;this.publisher=publisher;}
 @Scheduled(fixedDelayString="${messaging.publish-delay-ms:3000}") @Transactional
 public void dispatch(){
  for(var row:outbox.findTop20ByPublishedFalseOrderByOccurredAtAsc()){
   row.attempts++;
   try {publisher.send(row.event());row.published=true;}
   catch(Exception failure){
    if(failure instanceof InterruptedException)Thread.currentThread().interrupt();
    LoggerFactory.getLogger(getClass()).warn("PUBLISH_RETRY eventId={} repairId={} attempt={} failureType={}",row.eventId,row.repairId,row.attempts,failure.getClass().getSimpleName());
   }
  }
 }
}
