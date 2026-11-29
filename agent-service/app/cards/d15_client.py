"""D15 fixed Java card-control endpoints. Never expose a model-controlled URL."""
from __future__ import annotations
import os
import httpx
from app import banking_client as bank

BASE=os.getenv('BANK_CARD_CONTROLS_API_BASE', 'http://127.0.0.1:8080/api/demo/card-controls').rstrip('/')

async def call(method, path, bearer, payload=None):
    if os.getenv('BANK_API_MODE','java').lower()!='java':
        raise bank.BankError('Card controls require Java/MySQL demo mode',503)
    if not isinstance(bearer,str) or not bearer.startswith('Bearer ') or not bearer[7:].strip():
        raise bank.BankError('Please log in',401)
    if method not in ('GET','POST') or not path.startswith('/'):
        raise bank.BankError('Unsupported card control API',400)
    try:
        async with httpx.AsyncClient(timeout=12) as http:
            response=await http.request(method,BASE+path,
                       headers={'Authorization':bearer},json=payload)
        if response.status_code>=400:
            status=response.status_code
            raise bank.BankError('Java denied card control request; check original request',
                status if status in (400,401,403,404,409,422,503) else 502)
        return response.json()
    except bank.BankError:
        raise
    except (httpx.HTTPError,ValueError) as exc:
        raise bank.BankError('Card request result unknown; query Java original request',502) from exc


def positive_id(v):
    if type(v) is not int or v<=0:
        raise bank.BankError('Invalid card/control ID',400)

async def get_request(bearer,card_id,control_id):
    positive_id(card_id);positive_id(control_id)
    result=await call('GET',f'/{card_id}/requests/{control_id}',bearer)
    if not isinstance(result,dict) or result.get('controlId')!=control_id or result.get('cardId')!=card_id:
        raise bank.BankError('Java card request identity mismatch',502)
    return result

async def requests(bearer,card_id):
    positive_id(card_id)
    result=await call('GET',f'/{card_id}/requests',bearer)
    if not isinstance(result,list):raise bank.BankError('Invalid Java control list',502)
    return result

async def prepare(bearer,card_id,action,limit,request_id):
    positive_id(card_id)
    if action not in ('LOCK','UNLOCK','REPORT_LOST','LIMIT_INCREASE'):
        raise bank.BankError('Invalid card action',400)
    result=await call('POST',f'/{card_id}/prepare',bearer,
        {'action':action,'newSingleLimit':limit,'requestId':request_id})
    if not isinstance(result,dict) or result.get('cardId')!=card_id or result.get('action')!=action:
        raise bank.BankError('Card request response inconsistent',409)
    return result

async def confirm(bearer,card_id,control_id,approved,otp):
    positive_id(card_id);positive_id(control_id)
    if type(approved) is not bool:
        raise bank.BankError('Explicit boolean decision required',400)
    return await call('POST',f'/{card_id}/requests/{control_id}/confirm',bearer,
        {'confirmed':approved,'otpCode':otp})

async def demo_otp(bearer,card_id,control_id):
    positive_id(card_id);positive_id(control_id)
    return await call('GET',f'/{card_id}/requests/{control_id}/demo-otp',bearer)
