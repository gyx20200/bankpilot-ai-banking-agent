#!/usr/bin/env python3
"""Idempotent small patch to existing D17 App.vue; never overwrites the whole file."""
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'frontend/src/App.vue'
IMPORT_ANCHOR = 'import LifeBudgetCenter from "./components/LifeBudgetCenter.vue";'
IMPORT_NEW = 'import D18DemoConsole from "./components/D18DemoConsole.vue";'
TEMPLATE_ANCHOR = '''        <details class="bp-investment-panel">
          <summary>生日记忆与预算计划（D16，经确认）</summary>
          <LifeBudgetCenter :token="token" />
        </details>'''
# Support both D16 -> D17 placement variants; inject immediately after D16 panel.
TEMPLATE_NEW = '''        <details class="bp-investment-panel">
          <summary>D18 六大业务联调台（仅记录结果）</summary>
          <D18DemoConsole />
        </details>'''


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    if args.check == args.apply:p.error('choose exactly one of --check or --apply')
    text=FILE.read_text(encoding='utf-8')
    add_import=IMPORT_NEW not in text
    add_template='<D18DemoConsole' not in text
    if add_import and text.count(IMPORT_ANCHOR)!=1:
        raise SystemExit('D18 patch aborted: LifeBudgetCenter import anchor missing or repeated')
    if add_template and text.count(TEMPLATE_ANCHOR)!=1:
        raise SystemExit('D18 patch aborted: D16 details anchor missing or repeated; merge manually')
    if add_import:text=text.replace(IMPORT_ANCHOR,IMPORT_ANCHOR+'\n'+IMPORT_NEW,1)
    if add_template:text=text.replace(TEMPLATE_ANCHOR,TEMPLATE_ANCHOR+'\n'+TEMPLATE_NEW,1)
    if args.apply:FILE.write_text(text,encoding='utf-8')
    print('D18 patch '+('applied' if args.apply else 'validated')+
          (' (already applied)' if not add_import and not add_template else ''))


if __name__=='__main__': main()
