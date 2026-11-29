package com.bankpilot.demo;

import java.math.BigDecimal;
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

@SpringBootTest(properties={"spring.datasource.url=jdbc:h2:mem:bankpilotlife16;DB_CLOSE_DELAY=-1"})
@AutoConfigureMockMvc
@Sql(scripts="classpath:d16_life_h2.sql",executionPhase=Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class DemoLifeBudgetTest {
    @Autowired DemoLifeService life;
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @BeforeEach void clean() {
        jdbc.update("DELETE FROM demo_budget_reservation_events");
        jdbc.update("DELETE FROM demo_budget_reservations");
        jdbc.update("DELETE FROM demo_life_events");
    }
    @Test void anonymousCannotReadPrivateBirthday() throws Exception {
        mvc.perform(get("/api/demo/life/events")).andExpect(status().isUnauthorized());
    }
    @Test void memoryRequiresExplicitConsentAndRejectsInvalidDate() {
        assertThatThrownBy(()->life.rememberBirthday(1,"妈妈",5,20,false,"d16-consent-0001")).isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->life.rememberBirthday(1,"妈妈",2,30,true,"d16-date-0001")).isInstanceOf(RuntimeException.class);
        assertThat(life.events(1)).isEmpty();
    }
    @Test void birthdayReplayIsIdempotentAndDifferentPayloadRejected() {
        var a=life.rememberBirthday(1,"妈妈",5,20,true,"d16-memory-0001");
        var b=life.rememberBirthday(1,"妈妈",5,20,true,"d16-memory-0001");
        assertThat(a.eventId()).isEqualTo(b.eventId());
        assertThatThrownBy(()->life.rememberBirthday(1,"妈妈",5,21,true,"d16-memory-0001"))
            .isInstanceOf(RuntimeException.class);
        assertThat(life.events(1)).hasSize(1);
    }
    @Test void budgetingChangesOnlyPlanningAvailabilityNotBankBalance() {
        var e=life.rememberBirthday(1,"妈妈",5,20,true,"d16-event-0002");
        BigDecimal original=jdbc.queryForObject("SELECT balance FROM accounts WHERE id=1",BigDecimal.class);
        var r=life.reserve(1,e.eventId(),"500.00",true,"d16-reserve-0002");
        assertThat(life.summary(1).activeReserves()).isEqualByComparingTo("500.00");
        assertThat(life.summary(1).planningAvailable()).isEqualByComparingTo(original.subtract(new BigDecimal("500")));
        assertThat(jdbc.queryForObject("SELECT balance FROM accounts WHERE id=1",BigDecimal.class)).isEqualByComparingTo(original);
        assertThat(life.reserve(1,e.eventId(),"500.00",true,"d16-reserve-0002").reservationId()).isEqualTo(r.reservationId());
        assertThat(jdbc.queryForObject("SELECT COUNT(*) FROM demo_budget_reservation_events",Long.class)).isEqualTo(1);
    }
    @Test void cannotOverReserveAndCannotReinterpretRequestId() {
        var e=life.rememberBirthday(1,"朋友",7,1,true,"d16-event-0003");
        assertThatThrownBy(()->life.reserve(1,e.eventId(),"999999.00",true,"d16-big-0003")).isInstanceOf(RuntimeException.class);
        var r=life.reserve(1,e.eventId(),"100.00",true,"d16-key-0003");
        assertThatThrownBy(()->life.reserve(1,e.eventId(),"200.00",true,"d16-key-0003")).isInstanceOf(RuntimeException.class);
        assertThat(r.status()).isEqualTo("ACTIVE");
    }
    @Test void releaseIsIdempotentAndBalanceNeverMoves() {
        var e=life.rememberBirthday(1,"姐姐",8,12,true,"d16-event-0004");
        var r=life.reserve(1,e.eventId(),"120.00",true,"d16-reserve-0004");
        BigDecimal balance=life.summary(1).ledgerBalance();
        assertThat(life.release(1,r.reservationId(),true).status()).isEqualTo("RELEASED");
        assertThat(life.release(1,r.reservationId(),true).status()).isEqualTo("RELEASED");
        assertThat(life.summary(1).activeReserves()).isEqualByComparingTo("0");
        assertThat(life.summary(1).ledgerBalance()).isEqualByComparingTo(balance);
        assertThat(jdbc.queryForObject("SELECT COUNT(*) FROM demo_budget_reservation_events",Long.class)).isEqualTo(2);
    }
    @Test void ownerIsolationAndForgetLifecycle() {
        var e=life.rememberBirthday(1,"爸爸",3,10,true,"d16-event-0005");
        assertThat(life.events(2)).isEmpty();
        assertThatThrownBy(()->life.getEvent(2,e.eventId())).isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->life.reserve(2,e.eventId(),"100",true,"d16-foreign-0005")).isInstanceOf(RuntimeException.class);
        var r=life.reserve(1,e.eventId(),"100.00",true,"d16-reserve-0005");
        assertThatThrownBy(()->life.release(2,r.reservationId(),true)).isInstanceOf(RuntimeException.class);
        assertThatThrownBy(()->life.forget(1,e.eventId())).isInstanceOf(RuntimeException.class);
        life.release(1,r.reservationId(),true);
        life.forget(1,e.eventId());
        assertThat(life.events(1)).isEmpty();
        assertThat(life.reservations(1).get(0).eventId()).isNull();
    }
}
