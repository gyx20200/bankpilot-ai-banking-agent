package com.bankpilot.demo;

import jakarta.servlet.http.HttpServletRequest;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/** D15 simulated card-state controls. No payment credentials or actual OTP delivery. */
@RestController
@RequestMapping("/api/demo/card-controls")
public class DemoCardControlController {
    private final DemoCardControlService service;
    public DemoCardControlController(DemoCardControlService service) { this.service=service; }
    public record Prepare(String action,String newSingleLimit,String requestId) {}
    public record Decision(Boolean confirmed,String otpCode) {}
    public record DemoOtp(String otp, String notice) {}

    @GetMapping("/{cardId}/requests")
    public List<DemoCardControlService.ControlView> list(@PathVariable long cardId) {
        return service.list(AuthenticatedUser.id(),cardId);
    }
    @GetMapping("/{cardId}/requests/{id}")
    public DemoCardControlService.ControlView get(@PathVariable long cardId,@PathVariable long id) {
        return service.get(AuthenticatedUser.id(),cardId,id);
    }
    @PostMapping("/{cardId}/prepare")
    public DemoCardControlService.ControlView prepare(@PathVariable long cardId,@RequestBody Prepare b) {
        if(b==null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Request body required");
        return service.prepare(AuthenticatedUser.id(),cardId,b.action(),b.newSingleLimit(),b.requestId());
    }
    @PostMapping("/{cardId}/requests/{id}/confirm")
    public DemoCardControlService.ControlView confirm(@PathVariable long cardId,@PathVariable long id,
             @RequestBody Decision b) {
        if(b==null || b.confirmed()==null)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Explicit decision required");
        return service.confirm(AuthenticatedUser.id(),cardId,id,b.confirmed(),b.otpCode());
    }
    @GetMapping("/{cardId}/requests/{id}/demo-otp")
    public DemoOtp debug(@PathVariable long cardId,@PathVariable long id,HttpServletRequest req) {
        String ip=req.getRemoteAddr();
        if(!"127.0.0.1".equals(ip) && !"0:0:0:0:0:0:0:1".equals(ip) && !"::1".equals(ip))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Debug delivery is localhost-only");
        String code=service.debugOtp(AuthenticatedUser.id(),cardId,id);
        return new DemoOtp(code,"DEMO_ONLY: code retrieved from same browser is not genuine second-factor authentication");
    }
}
