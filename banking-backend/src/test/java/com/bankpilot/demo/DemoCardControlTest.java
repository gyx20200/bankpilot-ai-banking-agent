package com.bankpilot.demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties={
    "spring.datasource.url=jdbc:h2:mem:bankpilotcardsd15;DB_CLOSE_DELAY=-1",
    "bankpilot.demo.otp.debug-enabled=true"
})
@AutoConfigureMockMvc
@Sql(scripts={"classpath:d14_cards_h2.sql","classpath:d15_card_controls_h2.sql"},
     executionPhase=Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class DemoCardControlTest {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;
    @Autowired DemoCardControlService controls;

    @BeforeEach void reset() {
        jdbc.update("DELETE FROM demo_card_control_events");
        jdbc.update("DELETE FROM demo_card_control_requests");
        jdbc.update("DELETE FROM demo_card_limit_events");
        jdbc.update("DELETE FROM demo_card_applications");
        jdbc.update("DELETE FROM demo_virtual_cards");
        jdbc.update("INSERT INTO demo_virtual_cards(user_id,account_id,card_alias,card_type,status,daily_ceiling,single_tx_limit,online_enabled,issued_at) VALUES (1,1,'BP-VC-D15-UNIT','VIRTUAL_DEBIT','ACTIVE',3000.00,250.00,TRUE,CURRENT_TIMESTAMP)");
        jdbc.update("UPDATE accounts SET balance=12580.50 WHERE id=1");
    }
    String token() throws Exception {
        String raw=mvc.perform(post("/api/auth/demo-login").contentType(MediaType.APPLICATION_JSON)
             .content(json.writeValueAsString(Map.of("username","demo","password","JUnitDemoPassword2026!"))))
             .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return "Bearer "+json.readTree(raw).get("token").asText();
    }
    JsonNode send(String path,String bearer,Object body) throws Exception {
        String raw=mvc.perform(post(path).header("Authorization",bearer)
                 .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
                 .andExpect(status().is2xxSuccessful()).andReturn().getResponse().getContentAsString();
        return json.readTree(raw);
    }
    long cardId() { return jdbc.queryForObject("SELECT id FROM demo_virtual_cards WHERE user_id=1",Long.class); }
    String base(){return "/api/demo/card-controls/"+cardId();}
    JsonNode prepare(String bearer,String action,String limit,String key) throws Exception {
        return send(base()+"/prepare",bearer,Map.of("action",action,"newSingleLimit",limit,"requestId",key));
    }
    JsonNode prepareNoLimit(String bearer,String action,String key) throws Exception {
        return send(base()+"/prepare",bearer,Map.of("action",action,"requestId",key));
    }
    JsonNode decide(String bearer,long rid,boolean confirm,String code) throws Exception {
        return send(base()+"/requests/"+rid+"/confirm",bearer,
                Map.of("confirmed",confirm,"otpCode",code==null?"":code));
    }
    String code(String bearer,long id) throws Exception {
        String raw=mvc.perform(get(base()+"/requests/"+id+"/demo-otp")
              .header("Authorization",bearer)).andExpect(status().isOk())
              .andReturn().getResponse().getContentAsString();
        return json.readTree(raw).get("otp").asText();
    }
    String state(){return jdbc.queryForObject("SELECT status FROM demo_virtual_cards WHERE user_id=1",String.class);}
    BigDecimal limit(){return jdbc.queryForObject("SELECT single_tx_limit FROM demo_virtual_cards WHERE user_id=1",BigDecimal.class);}
    long events(){return jdbc.queryForObject("SELECT COUNT(*) FROM demo_card_control_events",Long.class);}
    BigDecimal balance(){return jdbc.queryForObject("SELECT balance FROM accounts WHERE id=1",BigDecimal.class);}
    @Test void unauthenticatedRequestsDenied() throws Exception {
        mvc.perform(get(base()+"/requests")).andExpect(status().isUnauthorized());
        mvc.perform(post(base()+"/prepare").contentType(MediaType.APPLICATION_JSON).content("{}"))
            .andExpect(status().isUnauthorized());
    }
    @Test void lockRequiresDecisionAndIsIdempotent() throws Exception {
        String t=token();long id=prepareNoLimit(t,"LOCK","d15-lock-key-01").get("controlId").asLong();
        assertThat(state()).isEqualTo("ACTIVE");assertThat(events()).isZero();
        assertThat(prepareNoLimit(t,"LOCK","d15-lock-key-01").get("controlId").asLong()).isEqualTo(id);
        assertThat(decide(t,id,true,null).get("status").asText()).isEqualTo("COMPLETED");
        assertThat(state()).isEqualTo("LOCKED");
        decide(t,id,true,null);
        assertThat(events()).isEqualTo(1);assertThat(balance()).isEqualByComparingTo("12580.50");
    }
    @Test void unlockRequiresCorrectOtpAndPreventsReplay() throws Exception {
        String t=token();long lock=prepareNoLimit(t,"LOCK","d15-lock-key-02").get("controlId").asLong();
        decide(t,lock,true,null);
        long id=prepareNoLimit(t,"UNLOCK","d15-unlock-key-02").get("controlId").asLong();
        assertThat(decide(t,id,true,"").get("result").asText()).isEqualTo("OTP_REQUIRED");
        assertThat(state()).isEqualTo("LOCKED");
        String otp=code(t,id);
        assertThat(decide(t,id,true,otp).get("status").asText()).isEqualTo("COMPLETED");
        assertThat(state()).isEqualTo("ACTIVE");
        decide(t,id,true,otp);
        assertThat(events()).isEqualTo(2);
    }
    @Test void fiveWrongCodesLockOtpRequestNotCard() throws Exception {
        String t=token();long id=prepare(t,"LIMIT_INCREASE","500","d15-limit-key-03").get("controlId").asLong();
        String actual=code(t,id), wrong="000000".equals(actual)?"999999":"000000";
        for(int i=0;i<5;i++) {
            JsonNode v=decide(t,id,true,wrong);
            assertThat(v.get("remainingAttempts").asInt()).isEqualTo(4-i);
        }
        assertThat(controls.get(1,cardId(),id).status()).isEqualTo("OTP_LOCKED");
        assertThat(limit()).isEqualByComparingTo("250.00");assertThat(events()).isZero();
    }
    @Test void increaseWithinDailyCeilingAndRejectAboveIt() throws Exception {
        String t=token();long id=prepare(t,"LIMIT_INCREASE","500","d15-limit-key-04").get("controlId").asLong();
        String otp=code(t,id);
        assertThat(decide(t,id,true,otp).get("status").asText()).isEqualTo("COMPLETED");
        assertThat(limit()).isEqualByComparingTo("500.00");
        assertThat(balance()).isEqualByComparingTo("12580.50");
        mvc.perform(post(base()+"/prepare").header("Authorization",t)
          .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(
            Map.of("action","LIMIT_INCREASE","newSingleLimit","3500","requestId","d15-limit-overcap"))))
          .andExpect(status().isConflict());
    }
    @Test void reportLostIsTerminalEvenAfterRepeatedAttempt() throws Exception {
        String t=token();long id=prepareNoLimit(t,"REPORT_LOST","d15-lost-key-05").get("controlId").asLong();
        decide(t,id,true,null);
        assertThat(state()).isEqualTo("LOST");
        assertThatThrownBy(()->controls.prepare(1,cardId(),"UNLOCK",null,"d15-no-unlock-after-lost"))
          .isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThat(events()).isEqualTo(1);
    }
    @Test void rejectionLeavesStateAndLedgerUnchanged() throws Exception {
        String t=token();long id=prepareNoLimit(t,"LOCK","d15-cancel-key-06").get("controlId").asLong();
        assertThat(decide(t,id,false,null).get("status").asText()).isEqualTo("CANCELLED");
        assertThat(state()).isEqualTo("ACTIVE");assertThat(events()).isZero();
    }
    @Test void changeRequestKeyPayloadRejectedAndForeignOwnerDenied() throws Exception {
        String t=token();long id=prepare(t,"LIMIT_INCREASE","500","d15-repeat-key-07").get("controlId").asLong();
        mvc.perform(post(base()+"/prepare").header("Authorization",t)
          .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(
            Map.of("action","LIMIT_INCREASE","newSingleLimit","600","requestId","d15-repeat-key-07"))))
          .andExpect(status().isConflict());
        assertThatThrownBy(()->controls.get(2,cardId(),id))
          .isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
    }
}
