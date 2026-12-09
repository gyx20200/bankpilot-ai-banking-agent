import json
import random
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000"
RUN = str(random.randint(10**11, 10**12 - 1))
MY_PHONE = "13" + str(random.randint(10**8, 10**9 - 1))
PAYEE_PHONE = "13" + str(random.randint(10**8, 10**9 - 1))
PASSWORD = "Bankpilot2026!"
results = []


def call(method, path, payload=None, token=None, timeout=240):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"raw": raw[:300]}


def record(label, status, body):
    entry = {"case": label, "http": status}
    if isinstance(body, dict):
        entry.update({
            "status": body.get("status"),
            "assistantPersisted": body.get("assistantPersisted"),
            "warning": body.get("assistantHistoryWarning"),
            "reply": str(body.get("assistantReply") or body.get("reply") or "")[:100],
            "detail": str(body.get("detail") or "")[:200] if status >= 400 else None,
        })
    else:
        entry["body"] = str(body)[:200]
    results.append(entry)
    print(json.dumps(entry, ensure_ascii=False))
    return body


call("POST", "/api/agent/auth/register", {"username": "u" + PAYEE_PHONE[-8:], "password": PASSWORD,
                                         "fullName": "李小四", "phone": PAYEE_PHONE})
call("POST", "/api/agent/auth/register", {"username": "u" + MY_PHONE[-8:], "password": PASSWORD,
                                         "fullName": "验收用户", "phone": MY_PHONE})
status, body = call("POST", "/api/agent/auth/login", {"username": "u" + MY_PHONE[-8:], "password": PASSWORD})
token = body["token"]
_, created = call("POST", "/api/agent/conversations", {"title": "P2 verify " + RUN}, token)
conversation_id = created["conversationId"]
print("conversation", conversation_id)

cases = [
    ("balance", "帮我查一下账户余额"),
    ("transactions", "帮我查一下上个月的流水"),
    ("knowledge", "存款保险的赔付上限是多少？"),
    ("transfer", "帮我给李小四转账100元，备注验收"),
]
for label, message in cases:
    request_id = f"p2{label}{RUN}"[:32]
    call("POST", f"/api/agent/conversations/{conversation_id}/messages",
         {"content": message, "requestId": request_id}, token)
    status, body = call("POST", "/api/agent/workflows/dynamic/start", {
        "message": message, "conversationId": conversation_id, "userMessageRequestId": request_id,
    }, token)
    record(label, status, body)

    if label == "transfer" and body.get("status") == "WAITING_RECIPIENT_SELECTION":
        choices = body.get("recipientChoices") or []
        chosen = choices[0].get("recipientId") or choices[0].get("id")
        status, body = call("POST", "/api/agent/workflows/dynamic/recipient/select",
                            {"threadId": body["threadId"], "recipientId": int(chosen)}, token)
        record("transfer/select", status, body)
        status, body = call("POST", "/api/agent/workflows/dynamic/resume",
                            {"threadId": body["threadId"], "approved": True}, token)
        record("transfer/approve", status, body)

Path("../reports/e2e_p2.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
