"""保留原任务身份和工作量，生成独立的11月4日重排版本。"""
import copy
import csv
import hashlib
import importlib.util
import io
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent
DEST = BASE / '2026-11-04重排'
spec = importlib.util.spec_from_file_location('learning_local', Path('D:/Desktop/学习/tools/learning.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
api = mod.Learning(Path('D:/Desktop/学习'))
source_path = BASE / '每日任务.json'
source_sha = mod.sha(source_path)
old = mod.read(source_path)
tasks = {}
for day in old['days']:
    for task in day['tasks']:
        tasks[task['id']] = {**copy.deepcopy(task), 'original_scheduled_date': day['date']}
assert len(tasks) == 307
def tid(short):
    return 'ielts-20261129-' + short

# 作答已经存在；只扣除作答阶段估时，保留全部尚无证据的复盘与产出。
credits = {tid('1028-06'): 10, tid('1028-07'): 15, tid('1029-02'): 15}
credit_basis = {
    tid('1028-06'): 'records/b0a397f37747411e973ed09967b5b864.json：已提交10题原答；仅扣首次作答估时10分钟，保留25分钟复盘。',
    tid('1028-07'): 'records/64f66ce00c6349b8babeea8c3765c83b.json：已提交4题原答；仅扣首次作答估时15分钟，保留15分钟证据/替换复盘。',
    tid('1029-02'): 'records/3e29e7aaee634e20a022d5077c2140d9.json：Ideas指定内容读完自述；仅扣阅读估时15分钟，保留回译/卡片/独立输出15分钟。',
}
remaining = {k: t['minutes'] - credits.get(k, 0) for k, t in tasks.items()}
assert sum(remaining.values()) == 10350

today = [(tid('1028-01'),45), (tid('1030-ideas-r1'),25),
         (tid('1030-vocab-r1'),15), (tid('1030-sentence-r1'),20),
         (tid('1029-04'),60), (tid('1028-06'),25),
         (tid('1029-06'),25), (tid('1029-05'),55),
         (tid('1029-07'),30), (tid('1028-03'),20),
         (tid('1028-05'),20), (tid('1028-09'),10)]
assert sum(m for _,m in today) == 350
fixed = defaultdict(list)
fixed['2026-11-04'] = today
# 未来日期的每日词汇、跟读、记录继续按天；历史未做的相同练习另分配，不能冒称做过。
for day in old['days']:
    dt = day['date']
    if dt > '2026-11-04':
        for t in day['tasks']:
            if dt >= '2026-11-27' or t['title'].startswith(('词汇与间隔复习', '日常自选材料', '睡前复习')):
                fixed[dt].append((t['id'],remaining[t['id']]))

deps = defaultdict(list)
def dep(child,parent,lag=0):
    deps[tid(child)].append((tid(parent),lag))
for day in old['days']:
    for t in day['tasks']:
        if '-ideas-r2' in t['id'] or '-vocab-r2' in t['id'] or '-sentence-r2' in t['id']:
            suffix=t['id'].rsplit('-',2)[1]
            deps[t['id']].extend((k,1) for k in tasks if k.endswith('-'+suffix+'-r1'))
dep('1101-09','1029-05',1); dep('1101-09','1031-06',1)
dep('1104-06','1102-05',1); dep('1105-06','1104-07')
dep('1106-07','1103-05',1); dep('1108-07','1105-06',1)
dep('1110-07','1107-06',1); dep('1111-05','1110-05',1)
dep('1111-05','1109-05',1); dep('1112-06','1109-06',1)
dep('1113-06','1111-04',1)
for children,parent in [(['1114-05'],'1114-04'),(['1115-04','1115-05'],'1114-04'),
                        (['1120-05'],'1120-04'),(['1121-04','1121-05'],'1120-04'),
                        (['1125-05'],'1125-04'),(['1126-04','1126-05'],'1125-04')]:
    for child in children: dep(child,parent,0 if child.endswith('-05') and child[:4] in ['1114','1120','1125'] else 1)
dep('1117-06','1116-04',1); dep('1118-07','1117-04',1)
dep('1123-06','1122-04',1); dep('1124-04','1123-04',1); dep('1124-04','1123-05',1)
dep('1124-05','1113-05',1)
tutors=[k for k,t in tasks.items() if t['title'].startswith('外教第')]
for prev,nxt in zip(tutors,tutors[1:]): deps[nxt].append((prev,1))
for child,parent in [('1115-06','1114-06'),('1118-08','1117-07'),('1121-06','1120-06'),('1124-06','1123-07'),('1127-04','1126-07')]: dep(child,parent,1)

def simulate(cap):
    rem=remaining.copy(); finished={}; days=[]
    for offset in range(25):
        dt=(date(2026,11,4)+timedelta(days=offset)).isoformat()
        entries=[]; budget=350 if offset==0 else (cap if dt<='2026-11-26' else sum(m for _,m in fixed[dt]))
        def add(k,n):
            assert rem[k]>=n
            entries.append({'task':k,'minutes':n})
            rem[k]-=n
            if rem[k]==0: finished[k]=dt
        for k,n in fixed[dt]: add(k,n)
        space=budget-sum(e['minutes'] for e in entries)
        if 0<offset<23:
            for k,t in tasks.items():
                if not rem[k] or any(k==a for fd,rows in fixed.items() if fd>=dt for a,_ in rows): continue
                if any(p not in finished or date.fromisoformat(finished[p])+timedelta(days=lag)>date.fromisoformat(dt) for p,lag in deps[k]): continue
                # 完整练习/作文/外教不拆；课程、词汇、输入、回顾可在边界保存续接位置。
                splittable=t['title'].startswith(('课程笔记','词汇与间隔','输入与回译','睡前复习','日常自选','短句跟读'))
                if rem[k]>space and not splittable: continue
                n=min(rem[k],space)
                if n<10 and n!=rem[k]: continue
                if n: add(k,n); space-=n
                if not space: break
        days.append({'date':dt,'budget_minutes':budget,'core_minutes':sum(e['minutes'] for e in entries),'tasks':entries})
    return days,rem,finished

for cap in [450,455,460,465,470,475,480]:
    days,rem,finished=simulate(cap)
    if not any(rem.values()): break
assert not any(rem.values()), {k:v for k,v in rem.items() if v}
assert all(d['core_minutes']<=480 for d in days)
assert sum(d['core_minutes'] for d in days)==10350
for k,parents in deps.items():
    first=min(d['date'] for d in days if any(e['task']==k for e in d['tasks']))
    for parent,lag in parents:
        assert date.fromisoformat(first)>=date.fromisoformat(finished[parent])+timedelta(days=lag),(k,parent)

# 从原计划复制，仍引用原材料/原任务；不调用共享plan修改其他目标或未经确认的全局预算。
result={'version':'2026-11-04-replan-v1','goal':'ielts-20d','timezone':'Asia/Shanghai',
 'start':'2026-11-04','exam_date':'2026-11-29','status':'planned_not_completed',
 'source_sha256':source_sha,'source_plan':str(source_path),'original_task_count':307,
 'original_minutes':10390,'credited_estimated_minutes':40,'remaining_minutes':10350,
 'credits':credits,'credit_basis':credit_basis,
 'budget_basis':'延续用户原愿投入至8小时的授权；本版需要平均约7小时20分钟净学习，含休息通常9小时。仅雅思局部计划，不同步或叠加全局availability。持续性尚未验证。',
 'all_tasks':list(tasks.values()),'resources':old['resources'],'dependencies':dict(deps),'days':days,
 'unscheduled':[],'completion_policy':'仅有证据的阶段估时抵扣，不是精确实耗或整项完成；未来完成以records为准；外教需真实预约。'}
DEST.mkdir(exist_ok=True)
mod.write(DEST/'每日任务.json',result)
session=api.open_session('ielts-20d','11月4日：中断后保持原任务量重排')
sid=session['id']
api.record('ielts-20d',sid,'self_report','前几天未学习及全量重排要求',
 '用户表示前几天没有抽空学习，要求保留原任务量并重新安排；保留10/28作答和10/29Ideas历史事实，其余按未报告完成安排。',
 evidence={'basis':'用户2026-11-04本轮明确说明；未擅定中断的逐日精确范围。'})
sources=[{'external_path':str(source_path),'sha256':source_sha,'location':'307项任务、资源与原分钟；本版逐项映射'}]
def save(path,content):
    relative=path.relative_to(ROOT).as_posix()
    ans=api.save_note('ielts-20d',relative,content,mod.sha(path) if path.exists() else None,sources,True)
    assert ans['saved'],ans

def resource_links(t):
    rows=[]
    for key in t.get('resources',[]):
        r=old['resources'].get(key,{})
        p=r.get('path')
        if p: rows.append(f'[{key}](<{p}>)')
    return '；'.join(rows) or '本人记录／原计划所指材料'

intro='''所有时间为Asia/Shanghai。净学习时间不含休息。保留原307项任务及全部材料范围；只扣除已记录作答/阅读阶段的40分钟估时，不把整项标完成。\n\n每天新增词仍最多30—40个，同日多个词汇块用于旧词复习、语境和输出，不能叠加新增额度。历史跟读块保留为另一段练习，两个块用不同片段；晚间记录若同日有两块，第一块改为阶段闭卷回忆，末块记录。每项任务内原有跟读抵扣规则继续有效。\n\n原文中的10/xx、11/xx是来源日期，实际执行日期以本页为准；日期型“次日/前日”指本次任务完成之后。口语提示词沿用任务内链接的题目，不照搬旧日期。完成一项保存到任务ID名下，跨日续接不重做。外教是待预约的10次真人课，自练不能算已上外教；临时自练后仍需另外找到真人时段或等时交换。\n'''
today_override={
 tid('1028-01'):'先用10分钟遮住释义回忆10/29不熟词清单；再复习同义替换第1—20组及到期词，余时选最多30个真生词，选5个口头造句。不熟词清单是旧词，不重复当新增。',
 tid('1029-04'):'今天只做写作1和写作2，各30分钟：按下方原步骤中对应两课的小节读法、例子和小练习执行。写作2之后再做年龄结构小作文。口语3的30分钟已留在后续，不在今天挤做。',
 tid('1028-06'):'已有10题原答及5/10核对记录，不重做成首遍。打开剑12 PDF物理96—97页文字稿，回听Q3/6/8/9/10；选最多3句，先听→看稿→关稿听，记录实际漏听原因；修正experience拼写。剩余错题未处理就登记。',
 tid('1028-03'):'使用熟悉且带文字稿的30—60秒英语片段，听主旨、逐句跟读、留20—30秒自录及一个修改点。今天C12答案句若已跟读10分钟可抵扣；本版为保留原预算仍留20分钟，多出的10分钟用于换句冷读/复述，不额外加时。',
}
for d in days:
    dt=d['date']; lines=[f'# {dt}｜重排执行页', '',f"净学习 **{d['core_minutes']}分钟**。",'', '[重排总览](../README.md)', '',intro]
    seen=defaultdict(int)
    for i,e in enumerate(d['tasks'],1):
        k=e['task']; t=tasks[k]
        earlier=sum(x['minutes'] for q in days if q['date']<dt for x in q['tasks'] if x['task']==k)
        lines.extend([f"## {i}. {t['title']}（{e['minutes']}分钟）",'',f"任务ID：`{k}`；原总量{t['minutes']}分钟；此前计划已分配{earlier}分钟（不是完成证据）。",'',f"材料：{resource_links(t)}",'',f"定位：{t.get('location','按题号/章节定位；见下方步骤。')}",''])
        if dt=='2026-11-04' and k in today_override:lines.extend(['**今天实际做法：** '+today_override[k],''])
        elif k in credits: lines.extend(['**本次只补未有证据的阶段：** '+credit_basis[k],''])
        if e['minutes'] < remaining[k]: lines.extend(['**分段执行：** 本次只用上列分钟，结束保存最后完成的课名/小节/步骤，下一段从该处续接；下列是原完整任务说明。',''])
        lines.extend([t['steps'],'',f"验收：{t['acceptance']}",''])
    lines.extend(['## 今日实际记录','','逐项记录：任务ID｜实际分钟｜实际读到/做到哪里｜原答/稿件/录音｜未完成范围。只读计划不填完成。',''])
    save(DEST/'每日'/f'{dt}.md','\n'.join(lines))

rows=['# 11月4日重排：保留原任务量','',
 '**当前执行版本。** 11月4—26日完成剩余主体任务，11月27日175分钟、28日85分钟，29日考试。',
 '', '原307项、10390分钟全部逐项保留；已有记录只抵扣40分钟阶段估时，剩余**10350分钟（172小时30分钟）**。其中11/4—26平均438.7分钟/日（约7小时19分）；连同休息通常需约9小时。执行可行性取决于实际投入，不能据此保证分数或完成。',
 '',f'本版单日上限{cap}分钟；11/4为350分钟。没有把延误任务标为完成，也没有减少材料页数、作文、反馈或模考。',
 '', '**预算边界：** 这是雅思局部重排。共享availability仍为早期工作日120/周末180分钟且未确认；本次没有修改它，也没有据此分配其他课程时间。此强度须作为近期雅思时间优先使用，不能再给其他目标重复分配相同时段。',
 '', '**如果每天只能4小时：** 25天仅6000分钟，较本版短4350分钟；必须调整范围或期限，无法同时保留原量与考前期限。若中途再次耽搁，先报告实际完成/可用小时，不能将欠账无限塞到明天。',
 '', '[今天具体执行页](每日/2026-11-04.md) · [任务映射CSV](任务映射.csv) · [机器计划](每日任务.json)', '',
 intro,'', '## 逐日安排','','|日期|净分钟|净小时|当天完整清单|','|---|---:|---:|---|']
for d in days: rows.append(f"|{d['date']}|{d['core_minutes']}|{d['core_minutes']/60:.2f}|[打开](每日/{d['date']}.md)|")
rows.extend(['','## 关键节点','','|事项|新日期|','|---|---|'])
for k,t in tasks.items():
    if t['title'].startswith(('外教第','完整模拟','最后完整模拟')):
        rows.append(f"|{t['title']}|{finished[k]}|")
rows.extend(['','## 已有学习如何保留',''])
for k,v in credit_basis.items():rows.extend([f'- `{k}`：{v}'])
rows.extend(['','上述抵扣是规划估时，不是用户实际耗时、掌握证明或task_progress整项完成。10/29的Ideas阅读自述继续有效；其未有证据的回译和独立输出保留。',
 '', '## 材料两轮及依赖','',
 'Ideas正文10—52页、专业词汇25页、六份句型116页主句型的原有两轮逐页任务全部保留。第二轮每种材料均等该材料首轮全部结束至少次日才开始。课程31课的指定方法、例子和小练习保持；“读完方法笔记”仍不等于掌握。',
 '', '模考保持165分钟完整块；听读写深复盘在模考至少次日。外教按原课次顺序，课间至少隔一天日期；每课含15分钟准备、30分钟真人课、15分钟整理。所有日期仍待真人预约。',
 '', '旧计划中的动态减量/自动放弃积压规则不适用于本次“全量保留”要求；本版明确登记剩余量并重排。原计划、历史日页与记录保留。',
 '', '## 验证范围','',
 '已核对307个原ID、分钟守恒、逐日上限、任务分段总和、依赖顺序、模考完整块、外教10课与两轮输入材料。材料文件存在性和本版链接另见验证结果.json。尚未验证本人能否持续执行、外教预约、教师反馈周期、音频内容以及成绩达标。'])
save(DEST/'README.md','\n'.join(rows)+'\n')
buf=io.StringIO(newline=''); w=csv.writer(buf); w.writerow(['原任务ID','任务','原日期','原分钟','已有阶段估时抵扣','剩余分钟','新分配日期与分钟'])
for k,t in tasks.items():
    allocation=';'.join(f"{d['date']}:{e['minutes']}" for d in days for e in d['tasks'] if e['task']==k)
    w.writerow([k,t['title'],t['original_scheduled_date'],t['minutes'],credits.get(k,0),remaining[k],allocation])
mod.atomic_text(DEST/'任务映射.csv','\ufeff'+buf.getvalue())

# 只更新导航指针；共享JSON由锁和读前指纹保护，旧配置备份保留。
for p in [BASE/'README.md',BASE/'每日雅思备考执行计划.md',BASE/'输入材料两轮每日安排.md',ROOT/'MAP.md']:
    content=p.read_text(encoding='utf-8')
    link='2026-11-04重排/README.md' if p.parent==BASE else 'notes/2026-11-29备考方案/2026-11-04重排/README.md'
    banner=f'> **2026-11-04已重排：** 当前执行[全量保留新版]({link})；下方旧日期安排留作历史来源。\n\n'
    save(p,banner+content)
goal_path=ROOT/'goal.json'; before=mod.sha(goal_path); goal=mod.read(goal_path)
with mod.lock(ROOT/'.goal.lock'):
    assert mod.sha(goal_path)==before
    mod.write(DEST/'goal-修改前.json',goal)
    goal['details']['active_plan']='notes/2026-11-29备考方案/2026-11-04重排/README.md'
    goal['details']['active_plan_data']='notes/2026-11-29备考方案/2026-11-04重排/每日任务.json'
    goal['details']['current_stage']='2026-11-04中断后全量重排；原307项保留，实际完成以records为准'
    goal['details']['budget_basis']=result['budget_basis']
    mod.write(goal_path,goal)
api.record('ielts-20d',sid,'note','原307项全量重排已保存',
 '生成11/4—28全量剩余计划、25份日页和原ID映射；10390原分钟减40阶段估时=10350剩余分钟；未标记未来学习完成。',
 evidence={'basis':'原计划和历史学习事件逐项核对；本轮实际生成并验证', 'output':str(DEST/'README.md')})
api.checkpoint('ielts-20d',sid,0,None,str(DEST/'每日/2026-11-04.md'),
 '已保留原量重排；今日350分钟，先从词汇和第一轮输入开始；完成情况未报告。',
 ['每日约7小时20分钟净学习能否持续','10次真人外教尚未预约','已有作答/阅读的配套产物待补'],
 '执行11/4新版日页，报告实际产物与未完成范围；不要沿用旧11/4页。')
print(json.dumps({'session':sid,'cap':cap,'days':[(d['date'],d['core_minutes']) for d in days],
 'key_dates':[(t['title'],finished[k]) for k,t in tasks.items() if t['title'].startswith(('完整模拟','最后完整模拟','外教第'))]},ensure_ascii=False,indent=2))
