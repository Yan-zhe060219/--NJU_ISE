"""生成11/14重排审阅版；保留实质任务与记录，校验通过后才启用。"""
from pathlib import Path
import json, copy, re, importlib.util, collections, sys

ROOT=Path('D:/Desktop/学习/self-study/雅思')
BASE=ROOT/'notes/2026-11-29备考方案'
SRC=BASE/'2026-11-10重排'
OUT=BASE/'2026-11-14重排'
spec=importlib.util.spec_from_file_location('learning','D:/Desktop/学习/tools/learning.py')
lib=importlib.util.module_from_spec(spec); spec.loader.exec_module(lib)
api=lib.Learning(Path('D:/Desktop/学习'))
old=lib.read(SRC/'每日任务.json'); source_hash=lib.sha(SRC/'每日任务.json')
original=[copy.deepcopy(t) for d in old['days'] if d['date']>='2026-11-12' for t in d['tasks']]
sub=[t for t in original if t['category'] not in ['听力打卡','词汇复习']]
assert len(sub)==232 and sum(t['estimated_minutes'] for t in sub)==5865
assert all(t['status']=='planned_not_completed' for t in original)
byid={t['id']:t for t in sub}
days={n:{'date':f'2026-11-{n:02d}','tasks':[],'available_minutes':360 if n in [20,27] else 540} for n in range(14,29)}
assigned={}
def put(t,n):
    t=copy.deepcopy(t);t['previous_scheduled_date']=t['scheduled_date'];t['scheduled_date']=days[n]['date']
    days[n]['tasks'].append(t);assigned[t['id']]=n
def mins(n):return sum(t['estimated_minutes'] for t in days[n]['tasks'])
def link(p,label=None):return f'[{label or Path(p).name}](<{Path(p).as_posix()}>)'
def duration(n):return f'{n//60}小时{n%60:02d}分钟'
fixed={t['id']:(14 if any(s in t['id'] for s in ['阅读','写作']) else 15) for t in sub if t['category']=='课程笔记'}
fixed.update({'1029-05':14,'1029-06':14,'1031-07':15,'1114-04':21,'1120-04':24,'1125-04':26,'1126-04':27,'1126-05':27,'1127-04':28,'1127-05':28,'1128-04':28,'1127-06':28})
fixed.update({'1123-04':25,'1123-05':25,'1122-04':23})
external=[t for t in sub if t['category']=='外教']
fixed.update(dict(zip([t['id'] for t in external],[16,17,18,19,21,22,23,24,25,26])))
for ident,n in fixed.items():put(byid[ident],n)
# 保留全部170分钟星词复习，17个原ID合并为15个日期的清单项，数量不静默减少。
stars=[t for t in original if t['category']=='词汇复习']
for n in days:
    chunk=[stars[n-14]]
    if n==18:chunk.append(stars[15])
    if n==23:chunk.append(stars[16])
    refs=[SRC/'每日/2026-11-11.md'] if n==14 else [OUT/'每日'/f'2026-11-{k:02d}.md' for k in sorted(set([n-1,max(14,n-3)]))]
    days[n]['tasks'].append({'id':f'star-1114-{n}','title':'复习已标记★词（全部未熟项）','category':'词汇复习','estimated_minutes':10*len(chunk),'location':'；'.join(link(p,'★词位置 '+p.stem) for p in refs),'source_task_ids':[t['id'] for t in chunk],'status':'planned_not_completed','scheduled_date':days[n]['date']})
    days[n]['tasks'].append({'id':f'listen20-1114-{n}','title':'自选听力20分钟','category':'听力打卡','estimated_minutes':20,'location':'','status':'planned_not_completed','scheduled_date':days[n]['date']})
inputs=[t for t in sub if t['category'] in ['材料阅读','词汇']]
practice=[t for t in sub if t['id'] not in fixed and t not in inputs]
def eligible(t,n):
    # 不同科课程独立解锁；复盘至少隔一日，避免尚无结果就安排反馈。
    if t['category'] in ['听力首练','口语对练'] and n<15:return False
    if t['id']=='1028-06' and n<15:return False
    return all(dep in assigned and assigned[dep]<n for dep in t.get('depends_on',[]))
