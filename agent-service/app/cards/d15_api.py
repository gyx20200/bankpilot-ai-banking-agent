"""D15 short-lived card-control approvals; OTP is never put into LangGraph state."""
from __future__ import annotations
import asyncio
import re
from datetime import datetime,timedelta,timezone
from uuid import uuid4
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, StrictBool
from langgraph.types import Command
from app import banking_client as bank
from app.graph.task_planner import plan_tasks,PlannerError
from . import client
from . import d15_client
from .d15_workflow import graph

router=APIRouter(prefix='/api/agent/card-controls',tags=['D15 Demo Card Controls'])
_sessions={}
_locks={}

class StartBody(BaseModel):
    message: str=Field(min_length=1,max_length=300)
    requestId: str=Field(pattern=r'^[A-Za-z0-9_-]{8,64}$')
class Decision(BaseModel):
    threadId: str=Field(min_length=8,max_length=128)
    approved: StrictBool
    otpCode: str | None=Field(default=None,max_length=6)
class DirectCancel(BaseModel):
    confirmed: StrictBool=False

async def owner(token):
    try: data=await bank.current_user(token)
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc
    uid=data.get('userId')
    if type(uid) is not int or uid<=0: raise HTTPException(502,'Java authentication invalid')
    return uid

async def ensure_one_card(token):
    cards=await client.cards(token)
    if len(cards)!=1:raise HTTPException(409,'D15 requires exactly one owned demo virtual card')
    card=cards[0]
    if type(card.get('cardId')) is not int:raise HTTPException(502,'Card identity invalid')
    return card

@router.get('/{cid}/requests')
async def requests(cid:int,authorization:str|None=Header(default=None)):
    await owner(authorization)
    try:return await d15_client.requests(authorization,cid)
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc

@router.get('/{cid}/requests/{rid}')
async def get_request(cid:int,rid:int,authorization:str|None=Header(default=None)):
    await owner(authorization)
    try:return await d15_client.get_request(authorization,cid,rid)
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc

@router.get('/{cid}/requests/{rid}/demo-otp')
async def demo_otp(cid:int,rid:int,authorization:str|None=Header(default=None)):
    await owner(authorization)
    try:return await d15_client.demo_otp(authorization,cid,rid)
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc

@router.post('/{cid}/requests/{rid}/cancel')
async def cancel_old(cid:int,rid:int,authorization:str|None=Header(default=None)):
    await owner(authorization)
    try:
        old=await d15_client.get_request(authorization,cid,rid)
        if not old['status'].startswith('PENDING_'):
            return old
        return await d15_client.confirm(authorization,cid,rid,False,None)
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc

# Do not rely on model-extracted cardId or userId. Current Java identity owns the sole card.
ACTION_NAMES={'card_lock':'LOCK','card_unlock':'UNLOCK',
              'card_report_lost':'REPORT_LOST','card_limit_increase':'LIMIT_INCREASE'}

def _consistent_intent(message,task):
    s=message.strip()
    kind=task.type
    patterns={
        'card_lock':r'锁定|锁卡|冻结',
        'card_unlock':r'解锁|解除锁定|解除冻结',
        'card_report_lost':r'挂失|丢失|遗失',
        'card_limit_increase':r'提高|提升|增加|调高',
    }
    # Avoid ambiguous mixed commands or conflicting lower/raise intentions.
    if kind not in patterns or not re.search(patterns[kind],s) or '卡' not in s:
        return False
    if kind=='card_lock' and re.search(patterns['card_unlock']+'|'+patterns['card_report_lost'],s):return False
    if kind=='card_unlock' and re.search(patterns['card_report_lost'],s):return False
    if kind=='card_limit_increase' and re.search(r'降低|减少|调低',s):return False
    if kind=='card_report_lost' and re.search(r'解除挂失',s):return False
    if kind=='card_limit_increase':
        amount=getattr(task,'new_limit',None)
        if not isinstance(amount,str) or not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,2})?',amount):
            return False
        if not re.search(r'(?<!\d)'+re.escape(amount)+r'\s*元',s):return False
    return True

