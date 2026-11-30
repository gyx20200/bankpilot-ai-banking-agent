import asyncio
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.life.extractor import preview, ExtractionError
from app.life import api


def run(coro): return asyncio.run(coro)

def test_preview_birthday_is_strict_and_has_no_implicit_write():
    assert preview('记住妈妈的生日是5月20日') == {
        'action':'REMEMBER_BIRTHDAY','personLabel':'妈妈','month':5,'day':20}
    with pytest.raises(ExtractionError):preview('记住妈妈的生日是2月30日')
    with pytest.raises(ExtractionError):preview('记住妈妈生日吧，然后直接帮我扣款')

def test_reservation_preview_requires_explicit_amount():
    assert preview('给妈妈生日预留500元')['amount']=='500.00'
    with pytest.raises(ExtractionError):preview('给妈妈生日预留-100元')

def test_cancelled_confirmation_never_writes(monkeypatch):
    async def user(token):return {'userId':1}
    async def fake_remember(*args,**kwargs): raise AssertionError('No write allowed')
    monkeypatch.setattr(api.bank,'current_user',user)
    monkeypatch.setattr(api.client,'remember',fake_remember)
    result=run(api.confirm(api.ConfirmBody(action='REMEMBER_BIRTHDAY',confirmed=False,
        personLabel='妈妈',month=5,day=20,requestId='d16-dry-0001'),authorization='Bearer test'))
    assert result['status']=='CANCELLED'

def test_preview_never_saves_event(monkeypatch):
    async def user(token):return {'userId':1}
    async def fail(*args,**kwargs):raise AssertionError('Unexpected write')
    monkeypatch.setattr(api.bank,'current_user',user)
    monkeypatch.setattr(api.client,'remember',fail)
    response=run(api.preview(api.PreviewBody(message='记住妈妈的生日是5月20日'),authorization='Bearer test'))
    assert response['status']=='PREVIEW_ONLY' and response['proposal']['month']==5

def test_confirm_saved_only_after_explicit_approval(monkeypatch):
    async def user(token):return {'userId':1}
    calls=[]
    async def remember(token,payload):calls.append(payload);return {'eventId':5}
    monkeypatch.setattr(api.bank,'current_user',user)
    monkeypatch.setattr(api.client,'remember',remember)
    out=run(api.confirm(api.ConfirmBody(action='REMEMBER_BIRTHDAY',confirmed=True,
        personLabel='妈妈',month=5,day=20,requestId='d16-consent-0001'),authorization='Bearer test'))
    assert out['eventId']==5 and len(calls)==1 and calls[0]['consent'] is True

def test_reserve_requires_event_and_confirm(monkeypatch):
    async def user(token):return {'userId':1}
    calls=[]
    async def reserve(token,payload):calls.append(payload);return {'reservationId':9}
    monkeypatch.setattr(api.bank,'current_user',user)
    monkeypatch.setattr(api.client,'reserve',reserve)
    with pytest.raises(HTTPException):
        run(api.confirm(api.ConfirmBody(action='RESERVE_BUDGET',confirmed=True,
            amount='300.00',requestId='d16-noevent-0001'),authorization='Bearer test'))
    out=run(api.confirm(api.ConfirmBody(action='RESERVE_BUDGET',confirmed=True,
        eventId=3,amount='300.00',requestId='d16-res-0001'),authorization='Bearer test'))
    assert out['reservationId']==9 and len(calls)==1


def test_other_user_token_cannot_read(monkeypatch):
    async def deny(token):raise api.bank.BankError('Unauthorized',401)
    monkeypatch.setattr(api.bank,'current_user',deny)
    with pytest.raises(HTTPException) as exc:
        run(api.events(authorization='Bearer invalid'))
    assert exc.value.status_code==401
