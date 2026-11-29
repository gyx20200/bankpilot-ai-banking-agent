"""Fail-closed additive patch against verified D15 main. Run from repo root.
python scripts/apply_d16_life_patch.py --check or --apply
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--apply',action='store_true')
a=p.parse_args()
if a.check == a.apply:p.error('choose exactly --check OR --apply')
root=Path.cwd()
changes=[
 ('agent-service/main.py',
  'from app.cards.d15_api import router as card_controls_router\n',
  'from app.cards.d15_api import router as card_controls_router\nfrom app.life.api import router as life_router\n',
  'from app.life.api import router as life_router'),
 ('agent-service/main.py',
  'app.include_router(card_controls_router)\n',
  'app.include_router(card_controls_router)\napp.include_router(life_router)\n',
  'app.include_router(life_router)'),
 ('frontend/src/App.vue',
  'import CardCenter from "./components/CardCenter.vue";\n',
  'import CardCenter from "./components/CardCenter.vue";\nimport LifeBudgetCenter from "./components/LifeBudgetCenter.vue";\n',
  'import LifeBudgetCenter from'),
 ('frontend/src/App.vue',
  '          <CardCenter :token="token" />\n        </details>',
  '          <CardCenter :token="token" />\n        </details>\n        <details class="bp-investment-panel">\n          <summary>生日记忆与预算计划（D16，经确认）</summary>\n          <LifeBudgetCenter :token="token" />\n        </details>',
  '<LifeBudgetCenter :token="token"')
]
original={};planned={}
for f,src,dst,marker in changes:
    path=root/f
    if not path.is_file():raise SystemExit(f'Missing file: {f}')
    s=planned.get(f,path.read_text(encoding='utf-8'))
    original.setdefault(f,path.read_text(encoding='utf-8'))
    if marker in s:
        print('SKIP already applied:',f,marker[:35]);planned[f]=s;continue
    count=s.count(src)
    if count != 1:raise SystemExit(f'ABORT {f}: expected one anchor, got {count}: {src!r}')
    planned[f]=s.replace(src,dst,1)
if a.apply:
    for f,s in planned.items():
        if s != original[f]: (root/f).write_text(s,encoding='utf-8')
print('D16 patch:', 'applied' if a.apply else 'anchors verified')
