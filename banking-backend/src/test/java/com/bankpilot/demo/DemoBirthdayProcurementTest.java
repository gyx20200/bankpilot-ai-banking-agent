package com.bankpilot.demo;

import java.math.BigDecimal;
import java.time.LocalDate;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties={"spring.datasource.url=jdbc:h2:mem:bankpilotbirthday17;DB_CLOSE_DELAY=-1", "bankpilot.d17.reminders.enabled=false"})
@AutoConfigureMockMvc
@Sql(scripts={"classpath:d16_life_h2.sql","classpath:d17_birthday_h2.sql"},executionPhase=Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class DemoBirthdayProcurementTest {
    @Autowired DemoLifeService life;
    @Autowired DemoBirthdayProcurementService procure;
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @BeforeEach void clean(){
        jdbc.update("DELETE FROM demo_birthday_due_tasks");
        jdbc.update("DELETE FROM demo_birthday_order_audit");
        jdbc.update("DELETE FROM demo_birthday_orders");
        jdbc.update("DELETE FROM demo_budget_reservation_events");
        jdbc.update("DELETE FROM demo_budget_reservations");
        jdbc.update("DELETE FROM demo_life_events");
    }
    private long[] birthdayWithReserve(String alias,String money,String suffix) {
        var e=life.rememberBirthday(1,alias,5,20,true,"d17-event-"+suffix);
        var r=life.reserve(1,e.eventId(),money,true,"d17-reserve-"+suffix);
        return new long[]{e.eventId(),r.reservationId()};
    }
    @Test void anonymousCannotAccessProducts() throws Exception {
        mvc.perform(get("/api/demo/birthday/products")).andExpect(status().isUnauthorized());
    }
    @Test void productCatalogIsReadOnlyAndSimulationLabeled(){
        assertThat(procure.products()).hasSize(3);
        assertThat(procure.products().get(0).source()).contains("DEMO");
    }
    @Test void prepareIsIdempotentAndNeverDebitsBank() {
        var ids=birthdayWithReserve("妈妈","500.00","idem");
        BigDecimal balance=life.summary(1).ledgerBalance();
        var a=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-idem-1");
        var b=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-idem-1");
        assertThat(a.orderId()).isEqualTo(b.orderId());
        assertThat(a.status()).isEqualTo("PENDING_CONFIRM");
        assertThat(life.summary(1).ledgerBalance()).isEqualByComparingTo(balance);
        assertThatThrownBy(()->procure.prepare(1,ids[0],ids[1],17102,1,"d17-order-idem-1"))
            .isInstanceOf(RuntimeException.class);
        assertThat(jdbc.queryForObject("SELECT COUNT(*) FROM demo_birthday_order_audit",Integer.class)).isEqualTo(1);
    }
    @Test void confirmationIsExplicitAndExactlyOnce() {
        var ids=birthdayWithReserve("妈妈","500.00","confirm");
        BigDecimal balance=life.summary(1).ledgerBalance();
        var a=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-confirm-1");
        assertThat(procure.order(1,a.orderId()).status()).isEqualTo("PENDING_CONFIRM");
        assertThat(procure.decide(1,a.orderId(),true).status()).isEqualTo("SIMULATED_PLACED");
        assertThat(procure.decide(1,a.orderId(),true).status()).isEqualTo("SIMULATED_PLACED");
        assertThat(jdbc.queryForObject("SELECT COUNT(*) FROM demo_birthday_order_audit WHERE action='PLACE'",Integer.class)).isEqualTo(1);
        assertThat(life.summary(1).ledgerBalance()).isEqualByComparingTo(balance);
        assertThat(life.summary(1).activeReserves()).isEqualByComparingTo("500.00");
    }
    @Test void denialReleasesOrderAllocationButNotReservation(){
        var ids=birthdayWithReserve("姐姐","300.00","cancel");
        var a=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-cancel-1");
        assertThat(procure.decide(1,a.orderId(),false).status()).isEqualTo("CANCELLED");
        assertThat(procure.decide(1,a.orderId(),true).status()).isEqualTo("CANCELLED");
        var b=procure.prepare(1,ids[0],ids[1],17102,1,"d17-order-cancel-2");
        assertThat(b.status()).isEqualTo("PENDING_CONFIRM");
    }
    @Test void budgetAndOwnerChecksCannotBeBypassed(){
        var ids=birthdayWithReserve("妈妈","250.00","budget");
        assertThatThrownBy(()->procure.prepare(1,ids[0],ids[1],17102,1,"d17-order-too-big"))
             .isInstanceOf(RuntimeException.class);
        var p=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-valid-1");
        assertThatThrownBy(()->procure.prepare(1,ids[0],ids[1],17103,1,"d17-order-overbook"))
             .isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->procure.order(2,p.orderId())).isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->procure.decide(2,p.orderId(),true)).isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->procure.prepare(2,ids[0],ids[1],17103,1,"d17-order-other-user"))
             .isInstanceOf(RuntimeException.class);
    }
    @Test void releasedReserveCannotBeConfirmed(){
        var ids=birthdayWithReserve("弟弟","500.00","release");
        var p=procure.prepare(1,ids[0],ids[1],17101,1,"d17-order-release-1");
        life.release(1,ids[1],true);
        assertThatThrownBy(()->procure.decide(1,p.orderId(),true)).isInstanceOf(RuntimeException.class);
        assertThat(procure.order(1,p.orderId()).status()).isEqualTo("PENDING_CONFIRM");
    }
    @Test void dueReminderOnBirthdayMinusTwoDaysAndIdempotent(){
        LocalDate now=LocalDate.of(2026,11,30);
        LocalDate birthday=now.plusDays(2);
        var e=life.rememberBirthday(1,"纪念",birthday.getMonthValue(),birthday.getDayOfMonth(),true,"d17-reminder-event-1");
        assertThat(procure.reconcile(1,now.minusDays(1))).isEqualTo(0);
        assertThat(procure.reconcile(1,now)).isEqualTo(1);
        assertThat(procure.reconcile(1,now)).isEqualTo(0);
        var task=procure.tasks(1).get(0);
        assertThat(task.eventId()).isEqualTo(e.eventId());
        assertThat(task.dueDate()).isEqualTo(now);
        assertThat(task.birthdayDate()).isEqualTo(birthday);
        procure.markDone(1,task.taskId());
        procure.markDone(1,task.taskId());
        assertThat(procure.tasks(1).get(0).status()).isEqualTo("DONE");
        assertThatThrownBy(()->procure.markDone(2,task.taskId())).isInstanceOf(RuntimeException.class);
    }
}
