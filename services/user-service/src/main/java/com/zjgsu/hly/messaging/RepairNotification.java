package com.zjgsu.hly.messaging;
import jakarta.persistence.*;
@Entity @Table(name="repair_notifications")
public class RepairNotification {
 @Id @Column(name="event_id",length=36) public String eventId;
 @Column(name="repair_id") public Long repairId;
 @Column(name="resident_id") public Long residentId;
 @Column(name="occurred_at",length=50) public String occurredAt;
 @Column(name="processed_at",length=50) public String processedAt;
 public String status;
}
