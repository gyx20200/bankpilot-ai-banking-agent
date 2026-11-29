"""D15 approval checkpoint contains NO OTP and does not execute a bank mutation.

Java authorization happens at an authenticated FastAPI resume boundary before resuming.
"""
from __future__ import annotations
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.runtime import Runtime

class Context(TypedDict):
    authorization: str

class State(TypedDict, total=False):
    request: dict[str, Any]
    approved: bool
    status: str
    details: str


def pause(state: State) -> dict:
    request=state['request']
    decision=interrupt({
        'kind':'D15_DEMO_CARD_CONTROL',
        'controlId':request['controlId'],
        'cardId':request['cardId'],
        'action':request['action'],
        'requestedSingleLimit':request.get('requestedSingleLimit'),
        'otpRequired':request['otpRequired'],
        'notice':'需要本人核对并确认；解锁和提高单笔限额还需独立输入演示OTP。',
    })
    if type(decision) is not bool:
        return {'status':'INVALID_DECISION'}
    return {'approved':decision,'status':'VERIFY_PENDING'}


async def verify(state: State, runtime: Runtime[Context]) -> dict:
    request=state['request']
    # Java uses a distinct /api/demo/card-controls base, not D14 client base.
    from .d15_client import get_request
    remote=await get_request(runtime.context['authorization'],
                            request['cardId'],request['controlId'])
    status=remote['status']
    if status==('COMPLETED' if state['approved'] else 'CANCELLED'):
        return {'status':'COMPLETED' if state['approved'] else 'REJECTED',
                'details':'Java 已核实控制结果；本流程没有创建任何支付交易。'}
    return {'status':'NOT_CONFIRMED','details':'原请求状态尚未确认，请读取 Java 原申请。'}


builder=StateGraph(State,context_schema=Context)
builder.add_node('pause',pause)
builder.add_node('verify',verify)
builder.add_edge(START,'pause')
builder.add_edge('pause','verify')
builder.add_edge('verify',END)
# A server restart loses the short-lived approval session; original Java request persists.
graph=builder.compile(checkpointer=InMemorySaver())
