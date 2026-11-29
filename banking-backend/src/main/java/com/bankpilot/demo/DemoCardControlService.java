package com.bankpilot.demo;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/** D15 demo-card metadata controls. NOT a card issuer, payment rail, or real MFA. */
@Service
public class DemoCardControlService {
    private static final ZoneId CN = ZoneId.of("Asia/Shanghai");
    private static final Pattern KEY = Pattern.compile("[A-Za-z0-9_-]{8,64}");
    private static final Pattern MONEY = Pattern.compile("[0-9]{1,6}(?:\\.[0-9]{1,2})?");
    private static final int MAX_OTP_FAILURES = 5;
    private final JdbcTemplate jdbc;
    private final boolean devOtpEnabled;
    private final SecureRandom random = new SecureRandom();
    // Local-only demo delivery channel. Never used to approve on behalf of a user.
    private final Map<Long, String> debugCodes = new ConcurrentHashMap<>();

    public DemoCardControlService(JdbcTemplate jdbc,
            @Value("${bankpilot.demo.otp.debug-enabled:false}") boolean devOtpEnabled) {
        this.jdbc = jdbc;
        this.devOtpEnabled = devOtpEnabled;
    }
    private static LocalDateTime now() { return LocalDateTime.now(CN); }
    private static Timestamp stamp() { return Timestamp.valueOf(now()); }
    private static ResponseStatusException bad(String s) { return new ResponseStatusException(HttpStatus.BAD_REQUEST, s); }
    private static ResponseStatusException conflict(String s) { return new ResponseStatusException(HttpStatus.CONFLICT, s); }
    private static ResponseStatusException missing() { return new ResponseStatusException(HttpStatus.NOT_FOUND, "Card control request not found"); }
    private static void key(String k) { if(k == null || !KEY.matcher(k).matches()) throw bad("Invalid requestId"); }

    public record ControlView(long controlId, long cardId, String action,
            BigDecimal requestedSingleLimit, String status, boolean otpRequired,
            int remainingAttempts, String result, String source) {}
    private record Card(long id,String state,BigDecimal daily,BigDecimal single) {}
    private record Control(long id,long cardId,String action,BigDecimal requested,
            String expectedState,BigDecimal expectedSingle,String status,
            String salt,String hash,LocalDateTime expires,int failures,LocalDateTime created) {}

