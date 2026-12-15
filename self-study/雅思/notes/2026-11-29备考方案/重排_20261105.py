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

BASE = Path('notes/2026-11-29备考方案').resolve()
ROOT = BASE.parent.parent
DEST = BASE / '2026-11-05重排'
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

today = [(tid('1028-04'),60), (tid('1028-01'),45), (tid('1030-ideas-r1'),25),
         (tid('1030-vocab-r1'),15), (tid('1030-sentence-r1'),20),
         (tid('1029-04'),60), (tid('1028-06'),25),
         (tid('1029-06'),25), (tid('1029-05'),55),
         (tid('1029-07'),30), (tid('1028-03'),20),
         (tid('1028-05'),20), (tid('1028-09'),10)]
assert sum(m for _,m in today) == 410
fixed = defaultdict(list)
fixed['2026-11-05'] = today
# 未来日期的每日词汇、跟读、记录继续按天；历史未做的相同练习另分配，不能冒称做过。
for day in old['days']:
    dt = day['date']
    if dt > '2026-11-05':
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
    for offset in range(24):
        dt=(date(2026,11,5)+timedelta(days=offset)).isoformat()
        entries=[]; budget=410 if offset==0 else (cap if dt<='2026-11-26' else sum(m for _,m in fixed[dt]))
        def add(k,n):
            assert rem[k]>=n
            entries.append({'task':k,'minutes':n})
            rem[k]-=n
            if rem[k]==0: finished[k]=dt
        for k,n in fixed[dt]: add(k,n)
        space=budget-sum(e['minutes'] for e in entries)
        if 0<offset<22:
            for k,t in tasks.items():
                if not rem[k] or any(k==a for fd,rows in fixed.items() if fd>=dt for a,_ in rows): continue
                if any(p not in finished or date.fromisoformat(finished[p])+timedelta(days=lag)>date.fromisoformat(dt) for p,lag in deps[k]): continue
                # 完整练习/作文/外教不拆；课程、词汇、输入、回顾可在边界保存续接位置。
                
                # 旧的重复日常块分散安排，每天每类至多两块。
                category=next((c for c in ['词汇与间隔','日常自选','短句跟读','睡前复习'] if t['title'].startswith(c)),None)
                if category and sum(tasks[e['task']]['title'].startswith(category) for e in entries)>=2: continue
                splittable=t['title'].startswith(('课程笔记','词汇与间隔','输入与回译','睡前复习','日常自选','短句跟读'))
                if rem[k]>space and not splittable: continue
                n=min(rem[k],space)
                if n<10 and n!=rem[k]: continue
                if n: add(k,n); space-=n
                if not space: break
        days.append({'date':dt,'budget_minutes':budget,'core_minutes':sum(e['minutes'] for e in entries),'tasks':entries})
    return days,rem,finished

for cap in [465,470,475,480]:
    days,rem,finished=simulate(cap)
    if not any(rem.values()): break
assert not any(rem.values()), {k:v for k,v in rem.items() if v}
assert all(d['core_minutes']<=480 for d in days)
assert sum(d['core_minutes'] for d in days)==10350
for k,parents in deps.items():
    first=min(d['date'] for d in days if any(e['task']==k for e in d['tasks']))
    for parent,lag in parents:
        assert date.fromisoformat(first)>=date.fromisoformat(finished[parent])+timedelta(days=lag),(k,parent)



# 日页先训练、最后记录；阶段复习块仍全部保留。
for d in days:
    logs=[e for e in d['tasks'] if tasks[e['task']]['title']=='睡前复习与当天记录']
    if logs:
        last=next((e for e in logs if tasks[e['task']]['original_scheduled_date']==d['date']),logs[-1])
        d['tasks'].remove(last); d['tasks'].append(last)
first=days[0]['tasks']; first[0],first[1]=first[1],first[0]
previous=BASE/'2026-11-04重排'/'每日任务.json'
result={'version':'2026-11-05-replan-v1','goal':'ielts-20d','timezone':'Asia/Shanghai',
 'start':'2026-11-05','exam_date':'2026-11-29','status':'planned_not_completed',
 'source_sha256':source_sha,'source_plan':str(source_path),'supersedes':str(previous),
 'original_task_count':307,'original_minutes':10390,'credited_estimated_minutes':40,
 'remaining_minutes':10350,'credits':credits,'credit_basis':credit_basis,
 'budget_basis':'用户11/5要求11/4零完成后全量保留重排；11/5—26平均458.64分钟净学习，通常含休息约9—10小时。沿用原愿投入至8小时的上限，持续性未验证。仅雅思局部计划，未修改共享预算。',
 'all_tasks':list(tasks.values()),'resources':old['resources'],'dependencies':dict(deps),'days':days,
 'unscheduled':[],'completion_policy':'11/4未完成，无新增完成抵扣；40分钟仅沿用既有作答/阅读阶段的规划估时，不是实际耗时或整项完成。'}
