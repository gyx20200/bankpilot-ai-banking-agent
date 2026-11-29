"""Fail-closed, idempotent incremental D15 patch for the verified D14 main tree.
Run from repository root: python scripts/apply_d15_card_patch.py --check / --apply.
Never copy whole old D14 files over newer code.
"""
from pathlib import Path
import argparse

p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--apply',action='store_true');args=p.parse_args()
if args.check==args.apply:p.error('Choose exactly one of --check or --apply')
root=Path.cwd()
updates={
 'agent-service/app/graph/task_registry.py':[
   ("    'card_apply': TaskSpec(description=",'    \'card_apply\': TaskSpec(description='),
 ],
}

def ensure_replacement(rel,needle,replacement,already):
    path=root/rel
    if not path.is_file():raise SystemExit(f'Missing {rel}; run from project root')
    text=path.read_text('utf-8')
    if already in text:
        print(f'SKIP {rel}: already patched');return
    count=text.count(needle)
    if count!=1:raise SystemExit(f'ABORT {rel}: expected 1 anchor, found {count}; inspect current code')
    edited=text.replace(needle,replacement,1)
    if args.apply:path.write_text(edited,'utf-8')
    print(('APPLY' if args.apply else 'READY'),rel)

# Append before registry close using known unique D14 card_apply line and trailing brace.
reg='agent-service/app/graph/task_registry.py'
rp=root/reg
rtext=rp.read_text('utf-8')
anchor="    'card_apply': TaskSpec(description='申请虚拟模拟借记卡；只准备订单，必须本人审批', executor_key='d14_card_write', risk_level='MEDIUM'),\n"
insert=anchor+"""    'card_lock': TaskSpec(description='锁定本人模拟虚拟卡；需本人确认', executor_key='d15_card_control', risk_level='HIGH'),
    'card_unlock': TaskSpec(description='解锁本人模拟虚拟卡；必须OTP与本人确认', executor_key='d15_card_control', risk_level='HIGH'),
    'card_report_lost': TaskSpec(description='将本人模拟虚拟卡标记挂失终态；需本人确认', executor_key='d15_card_control', risk_level='HIGH'),
    'card_limit_increase': TaskSpec(description='提高本人模拟卡单笔限制，最高不超过已设定每日参考上限；OTP与本人确认', executor_key='d15_card_control', risk_level='HIGH', required_params=('new_limit',)),
"""
ensure_replacement(reg,anchor,insert,"'card_limit_increase': TaskSpec(")

pl='agent-service/app/graph/task_planner.py'
ensure_replacement(pl,'    units: str | None = None\n',
  '    units: str | None = None\n    new_limit: str | None = None\n',
  '    new_limit: str | None = None\n')
ensure_replacement(pl,'"product_name", "units"):',
  '"product_name", "units", "new_limit"):',
  '"product_name", "units", "new_limit"):')
ensure_replacement(pl,'TASK_PARAMETER_SCHEMAS = {\n',
  'TASK_PARAMETER_SCHEMAS = {\n    "new_limit": {"type":"string", "description":"从当前原话逐字摘录的新单笔限制金额数字（元），不能猜测"},\n',
  '    "new_limit": {"type":"string"')
# Validator: reject hallucinated/mismatched limit before any bank API.
anchor='        if task.type in (\'investment_buy\',\'investment_redeem\'):\n'
content="""        if task.type=='card_limit_increase':
            if (not isinstance(task.new_limit,str) or
                not re.fullmatch(r'[0-9]{1,6}(?:\\.[0-9]{1,2})?',task.new_limit) or
                message is None or
                not re.search(r'(?<!\\d)'+re.escape(task.new_limit)+r'\\s*元',message)):
                return _clarify(draft.tasks,'请在当前指令明确写出新上限，例如将模拟卡单笔限制提高到500元。')

"""
ensure_replacement(pl,anchor,content+anchor,"        if task.type=='card_limit_increase':")
anchor='        "D11支持以下可复用Agent Skills："'
content="""        "D15模拟虚拟卡控制：锁定我的模拟卡选择card_lock；解锁我的模拟卡选择card_unlock；"
        "挂失我的模拟卡选择card_report_lost；将模拟卡单笔限制提高到500元选择card_limit_increase，"
        "new_limit只填写当前原话的数字500（没有元单位），不得伪造数额。"
        "这四项只规划任务；卡片归属由Java核验，写操作必须本人确认，解锁和提高上限必须提供OTP，"
        "绝不在模型工具中提供OTP或执行卡片状态变化。"
"""
ensure_replacement(pl,anchor,content+anchor,'"D15模拟虚拟卡控制：')

main='agent-service/main.py'
anchor='from app.cards.api import router as cards_router\n'
ensure_replacement(main,anchor,anchor+'from app.cards.d15_api import router as card_controls_router\n',
   'from app.cards.d15_api import router as card_controls_router')
anchor='app.include_router(cards_router)\n'
ensure_replacement(main,anchor,anchor+'app.include_router(card_controls_router)\n',
   'app.include_router(card_controls_router)')

vue='frontend/src/components/CardCenter.vue'
anchor="import { ref, watch } from 'vue'\n"
ensure_replacement(vue,anchor,anchor+"import CardControlPanel from './CardControlPanel.vue'\n",'import CardControlPanel from')
anchor='    </article>\n    <h4>自然语言申请（独立审批工作流）'
ensure_replacement(vue,anchor,'      <CardControlPanel :token="token" :card="c" @updated="refresh" />\n'+anchor,
   '<CardControlPanel :token="token"')
print('PATCH', 'applied' if args.apply else 'anchors validated')
