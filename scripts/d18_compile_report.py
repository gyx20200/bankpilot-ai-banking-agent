#!/usr/bin/env python3
"""Turn filled D18_CASES.csv + read-only probe into an audit-friendly Markdown report."""
from __future__ import annotations
import argparse,csv,json
from pathlib import Path
from datetime import datetime,timezone


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--cases',default='reports/d18/D18_CASES.csv')
    p.add_argument('--probe',default='reports/d18/after.json')
    p.add_argument('--out',default='reports/d18/D18_REPORT.md')
    x=p.parse_args()
    with Path(x.cases).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    accepted={'PASS','FAIL','BLOCKED','PENDING'}
    for r in rows:
        if r.get('result','').upper() not in accepted: raise SystemExit('Unknown result for '+r['case_id'])
    passed=sum(r['result'].upper()=='PASS' for r in rows)
    failed=sum(r['result'].upper()=='FAIL' for r in rows)
    report=['# BankPilot D18 集成验收报告',
     f'生成时间 (UTC)：{datetime.now(timezone.utc).isoformat()}',
     '',f'场景通过：**{passed}/{len(rows)}**；失败：**{failed}**；待验收/阻塞：**{len(rows)-passed-failed}**。',
     '', '| ID | 场景 | 状态 | 实际结果 | 证据 |','|---|---|---|---|---|']
    for r in rows:
        cells=[r.get('case_id',''),r.get('scenario',''),r.get('result',''),r.get('actual',''),r.get('evidence','')]
        report.append('| '+' | '.join(str(v).replace('|','/').replace('\n',' ') for v in cells)+' |')
    path=Path(x.probe)
    if path.exists():
        probe=json.loads(path.read_text(encoding='utf-8'))
        report.extend(['','## 只读接口巡检',f"结果：**{probe.get('overall','UNKNOWN')}**",''])
        for source in ('java','agent'):
            for key,val in probe.get(source,{}).items():
                report.append(f"- {source}.{key}: HTTP {val.get('status',0)}; {('PASS' if val.get('pass') else 'FAIL')}")
        for key,val in probe.get('compared',{}).items():report.append(f'- read-only before/after {key}: {val}')
    else:report.extend(['','## 只读接口巡检','尚无探针输出；不得视为通过。'])
    report.extend(['','## 未完成事项','- 由负责人逐项核对未通过及 BLOCKED 项。',
                   '- 不把模拟商品采购或 D16 预算预留描述成真实支付、冻结或配送。',
                   '- D18 不声称已完成 D19 的并发测试/容器部署。'])
    out=Path(x.out);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text('\n'.join(report)+'\n',encoding='utf-8')
    print(f'written {out} | PASS {passed}/{len(rows)}, FAIL {failed}')
if __name__=='__main__':main()
