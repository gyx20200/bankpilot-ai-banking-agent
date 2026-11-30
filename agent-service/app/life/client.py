"""Fixed Java-backed life-budget client. No user-supplied URLs; no MCP write access."""
from __future__ import annotations
import os
import httpx
from app import banking_client as bank

BASE = os.getenv('BANK_LIFE_API_BASE', 'http://127.0.0.1:8080/api/demo/life').rstrip('/')

async def call(method: str, path: str, bearer: str | None, payload: dict | None = None):
    if os.getenv('BANK_API_MODE', 'java').lower() != 'java':
        raise bank.BankError('Life/budget demo requires Java/MySQL mode', 503)
    if not bearer or not bearer.startswith('Bearer ') or not bearer[7:].strip():
        raise bank.BankError('请先登录', 401)
    if method not in ('GET', 'POST', 'DELETE') or (path and not path.startswith('/')):
        raise bank.BankError('Unsupported life/budget route', 400)
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
            response = await client.request(method, BASE + path,
                                            headers={'Authorization': bearer}, json=payload)
        if response.status_code >= 400:
            status = response.status_code
            raise bank.BankError('Java 拒绝请求；请先查询原事件或预留记录。',
                                 status if status in (400,401,403,404,409,422,503) else 502)
        if response.status_code == 204 or not response.content:
            return {'status': 'DELETED'}
        return response.json()
    except bank.BankError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise bank.BankError('Java 操作结果不确定；请查询原记录，勿直接重试创建。', 502) from exc

async def events(token): return await call('GET', '/events', token)
async def event(token, eid): return await call('GET', f'/events/{int(eid)}', token)
async def summary(token): return await call('GET', '/summary', token)
async def reservations(token): return await call('GET', '/reservations', token)
async def remember(token, payload): return await call('POST', '/events', token, payload)
async def reserve(token, payload): return await call('POST', '/reservations', token, payload)
async def release(token, rid): return await call('POST', f'/reservations/{int(rid)}/release',token, {'confirmed': True})
async def forget(token, eid): return await call('DELETE', f'/events/{int(eid)}',token)
