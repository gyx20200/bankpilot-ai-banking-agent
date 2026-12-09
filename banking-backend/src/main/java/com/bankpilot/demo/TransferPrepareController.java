package com.bankpilot.demo;

import java.math.BigDecimal;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/transfers")
public class TransferPrepareController {
    private final TransferPrepareService service;
    public TransferPrepareController(TransferPrepareService service) {
        this.service = service;
    }

    public record PrepareRequest(Long payeeId, String amount, String requestId, String remark) { }
    public record OrderView(long orderId, String payeeName, String accountMasked,
                            BigDecimal amount, String riskLevel, String status, String remark,
                            BigDecimal dailyUsed, BigDecimal dailyLimit) {
        /** Legacy 7-field shape for callers that do not compute the daily aggregate. */
        public OrderView(long orderId, String payeeName, String accountMasked,
                         BigDecimal amount, String riskLevel, String status, String remark) {
            this(orderId, payeeName, accountMasked, amount, riskLevel, status, remark, null, null);
        }
    }

    @PostMapping("/prepare")
    @ResponseStatus(HttpStatus.CREATED)
    public OrderView prepare(@RequestBody PrepareRequest request) {
        return service.prepare(AuthenticatedUser.id(), request);
    }
}
