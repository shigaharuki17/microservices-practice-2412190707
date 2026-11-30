package com.zjgsu.hly.messaging;
import jakarta.persistence.*;
@Entity @Table(name="repair_event_outbox")
public class RepairOutbox {
 @Id @Column(length=36) public String eventId;
 public Long repairId; public Long residentId;
 @Column(length=50) public String occurredAt;
 public boolean published; public int attempts;
 public RepairOutbox(){}
 public RepairOutbox(RepairCreated event){eventId=event.eventId();repairId=event.repairId();residentId=event.residentId();occurredAt=event.occurredAt();}
 public RepairCreated event(){return new RepairCreated(eventId,"REPAIR_CREATED",repairId,residentId,occurredAt);}
}