DEST.mkdir(exist_ok=True)
mod.write(DEST/'每日任务.json',result)
assert source_sha==mod.sha(source_path)
sources=[{'external_path':str(source_path),'sha256':source_sha,'location':'307项原任务、原分钟、材料定位和验收'},
         {'external_path':str(previous),'sha256':mod.sha(previous),'location':'11/4重排版本及已核实的历史作答/阅读阶段抵扣'}]
def save(p,s):
    res=api.save_note('ielts-20d',p.relative_to(ROOT).as_posix(),s,mod.sha(p) if p.exists() else None,sources,True)
    assert res['saved'],res

def resource_links(t):
    return '；'.join(f"[{r}](<{old['resources'][r]['path']}>)" for r in t.get('resources',[]) if r in old['resources'] and old['resources'][r].get('path')) or '本人记录／原任务说明'

rules="""以本页日期和分钟为本轮执行依据；原步骤中的10月/11月日期只用于定位原任务、先前练习和口语题目。原始步骤是完整说明，分段任务按下面“本次范围”续接，不重复完成过的阶段。

同日多个词汇块合计新增仍最多30—40个；额外词汇时间用于旧词、语境、默写与自主造句，不把新增上限相加。多个跟读块用不同片段，任务内已经跟读的分钟按原规则抵扣，空出的预算用于冷读/换句复述。旧的日终记录块改为阶段闭卷回忆，真正的当天记录放在最后。

完整作文、听读练习、模考、外教不拆段；计时到先保存原答/初稿。外教每次仍含课前15＋真人30＋课后15分钟；未预约时自练不能算已上真人课，实际改期须与其他块等时交换。所有计划都不是完成证据。
"""
focus={tid('1028-01'):'先遮住释义回忆10/29不熟词清单（10分钟），再做同义替换1—20组及到期旧词；余时选最多30个真正不熟词，并挑5个口头造句。旧生词清单属于复习，不能当新词重复计数。',
 tid('1028-04'):'今天只做阅读1、听力1，各30分钟。每课5分钟看结构、20分钟读核心方法及1—2个例子、5分钟闭卷写方法步骤和疑问。口语2的30分钟另日续接，不在本块做。',
 tid('1029-04'):'今天只做写作1、写作2，各30分钟，按下方对应课程指定小节、例子及闭卷小练习执行。先读写作2再独立写年龄结构小作文；口语3的30分钟另日续接。',
 tid('1028-06'):'已有10题原答与5/10核对记录，不重新算首遍。用剑12 PDF物理96—97页文字稿回听Q3、6、8、9、10，优先选3条答案句“先听→看稿→关稿听”；记实际漏听/干扰/拼写问题，修正experience。未处理的错题列出。',
 tid('1028-03'):'选带可靠文字稿的熟悉30—60秒片段，逐句听、核义、跟读、关稿复述，留20—30秒自录和一个修改点。若听力块已跟读10分钟，在本块抵扣10分钟，余下预算练冷读/换句复述，不重复计时。'}
