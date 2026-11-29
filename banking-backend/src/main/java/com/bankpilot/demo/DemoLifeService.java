package com.bankpilot.demo;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/** D16 consented birthday memory and SOFT planning earmarks: NOT bank-funds holds or payments. */
@Service
public class DemoLifeService {
    private static final ZoneId CN = ZoneId.of("Asia/Shanghai");
    private static final Pattern KEY = Pattern.compile("[A-Za-z0-9_-]{8,64}");
    private static final Pattern AMOUNT = Pattern.compile("[0-9]{1,7}(?:\\.[0-9]{1,2})?");
    private final JdbcTemplate jdbc;
    public DemoLifeService(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    private static Timestamp now() { return Timestamp.valueOf(LocalDateTime.now(CN)); }
    private static ResponseStatusException bad(String s) { return new ResponseStatusException(HttpStatus.BAD_REQUEST,s); }
    private static ResponseStatusException conflict(String s) { return new ResponseStatusException(HttpStatus.CONFLICT,s); }
    private static ResponseStatusException missing() { return new ResponseStatusException(HttpStatus.NOT_FOUND,"Item not found"); }
    private static void checkKey(String rid) { if(rid==null || !KEY.matcher(rid).matches()) throw bad("Invalid requestId"); }

    public record EventView(long eventId,String personLabel,int month,int day,String eventType,String source) { }
    public record ReserveView(long reservationId,Long eventId,BigDecimal amount,String status,String source) { }
    public record SummaryView(long accountId,BigDecimal ledgerBalance,BigDecimal activeReserves,
                              BigDecimal planningAvailable,boolean bankFundsBlocked,String source) { }
    private record Account(long id,BigDecimal balance) { }
    private void lockUser(long uid) {
        var rows=jdbc.query("SELECT id FROM users WHERE id=? AND status='ACTIVE' FOR UPDATE",
             (rs,i)->rs.getLong(1),uid);
        if(rows.size()!=1) throw missing();
    }
    private Account activeAccount(long uid,boolean lock) {
        String query="SELECT id,balance FROM accounts WHERE user_id=? AND status='ACTIVE' ORDER BY id"+
                (lock ? " FOR UPDATE" : "");
        var rows=jdbc.query(query,(rs,i)->new Account(rs.getLong(1),rs.getBigDecimal(2)),uid);
        if(rows.isEmpty()) throw conflict("Active demo bank account is required");
        return rows.get(0);
    }
    private BigDecimal activeAmount(long uid,long accountId) {
        BigDecimal val=jdbc.queryForObject("""
            SELECT COALESCE(SUM(amount),0) FROM demo_budget_reservations
             WHERE user_id=? AND account_id=? AND status='ACTIVE'
            """,BigDecimal.class,uid,accountId);
        return val==null?BigDecimal.ZERO:val;
    }
    private EventView event(long uid,long eventId) {
        var values=jdbc.query("""
          SELECT id,person_label,event_month,event_day FROM demo_life_events WHERE id=? AND user_id=?
          """,(rs,i)->new EventView(rs.getLong(1),rs.getString(2),rs.getInt(3),rs.getInt(4),
                   "BIRTHDAY","JAVA_MYSQL_CONSENTED_DEMO"),eventId,uid);
        if(values.isEmpty()) throw missing();
        return values.get(0);
    }
    @Transactional(readOnly=true)
    public List<EventView> events(long uid) {
        return jdbc.query("""
          SELECT id,person_label,event_month,event_day FROM demo_life_events
           WHERE user_id=? ORDER BY id DESC
          """,(rs,i)->new EventView(rs.getLong(1),rs.getString(2),rs.getInt(3),rs.getInt(4),
                   "BIRTHDAY","JAVA_MYSQL_CONSENTED_DEMO"),uid);
    }
    @Transactional(readOnly=true)
    public EventView getEvent(long uid,long eid) { return event(uid,eid); }

    @Transactional
    public EventView rememberBirthday(long uid,String label,int month,int day,boolean consent,String rid) {
        if(!consent) throw bad("Explicit user consent required");
        checkKey(rid);
        if(label==null || !label.matches("[\\p{IsHan}A-Za-z0-9_-]{1,40}")) throw bad("Use a short relationship/alias label");
        try { LocalDate.of(2000,month,day); } catch(DateTimeException ex) { throw bad("Invalid birthday month/day"); }
        lockUser(uid);
        var prior=jdbc.query("""
          SELECT id,person_label,event_month,event_day FROM demo_life_events WHERE user_id=? AND request_id=?
          """,(rs,i)->new Object[]{rs.getLong(1),rs.getString(2),rs.getInt(3),rs.getInt(4)},uid,rid);
        if(!prior.isEmpty()) {
            Object[] p=prior.get(0);
            if(!label.equals(p[1]) || month!=(int)p[2] || day!=(int)p[3]) throw conflict("requestId reused with different event");
            return event(uid,(long)p[0]);
        }
        Long duplicates=jdbc.queryForObject("SELECT COUNT(*) FROM demo_life_events WHERE user_id=? AND person_label=?",
                Long.class,uid,label);
        if(duplicates!=null && duplicates>0) throw conflict("Alias already remembered; delete old event to change date");
        jdbc.update("""
          INSERT INTO demo_life_events(user_id,person_label,event_type,event_month,event_day,
                                      consent_explicit,request_id,created_at)
          VALUES (?,?,'BIRTHDAY',?,?,TRUE,?,?)
          """,uid,label,month,day,rid,now());
        Long id=jdbc.queryForObject("SELECT id FROM demo_life_events WHERE user_id=? AND request_id=?",
                Long.class,uid,rid);
        if(id==null) throw new IllegalStateException("Saved event not found");
        return event(uid,id);
    }
    @Transactional
    public void forget(long uid,long eid) {
        lockUser(uid);event(uid,eid);
        Long active=jdbc.queryForObject("""
            SELECT COUNT(*) FROM demo_budget_reservations
             WHERE user_id=? AND event_id=? AND status='ACTIVE'
            """,Long.class,uid,eid);
        if(active!=null && active>0) throw conflict("Release linked planning reservations before forgetting");
        jdbc.update("DELETE FROM demo_life_events WHERE id=? AND user_id=?",eid,uid);
    }
    private ReserveView reservation(long uid,long rid) {
        var rows=jdbc.query("""
          SELECT id,event_id,amount,status FROM demo_budget_reservations WHERE id=? AND user_id=?
          """,(rs,i)->new ReserveView(rs.getLong(1),rs.getObject(2)==null?null:rs.getLong(2),
                    rs.getBigDecimal(3),rs.getString(4),"JAVA_MYSQL_SOFT_PLAN_ONLY"),rid,uid);
        if(rows.isEmpty()) throw missing();
        return rows.get(0);
    }
    @Transactional(readOnly=true)
    public List<ReserveView> reservations(long uid) {
        return jdbc.query("""
          SELECT id,event_id,amount,status FROM demo_budget_reservations WHERE user_id=? ORDER BY id DESC
          """,(rs,i)->new ReserveView(rs.getLong(1),rs.getObject(2)==null?null:rs.getLong(2),
                    rs.getBigDecimal(3),rs.getString(4),"JAVA_MYSQL_SOFT_PLAN_ONLY"),uid);
    }
    @Transactional(readOnly=true)
    public SummaryView summary(long uid) {
        Account a=activeAccount(uid,false);
        BigDecimal reserved=activeAmount(uid,a.id());
        return new SummaryView(a.id(),a.balance(),reserved,
                a.balance().subtract(reserved).max(BigDecimal.ZERO),false,"JAVA_MYSQL_SOFT_PLAN_ONLY");
    }
    @Transactional
    public ReserveView reserve(long uid,long eid,String money,boolean confirmed,String rid) {
        if(!confirmed) throw bad("User confirmation required for planning reservation");
        checkKey(rid);
        if(money==null || !AMOUNT.matcher(money).matches()) throw bad("Amount must be positive decimal");
        BigDecimal amount=new BigDecimal(money).setScale(2);
        if(amount.signum()<=0) throw bad("Amount must be positive");
        lockUser(uid);
        var old=jdbc.query("""
          SELECT id,event_id,amount FROM demo_budget_reservations WHERE user_id=? AND request_id=?
          """,(rs,i)->new Object[]{rs.getLong(1),rs.getObject(2)==null?null:rs.getLong(2),rs.getBigDecimal(3)},uid,rid);
        if(!old.isEmpty()) {
            Object[] p=old.get(0);
            if(p[1]==null || (long)p[1]!=eid || ((BigDecimal)p[2]).compareTo(amount)!=0)
                throw conflict("requestId reused with different reservation");
            return reservation(uid,(long)p[0]);
        }
        event(uid,eid); // owner proof
        Account account=activeAccount(uid,true); // lock current balance while reserving
        BigDecimal available=account.balance().subtract(activeAmount(uid,account.id()));
        if(available.compareTo(amount)<0) throw conflict("Insufficient planning available balance");
        jdbc.update("""
          INSERT INTO demo_budget_reservations(user_id,account_id,event_id,amount,status,request_id,created_at)
          VALUES (?,?,?,?,'ACTIVE',?,?)
          """,uid,account.id(),eid,amount,rid,now());
        Long id=jdbc.queryForObject("SELECT id FROM demo_budget_reservations WHERE user_id=? AND request_id=?",
             Long.class,uid,rid);
        if(id==null) throw new IllegalStateException("Budget reservation missing");
        jdbc.update("""
          INSERT INTO demo_budget_reservation_events(reservation_id,user_id,action,created_at)
          VALUES (?,?,'RESERVE',?)
          """,id,uid,now());
        return reservation(uid,id);
    }
    @Transactional
    public ReserveView release(long uid,long rid,boolean confirmed) {
        if(!confirmed) throw bad("Explicit release confirmation required");
        lockUser(uid);
        var rows=jdbc.query("""
          SELECT id,status FROM demo_budget_reservations WHERE id=? AND user_id=? FOR UPDATE
          """,(rs,i)->new Object[]{rs.getLong(1),rs.getString(2)},rid,uid);
        if(rows.isEmpty()) throw missing();
        if("RELEASED".equals(rows.get(0)[1])) return reservation(uid,rid);
        jdbc.update("UPDATE demo_budget_reservations SET status='RELEASED',released_at=? WHERE id=? AND user_id=?",
                now(),rid,uid);
        jdbc.update("""
          INSERT INTO demo_budget_reservation_events(reservation_id,user_id,action,created_at)
          VALUES (?,?,'RELEASE',?)
          """,rid,uid,now());
        return reservation(uid,rid);
    }
}
