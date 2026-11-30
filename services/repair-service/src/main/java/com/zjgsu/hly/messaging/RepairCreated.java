package com.zjgsu.hly.messaging;
import java.time.Instant;
public record RepairCreated(String eventId,String eventType,long repairId,long residentId,String occurredAt) {
 public RepairCreated {
  if(eventId==null || eventId.isBlank() || !"REPAIR_CREATED".equals(eventType) || repairId<=0 || residentId<=0)
   throw new IllegalArgumentException("Invalid repair event");
  Instant.parse(occurredAt);
 }
}
