package com.bankpilot.demo;

import java.time.LocalDate;
import java.time.ZoneId;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Optional daily task materialization; never places orders or sends messages. */
@Component
@EnableScheduling
@ConditionalOnProperty(name="bankpilot.d17.reminders.enabled",havingValue="true")
public class DemoBirthdayDueScheduler {
    private final DemoBirthdayProcurementService service;
    public DemoBirthdayDueScheduler(DemoBirthdayProcurementService service) {this.service=service;}
    @Scheduled(cron="0 0 9 * * *",zone="Asia/Shanghai")
    public void daily() {
        LocalDate today=LocalDate.now(ZoneId.of("Asia/Shanghai"));
        for(Long uid:service.activeUserIds()) {
            try {service.reconcile(uid,today);}
            catch(RuntimeException ex) {
                // Do not log event labels, birthday or credentials.
                org.slf4j.LoggerFactory.getLogger(getClass()).warn("D17 due-task reconciliation failed for one user");
            }
        }
    }
}
