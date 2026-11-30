package com.bankpilot.demo;

import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/** D16 authenticated demo birthday and soft-budget module. */
@RestController
@RequestMapping("/api/demo/life")
public class DemoLifeController {
    private final DemoLifeService service;
    public DemoLifeController(DemoLifeService service) { this.service=service; }
    public record Birthday(String personLabel,Integer month,Integer day,Boolean consent,String requestId) {}
    public record Reserve(Long eventId,String amount,Boolean confirmed,String requestId) {}
    public record Decision(Boolean confirmed) {}

    @GetMapping("/events")
    public List<DemoLifeService.EventView> events() { return service.events(AuthenticatedUser.id()); }
    @GetMapping("/events/{id}")
    public DemoLifeService.EventView event(@PathVariable long id) {
        return service.getEvent(AuthenticatedUser.id(),id);
    }
    @PostMapping("/events")
    public DemoLifeService.EventView remember(@RequestBody Birthday b) {
        if(b==null || b.month()==null || b.day()==null || b.consent()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Required consent/event fields missing");
        return service.rememberBirthday(AuthenticatedUser.id(),b.personLabel(),b.month(),b.day(),b.consent(),b.requestId());
    }
    @DeleteMapping("/events/{id}")
    public void forget(@PathVariable long id) { service.forget(AuthenticatedUser.id(),id); }
    @GetMapping("/reservations")
    public List<DemoLifeService.ReserveView> reservations() { return service.reservations(AuthenticatedUser.id()); }
    @PostMapping("/reservations")
    public DemoLifeService.ReserveView reserve(@RequestBody Reserve b) {
        if(b==null || b.eventId()==null || b.confirmed()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Required reservation fields missing");
        return service.reserve(AuthenticatedUser.id(),b.eventId(),b.amount(),b.confirmed(),b.requestId());
    }
    @PostMapping("/reservations/{id}/release")
    public DemoLifeService.ReserveView release(@PathVariable long id,@RequestBody Decision b) {
        if(b==null || b.confirmed()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Explicit release confirmation required");
        return service.release(AuthenticatedUser.id(),id,b.confirmed());
    }
    @GetMapping("/summary")
    public DemoLifeService.SummaryView summary() { return service.summary(AuthenticatedUser.id()); }
}
