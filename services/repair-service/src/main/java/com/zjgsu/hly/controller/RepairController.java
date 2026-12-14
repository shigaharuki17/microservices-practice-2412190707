package com.zjgsu.hly.controller;
import com.zjgsu.hly.dto.RepairRequests.*;
import com.zjgsu.hly.model.RepairOrder;
import com.zjgsu.hly.service.RepairService;
import jakarta.validation.Valid;
import java.util.List;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/repair-orders")
public class RepairController {
    private final RepairService service;
    public RepairController(RepairService service) { this.service=service; }
    @PostMapping public ResponseEntity<RepairOrder> create(@Valid @RequestBody Create r) {
        var o=service.create(r); return ResponseEntity.created(URI.create("/api/repair-orders/"+o.id)).body(o);
    }
    @GetMapping public List<RepairOrder> list() { return service.list(); }
    @GetMapping("/{id}") public RepairOrder get(@PathVariable Long id) { return service.get(id); }
    @GetMapping("/{id}/history")
    public java.util.List<com.zjgsu.hly.model.RepairActivity> history(@PathVariable Long id) {return service.history(id);}
    @PostMapping("/{id}/complete")
    public RepairOrder complete(@PathVariable Long id,@Valid @RequestBody Complete r,
            @RequestHeader(value="X-Authenticated-Role",defaultValue="") String role) {
        requireAdmin(role); return service.complete(id,r);
    }
    @PostMapping("/{id}/acceptance")
    public RepairOrder acceptance(@PathVariable Long id,@Valid @RequestBody Acceptance r,
            @RequestHeader(value="X-Authenticated-Role",defaultValue="") String role) {
        requireAdmin(role); return service.acceptance(id,r);
    }
    private void requireAdmin(String role) {
        if(!java.util.Arrays.asList(role.split(",")).contains("ADMIN"))
            throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN,"Administrator required");
    }
    @DeleteMapping("/{id}") public ResponseEntity<Void> delete(@PathVariable Long id) {
        service.delete(id); return ResponseEntity.noContent().build();
    }
    @PostMapping("/{id}/review") public RepairOrder review(@PathVariable Long id,@Valid @RequestBody Review r) { return service.review(id,r); }
    @PostMapping("/{id}/assign") public RepairOrder assign(@PathVariable Long id,@Valid @RequestBody Assign r) { return service.assign(id,r); }
    @PostMapping("/{id}/accept") public RepairOrder accept(@PathVariable Long id,@Valid @RequestBody Assign r) { return service.accept(id,r); }
}
