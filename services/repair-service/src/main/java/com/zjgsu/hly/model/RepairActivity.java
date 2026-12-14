package com.zjgsu.hly.model;
import jakarta.persistence.*;
import java.time.LocalDateTime;
@Entity @Table(name="repair_activities", indexes=@Index(name="idx_activity_order",columnList="repairOrderId,id"))
public class RepairActivity {
    @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
    @Column(nullable=false) public Long repairOrderId;
    @Column(nullable=false,length=30) public String action;
    @Column(length=20) public String fromStatus;
    @Column(nullable=false,length=20) public String toStatus;
    @Column(nullable=false,length=100) public String actor;
    @Column(length=1000) public String note;
    @Column(nullable=false,updatable=false) public LocalDateTime occurredAt;
    @PrePersist void created(){occurredAt=LocalDateTime.now();}
}