for n in days:
    cap=300 if n in [20,27] else (260 if n==28 else 470)
    input_target=100 if n==15 else (100 if n in [20,27] else 150)
    while True:
        left=cap-mins(n)
        mat=next((t for t in inputs if t['id'] not in assigned),None)
        available=[t for t in practice if t['id'] not in assigned and t['estimated_minutes']<=left and eligible(t,n)]
        oral_today=any(t['category']=='口语对练' for t in days[n]['tasks'])
        available.sort(key=lambda t:0 if t['category']=='复盘' else (1 if t['category']=='口语对练' and not oral_today else 2))
        p=next(iter(available),None)
        im=sum(t['estimated_minutes'] for t in days[n]['tasks'] if t['category'] in ['材料阅读','词汇'])
        if mat and mat['estimated_minutes']<=left and (im<input_target or p is None):pick=mat
        elif p:pick=p
        elif mat and mat['estimated_minutes']<=left:pick=mat
        else:break
        put(pick,n)
remaining=[t for t in sub if t['id'] not in assigned]
if remaining:
    print('UNASSIGNED',[(t['id'],t['estimated_minutes']) for t in remaining]);sys.exit(1)
rank={'课程笔记':0,'材料阅读':1,'词汇':2,'词汇复习':3,'阅读首练':4,'听力首练':4,'Task1':4,'Task2':4,'指定任务':4,'完整模考':4,'复盘':5,'口语对练':6,'外教':6,'听力打卡':7}
for n,d in days.items():
    d['tasks'].sort(key=lambda t:(rank[t['category']],t['id'] if t['category']=='课程笔记' else ''))
    d['estimated_minutes']=mins(n);d['buffer_minutes']=d['available_minutes']-mins(n)
    d['buffer_slots_minutes']=[30,d['buffer_minutes']-30]
    # 提前项是后续任务引用，绝不再次计入总量；依赖须已在更早日期完成。
    candidates=[t for k,e in days.items() if k>n for t in e['tasks'] if t['category'] in ['材料阅读','词汇'] and all(assigned.get(dep,99)<n for dep in t.get('depends_on',[]))]
    # 只取原日期最近的一个，避免越过未读材料的顺序。
    d['optional_advance']=[{'task_id':t['id'],'from_date':t['scheduled_date'],'title':t['title'],'estimated_minutes':t['estimated_minutes'],'location':t['location']} for t in candidates[:1]]
for n,d in days.items():print(n,d['estimated_minutes'],'buffer',d['buffer_minutes'],'notes',[t['id'] for t in d['tasks'] if t['category']=='课程笔记'],'practice',[t['id'] for t in d['tasks'] if t['category'] not in ['课程笔记','材料阅读','词汇','词汇复习','听力打卡']])
assert sum(d['estimated_minutes'] for d in days.values())==6335
assert set(assigned)==set(byid)
assert not set(assigned)&set(old['completed_task_ids'])
for n,d in days.items():
    assert d['buffer_minutes']>=54
    for t in d['tasks']:
        for dep in t.get('depends_on',[]):assert assigned[dep]<n,(t['id'],dep,n)
lib.write(OUT/'排布预览.json',{'days':list(days.values()),'assigned':assigned,'source_sha256':source_hash})
if '--publish' not in sys.argv:sys.exit(0)
assert not (OUT/'启用回执.json').exists(),'禁止重复生成覆盖用户勾选或新增重复事件'
assert lib.sha(SRC/'每日任务.json')==source_hash
records_before={p.name:lib.sha(p) for p in (ROOT/'records').glob('*.json')}
for folder in ['每日','练习记录','口语对练','核验','历史备份']:(OUT/folder).mkdir(exist_ok=True)
for p in [ROOT/'goal.json',BASE/'README.md',SRC/'README.md',OUT/'待确认时间预算.md']:
    name=('旧版入口.md' if p==SRC/'README.md' else ('总入口.md' if p==BASE/'README.md' else p.name))
    (OUT/'历史备份'/name).write_bytes(p.read_bytes())
def relocate(s):return s.replace(SRC.as_posix(),OUT.as_posix()).replace(str(SRC),str(OUT))
for folder in ['练习记录','口语对练']:
    for p in (SRC/folder).glob('*.md'):
        if p.stem not in assigned:continue
        text=relocate(p.read_text(encoding='utf-8-sig'));n=assigned[p.stem]
        text=re.sub(r'^# 11/\d+ 口语对练',f'# 11/{n} 口语对练',text,flags=re.M)
        text=re.sub(r'计划日期：11/\d+。',f'计划日期：11/{n}。',text)
        lib.atomic_text(OUT/folder/p.name,text)