for d in days:
    dt=d['date'];parts=[f"# {dt}｜11月5日重排执行页",'',f"净学习 **{d['core_minutes']}分钟**；休息另计。",'','[当前完整计划](../README.md) · [两轮页码与日期](../输入材料两轮日期表.md)','',rules]
    for idx,e in enumerate(d['tasks'],1):
        k=e['task'];t=tasks[k]
        prior=sum(a['minutes'] for before in days if before['date']<dt for a in before['tasks'] if a['task']==k)
        parts += [f"## {idx}. {t['title']}（{e['minutes']}分钟）",'',f"任务ID：`{k}`；原总量{t['minutes']}分钟；本版此前分配{prior}分钟（不代表已完成）。",'',f"材料：{resource_links(t)}",'',f"定位：{t.get('location','按下方章节和题号定位。')}",'']
        if k in credits:parts += ['**已做阶段只按原记录保留：** '+credit_basis[k],'']
        if dt=='2026-11-05' and k in focus: parts += ['**今天执行范围：** '+focus[k],'']
        if t['title'].startswith('课程笔记'):
            names=t.get('resources',[])
            # 原课程块按每课30分钟；标明跨日精确续接的课名和课内偏移。
            lo=prior;hi=prior+e['minutes'];scopes=[]
            for i,name in enumerate(names):
                a=max(lo,i*30);b=min(hi,(i+1)*30)
                if a<b:scopes.append(f'{name}：本课第{a-i*30}—{b-i*30}分钟步骤')
            parts += ['**本次范围：** '+'；'.join(scopes)+'。课内计时段用于续接阅读/小练习，不是视频时间戳。','']
        elif prior or e['minutes']<remaining[k]:
            parts += [f"**分段续接：** 本版累计分配第{prior}—{prior+e['minutes']}分钟范围，先核对自己实际上次保存位置，再续做；不是整份原说明每次重做。",'']
        parts += ['### 原任务完整操作（按本次范围执行）','',t['steps'],'',f"验收：{t['acceptance']}",'']
    parts += ['## 今日实际记录','','每项填写：ID｜实际分钟｜做到了哪一课/哪一步｜答案/证据/初稿/录音位置｜未完成范围。阅读/生成本计划不算已学习。','']
    save(DEST/'每日'/f'{dt}.md','\n'.join(parts))

summary=['# 11月5日重排：原307项任务量全部保留','',
 '**本版替代11月4日版本的未来安排。11月4日按本人报告记录为未完成，未新增任何完成抵扣。**',
 '', '原307项共10390分钟；仅保留原来有证据的40分钟作答/阅读阶段估时抵扣，剩余10350分钟（172小时30分钟）。原材料、页码、输出及验收逐项保留，完成仍看实际记录。',
 '', '**所需投入：** 11月5—26日22天平均458.64分钟/日，约7小时39分净学习，含休息通常需9—10小时。今天410分钟；后续多数日460—470分钟，11/26为325分钟，11/27为175分钟，11/28为85分钟，11/29考试。',
 '', '**可行性边界：** 按任务估时可在考前排完；这不保证实际能按估时完成，也不保证考试分数。当前总可用预算比任务量仅约140分钟余量，不能再把一天完整延误直接叠到明天。若实际只能4小时/天，24天仅5760分钟，距本版少4590分钟，不能同时维持原任务量和11/29期限。',
 '', '**范围：** 只调整雅思局部日程，未修改共享availability.json；本版时间不能再给其他课程重复分配。外教10次均为待预约时段，非已预约。',
 '', '[今天执行页](每日/2026-11-05.md) · [两轮页码与日期](输入材料两轮日期表.md) · [任务逐项映射](任务映射.csv) · [机器计划](每日任务.json)',
 '', rules,'', '## 每天安排','','|日期|净分钟|净小时|任务清单|','|---|---:|---:|---|']
for d in days:summary.append(f"|{d['date']}|{d['core_minutes']}|{d['core_minutes']/60:.2f}|[打开](每日/{d['date']}.md)|")
summary += ['','## 模考与外教','','|事项|新日期|','|---|---|']
for k,t in tasks.items():
    if t['title'].startswith(('完整模拟','最后完整模拟')) or k in tutors:summary.append(f"|{t['title']}|{finished[k]}|")
summary += ['','完整模考165分钟不拆段，听读写深复盘至少次日；外教按课次递进，保留10次30分钟真人课及各自准备/整理。',
 '', '## 两轮输入','','Ideas正文10—52页、专业词汇25页、六份句型116页主句型全部保持原两轮范围。第二轮各材料均在该材料第一轮全部结束至少次日开始；不是长例段逐字背熟。',
 '', '## 已有学习事实','','10/28听力与阅读原答、10/29Ideas指定范围阅读自述继续保留；只扣除上述阶段的规划估时，不扩大为整项完成。缺少证据的复盘、卡片与独立输出仍在计划内。',
 '', '## 中断后的处理','','本版替代旧方案中“欠账不补/直接删除”建议，依照本轮全量保留要求登记所有剩余任务。如当天做不完，保存实际停点再重排，不把看资料或AI输出视作本人练习完成。',
 '', '## 验证与限制','','逐原任务ID和分钟核对、依赖顺序、每日分钟、完整模考、真人课次、材料文件及本版链接已核查，见验证结果.json。Git无法进入外层仓库，未完成Git差异核对；未提交。实际执行持续性、外教预约和教师反馈未验证。']
