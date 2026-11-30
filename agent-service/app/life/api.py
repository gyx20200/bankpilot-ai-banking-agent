"""D16 user-consented life-event and planning-budget APIs. No automatic purchase.

Writes are allowed only via an explicit browser confirmation POST. The preview and
planning routes are read-only. No raw birthday/amount is sent to an LLM provider.
"""
from __future__ import annotations
from datetime import datetime, date
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, StrictBool
from app import banking_client as bank
from . import client
from .extractor import preview as extract_preview, ExtractionError

router = APIRouter(prefix='/api/agent/life', tags=['D16 Consented Demo Memory'])
CN = ZoneInfo('Asia/Shanghai')

class PreviewBody(BaseModel):
    message: str = Field(min_length=1, max_length=160)
class ConfirmBody(BaseModel):
    action: str
    confirmed: StrictBool
    requestId: str = Field(pattern=r'^[A-Za-z0-9_-]{8,64}$')
    personLabel: str | None = None
    month: int | None = None
    day: int | None = None
    eventId: int | None = None
    amount: str | None = None
class DecisionBody(BaseModel):
    confirmed: StrictBool

async def owner(token):
    try: profile = await bank.current_user(token)
    except bank.BankError as exc: raise HTTPException(exc.status,str(exc)) from exc
    uid=profile.get('userId')
    if type(uid) is not int or uid <= 0: raise HTTPException(502,'Java 用户身份无效')
    return uid

def error(exc):
    raise HTTPException(exc.status, str(exc)) from exc

@router.get('/events')
async def events(authorization: str | None = Header(default=None)):
    await owner(authorization)
    try: return await client.events(authorization)
    except bank.BankError as exc: error(exc)

@router.get('/reservations')
async def reservations(authorization: str | None = Header(default=None)):
    await owner(authorization)
    try: return await client.reservations(authorization)
    except bank.BankError as exc: error(exc)

@router.get('/summary')
async def summary(authorization: str | None = Header(default=None)):
    await owner(authorization)
    try: return await client.summary(authorization)
    except bank.BankError as exc: error(exc)

@router.post('/preview')
async def preview(body: PreviewBody, authorization: str | None = Header(default=None)):
    await owner(authorization)
    try:
        parsed=extract_preview(body.message)
        if parsed['action']=='RESERVE_BUDGET':
            available = await client.events(authorization)
            matching=[e for e in available if e['personLabel']==parsed['personLabel']]
            if len(matching)!=1:
                return {'status':'NEEDS_CLARIFICATION',
                        'details':'请先明确保存并确认该人的生日，再为该事件预留预算。'}
            parsed['eventId']=matching[0]['eventId']
        return {'status':'PREVIEW_ONLY', 'proposal':parsed,
                'notice':'尚未写入长期记忆或预留预算；必须由本人确认。'}
    except ExtractionError as exc:
        return {'status':'NEEDS_CLARIFICATION','details':str(exc)}
    except bank.BankError as exc: error(exc)

@router.post('/confirm')
async def confirm(body: ConfirmBody, authorization: str | None = Header(default=None)):
    await owner(authorization)
    if not body.confirmed:
        return {'status':'CANCELLED', 'details':'用户没有确认，Java 数据未变更'}
    try:
        if body.action=='REMEMBER_BIRTHDAY':
            if not body.personLabel or body.month is None or body.day is None:
                raise HTTPException(400,'确认缺少生日数据')
            return await client.remember(authorization,{
                'personLabel':body.personLabel,'month':body.month,'day':body.day,
                'consent':True,'requestId':body.requestId})
        if body.action=='RESERVE_BUDGET':
            if body.eventId is None or body.eventId<=0 or body.amount is None:
                raise HTTPException(400,'确认缺少事件或金额')
            return await client.reserve(authorization,{
                'eventId':body.eventId,'amount':body.amount,
                'confirmed':True,'requestId':body.requestId})
        raise HTTPException(400,'不受支持的事件操作')
    except bank.BankError as exc: error(exc)

@router.post('/reservations/{rid}/release')
async def release(rid: int, body: DecisionBody, authorization: str | None = Header(default=None)):
    await owner(authorization)
    if not body.confirmed: return {'status':'CANCELLED','details':'未改变预算预留'}
    try: return await client.release(authorization,rid)
    except bank.BankError as exc: error(exc)

@router.delete('/events/{eid}')
async def forget(eid: int, authorization: str | None = Header(default=None)):
    await owner(authorization)
    try: return await client.forget(authorization,eid)
    except bank.BankError as exc: error(exc)

@router.get('/plan/{eid}')
async def plan(eid: int, authorization: str | None = Header(default=None)):
    await owner(authorization)
    try:
        event = await client.event(authorization,eid)
        summary = await client.summary(authorization)
        reservations = await client.reservations(authorization)
    except bank.BankError as exc: error(exc)
    today=datetime.now(CN).date()
    next_day=None
    for year in range(today.year,today.year+9):
        try: candidate=date(year,event['month'],event['day'])
        except ValueError: continue
        if candidate>=today:
            next_day=candidate
            break
    if next_day is None: raise HTTPException(502,'下一次纪念日期计算失败')
    planned=sum((Decimal(str(r['amount'])) for r in reservations
                if r['status']=='ACTIVE' and r.get('eventId')==eid), Decimal('0'))
    return {
       'eventId':eid,'personLabel':event['personLabel'],'nextDate':next_day.isoformat(),
       'daysRemaining':(next_day-today).days,'eventReserved':f'{planned:.2f}',
       'planningAvailable':summary['planningAvailable'],
       'items':['核对生日日期与本人同意的记忆内容','查看模拟账户余额并明确预算',
                '如需预留，必须在页面再次确认','D17 采购前还需重新确认商户、金额与执行'],
       'notice':'仅生成规划，不会自动购买、转账、下单或设置后台提醒。',
       'source':'JAVA_MYSQL_CONSENTED_DEMO'
    }