for d in days.values():
    for t in d['tasks']:
        # 原11/11星词链接必须保留，不能指向新计划不存在的历史日期。
        if t['category']!='词汇复习':t['location']=relocate(t['location'])
        if 'record_path' in t:t['record_path']=relocate(t['record_path'])
    for t in d['optional_advance']:t['location']=relocate(t['location'])

def task_lines(t):
    lines=[f'- [ ] **{t["title"]}**（约{t["estimated_minutes"]}分钟）']
    if t['location']:lines+=['  '+t['location'].replace('\n\n','  \n  ')]
    return lines
groups={'课程笔记':'课程笔记：整份阅读','材料阅读':'材料阅读','词汇':'词汇','词汇复习':'词汇','阅读首练':'练习','听力首练':'练习','Task1':'练习','Task2':'练习','指定任务':'练习','完整模考':'练习','复盘':'复盘','口语对练':'口语','外教':'口语','听力打卡':'听力打卡'}
for n,d in days.items():
    lines=[f'# 11月{n}日任务清单','',f'当日任务：**{duration(d["estimated_minutes"])}**；补进度缓冲：**{duration(d["buffer_minutes"])}**。总可用上限{duration(d["available_minutes"])}，不含休息。','',
           '这是可调整的估时，不是限时读完要求。完成勾选；不熟词加★；练习结果反馈后由助手记录。','', '## 当日任务','']
    last=None
    for t in d['tasks']:
        g=groups[t['category']]
        if g!=last:lines+=['','### '+g,''];last=g
        lines+=task_lines(t)
    lines+=['','## 补进度时段','',f'- 完成前半日任务后：30分钟。',f'- 当日任务结束后：{d["buffer_minutes"]-30}分钟。',
            '- 先用于当日超时，再处理最早欠项；没有欠项即可休息。缓冲不必用满。', '', '## 有余力可提前做','']
    if d['optional_advance']:
        for t in d['optional_advance']:
            lines+=[f'- **{t["title"]}**（约{t["estimated_minutes"]}分钟；原安排{t["from_date"][5:].replace("-","/")}，只提前一次）。',
                    '  '+t['location'].replace('\n\n','  \n  ')]
        lines+=['','提前完成后告诉助手，按同一任务ID登记并划掉原日期对应项；不额外加量。']
    else:lines+=['无新增任务；没有欠项就休息。']
    lines+=['','★词：','','跟读：自行安排。','',link(OUT/'重排说明.md','缓冲、顺延与估时规则')+' · '+link(OUT/'README.md','返回总计划')]
    lib.atomic_text(OUT/'每日'/f'2026-11-{n:02d}.md','\n'.join(lines)+'\n')

total=sum(d['estimated_minutes'] for d in days.values());capacity=sum(d['available_minutes'] for d in days.values());buffers=capacity-total
new=copy.deepcopy(old)
new.update(version='2026-11-14-full-workload-buffer-v1',start='2026-11-14',status='reviewable_current_proposal_not_completion',source_plan=str(SRC/'每日任务.json'),source_sha256=source_hash,days=list(days.values()),
    budget_note='用户同意先排普通日约8.5—9小时、周五6小时审阅版；本版普通日上限540分钟、周五360分钟，含听力及补进度缓冲，不含休息。未使用的缓冲可休息。',
    completion_basis='11/6、11/10、11/11各17项用户自述完成；18/31份完整课程笔记已读。未推断实际用时或掌握。',
    recurring_policy='15天听力共300分钟，漏掉的40分钟不补；原17项星词复习共170分钟合并为15天，保留原ID映射和复习总时长。',
    totals={'substantive_tasks':232,'substantive_minutes':5865,'star_review_minutes':170,'listening_minutes':300,'task_minutes':total,'capacity_minutes':capacity,'buffer_minutes':buffers},
    course_finish_dates={'写作':'2026-11-14','阅读':'2026-11-14','听力':'2026-11-15','口语':'2026-11-15'},
    first_practice_dates={'写作':'2026-11-14','阅读':'2026-11-14','听力':'2026-11-15','口语':'2026-11-15'},
    review_policy='根据用户真实完成与耗时调整；当前新增任务均未完成；提前项只引用后续ID，不重复计量。')