save(DEST/'README.md','\n'.join(summary)+'\n')
lines=['# 两轮输入材料：11月5日新版日期','','物理页范围及验收不变。','','|执行日期|任务|物理页／章节|分钟|','|---|---|---|---:|']
for d in days:
    for e in d['tasks']:
        t=tasks[e['task']]
        if any(t['id'].endswith('-'+kind+'-'+rnd) for kind in ['ideas','vocab','sentence'] for rnd in ['r1','r2']):
            loc=t.get('location',t['title']).replace('\n','；').replace('|','／')
            lines.append(f"|{d['date']}|{t['title']}|{loc}|{e['minutes']}|")
save(DEST/'输入材料两轮日期表.md','\n'.join(lines)+'\n')
buf=io.StringIO(newline='');w=csv.writer(buf);w.writerow(['原任务ID','任务','原日期','原分钟','有证据阶段估时抵扣','剩余分钟','新日期与分钟'])
for k,t in tasks.items():
    allocation=';'.join(f"{d['date']}:{e['minutes']}" for d in days for e in d['tasks'] if e['task']==k)
    w.writerow([k,t['title'],t['original_scheduled_date'],t['minutes'],credits.get(k,0),remaining[k],allocation])
mod.atomic_text(DEST/'任务映射.csv','\ufeff'+buf.getvalue())
# 更新导航并保留历史版本；不改旧计划任务数据和学习事实。
for p in [BASE/'README.md',BASE/'每日雅思备考执行计划.md',BASE/'输入材料两轮每日安排.md',ROOT/'MAP.md',BASE/'2026-11-04重排'/'README.md']:
    link=Path(__import__('os').path.relpath(DEST/'README.md',p.parent)).as_posix()
    banner=f'> **2026-11-05最新重排：** 请执行[本版全量保留计划]({link})；下方旧日期保留作历史来源。\n\n'
    save(p,banner+p.read_text(encoding='utf-8'))
for p in (BASE/'2026-11-04重排'/'每日').glob('*.md'):
    if p.stem>='2026-11-05':
        link=Path(__import__('os').path.relpath(DEST/'每日'/p.name,p.parent)).as_posix()
        save(p,f'> **已由11月5日重排替代：** 使用[本日期最新执行页]({link})。\n\n'+p.read_text(encoding='utf-8'))
# 目标配置先备份、再在锁内核对指纹。
g=ROOT/'goal.json';before=mod.sha(g);goal=mod.read(g)
with mod.lock(ROOT/'.goal.lock'):
    assert mod.sha(g)==before
    mod.write(DEST/'goal-修改前.json',goal)
    goal['details']['active_plan']=str((DEST/'README.md').relative_to(ROOT)).replace('\\','/')
    goal['details']['active_plan_data']=str((DEST/'每日任务.json').relative_to(ROOT)).replace('\\','/')
    goal['details']['current_stage']='2026-11-05再次中断后全量重排；11/4未完成；未来安排不代表完成。'
    goal['details']['budget_basis']=result['budget_basis']
    mod.write(g,goal)
session=api.open_session('ielts-20d','11月5日：11/4未完成后全量重排')
sid=session['id']
api.record('ielts-20d',sid,'self_report','11月4日未完成任务','用户报告11/4未能抽空完成任务，要求11/5再次重排且保留原任务量；本版不新增完成抵扣。',evidence={'basis':'用户2026-11-05本轮明确说明','date':'2026-11-04','new_completion_credit':0})
api.record('ielts-20d',sid,'note','11月5日全量剩余重排','保留原307项和10350剩余分钟；今天410分钟，主体截至11/26，27—28减量。',evidence={'basis':'本轮逐项计算和实际生成','output':str(DEST/'README.md')})
api.checkpoint('ielts-20d',sid,0,None,str(DEST/'每日/2026-11-05.md'),'11/4未完成已记录；11/5新版已生成，今天410分钟，尚无实际练习完成报告。',['每日约7小时39分净投入是否能持续','外教预约和写作批改待落实'],'从11/5新版第一项开始，按实际范围报告完成，不沿用旧版11/5页。')
print(json.dumps({'session':sid,'cap':cap,'today':days[0]['core_minutes'],'days':[(d['date'],d['core_minutes']) for d in days], 'nodes':[(tasks[k]['title'],finished[k]) for k in tasks if k in tutors or tasks[k]['title'].startswith(('完整模拟','最后完整模拟'))]},ensure_ascii=False))
