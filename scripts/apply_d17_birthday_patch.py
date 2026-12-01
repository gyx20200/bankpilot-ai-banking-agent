"""Idempotent, guarded D17 patch for BankPilot main.py and App.vue.
Run --check first, then --apply. Never blindly overwrite D1-D16 files.
"""
import argparse
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def add(path,anchor,content):
    text=path.read_text(encoding='utf-8')
    if content in text:return False
    if text.count(anchor)!=1:raise RuntimeError(f'Expected exactly one anchor in {path}: {anchor}')
    path.write_text(text.replace(anchor,anchor+content),encoding='utf-8')
    return True

def check(path,anchor,content):
    text=path.read_text(encoding='utf-8')
    if content in text:return 'already applied'
    if text.count(anchor)!=1:raise RuntimeError(f'Anchor not found/ambiguous in {path}: {anchor}')
    return 'ready'

CHANGES=[
('agent-service/main.py',
 'from app.life.api import router as life_router\n',
 'from app.birthday.api import router as birthday_router\n'),
('agent-service/main.py',
 'app.include_router(life_router)\n',
 'app.include_router(birthday_router)\n'),
('frontend/src/App.vue',
 'import LifeBudgetCenter from "./components/LifeBudgetCenter.vue";\n',
 'import BirthdayProcurementCenter from "./components/BirthdayProcurementCenter.vue";\n'),
('frontend/src/App.vue',
 '          <LifeBudgetCenter :token="token" />\n        </details>\n',
 '        <details class="bp-investment-panel">\n          <summary>生日礼物模拟采购（D17，经确认）</summary>\n          <BirthdayProcurementCenter :token="token" />\n        </details>\n'),
]

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true');g.add_argument('--apply',action='store_true')
    args=p.parse_args()
    # validate all before writing any
    for rel,anchor,content in CHANGES:
        print(rel,check(ROOT/rel,anchor,content))
    if args.apply:
        for rel,anchor,content in CHANGES:
            add(ROOT/rel,anchor,content)
        print('D17 patch applied; review git diff before testing.')

if __name__=='__main__':main()