new['historical_facts']+=['2026-11-13用户确认11/11全部完成；原11/12及以后未完成，重排至11/14—28。','用户同意普通日约8.5—9小时、周五6小时的全量含缓冲审阅版；此安排不保证每天实际完成。']
lib.write(OUT/'每日任务.json',new)
mapping=[{'id':t['id'],'title':t['title'],'from':t['scheduled_date'],'to':days[assigned[t['id']]]['date'],'estimated_minutes':t['estimated_minutes'],'units':t.get('units')} for t in sub]
lib.write(OUT/'核验/逐项迁移.json',mapping)

report=f'''# 全量保留与缓冲规则

本版根据2026-11-13用户同意的加时范围制定，先供审阅和试行。考试日期11/29。

## 完成事实与剩余总量

- 11/6、11/10、11/11各17项按用户自述登记；课程已读18/31份，剩余13份整份阅读，不选读。
- 原11/12—28剩余266项、6375分钟：232项材料与实质练习5865分钟；星词复习170分钟；17次听力340分钟。
- 本版保留全部232个实质任务ID、材料范围、轮次、题号与数量。星词复习170分钟保留。听力改为11/14—28每天20分钟，共300分钟；遗漏打卡40分钟不补。
- 现有262个当日清单项（232项实质任务＋15项星词复习＋15次听力），共**{duration(total)}**。合并星词清单不减少原复习预算，不增加造句等训练。
- 普通日最多9小时，两个周五11/20、11/27各6小时，共**{duration(capacity)}**。可用缓冲**{duration(buffers)}**，占总可用时间{buffers/capacity:.1%}。
- 任务耗时沿用原估值，未冒充实测。每份笔记暂估35分钟；仔细读得更久时先占缓冲，完整阅读范围不变。每天清单含20分钟听力，不含吃饭和休息。9小时是上限，不要求把空余时间坐满。

## 课程与练习顺序

| 科目 | 剩余整份笔记 | 读完日期 | 首次练习 |
|---|---|---|---|
| 写作 | 写作6、7、8 | 11/14 | 11/14：C9 T3 Task1 |
| 阅读 | 阅读6、7、8 | 11/14 | 11/14：C5 T1 Passage1 Q4—7 |
| 听力 | 听力5、6、7、8 | 11/15 | 11/15：C14 T2 Part3 |
| 口语 | 口语6、7、8 | 11/15 | 11/15：购物、电子设备两组对练 |

课程列在每日页最前，练习单列；当天同科笔记读完后才做对应练习。某科笔记顺延时，只暂缓该科尚未解锁的练习，其他科照常。

三套完整模考：11/21 C17 T2、11/24 C18 T2、11/26 C19 T2。复盘均在相应练习之后，最后模考于11/27反馈。11/28任务降至2小时45分钟，其余时间供收尾或休息。

## 补进度与顺延

1. 每天明确留两段：前半日结束后30分钟、当日任务结束后的剩余缓冲（分钟数见每日页）。先吸收当天超时，再处理最早未完成任务。没有欠项就休息，不用填满。
2. 一项只完成一部分时保留原任务ID及已完成页码/题号，之后只安排剩余量；不重新做已完成部分。不把预计耗时写成实际耗时。
3. 当天未完成：移到下一学习日的缓冲；缓冲仍不够，则用欠项替换该日等量的非依赖任务，被替换项进入后续缓冲。不会直接叠在满额日程上，也不整体平移全部日期。
4. 先保课程依赖和模考后的反馈顺序；固定模考可在你反馈实际进度后调整，但不能把复盘放在原练习之前。11/20、11/27保持6小时上限。
5. 连续两天有欠项，或累计欠项预计超过下一学习日缓冲时，由助手按反馈重算：剩余任务分钟、剩余可用缓冲和缺口。若缓冲耗尽，明确列出无法在11/28前完成的任务，等你决定加时或调整期限；不偷偷删量，不宣称必然能完成。
6. “有余力可提前做”只引用未来已有任务，不计入当天必做量。仅在当日任务完成、没有欠项时使用；提前完成后取消原日期对应项。当天漏掉的20分钟听力不积欠，跟读自行安排。

## 记录与外部安排

- 每日页勾选＋★词即可；不要求造句、方法复述或额外复盘卡。练习答案、作文、口语反馈发来后由助手记录。
- 只按明确反馈登记完成。空记录、已生成笔记和参考答案都不是学习完成证据。
- 保留原10次外教各30分钟的任务量。这些日期是预留练习时段，不代表已经预约；如老师时间不匹配，反馈后互换口语时段并保持反馈先后，不擅自减少或替换课次。
- Robb逐题参考答案可辅助原有口语练习，不另加677项背诵任务。没有资源核对、报名检查任务。

## 核验边界

逐项比对任务ID、材料数量、页段、估时与依赖关系，检查所有每日页的本地链接。仅证明计划和文件结构完整，不证明估时符合实际、已经学习或达到目标分数。Git状态读取失败（上级仓库路径不可访问）；保留历史备份，未提交。
'''
lib.atomic_text(OUT/'重排说明.md',report)
lines=['# 11/14—11/28全量任务计划（审阅版）','',
       '11/6、11/10、11/11各17项已完成；以下全部为待做任务。按你同意的普通日约8.5—9小时、周五6小时先排，收到实际耗时后调整。','',
       link(OUT/'每日/2026-11-14.md','11/14直接执行清单')+' · '+link(OUT/'重排说明.md','总量、课程进度与顺延规则')+' · '+link(OUT/'全部每日清单.md','15天完整清单'),' ',
       f'全部任务{duration(total)}；缓冲{duration(buffers)}。普通日上限9小时，周五6小时，均含听力与缓冲、不含休息。','',
       '写作、阅读11/14读完课程并开始练习；听力、口语11/15读完课程并开始练习。11/16起以充分练习为主，原材料阅读与复习轮次继续保留。','',
       '| 日期 | 当日主要任务（全部数量与位置见链接） | 任务净用时 | 补进度缓冲 |','|---|---|---|---|']