    private void lockUser(long uid) {
        var ids = jdbc.query("SELECT id FROM users WHERE id=? AND status='ACTIVE' FOR UPDATE",
                (rs,i)->rs.getLong(1),uid);
        if(ids.size()!=1) throw missing();
    }
    private Card card(long uid,long cid,boolean lock) {
        String sql = "SELECT id,status,daily_ceiling,single_tx_limit FROM demo_virtual_cards WHERE id=? AND user_id=?" +
                (lock ? " FOR UPDATE" : "");
        var rows = jdbc.query(sql,(rs,i)->new Card(rs.getLong(1),rs.getString(2),rs.getBigDecimal(3),
                rs.getBigDecimal(4)),cid,uid);
        if(rows.isEmpty()) throw missing();
        return rows.get(0);
    }
    private Control control(long uid,long cid,long rid,boolean lock) {
        String sql = """
           SELECT id,card_id,action,requested_single_limit,expected_card_status,expected_single_limit,
                  status,otp_salt,otp_hash,otp_expires_at,otp_failed_attempts,created_at
           FROM demo_card_control_requests WHERE id=? AND user_id=? AND card_id=?
           """ + (lock ? " FOR UPDATE" : "");
        var rows=jdbc.query(sql,(rs,i)->new Control(rs.getLong(1),rs.getLong(2),rs.getString(3),
             rs.getBigDecimal(4),rs.getString(5),rs.getBigDecimal(6),rs.getString(7),
             rs.getString(8),rs.getString(9),
             rs.getTimestamp(10)==null?null:rs.getTimestamp(10).toLocalDateTime(),
             rs.getInt(11),rs.getTimestamp(12).toLocalDateTime()),rid,uid,cid);
        if(rows.isEmpty()) throw missing();
        return rows.get(0);
    }
    private static boolean otpAction(String action) {
        return "UNLOCK".equals(action) || "LIMIT_INCREASE".equals(action);
    }
    private static BigDecimal newLimit(String action,String s) {
        if(!"LIMIT_INCREASE".equals(action)) {
            if(s!=null && !s.isBlank()) throw bad("Limit is not permitted for this action");
            return null;
        }
        if(s==null || !MONEY.matcher(s).matches()) throw bad("Invalid new single limit");
        BigDecimal v=new BigDecimal(s).setScale(2,RoundingMode.UNNECESSARY);
        if(v.signum()<=0) throw bad("Limit must be positive");
        return v;
    }
    private static void transitionAllowed(Card c,String action,BigDecimal proposed) {
        boolean valid=switch(action) {
            case "LOCK" -> "ACTIVE".equals(c.state());
            case "UNLOCK" -> "LOCKED".equals(c.state());
            case "REPORT_LOST" -> "ACTIVE".equals(c.state()) || "LOCKED".equals(c.state());
            case "LIMIT_INCREASE" -> "ACTIVE".equals(c.state()) && proposed!=null &&
                    proposed.compareTo(c.single())>0 && proposed.compareTo(c.daily())<=0;
            default -> false;
        };
        if(!valid) throw conflict("Card state or limit does not permit this action");
    }
    private static String digest(String salt,String otp) {
        try {
            PBEKeySpec spec=new PBEKeySpec(otp.toCharArray(),HexFormat.of().parseHex(salt),65_536,256);
            try {
                byte[] hash=SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
                return HexFormat.of().formatHex(hash);
            } finally { spec.clearPassword(); }
        } catch (Exception e) { throw new IllegalStateException("OTP verification unavailable",e); }
    }
    private ControlView view(Control r,String result) {
        return new ControlView(r.id(),r.cardId(),r.action(),r.requested(),r.status(),otpAction(r.action()),
                Math.max(0,MAX_OTP_FAILURES-r.failures()),result,"JAVA_MYSQL_DEMO_ONLY");
    }
    private void status(long id,String s) {
        jdbc.update("UPDATE demo_card_control_requests SET status=?,updated_at=? WHERE id=?",s,stamp(),id);
    }
    @Transactional(readOnly=true)
    public ControlView get(long uid,long cid,long id) {
        card(uid,cid,false);
        return view(control(uid,cid,id,false),"CURRENT");
    }
    @Transactional(readOnly=true)
    public List<ControlView> list(long uid,long cid) {
        card(uid,cid,false);
        var ids=jdbc.query("SELECT id FROM demo_card_control_requests WHERE user_id=? AND card_id=? ORDER BY id DESC LIMIT 30",
                (rs,i)->rs.getLong(1),uid,cid);
        return ids.stream().map(id->view(control(uid,cid,id,false),"CURRENT")).toList();
    }

