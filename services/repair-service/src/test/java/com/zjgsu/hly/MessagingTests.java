package com.zjgsu.hly;
import com.zjgsu.hly.messaging.*;
import com.zjgsu.hly.service.RepairService;
import com.zjgsu.hly.client.DependencyClient;
import com.zjgsu.hly.dto.RepairRequests.Create;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
@SpringBootTest @ActiveProfiles("test")
class MessagingTests {
 @Autowired RepairService repairs; @Autowired RepairOutboxRepository outbox;
 @Autowired PlatformTransactionManager tx;
 @MockitoBean DependencyClient dependencies;
 @MockitoBean RepairEventPublisher publisher;
 @Test void orderAndOutboxRollbackTogether(){
  when(dependencies.resident(1L)).thenReturn(new DependencyClient.ResidentInfo(1L,"Test","13900000101"));
  long before=outbox.count();
  new TransactionTemplate(tx).executeWithoutResult(status->{
   var order=repairs.create(new Create(1L,"TEST","MQ test","PLUMBING"));
   assertTrue(outbox.findAll().stream().anyMatch(e->e.repairId.equals(order.id)));
   status.setRollbackOnly();
  });
  assertEquals(before,outbox.count());
 }
 @Test void failedPublishStaysPendingAndNextAttemptSucceeds()throws Exception{
  var rows=mock(RepairOutboxRepository.class);
  var row=new RepairOutbox(new RepairCreated("unit-event","REPAIR_CREATED",1,1,"2026-11-30T00:00:00Z"));
  when(rows.findTop20ByPublishedFalseOrderByOccurredAtAsc()).thenReturn(java.util.List.of(row));
  doThrow(new IllegalStateException("broker unavailable")).doNothing().when(publisher).send(any());
  var worker=new OutboxDispatcher(rows,publisher);
  worker.dispatch();assertFalse(row.published);assertEquals(1,row.attempts);
  worker.dispatch();assertTrue(row.published);assertEquals(2,row.attempts);
 }
}
