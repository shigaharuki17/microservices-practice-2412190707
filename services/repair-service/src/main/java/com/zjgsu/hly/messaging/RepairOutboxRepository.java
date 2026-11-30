package com.zjgsu.hly.messaging;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
public interface RepairOutboxRepository extends JpaRepository<RepairOutbox,String> {
 List<RepairOutbox> findTop20ByPublishedFalseOrderByOccurredAtAsc();
}