    @Transactional
    public ControlView prepare(long uid,long cid,String action,String limit,String requestId) {
        key(requestId);
        BigDecimal desired=newLimit(action,limit);
        if(!List.of("LOCK","UNLOCK","REPORT_LOST","LIMIT_INCREASE").contains(action)) throw bad("Unknown card action");
        if(otpAction(action) && !devOtpEnabled)
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                "D15 demo OTP delivery is disabled; configure a real independent provider before deployment");
        lockUser(uid);
        Card c=card(uid,cid,true);
        var previous=jdbc.query("""
            SELECT id,card_id,action,requested_single_limit FROM demo_card_control_requests
             WHERE user_id=? AND request_id=? FOR UPDATE
            """,(rs,i)->new Object[]{rs.getLong(1),rs.getLong(2),rs.getString(3),rs.getBigDecimal(4)},uid,requestId);
        if(!previous.isEmpty()) {
            Object[] p=previous.get(0);BigDecimal prev=(BigDecimal)p[3];
            if((long)p[1]!=cid || !action.equals(p[2]) || (prev==null?desired!=null:desired==null||prev.compareTo(desired)!=0))
                throw conflict("requestId reused for a different card operation");
            return view(control(uid,cid,(long)p[0],false),"IDEMPOTENT_REPLAY");
        }
        transitionAllowed(c,action,desired);
        String salt=null,hash=null,code=null;
        LocalDateTime expires=null;
        if(otpAction(action)) {
            byte[] b=new byte[16];random.nextBytes(b);
            salt=HexFormat.of().formatHex(b);
            code="%06d".formatted(random.nextInt(1_000_000));
            hash=digest(salt,code);
            expires=now().plusMinutes(2);
        }
        jdbc.update("""
           INSERT INTO demo_card_control_requests(user_id,card_id,request_id,action,requested_single_limit,
                expected_card_status,expected_single_limit,status,otp_salt,otp_hash,otp_expires_at,
                otp_failed_attempts,created_at,updated_at)
           VALUES(?,?,?,?,?,?,?, ?,?,?,?,0,?,?)
           """,uid,cid,requestId,action,desired,c.state(),c.single(),
                otpAction(action)?"PENDING_OTP":"PENDING_CONFIRM",salt,hash,
                expires==null?null:Timestamp.valueOf(expires),stamp(),stamp());
        Long id=jdbc.queryForObject("SELECT id FROM demo_card_control_requests WHERE user_id=? AND request_id=?",
                Long.class,uid,requestId);
        if(id==null) throw new IllegalStateException("Created request not found");
        if(code!=null) debugCodes.put(id,code);
        return view(control(uid,cid,id,false),otpAction(action)?"DEMO_OTP_ISSUED":"AWAITING_CONFIRMATION");
    }

    @Transactional
    public ControlView confirm(long uid,long cid,long id,boolean confirmed,String otp) {
        lockUser(uid);
        Card c=card(uid,cid,true);
        Control r=control(uid,cid,id,true);
        if(!r.status().startsWith("PENDING_")) return view(r,"ALREADY_TERMINAL");
        if(!confirmed) {
            status(id,"CANCELLED");debugCodes.remove(id);
            return view(control(uid,cid,id,false),"CANCELLED_BY_USER");
        }
        if(r.created().isBefore(now().minusMinutes(5))) {
            status(id,"EXPIRED");debugCodes.remove(id);
            return view(control(uid,cid,id,false),"APPROVAL_EXPIRED");
        }
        if(otpAction(r.action())) {
            if(r.expires()==null || !r.expires().isAfter(now())) {
                status(id,"EXPIRED");debugCodes.remove(id);
                return view(control(uid,cid,id,false),"OTP_EXPIRED");
            }
            if(otp==null || !otp.matches("\\d{6}")) return view(r,"OTP_REQUIRED");
            if(!MessageDigest.isEqual(r.hash().getBytes(StandardCharsets.UTF_8),
                    digest(r.salt(),otp).getBytes(StandardCharsets.UTF_8))) {
                int fails=r.failures()+1;
                String next=fails>=MAX_OTP_FAILURES?"OTP_LOCKED":r.status();
                jdbc.update("UPDATE demo_card_control_requests SET otp_failed_attempts=?,status=?,updated_at=? WHERE id=?",
                    fails,next,stamp(),id);
                if(fails>=MAX_OTP_FAILURES) debugCodes.remove(id);
                return view(control(uid,cid,id,false),fails>=MAX_OTP_FAILURES?"OTP_LOCKED":"OTP_INVALID");
            }
        }
        if(!c.state().equals(r.expectedState()) || c.single().compareTo(r.expectedSingle())!=0) {
            status(id,"STALE");debugCodes.remove(id);
            return view(control(uid,cid,id,false),"CARD_CHANGED_SINCE_PREPARE");
        }
        transitionAllowed(c,r.action(),r.requested());
        String nextState=switch(r.action()) {
            case "LOCK" -> "LOCKED";
            case "UNLOCK" -> "ACTIVE";
            case "REPORT_LOST" -> "LOST";
            default -> c.state();
        };
        BigDecimal nextLimit="LIMIT_INCREASE".equals(r.action())?r.requested():c.single();
        int changed=jdbc.update("UPDATE demo_virtual_cards SET status=?,single_tx_limit=? WHERE id=? AND user_id=?",
                nextState,nextLimit,cid,uid);
        if(changed!=1) throw conflict("Card state update failed");
        jdbc.update("""
          INSERT INTO demo_card_control_events(request_id,user_id,card_id,action,old_status,new_status,
                    old_limit,new_limit,created_at) VALUES(?,?,?,?,?,?,?,?,?)
          """,id,uid,cid,r.action(),c.state(),nextState,c.single(),nextLimit,stamp());
        status(id,"COMPLETED");debugCodes.remove(id);
        return view(control(uid,cid,id,false),"BANK_VERIFIED");
    }

    /** Insecure local demonstration OTP retrieval; never enable outside isolated development. */
    @Transactional(readOnly=true)
    public String debugOtp(long uid,long cid,long id) {
        if(!devOtpEnabled) throw missing();
        Control r=control(uid,cid,id,false);
        if(!"PENDING_OTP".equals(r.status()) || r.expires()==null || !r.expires().isAfter(now())) throw missing();
        String code=debugCodes.get(id);
        if(code==null) throw missing();
        return code;
    }
}
