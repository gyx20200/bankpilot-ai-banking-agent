"""D15 fast Agent-only regression; mocked bank, no Java/MySQL writes."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from app.cards import d15_api as api

class Task:
    def __init__(self,t,new_limit=None):self.type=t;self.new_limit=new_limit

@pytest.fixture
def fake(monkeypatch):
    data={}
    calls={'prepare':[],'confirm':[]}
    async def current_user(token):
        if token=='Bearer A':return {'userId':1}
        if token=='Bearer B':return {'userId':2}
        raise HTTPException(401)
    async def cards(_):
        return [{'cardId':1,'status':'ACTIVE','singleTransactionLimit':250,'dailyCeiling':3000}]
    async def plan(message):
        if '未知' in message:return SimpleNamespace(status='ready',tasks=[Task('investment_buy')])
        if '提高' in message:return SimpleNamespace(status='ready',tasks=[Task('card_limit_increase','500')])
        if '解锁' in message:return SimpleNamespace(status='ready',tasks=[Task('card_unlock')])
        if '挂失' in message:return SimpleNamespace(status='ready',tasks=[Task('card_report_lost')])
        return SimpleNamespace(status='ready',tasks=[Task('card_lock')])
    async def prepare(token,cid,action,limit,rid):
        calls['prepare'].append((cid,action,limit,rid))
        oid=len(calls['prepare'])+100
        data[oid]={'controlId':oid,'cardId':cid,'action':action,
                   'requestedSingleLimit':limit,'otpRequired':action in ('UNLOCK','LIMIT_INCREASE'),
                   'remainingAttempts':5,'status':'PENDING_OTP' if action in ('UNLOCK','LIMIT_INCREASE') else 'PENDING_CONFIRM'}
        return dict(data[oid])
    async def get_request(_,cid,oid):
        return dict(data[oid])
    async def confirm(_,cid,oid,approved,otp):
        calls['confirm'].append((cid,oid,approved,otp))
        if data[oid]['otpRequired'] and approved and otp != '654321':
            data[oid]['remainingAttempts']-=1
            return dict(data[oid])
        data[oid]['status']='COMPLETED' if approved else 'CANCELLED'
        return dict(data[oid])
    monkeypatch.setattr(api.bank,'current_user',current_user)
    monkeypatch.setattr(api.client,'cards',cards)
    monkeypatch.setattr(api,'plan_tasks',plan)
    monkeypatch.setattr(api.d15_client,'prepare',prepare)
    monkeypatch.setattr(api.d15_client,'get_request',get_request)
    monkeypatch.setattr(api.d15_client,'confirm',confirm)
    # Workflow imports the same d15_client module.
    yield calls,data
    api._sessions.clear();api._locks.clear()

def run(x):return asyncio.run(x)
def request(msg):return api.StartBody(message=msg,requestId=uuid4().hex)

def test_lock_requires_confirmation(fake):
    calls,_=fake
    item=run(api.start(request('锁定我的模拟卡'),authorization='Bearer A'))
    assert item['status']=='WAITING_CARD_CONTROL_APPROVAL'
    assert calls['confirm']==[]
    result=run(api.resume(api.Decision(threadId=item['threadId'],approved=True),authorization='Bearer A'))
    assert result['status']=='COMPLETED'
    assert len(calls['confirm'])==1 and calls['confirm'][0][3] is None

def test_unlock_requires_otp_but_does_not_store_it_in_graph(fake):
    calls,data=fake
    item=run(api.start(request('解锁我的模拟卡'),authorization='Bearer A'))
    bad=run(api.resume(api.Decision(threadId=item['threadId'],approved=True,otpCode='000000'),authorization='Bearer A'))
    assert bad['status']=='OTP_RETRY'
    assert data[item['request']['controlId']]['status']=='PENDING_OTP'
    good=run(api.resume(api.Decision(threadId=item['threadId'],approved=True,otpCode='654321'),authorization='Bearer A'))
    assert good['status']=='COMPLETED'
    assert calls['confirm'][-1][3]=='654321'
    assert '654321' not in str(item)

def test_other_user_cannot_approve(fake):
    calls,_=fake
    item=run(api.start(request('锁定我的模拟卡'),authorization='Bearer A'))
    with pytest.raises(HTTPException) as exc:
        run(api.resume(api.Decision(threadId=item['threadId'],approved=True),authorization='Bearer B'))
    assert exc.value.status_code==403 and calls['confirm']==[]

def test_wrong_planner_task_cannot_create_request(fake):
    calls,_=fake
    item=run(api.start(request('未知操作'),authorization='Bearer A'))
    assert item['status']=='NEEDS_CLARIFICATION' and not calls['prepare']

def test_card_limit_requires_verbatim_amount(fake):
    calls,_=fake
    item=run(api.start(request('将我的模拟卡单笔限制提高到600元'),authorization='Bearer A'))
    assert item['status']=='NEEDS_CLARIFICATION' and not calls['prepare']

def test_denial_cannot_change_card(fake):
    calls,_=fake
    item=run(api.start(request('挂失我的模拟卡'),authorization='Bearer A'))
    result=run(api.resume(api.Decision(threadId=item['threadId'],approved=False),authorization='Bearer A'))
    assert result['status']=='REJECTED' and calls['confirm'][0][2] is False
