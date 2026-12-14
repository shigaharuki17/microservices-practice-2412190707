package com.zjgsu.hly.repository;
import com.zjgsu.hly.model.RepairActivity;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
public interface RepairActivityRepository extends JpaRepository<RepairActivity,Long> {
    List<RepairActivity> findByRepairOrderIdOrderByIdAsc(Long repairOrderId);
}