for n,d in days.items():
    focus=[t['title'] for t in d['tasks'] if t['category'] not in ['材料阅读','词汇','词汇复习','听力打卡']]
    lines.append('| '+link(OUT/'每日'/f'2026-11-{n:02d}.md',f'11/{n}'+(' 周五' if n in [20,27] else ''))+' | '+'；'.join(focus)+' | '+duration(d['estimated_minutes'])+' | '+duration(d['buffer_minutes'])+' |')
lines+=['','每日另有原定材料阅读、词汇及20分钟听力，已计入任务净用时，不是额外加量。缓冲先补欠项，无欠项就休息；提前项仅移动未来任务。','',
        '11/28缓冲较大，作为最后补进度空间；进度正常时只做2小时45分钟任务即可。具体顺延规则见上方说明。','',link(SRC/'README.md','11/10历史版（保留完成记录）')]
lib.atomic_text(OUT/'README.md','\n'.join(lines)+'\n')
combined=['# 11/14—11/28全部每日清单','',link(OUT/'README.md','返回总览'),'']
for n in days:combined+=['---','',(OUT/'每日'/f'2026-11-{n:02d}.md').read_text(encoding='utf-8')]
lib.atomic_text(OUT/'全部每日清单.md','\n'.join(combined))

# 保存/启用前完整核验，禁止把失败结果标记为当前版本。
retained={t['id']:t for d in days.values() for t in d['tasks'] if t['id'] in byid}
for t in sub:
    z=retained[t['id']]
    for field in ['title','category','estimated_minutes','units','source_ids','depends_on']:assert t.get(field)==z.get(field),(t['id'],field)
    assert z['location']==relocate(t['location'])
allids=[t['id'] for d in days.values() for t in d['tasks']]
assert len(allids)==len(set(allids))==262
assert sorted(t['id'] for t in stars)==sorted(i for d in days.values() for t in d['tasks'] for i in t.get('source_task_ids',[]))
for material in {t.get('units',{}).get('material') for t in sub}:
    first=[assigned[t['id']] for t in sub if t.get('units',{}).get('material')==material and t.get('units',{}).get('round')==1]
    second=[assigned[t['id']] for t in sub if t.get('units',{}).get('material')==material and t.get('units',{}).get('round')==2]
    if first and second:assert max(first)<=min(second),material
broken=[];links=0
for p in [OUT/'README.md',OUT/'重排说明.md',OUT/'全部每日清单.md',*list((OUT/'每日').glob('*.md')),*list((OUT/'口语对练').glob('*.md')),*list((OUT/'练习记录').glob('*.md'))]:
    for target in re.findall(r'\]\(<([^>]+)>\)',p.read_text(encoding='utf-8')):
        links+=1
        if not Path(target).exists():broken.append([str(p),target])
