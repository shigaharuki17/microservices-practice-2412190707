package com.zjgsu.hly.service;
import com.zjgsu.hly.client.DependencyClient;
import com.zjgsu.hly.dto.RepairRequests.*;
import com.zjgsu.hly.error.BusinessException;
import com.zjgsu.hly.model.RepairOrder;
import com.zjgsu.hly.repository.RepairOrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.domain.Sort;
import java.util.List;
@Service @Transactional(readOnly=true)
public class RepairService {
    private final RepairOrderRepository orders;
    private final DependencyClient dependencies;
    private final com.zjgsu.hly.config.RepairPolicy policy;
    private final com.zjgsu.hly.messaging.RepairOutboxRepository outbox;
    private final com.zjgsu.hly.repository.RepairActivityRepository activities;
    public RepairService(RepairOrderRepository orders,DependencyClient dependencies,com.zjgsu.hly.config.RepairPolicy policy,com.zjgsu.hly.messaging.RepairOutboxRepository outbox, com.zjgsu.hly.repository.RepairActivityRepository activities) {
        this.orders=orders; this.dependencies=dependencies; this.policy=policy; this.outbox=outbox; this.activities=activities;
    }
    @Transactional public RepairOrder create(Create r) {
        policy.requireNewOrders(); // Dynamic switch is checked before remote calls and INSERT.
        // Validate via real HTTP before any local INSERT. No cross-service Repository access.
        var resident=dependencies.resident(r.residentId());
        var o=new RepairOrder(); o.residentId=resident.id(); o.residentName=resident.name();
        o.contactPhone=resident.phone(); o.location=r.location().trim();
        o.description=r.description().trim(); o.category=r.category(); o.status="SUBMITTED";
        orders.saveAndFlush(o);
        var event=new com.zjgsu.hly.messaging.RepairCreated(java.util.UUID.randomUUID().toString(),"REPAIR_CREATED",o.id,o.residentId,java.time.Instant.now().toString());
        outbox.save(new com.zjgsu.hly.messaging.RepairOutbox(event)); // same local transaction as order
        record(o,"CREATE",null,"报修已提交");
        return o;
    }
    public RepairOrder get(Long id) { return orders.findById(id).orElseThrow(()->new BusinessException(404,"工单不存在")); }
    public List<RepairOrder> list() { return orders.findAll(Sort.by("id")); }
    @Transactional public void delete(Long id) {
        var order=get(id);
        // Only remove the local order. Resident and technician data belong to other services.
        record(order,"DELETE",order.status,"管理员删除工单");
        orders.delete(order);
        orders.flush();
    }
    @Transactional public RepairOrder review(Long id,Review r) {
        var o=get(id); require(o,"SUBMITTED"); o.status=r.approved()?"APPROVED":"REJECTED";
        o.reviewNote=r.note().trim(); orders.saveAndFlush(o);
        record(o,r.approved()?"APPROVE":"REJECT","SUBMITTED",o.reviewNote); return o;
    }
    @Transactional public RepairOrder assign(Long id,Assign r) {
        var o=get(id); require(o,"APPROVED");
        var t=dependencies.technician(r.technicianId());
        if(!t.available()) throw new BusinessException(409,"维修人员不可接单");
        if(!o.category.equals(t.skill())) throw new BusinessException(409,"技能与报修类别不匹配");
        o.technicianId=t.id(); o.status="ASSIGNED"; orders.saveAndFlush(o);
        record(o,"ASSIGN","APPROVED","分配维修人员 #"+t.id()); return o;
    }
    @Transactional public RepairOrder accept(Long id,Assign r) {
        var o=get(id); require(o,"ASSIGNED");
        if(!o.technicianId.equals(r.technicianId())) throw new BusinessException(409,"接单人员不匹配");
        dependencies.technician(r.technicianId());
        o.status="ACCEPTED"; orders.saveAndFlush(o);
        record(o,"ACCEPT","ASSIGNED","维修人员 #"+r.technicianId()+" 确认接单"); return o;
    }
    @Transactional public RepairOrder complete(Long id,Complete r) {
        var o=get(id); require(o,"ACCEPTED");
        o.completionNote=r.note().trim(); o.completedAt=java.time.LocalDateTime.now();
        o.acceptanceNote=null; o.closedAt=null; o.status="COMPLETED";
        orders.saveAndFlush(o); record(o,"COMPLETE","ACCEPTED",o.completionNote); return o;
    }
    @Transactional public RepairOrder acceptance(Long id,Acceptance r) {
        var o=get(id); require(o,"COMPLETED");
        o.acceptanceNote=r.note().trim(); o.status=r.approved()?"CLOSED":"ACCEPTED";
        o.closedAt=r.approved()?java.time.LocalDateTime.now():null;
        orders.saveAndFlush(o);
        record(o,r.approved()?"CLOSE":"REWORK","COMPLETED",o.acceptanceNote); return o;
    }
    public java.util.List<com.zjgsu.hly.model.RepairActivity> history(Long id) {
        get(id); return activities.findByRepairOrderIdOrderByIdAsc(id);
    }
    private void record(RepairOrder order,String action,String previous,String note) {
        var row=new com.zjgsu.hly.model.RepairActivity();
        row.repairOrderId=order.id;row.action=action;row.fromStatus=previous;
        row.toStatus=order.status;row.note=note;row.actor="system";
        var context=org.springframework.web.context.request.RequestContextHolder.getRequestAttributes();
        if(context instanceof org.springframework.web.context.request.ServletRequestAttributes attrs) {
            String actor=attrs.getRequest().getHeader("X-Authenticated-User");
            if(actor!=null && !actor.isBlank())row.actor=actor.substring(0,Math.min(100,actor.length()));
        }
        activities.save(row);
    }
    private void require(RepairOrder o,String expected) {
        if(!expected.equals(o.status)) throw new BusinessException(409,"当前工单状态不允许此操作");
    }
}
