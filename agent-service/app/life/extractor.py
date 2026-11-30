"""D16 deterministic safe extraction: preview only, never implicitly saves memories.

Optional LLM paraphrasing can be added later; it cannot authorize a write.
"""
from __future__ import annotations
import re
from datetime import date
from decimal import Decimal

_LABEL = r'(?P<label>[\u4e00-\u9fffA-Za-z0-9_]{1,20})'
_BIRTHDAY = re.compile(r'^记住' + _LABEL + r'的生日(?:是|为)(?P<month>\d{1,2})月(?P<day>\d{1,2})日[。！!]?$',re.UNICODE)
_RESERVE = re.compile(r'^给' + _LABEL + r'(?:的)?生日预留(?P<amount>\d{1,7}(?:\.\d{1,2})?)元[。！!]?$',re.UNICODE)

class ExtractionError(ValueError): pass

def preview(message: str) -> dict:
    s = message.strip()
    m = _BIRTHDAY.fullmatch(s)
    if m:
        month,day = int(m['month']),int(m['day'])
        try: date(2000,month,day)   # Only month/day stored; leap day allowed.
        except ValueError as exc: raise ExtractionError('生日日期无效') from exc
        return {'action':'REMEMBER_BIRTHDAY','personLabel':m['label'],'month':month,'day':day}
    m = _RESERVE.fullmatch(s)
    if m:
        amount = Decimal(m['amount'])
        if amount <= 0: raise ExtractionError('预算必须大于0')
        return {'action':'RESERVE_BUDGET','personLabel':m['label'],'amount':f'{amount:.2f}'}
    raise ExtractionError('请使用明确格式，例如：记住妈妈的生日是5月20日；给妈妈生日预留500元。')
