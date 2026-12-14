package com.zjgsu.hly;
import com.zjgsu.hly.client.DependencyClient;
import com.zjgsu.hly.client.DependencyClient.*;
import com.zjgsu.hly.dto.RepairRequests.*;
import com.zjgsu.hly.error.BusinessException;
import com.zjgsu.hly.service.RepairService;
import com.zjgsu.hly.repository.*;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest @ActiveProfiles("test") @AutoConfigureMockMvc @Transactional
class LifecycleTests {
 @Autowired RepairService service;
 @Autowired RepairActivityRepository activities;
 @Autowired MockMvc mvc;
 @MockitoBean DependencyClient dependency;
 @BeforeEach void setup(){
  when(dependency.resident(1L)).thenReturn(new ResidentInfo(1L,"住户","13900000101"));
  when(dependency.technician(1L)).thenReturn(new TechnicianInfo(1L,"师傅","13800000101","PLUMBING",true));
 }
 Long accepted(){
  var o=service.create(new Create(1L,"1幢101","漏水","PLUMBING"));
  service.review(o.id,new Review(true,"同意"));service.assign(o.id,new Assign(1L));service.accept(o.id,new Assign(1L));return o.id;
 }
 @Test void reworkThenCompletionAndClosureKeepChronologicalHistory(){
  Long id=accepted();
  service.complete(id,new Complete("更换接头"));
  assertEquals("COMPLETED",service.get(id).status);assertNotNull(service.get(id).completedAt);
  service.acceptance(id,new Acceptance(false,"仍有渗漏"));
  assertEquals("ACCEPTED",service.get(id).status);assertNull(service.get(id).closedAt);
  service.complete(id,new Complete("重新密封，检查无渗漏"));
  service.acceptance(id,new Acceptance(true,"验收通过"));
  var o=service.get(id);assertEquals("CLOSED",o.status);assertNotNull(o.closedAt);
  assertEquals("重新密封，检查无渗漏",o.completionNote);
  assertEquals(java.util.List.of("CREATE","APPROVE","ASSIGN","ACCEPT","COMPLETE","REWORK","COMPLETE","CLOSE"),service.history(id).stream().map(a->a.action).toList());
  assertEquals(409,assertThrows(BusinessException.class,()->service.complete(id,new Complete("不能再次完工"))).status);
  assertEquals(8,service.history(id).size());
 }
 @Test void cannotCompleteBeforeAcceptingOrAcceptBeforeCompletion(){
  var o=service.create(new Create(1L,"位置","问题","PLUMBING"));
  assertThrows(BusinessException.class,()->service.complete(o.id,new Complete("跳步")));
  assertThrows(BusinessException.class,()->service.acceptance(o.id,new Acceptance(true,"跳步")));
  assertEquals("SUBMITTED",service.get(o.id).status);assertEquals(1,service.history(o.id).size());
 }
 @Test void newEndpointsRejectResidentAndValidateNotes()throws Exception{
  Long id=accepted();
  mvc.perform(post("/api/repair-orders/{id}/complete",id).header("X-Authenticated-Role","RESIDENT").contentType("application/json").content("{\"note\":\"伪造操作\"}")).andExpect(status().isForbidden());
  mvc.perform(post("/api/repair-orders/{id}/complete",id).header("X-Authenticated-Role","ADMIN").contentType("application/json").content("{\"note\":\"   \"}")).andExpect(status().isBadRequest());
  assertEquals("ACCEPTED",service.get(id).status);assertEquals(4,service.history(id).size());
  mvc.perform(post("/api/repair-orders/{id}/complete",id).header("X-Authenticated-Role","ADMIN").header("X-Authenticated-User","admin").contentType("application/json").content("{\"note\":\"已修复\"}")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("COMPLETED"));
  assertEquals("admin",service.history(id).getLast().actor);
  mvc.perform(post("/api/repair-orders/{id}/acceptance",id).header("X-Authenticated-Role","RESIDENT").contentType("application/json").content("{\"approved\":true,\"note\":\"越权\"}")).andExpect(status().isForbidden());
  assertEquals("COMPLETED",service.get(id).status);
 }
 @Test void deletedOrdersKeepAuditWithoutCrossDatabaseCascade(){
  Long id=accepted();service.delete(id);
  assertEquals("DELETE",activities.findByRepairOrderIdOrderByIdAsc(id).getLast().action);
 }
}
