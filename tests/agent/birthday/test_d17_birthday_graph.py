"""No live Java, DeepSeek, or browser needed; tests real LangGraph interrupt semantics."""
import asyncio
from uuid import uuid4
import pytest
from app.birthday import workflow


def tid():return 'test-d17-'+uuid4().hex


def test_approval_requires_interrupt_and_user_resume():
    async def run():
        thread=tid()
        result=await workflow.begin(thread,1,101,'demo order 101')
        assert result['status']=='WAITING_BIRTHDAY_CONFIRMATION'
        config={'configurable':{'thread_id':thread}}
        snapshot=await workflow.graph.aget_state(config)
        assert snapshot.next == ('await_user',)
        assert snapshot.values['orderId']==101
        assert 'token' not in snapshot.values and 'otp' not in snapshot.values
        oid,approved=await workflow.resume(thread,1,True)
        assert oid==101 and approved is True
        with pytest.raises(ValueError):await workflow.resume(thread,1,True)
    asyncio.run(run())


def test_denied_approval_yields_false():
    async def run():
        thread=tid()
        await workflow.begin(thread,1,102,'demo order 102')
        oid,approved=await workflow.resume(thread,1,False)
        assert oid==102 and approved is False
    asyncio.run(run())


def test_different_user_cannot_resume_others_thread():
    async def run():
        thread=tid()
        await workflow.begin(thread,1,103,'demo order 103')
        with pytest.raises(PermissionError):await workflow.resume(thread,2,True)
        snapshot=await workflow.graph.aget_state({'configurable':{'thread_id':thread}})
        assert snapshot.next == ('await_user',)
    asyncio.run(run())


def test_unknown_thread_rejected():
    async def run():
        with pytest.raises(PermissionError):await workflow.resume(tid(),1,True)
    asyncio.run(run())
