"""Fixed Java-only D17 client. Never relays model-selected URLs or payment credentials."""
from __future__ import annotations
import os
import httpx
from app import banking_client as bank

BASE = os.getenv('BANK_BIRTHDAY_API_BASE', 'http://127.0.0.1:8080/api/demo/birthday').rstrip('/')

async def call(method: str, path: str, bearer: str | None, payload: dict | None = None):
    if os.getenv('BANK_API_MODE', 'java').lower() != 'java':
        raise bank.BankError('Birthday purchase simulation needs Java/MySQL', 503)
    if not bearer or not bearer.startswith('Bearer ') or not bearer[7:].strip():
        raise bank.BankError('请先登录', 401)
    if method not in {'GET', 'POST'} or not path.startswith('/'):
        raise bank.BankError('Unsupported birthday API', 400)
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=False) as session:
            response = await session.request(method, BASE + path,
                headers={'Authorization': bearer}, json=payload)
        if response.status_code >= 400:
            status=response.status_code
            raise bank.BankError('Java 拒绝该模拟采购操作，请查询原订单或事件。',
                                 status if status in {400,401,403,404,409,422,503} else 502)
        return response.json()
    except bank.BankError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise bank.BankError('Java 请求结果不确定；请查询原订单，勿重新创建。', 502) from exc

async def products(bearer): return await call('GET', '/products', bearer)
async def orders(bearer): return await call('GET', '/orders', bearer)
async def order(bearer, oid): return await call('GET', f'/orders/{int(oid)}', bearer)
async def prepare(bearer, body): return await call('POST','/orders/prepare',bearer,body)
async def decide(bearer, oid, confirmed):
    return await call('POST',f'/orders/{int(oid)}/decision',bearer,{'confirmed':confirmed})
async def tasks(bearer): return await call('GET','/tasks',bearer)
async def reconcile(bearer): return await call('POST','/tasks/reconcile',bearer,{})
async def done(bearer, tid): return await call('POST',f'/tasks/{int(tid)}/done',bearer,{})