@router.post('/start')
async def start(body:StartBody,authorization:str|None=Header(default=None)):
    uid=await owner(authorization)
    try:
        plan=await plan_tasks(body.message)
        if plan.status!='ready' or len(plan.tasks)!=1 or plan.tasks[0].type not in ACTION_NAMES:
            return {'status':'NEEDS_CLARIFICATION','details':'请明确单一卡片操作及必要的单笔上限金额。'}
        task=plan.tasks[0]
        if not _consistent_intent(body.message,task):
            return {'status':'NEEDS_CLARIFICATION','details':'卡片操作和原指令不一致；本次没有创建银行请求。'}
        card=await ensure_one_card(authorization)
        if card['status']=='LOST':
            return {'status':'NEEDS_CLARIFICATION','details':'卡片已经挂失，不允许再次操作。'}
        limit=task.new_limit if task.type=='card_limit_increase' else None
        control=await d15_client.prepare(authorization,card['cardId'],
                           ACTION_NAMES[task.type],limit,body.requestId)
        if not control['status'].startswith('PENDING_'):
            return {'status':control['status'],'request':control,'details':'Java 原请求已有终态；未重新执行。'}
        thread=uuid4().hex
        state=await graph.ainvoke({'request':control},
                 config={'configurable':{'thread_id':thread}},context={'authorization':authorization})
        if not state.get('__interrupt__'):
            raise RuntimeError('Missing approval checkpoint')
        _sessions[thread]={'uid':uid,'cardId':control['cardId'],
                'controlId':control['controlId'],'action':control['action'],
                'expires':datetime.now(timezone.utc)+timedelta(minutes=5)}
        _locks[thread]=asyncio.Lock()
        return {'threadId':thread,'status':'WAITING_CARD_CONTROL_APPROVAL',
                'request':control,'details':'Java 已建立原请求；卡片状态尚未改变。'}
    except PlannerError as exc:return {'status':'NEEDS_CLARIFICATION','details':str(exc)}
    except HTTPException:raise
    except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503,'工作流结果不确定：先查询 Java 原卡片控制请求，勿盲目重建。') from exc

@router.post('/resume')
async def resume(body:Decision,authorization:str|None=Header(default=None)):
    uid=await owner(authorization)
    session=_sessions.get(body.threadId)
    if session is None:raise HTTPException(409,'审批线程已丢失或服务器重启，请查询原请求。')
    if session['uid']!=uid:raise HTTPException(403,'其他用户不能审批该请求。')
    if session['expires']<datetime.now(timezone.utc):
        raise HTTPException(409,'审批已过期，请核对原请求，必要时取消。')
    async with _locks[body.threadId]:
        try:
            prior=await d15_client.get_request(authorization,session['cardId'],session['controlId'])
            if prior['action']!=session['action']:
                raise HTTPException(409,'原卡片控制操作不匹配。')
            if not prior['status'].startswith('PENDING_'):
                return {'status':prior['status'],'request':prior,
                        'details':'Java 原请求已有结果，不会再次执行。'}
            # OTP is consumed by Java directly. Never supply OTP to graph state or LLM.
            verified=await d15_client.confirm(authorization,session['cardId'],
                             session['controlId'],body.approved,body.otpCode)
            if verified['status']=='PENDING_OTP':
                return {'threadId':body.threadId,'status':'OTP_RETRY',
                        'request':verified,'details':'验证码缺失或错误；卡片状态未改变。'}
            if verified['status'] not in ('COMPLETED','CANCELLED'):
                _sessions.pop(body.threadId,None);_locks.pop(body.threadId,None)
                return {'status':verified['status'],'request':verified,
                        'details':'Java 未确认执行，请核对原请求。'}
            graph_state=await graph.ainvoke(Command(resume=body.approved),
                    config={'configurable':{'thread_id':body.threadId}},
                    context={'authorization':authorization})
            _sessions.pop(body.threadId,None);_locks.pop(body.threadId,None)
            return {'status':graph_state.get('status','NOT_CONFIRMED'),
                    'request':verified,'details':graph_state.get('details','')}
        except HTTPException:raise
        except bank.BankError as exc:raise HTTPException(exc.status,str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503,'审批结果不确定，请读取 Java 原请求，不要重复操作。') from exc
