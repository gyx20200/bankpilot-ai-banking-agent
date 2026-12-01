"""D17 birthday cross-scene plan and explicit simulated-order approvals."""
from __future__ import annotations
from datetime import datetime, date, timedelta
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, StrictBool
from app import banking_client as bank
from app.life import client as life
from . import client, workflow

router=APIRouter(prefix='/api/agent/birthday',tags=['D17 simulated birthday'])
CN=ZoneInfo('Asia/Shanghai')

class Start(BaseModel):
    eventId:int=Field(gt=0)
    reservationId:int=Field(gt=0)
    productId:int=Field(gt=0)
    quantity:int=Field(ge=1,le=10)
    requestId:str=Field(pattern=r'^[A-Za-z0-9_-]{8,64}$')

class Decision(BaseModel):
    threadId:str=Field(min_length=12,max_length=96)
    approved:StrictBool

async def user(bearer):
    try: profile=await bank.current_user(bearer)
    except bank.BankError as e: raise HTTPException(e.status,str(e)) from e
    return profile['userId']

def fail(e):
    raise HTTPException(e.status,str(e)) from e

@router.get('/products')
async def products(authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.products(authorization)
    except bank.BankError as e:fail(e)

@router.get('/orders')
async def orders(authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.orders(authorization)
    except bank.BankError as e:fail(e)

@router.get('/orders/{oid}')
async def order(oid:int,authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.order(authorization,oid)
    except bank.BankError as e:fail(e)

@router.get('/plan/{event_id}')
async def plan(event_id:int,authorization:str|None=Header(default=None)):
    await user(authorization)
    try:
        event=await life.event(authorization,event_id)
        reserves=await life.reservations(authorization)
        products=await client.products(authorization)
        orders=await client.orders(authorization)
    except bank.BankError as e:fail(e)
    today=datetime.now(CN).date()
    next_birth=None
    for y in range(today.year,today.year+9):
        try:d=date(y,event['month'],event['day'])
        except ValueError:continue
        if d>=today:
            next_birth=d
            break
    if next_birth is None:raise HTTPException(502,'No valid birthday occurrence')
    active=[r for r in reserves if r['status']=='ACTIVE' and r.get('eventId')==event_id]
    remaining=sum((Decimal(str(r['amount'])) for r in active),Decimal('0'))
    allocated=sum((Decimal(str(o['amount'])) for o in orders
                   if o.get('reservationId') in {r['reservationId'] for r in active}
                   and o.get('status') in {'PENDING_CONFIRM','SIMULATED_PLACED'}),Decimal('0'))
    return {'eventId':event_id,'personLabel':event['personLabel'],
      'birthdayDate':next_birth.isoformat(), 'reminderDate':(next_birth-timedelta(days=2)).isoformat(),
      'reservedAmount':f'{remaining:.2f}','allocatedToSimulatedOrders':f'{allocated:.2f}',
      'suggestions':[{'productId':p['productId'],'name':p['productName'],
                      'merchant':p['merchantName'],'price':str(p['unitPrice'])}
                     for p in products if p['available']],
      'steps':['查看已授权生日与预算','选择模拟鲜花或蛋糕','人工确认模拟采购单','到期提醒只提示，不自动购买'],
      'notice':'仅模拟订单，不支付、不配送、不自动扣减D16预留。'}

@router.post('/start')
async def start(body:Start, authorization:str|None=Header(default=None)):
    uid=await user(authorization)
    try:
        order=await client.prepare(authorization,body.model_dump())
    except bank.BankError as e:fail(e)
    if order.get('status')!='PENDING_CONFIRM':
        return {'status':'ALREADY_TERMINAL','order':order,'notice':'Java 已存在该原订单，不重新审批；请查询状态。'}
    thread=uuid4().hex
    result=await workflow.begin(thread,uid,int(order['orderId']),
          f"模拟商品 #{order['productId']} × {order['quantity']}，合计 ¥{order['amount']}")
    return {**result,'order':order}

@router.post('/resume')
async def resume(body:Decision,authorization:str|None=Header(default=None)):
    uid=await user(authorization)
    try:oid,approved=await workflow.resume(body.threadId,uid,body.approved)
    except PermissionError as e:raise HTTPException(404,'Approval thread not found') from e
    except ValueError as e:raise HTTPException(409,str(e)) from e
    try:
        result=await client.decide(authorization,oid,approved)
        verified=await client.order(authorization,oid)
    except bank.BankError as e:fail(e)
    if result['status']!=verified['status']:
        raise HTTPException(502,'Java order verification mismatch')
    return {'status':'COMPLETED' if verified['status']=='SIMULATED_PLACED' else 'CANCELLED',
            'order':verified,'notice':'仅模拟采购订单；没有真实支付或配送。'}

@router.post('/orders/{oid}/cancel')
async def cancel_old(oid:int,authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.decide(authorization,oid,False)
    except bank.BankError as e:fail(e)

@router.get('/tasks')
async def tasks(authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.tasks(authorization)
    except bank.BankError as e:fail(e)

@router.post('/tasks/reconcile')
async def reconcile(authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.reconcile(authorization)
    except bank.BankError as e:fail(e)

@router.post('/tasks/{tid}/done')
async def done(tid:int,authorization:str|None=Header(default=None)):
    await user(authorization)
    try:return await client.done(authorization,tid)
    except bank.BankError as e:fail(e)
