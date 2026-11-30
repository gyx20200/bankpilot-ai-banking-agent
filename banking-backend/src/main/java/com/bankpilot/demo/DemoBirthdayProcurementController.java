package com.bankpilot.demo;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/demo/birthday")
public class DemoBirthdayProcurementController {
    private final DemoBirthdayProcurementService service;
    public DemoBirthdayProcurementController(DemoBirthdayProcurementService service) {this.service=service;}
    public record PrepareBody(Long eventId,Long reservationId,Long productId,Integer quantity,String requestId) {}
    public record DecisionBody(Boolean confirmed) {}
    @GetMapping("/products")
    public List<DemoBirthdayProcurementService.Product> products() {AuthenticatedUser.id();return service.products();}
    @GetMapping("/orders")
    public List<DemoBirthdayProcurementService.Purchase> orders() {return service.orders(AuthenticatedUser.id());}
    @GetMapping("/orders/{id}")
    public DemoBirthdayProcurementService.Purchase order(@PathVariable long id) {return service.order(AuthenticatedUser.id(),id);}
    @PostMapping("/orders/prepare")
    public DemoBirthdayProcurementService.Purchase prepare(@RequestBody PrepareBody b) {
        if(b==null || b.eventId()==null || b.reservationId()==null || b.productId()==null || b.quantity()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Required product/event/reservation fields missing");
        return service.prepare(AuthenticatedUser.id(),b.eventId(),b.reservationId(),b.productId(),b.quantity(),b.requestId());
    }
    @PostMapping("/orders/{id}/decision")
    public DemoBirthdayProcurementService.Purchase decide(@PathVariable long id,@RequestBody DecisionBody b) {
        if(b==null || b.confirmed()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Explicit confirmation required");
        return service.decide(AuthenticatedUser.id(),id,b.confirmed());
    }
    @GetMapping("/tasks")
    public List<DemoBirthdayProcurementService.Reminder> tasks() {return service.tasks(AuthenticatedUser.id());}
    @PostMapping("/tasks/reconcile")
    public Map<String,Object> reconcile() {
        int created=service.reconcile(AuthenticatedUser.id(),LocalDate.now(ZoneId.of("Asia/Shanghai")));
        return Map.of("created",created,"notice","Only generates simulated reminders, never purchases");
    }
    @PostMapping("/tasks/{id}/done")
    public Map<String,String> done(@PathVariable long id) {
        service.markDone(AuthenticatedUser.id(),id);
        return Map.of("status","DONE");
    }
}
