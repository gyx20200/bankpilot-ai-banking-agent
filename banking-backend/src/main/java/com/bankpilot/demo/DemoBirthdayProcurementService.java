package com.bankpilot.demo;

import java.math.BigDecimal;
import java.sql.Date;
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

/** D17: DEMO-ONLY flower/cake purchase planning. No payment, shipment or balance debit. */
@Service
public class DemoBirthdayProcurementService {
    private static final ZoneId CN = ZoneId.of("Asia/Shanghai");
    private static final Pattern KEY = Pattern.compile("[A-Za-z0-9_-]{8,64}");
    private final JdbcTemplate jdbc;
    public DemoBirthdayProcurementService(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    private static Timestamp now() { return Timestamp.valueOf(LocalDateTime.now(CN)); }
    private static ResponseStatusException bad(String msg) { return new ResponseStatusException(HttpStatus.BAD_REQUEST,msg); }
    private static ResponseStatusException conflict(String msg) { return new ResponseStatusException(HttpStatus.CONFLICT,msg); }
    private static ResponseStatusException missing() { return new ResponseStatusException(HttpStatus.NOT_FOUND,"Not found"); }
    private void lockUser(long userId) {
        var found=jdbc.query("SELECT id FROM users WHERE id=? AND status='ACTIVE' FOR UPDATE",(rs,i)->rs.getLong(1),userId);
        if(found.size()!=1) throw missing();
    }
    public record Product(long productId,long merchantId,String merchantName,String productName,
                          BigDecimal unitPrice,boolean available,String source) {}
    public record Purchase(long orderId,Long eventId,long reservationId,long productId,
                           int quantity,BigDecimal unitPrice,BigDecimal amount,String status,
                           String source) {}
    public record Reminder(long taskId,long eventId,String personLabel,LocalDate birthdayDate,
                           LocalDate dueDate,String status,String source) {}
    private record Event(long id,int month,int day) {}
    private record Reserved(long eventId,BigDecimal amount,String status) {}

    @Transactional(readOnly=true)
    public List<Product> products() {
        return jdbc.query("""
            SELECT p.id,p.merchant_id,m.display_name,p.name,p.unit_price,p.enabled
              FROM demo_birthday_products p JOIN demo_birthday_merchants m ON m.id=p.merchant_id
             ORDER BY p.id
            """,(rs,i)->new Product(rs.getLong(1),rs.getLong(2),rs.getString(3),rs.getString(4),
                                      rs.getBigDecimal(5),rs.getBoolean(6),"JAVA_MYSQL_DEMO_ONLY"));
    }
    private Event event(long uid,long eid) {
        var list=jdbc.query("SELECT id,event_month,event_day FROM demo_life_events WHERE id=? AND user_id=?",
                            (rs,i)->new Event(rs.getLong(1),rs.getInt(2),rs.getInt(3)),eid,uid);
        if(list.isEmpty()) throw missing();
        return list.get(0);
    }
    private Reserved reservation(long uid,long rid) {
        var list=jdbc.query("""
            SELECT event_id,amount,status FROM demo_budget_reservations WHERE id=? AND user_id=? FOR UPDATE
            """,(rs,i)->new Reserved(rs.getLong(1),rs.getBigDecimal(2),rs.getString(3)),rid,uid);
        if(list.isEmpty()) throw missing();
        return list.get(0);
    }
    private Product product(long pid) {
        return products().stream().filter(p->p.productId()==pid).findFirst().orElseThrow(DemoBirthdayProcurementService::missing);
    }
    private Purchase load(long uid,long oid,boolean lock) {
        String sql="""
            SELECT id,event_id,reservation_id,product_id,quantity,unit_price,total_amount,status
              FROM demo_birthday_orders WHERE id=? AND user_id=?
            """+(lock?" FOR UPDATE":"");
        var rows=jdbc.query(sql,(rs,i)->new Purchase(rs.getLong(1),
            rs.getObject(2)==null?null:rs.getLong(2),rs.getLong(3),rs.getLong(4),rs.getInt(5),
            rs.getBigDecimal(6),rs.getBigDecimal(7),rs.getString(8),"JAVA_MYSQL_SIMULATED_ONLY"),oid,uid);
        if(rows.isEmpty()) throw missing();
        return rows.get(0);
    }
    @Transactional(readOnly=true)
    public Purchase order(long uid,long oid) { return load(uid,oid,false); }
    @Transactional(readOnly=true)
    public List<Purchase> orders(long uid) {
        return jdbc.query("""
             SELECT id,event_id,reservation_id,product_id,quantity,unit_price,total_amount,status
             FROM demo_birthday_orders WHERE user_id=? ORDER BY id DESC
             """,(rs,i)->new Purchase(rs.getLong(1),rs.getObject(2)==null?null:rs.getLong(2),
                 rs.getLong(3),rs.getLong(4),rs.getInt(5),rs.getBigDecimal(6),rs.getBigDecimal(7),
                 rs.getString(8),"JAVA_MYSQL_SIMULATED_ONLY"),uid);
    }
    @Transactional
    public Purchase prepare(long uid,long eid,long rid,long pid,int qty,String requestId) {
        if(requestId==null || !KEY.matcher(requestId).matches()) throw bad("Invalid requestId");
        if(qty<1 || qty>10) throw bad("Quantity must be between 1 and 10");
        lockUser(uid); // serializes all new orders and decisions for this bank user
        var prior=jdbc.query("SELECT id FROM demo_birthday_orders WHERE user_id=? AND request_id=?",
                              (rs,i)->rs.getLong(1),uid,requestId);
        if(!prior.isEmpty()) {
            Purchase p=load(uid,prior.get(0),false);
            if(p.eventId()==null || p.eventId()!=eid || p.reservationId()!=rid || p.productId()!=pid || p.quantity()!=qty)
                throw conflict("requestId already used for another purchase");
            return p;
        }
        event(uid,eid);
        Reserved r=reservation(uid,rid);
        if(r.eventId()!=eid || !"ACTIVE".equals(r.status())) throw conflict("Active reservation for this event required");
        Product p=product(pid);
        if(!p.available()) throw conflict("Demo product unavailable");
        BigDecimal amount=p.unitPrice().multiply(BigDecimal.valueOf(qty));
        BigDecimal allocated=jdbc.queryForObject("""
           SELECT COALESCE(SUM(total_amount),0) FROM demo_birthday_orders
           WHERE user_id=? AND reservation_id=? AND status IN ('PENDING_CONFIRM','SIMULATED_PLACED')
           """,BigDecimal.class,uid,rid);
        if(allocated==null) allocated=BigDecimal.ZERO;
        if(amount.add(allocated).compareTo(r.amount())>0)
            throw conflict("Simulated order exceeds remaining planned reservation allocation");
        jdbc.update("""
          INSERT INTO demo_birthday_orders
            (user_id,event_id,reservation_id,product_id,quantity,unit_price,total_amount,status,request_id,created_at)
          VALUES (?,?,?,?,?,?,?,'PENDING_CONFIRM',?,?)
          """,uid,eid,rid,pid,qty,p.unitPrice(),amount,requestId,now());
        Long oid=jdbc.queryForObject("SELECT id FROM demo_birthday_orders WHERE user_id=? AND request_id=?",
                   Long.class,uid,requestId);
        if(oid==null) throw new IllegalStateException("Prepared order missing");
        jdbc.update("""
          INSERT INTO demo_birthday_order_audit(order_id,user_id,action,created_at)
          VALUES (?,?,'PREPARE',?)
          """,oid,uid,now());
        return load(uid,oid,false);
    }
    @Transactional
    public Purchase decide(long uid,long oid,boolean confirmed) {
        lockUser(uid);
        Purchase old=load(uid,oid,true);
        if(!"PENDING_CONFIRM".equals(old.status())) return old; // terminal idempotency
        if(confirmed) {
            // Do not confirm a prepared order against a released/deleted soft reservation.
            Reserved r=reservation(uid,old.reservationId());
            if(!"ACTIVE".equals(r.status()) || old.eventId()==null || r.eventId()!=old.eventId())
                throw conflict("Reservation was changed; cannot confirm original simulated order");
        }
        String next=confirmed?"SIMULATED_PLACED":"CANCELLED";
        jdbc.update("UPDATE demo_birthday_orders SET status=?,decided_at=? WHERE id=? AND user_id=?",
                    next,now(),oid,uid);
        jdbc.update("""
          INSERT INTO demo_birthday_order_audit(order_id,user_id,action,created_at)
          VALUES (?,?,?,?)
          """,oid,uid,confirmed?"PLACE":"CANCEL",now());
        // Intentionally NO accounts, transactions, budget or investment write here.
        return load(uid,oid,false);
    }
    @Transactional(readOnly=true)
    public List<Reminder> tasks(long uid) {
        return jdbc.query("""
         SELECT t.id,t.event_id,e.person_label,t.birthday_date,t.due_date,t.status
         FROM demo_birthday_due_tasks t JOIN demo_life_events e ON e.id=t.event_id
         WHERE t.user_id=? ORDER BY t.due_date DESC,t.id DESC
         """,(rs,i)->new Reminder(rs.getLong(1),rs.getLong(2),rs.getString(3),
                 rs.getDate(4).toLocalDate(),rs.getDate(5).toLocalDate(),rs.getString(6),
                 "JAVA_MYSQL_REMINDER_ONLY"),uid);
    }
    /** Deterministic date parameter lets JUnit verify birthday-minus-two-days without waiting. */
    @Transactional
    public int reconcile(long uid,LocalDate today) {
        lockUser(uid);
        var events=jdbc.query("""
             SELECT id,event_month,event_day FROM demo_life_events WHERE user_id=?
             """,(rs,i)->new Event(rs.getLong(1),rs.getInt(2),rs.getInt(3)),uid);
        int created=0;
        for(Event e:events) {
            for(int year=today.getYear();year<=today.getYear()+1;year++) {
                LocalDate birthday;
                try { birthday=LocalDate.of(year,e.month(),e.day()); }
                catch(DateTimeException ex) { continue; } // Feb 29 non-leap years
                LocalDate due=birthday.minusDays(2);
                if(today.isBefore(due) || today.isAfter(birthday)) continue;
                Long exists=jdbc.queryForObject("""
                    SELECT COUNT(*) FROM demo_birthday_due_tasks
                    WHERE user_id=? AND event_id=? AND birthday_date=?
                    """,Long.class,uid,e.id(),Date.valueOf(birthday));
                if(exists!=null && exists>0) continue;
                jdbc.update("""
                    INSERT INTO demo_birthday_due_tasks
                      (user_id,event_id,birthday_date,due_date,status,created_at)
                    VALUES (?,?,?,?,'PENDING',?)
                    """,uid,e.id(),Date.valueOf(birthday),Date.valueOf(due),now());
                created++;
            }
        }
        return created;
    }
    @Transactional
    public void markDone(long uid,long tid) {
        lockUser(uid);
        var found=jdbc.query("SELECT status FROM demo_birthday_due_tasks WHERE id=? AND user_id=? FOR UPDATE",
            (rs,i)->rs.getString(1),tid,uid);
        if(found.isEmpty()) throw missing();
        if("DONE".equals(found.get(0))) return;
        jdbc.update("UPDATE demo_birthday_due_tasks SET status='DONE',completed_at=? WHERE id=? AND user_id=?",
             now(),tid,uid);
    }
    @Transactional(readOnly=true)
    public List<Long> activeUserIds() {
        return jdbc.query("SELECT id FROM users WHERE status='ACTIVE' ORDER BY id",
             (rs,i)->rs.getLong(1));
    }
}