assert not broken,broken
assert all(lib.sha(ROOT/'records'/name)==h for name,h in records_before.items())
lib.write(OUT/'核验/覆盖与顺序.json',{'substantive_ids_preserved':232,'duplicate_ids':[],'completed_ids_rescheduled':[],'task_minutes':total,'buffer_minutes':buffers,'all_daily_checkboxes_unchecked':True,'dependencies_strictly_earlier_day':True,'first_round_before_second_round':True,'local_links_checked':links,'broken_links':broken,'old_records_unchanged':True,'actual_duration_verified':False,'source_plan_sha256':source_hash})
with lib.lock(ROOT/'.goal.lock'):
    assert lib.sha(SRC/'每日任务.json')==source_hash
    goal=lib.read(ROOT/'goal.json')
    goal['details'].update(active_plan='notes/2026-11-29备考方案/2026-11-14重排/README.md',active_plan_data='notes/2026-11-29备考方案/2026-11-14重排/每日任务.json',
        current_stage='11/6、11/10、11/11各17项自述完成，18/31课程已读。11/14—28全量含缓冲审阅版已生成，新版任务尚未报告完成。',
        budget_basis='用户同意先排普通日约8.5—9小时、周五6小时审阅；本版任务6335分钟，缓冲1405分钟。估时未实测，不保证每天完成。',
        daily_budget_requested_max_minutes=540,review_plan_status='awaiting_user_feedback_on_generated_schedule',
        plan_daily_caps={'normal_minutes':540,'friday_minutes':360,'includes_listening_and_buffer':True,'excludes_breaks':True})
    lib.write(ROOT/'goal.json',goal)
lib.atomic_text(BASE/'README.md','# 雅思11月29日备考方案\n\n当前审阅与执行入口：'+link(OUT/'README.md','11/14—28全量含缓冲计划')+'。11/6、11/10、11/11各17项已按自述完成。\n\n'+link(OUT/'每日/2026-11-14.md','11/14任务')+' · '+link(OUT/'重排说明.md','剩余总量与顺延规则')+'\n\n历史：'+link(SRC/'README.md','11/10版')+'。\n')
p=SRC/'README.md';text=p.read_text(encoding='utf-8');lib.atomic_text(p,'> 11/12及以后未完成任务的日期已由'+link(OUT/'README.md','11/14审阅版')+'取代；本页保留历史完成记录与原日程。\n\n'+text)
p=OUT/'待确认时间预算.md';text=p.read_text(encoding='utf-8');lib.atomic_text(p,'> 已收到用户同意按普通日约8.5—9小时安排的回复；'+link(OUT/'README.md','新计划已生成供审阅')+'。以下为确认前的预算讨论记录。\n\n'+text)
sid=lib.read(OUT/'重排前核算.json')['session']
event=api.record('ielts-20d',sid,'note','11/14—28全量含缓冲重排审阅版','用户同意普通日约8.5—9小时、周五6小时先排审阅；232项剩余实质任务全部保留，任务6335分钟，缓冲1405分钟。课程11/14—15整份读完。新安排不构成学习完成。',evidence={'basis':'用户明确同意加时审阅版及现有任务逐项核验','plan_path':str(OUT/'每日任务.json'),'task_minutes':total,'buffer_minutes':buffers,'new_study_completion':False})
session=lib.read(ROOT/'sessions'/f'{sid}.json')
api.checkpoint('ielts-20d',sid,session['revision'],None,str(OUT/'README.md'),'全量重排审阅版已生成并逐项核验；11/14任务459分钟、缓冲81分钟；13份课程11/14—15读完。新增任务未完成。',['等待用户审阅每日负荷；实际阅读耗时尚未知；外教时段为计划而非预约回执'],'按11/14清单开始；依据完成与实际耗时登记，先用缓冲补欠项，再调整后续同量任务。')
lib.write(OUT/'启用回执.json',{'session':sid,'event_id':event['id'],'status':'reviewable_current_proposal_not_completion','source_sha256':source_hash,'task_minutes':total,'buffer_minutes':buffers,'new_study_events':0})
print('PUBLISHED',total,capacity,buffers,'links',links)
