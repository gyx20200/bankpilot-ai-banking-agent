"""Independent, memory-checkpointed DAG: prepared Java order -> interrupt -> user decision.

No credentials, OTP or PII are stored in LangGraph. The only Java write after
interrupt occurs in API, following an authenticated end-user POST.
"""
from __future__ import annotations
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import MemorySaver

class ApprovalState(TypedDict, total=False):
    userId: int
    orderId: int
    description: str
    approved: bool

def await_user(state: ApprovalState):
    approved=interrupt({
        'kind':'D17_BIRTHDAY_SIMULATED_ORDER',
        'orderId': state['orderId'],
        'description':state['description'],
        'noRealPayment':True,
    })
    if type(approved) is not bool:
        raise ValueError('Approval must be explicit boolean')
    return {'approved':approved}

builder=StateGraph(ApprovalState)
builder.add_node('await_user',await_user)
builder.add_edge(START,'await_user')
builder.add_edge('await_user',END)
graph=builder.compile(checkpointer=MemorySaver())

async def begin(thread_id: str, owner_id: int, order_id: int, description: str):
    config={'configurable':{'thread_id':thread_id}}
    await graph.ainvoke({'userId':owner_id,'orderId':order_id,'description':description},config)
    return {'threadId':thread_id,'status':'WAITING_BIRTHDAY_CONFIRMATION'}

async def resume(thread_id: str, owner_id: int, decision: bool):
    config={'configurable':{'thread_id':thread_id}}
    snapshot=await graph.aget_state(config)
    if not snapshot or not snapshot.values or snapshot.values.get('userId')!=owner_id:
        raise PermissionError('Unknown or non-owned approval thread')
    if not snapshot.next:
        raise ValueError('Approval thread already finished; query Java order')
    oid=snapshot.values['orderId']
    output=await graph.ainvoke(Command(resume=decision),config)
    if type(output.get('approved')) is not bool:
        raise RuntimeError('Approval did not return a decision')
    return oid,output['approved']
