"""登记11/6自述完成，并把余下材料/练习从11/10排起；不自动推断掌握。"""
import json,copy,re,importlib.util,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path('D:/Desktop/学习/self-study/雅思');BASE=ROOT/'notes/2026-11-29备考方案'
SRC=BASE/'2026-11-06重排';OUT=BASE/'2026-11-10重排'
spec=importlib.util.spec_from_file_location('learning','D:/Desktop/学习/tools/learning.py');lib=importlib.util.module_from_spec(spec);spec.loader.exec_module(lib);api=lib.Learning(Path('D:/Desktop/学习'))
def link(p,label=None):return f'[{label or Path(p).name}](<{Path(p).as_posix()}>)'
def wr(p,s):lib.atomic_text(p,s)
def read(p):return p.read_text(encoding='utf-8-sig')
source=SRC/'每日任务.json';source_hash=lib.sha(source);old=lib.read(source)
assert old['version']=='2026-11-06-quantity-checklist-v1'
assert not (OUT/'启用回执.json').exists(),'已经启用，禁止重复登记完成事件'
for folder in ['', '每日','练习记录','口语对练','核验','历史备份']:(OUT/folder).mkdir(parents=True,exist_ok=True)
before_records={p.name:lib.sha(p) for p in (ROOT/'records').glob('*.json')}
done=old['days'][0]['tasks'];assert old['days'][0]['date']=='2026-11-06' and len(done)==17
assert sum(t['category']=='课程笔记' for t in done)==6
pending=[(d['date'],copy.deepcopy(t)) for d in old['days'][1:] for t in d['tasks'] if t['category'] not in ['词汇复习','听力打卡']]
days={i:{'date':f'2026-11-{i:02d}','tasks':[],'estimated_minutes':30} for i in range(10,29)}
current=10;dates={};mapping=[]
for previous,t in pending:
 oldday=int(previous[-2:])
 if oldday>=27:day=oldday
 else:
  while days[current]['estimated_minutes']+t['estimated_minutes']>440 or (t['category']=='课程笔记' and sum(z['category']=='课程笔记' for z in days[current]['tasks'])>=6):current+=1
  day=current
  assert day<=26,'必须在11/26前排完主体任务'
 t['previous_scheduled_date']=previous;t['scheduled_date']=days[day]['date'];t['status']='planned_not_completed'
 days[day]['tasks'].append(t);days[day]['estimated_minutes']+=t['estimated_minutes'];dates[t['id']]=day
 mapping.append({'id':t['id'],'title':t['title'],'from':previous,'to':days[day]['date'],'estimated_minutes':t['estimated_minutes']})
assert len(dates)==len(pending)
# 复制原题记录与提示词；原词表和原材料继续用同一份，避免重复星词。
for folder in ['练习记录','口语对练']:
 for p in (SRC/folder).glob('*.md'):
  s=read(p);ident=p.stem
  if ident in dates:
   s=re.sub(r'^# 11/\d+ 口语对练',f'# 11/{dates[ident]} 口语对练',s,flags=re.M)
   s=re.sub(r'计划日期：11/\d+。',f'计划日期：11/{dates[ident]}。',s)
  s=s.replace((SRC/'练习记录').as_posix(),(OUT/'练习记录').as_posix()).replace((SRC/'口语对练').as_posix(),(OUT/'口语对练').as_posix())
  wr(OUT/folder/p.name,s)
rank={'课程笔记':0,'材料阅读':1,'词汇':2,'词汇复习':3,'阅读首练':4,'听力首练':4,'Task1':4,'Task2':4,'指定任务':4,'完整模考':4,'定向复盘':5,'复盘':5,'口语对练':6,'外教':7,'听力打卡':8}
for day,d in days.items():
 for t in d['tasks']:
  t['location']=t['location'].replace((SRC/'练习记录').as_posix(),(OUT/'练习记录').as_posix()).replace((SRC/'口语对练').as_posix(),(OUT/'口语对练').as_posix())
  if 'record_path' in t:t['record_path']=str(OUT/'练习记录'/Path(t['record_path']).name)
  for dep in t.get('depends_on',[]):assert dates[dep]<=day,(t['id'],dep)
 refs=[SRC/'每日/2026-11-06.md'] if day==10 else [OUT/'每日'/f'2026-11-{n:02d}.md' for n in sorted(set([day-1,max(10,day-3)]))]
 d['tasks']+= [{'id':f'star-resume-{day}','title':'复习11/6标记的★词' if day==10 else '复习上一天及前三天清单中的★词（全部已标记项）','category':'词汇复习','estimated_minutes':10,'location':'；'.join(link(p,p.stem+'标记位置') for p in refs),'status':'planned_not_completed'}, {'id':f'listen20-resume-{day}','title':'自选听力20分钟','category':'听力打卡','estimated_minutes':20,'location':'','status':'planned_not_completed'}]
 d['tasks'].sort(key=lambda t:rank[t['category']]);assert d['estimated_minutes']==sum(t['estimated_minutes'] for t in d['tasks'])
 # 同日依赖必须先于复盘；本版保留原日期排序的依赖，再按分栏验证。
 ids=[t['id'] for t in d['tasks']]
 for t in d['tasks']:
  for dep in t.get('depends_on',[]):
   if dates[dep]==day:assert ids.index(dep)<ids.index(t['id']),(day,t['id'],dep)
 lines=[f'# 11月{day}日任务清单','',f'粗估净用时：{d["estimated_minutes"]/60:.1f}小时，不含休息。','', '完成后勾选，不熟词加★。练习结果发给我，由我记录。',''];last=None
 for t in d['tasks']:
  group={0:'课程笔记',1:'材料阅读',2:'词汇',3:'词汇',4:'练习',5:'复盘',6:'口语',7:'口语',8:'听力打卡'}[rank[t['category']]]
  if group!=last:lines+=['','## '+group,''];last=group
  lines+=['- [ ] **'+t['title']+'**'+('  \n  '+t['location'].replace('\n\n','  \n  ') if t['location'] else '')]
 lines+=['','★词：','','跟读：自行安排。','',link(OUT/'README.md','返回总计划')]
 wr(OUT/'每日'/f'2026-11-{day:02d}.md','\n'.join(lines)+'\n')

new=copy.deepcopy(old);new.update(version='2026-11-10-quantity-checklist-v1',start='2026-11-10',source_plan=str(source),source_sha256=source_hash,days=list(days.values()),completed_task_ids=[t['id'] for t in done],completion_basis='用户2026-11-09明确报告11/6全部任务完成；按自述完成登记，不等于独立掌握；387分钟仅原计划估时。',recurring_policy='旧22天的星词复习和听力打卡按新19天重建；不堆叠漏掉日期的日常打卡。全部剩余材料与实质练习原量保留。')
new['historical_facts']+=['2026-11-09用户报告11/6全部17项完成，六份课程笔记全文已读；11/7及之后剩余任务从11/10重排。']
new['status']='active_plan_not_completion';new['budget_note']='剩余7146分钟为规划粗估，主体任务每日不超过440分钟，11/27—28轻复习。'
lib.write(OUT/'每日任务.json',new);lib.write(OUT/'核验/逐项迁移.json',mapping)
total=sum(d['estimated_minutes'] for d in days.values());assert total==7146
oldtodo=sum(d['estimated_minutes'] for d in old['days'][1:]);assert oldtodo==7236
retained=[t for d in days.values() for t in d['tasks'] if t['category'] not in ['词汇复习','听力打卡']]
assert Counter(t['id'] for _,t in pending)==Counter(t['id'] for t in retained)
for a,t in pending:
 n=next(z for z in retained if z['id']==t['id']);assert t['title']==n['title'] and t.get('units')==n.get('units') and t['estimated_minutes']==n['estimated_minutes']
assert not set(t['id'] for t in done)&set(t['id'] for t in retained)
notes=[(day,t['id']) for day,d in days.items() for t in d['tasks'] if t['category']=='课程笔记'];assert len(notes)==25 and max(day for day,k in notes)==14
mocks=[(d['date'],t['title']) for d in days.values() for t in d['tasks'] if t['category']=='完整模考'];assert len(mocks)==3
report=f'''# 本次重排与完成记录

登记日：2026-11-09。开始执行：2026-11-10。考试仍为11/29。

- 11/6的17项任务全部按用户自述完成登记，其中6份完整课程笔记已读。原估时387分钟不作为实际用时，更不作为掌握证据。
- 11/7起剩余的{len(retained)}项材料/练习逐项原量保留；相同ID、题目、页段、数量和估时不变。
- 余下25份课程笔记在11/10—14整份读完；已完成的6份不重复安排。练习与阅读分栏。
- 日常★词复习、20分钟自选听力由22天改为19天，不补做漏掉日期的打卡。因此7236分钟减去3×30分钟＝7146分钟，约119.1小时。没有用减少材料页数或真题题量来降负荷。
- 11/10—26主体学习日粗估5.1—7.3小时；11/27为110分钟，11/28为55分钟。含休息会更久，估时不是学习效果保证。
- 未新增造句、回译、方法卡或资源核对；跟读仍自行安排。

三套模考：

'''+ '\n'.join(f'- {dt}：{title}' for dt,title in mocks)+f'\n\n完整迁移表：{link(OUT/"核验/逐项迁移.json")}。材料覆盖范围仍按{link(SRC/"总量与调整.md","11/6版材料总量说明")}；其中11/6已读部分本次已抵扣。\n\n原计划、旧记录与原材料均保留。Git状态仍因上级仓库路径无法访问而不可读取；本次未提交。\n'
wr(OUT/'重排说明.md',report)
lines=['# 11月10日起任务清单','', '11/6全部17项已按自述完成登记。执行本版11/10—28安排，11/29考试。','',link(OUT/'每日/2026-11-10.md','明天11/10做什么')+' ｜ '+link(OUT/'重排说明.md','剩余总量与调整'),'','剩余25份完整笔记在11/10—14读完；材料与实质练习不减量。每天20分钟自选听力只打卡，跟读自行安排。','','| 日期 | 课程笔记/主要练习 | 粗估净用时 |','|---|---|---|']
for day,d in days.items():
 focus=[t['title'] for t in d['tasks'] if t['category']=='课程笔记' or 'record_path' in t]
 lines+=['| '+link(OUT/'每日'/f'2026-11-{day:02d}.md',f'11/{day}')+' | '+'；'.join(focus)+f' | {d["estimated_minutes"]/60:.1f}小时 |']
wr(OUT/'README.md','\n'.join(lines)+'\n')
bad=[];count=0
for p in OUT.rglob('*.md'):
 for target in re.findall(r'\]\(<([^>]+)>\)',read(p)):
  count+=1
  if not Path(target).exists():bad.append((str(p),target))
assert not bad,bad
for name,digest in before_records.items():assert lib.sha(ROOT/'records'/name)==digest
lib.write(OUT/'核验/验证结果.json',{'old_completed_count':17,'completed_courses':6,'retained_substantive_tasks':len(retained),'remaining_courses':25,'daily_listening_count':19,'unchanged_substantive_minutes':sum(t['estimated_minutes'] for t in retained),'remaining_estimated_minutes':total,'max_day_minutes':max(d['estimated_minutes'] for d in days.values()),'mock_dates':mocks,'broken_links':bad,'links_checked':count,'all_prior_records_unchanged':True,'same_day_dependency_order_checked':True})

# 先追加不可变学习事实，再更新相应清单；不存在成绩、星词或用时推断。
session=api.open_session('ielts-20d','11/9登记11/6完成，11/10继续备考')
events=[]
for t in done:
 e=api.record('ielts-20d',session['id'],'studied',t['title'],'用户2026-11-09明确报告11/6安排的任务均完成；该项按自述完成登记。',evidence={'basis':'用户原话：11.6安排的任务均完成，记录为完成；同时明确六份课程笔记已阅读完毕','plan_task_id':t['id'],'plan_version':old['version'],'scheduled_date':'2026-11-06','completion_basis':'user_report','completed_fraction':1,'actual_minutes':None,'mastery_inferred':False})
 events.append(e['id'])
api.record('ielts-20d',session['id'],'self_report','11/7起未完成任务重排','用户表示后续几天被其他事情绊住，要求11/7及之后的任务从明天11/10重排，继续沿用数量清单原则。',evidence={'basis':'2026-11-09本轮用户陈述','resume_date':'2026-11-10'})
assert lib.sha(source)==source_hash,'原计划被并发改动，停止覆盖'
for p in [source,SRC/'每日/2026-11-06.md',ROOT/'goal.json',ROOT/'README.md',ROOT/'MAP.md',BASE/'README.md']:
 name='方案入口.md' if p==BASE/'README.md' else '原计划.json' if p==source else p.name
 (OUT/'历史备份'/name).write_bytes(p.read_bytes())
with lib.lock(ROOT/'.goal.lock'):
 assert lib.sha(source)==source_hash
 for t,eid in zip(old['days'][0]['tasks'],events):t.update(status='completed_user_report',completion_event=eid,reported_on='2026-11-09')
 old['days'][0]['status']='completed_user_report';lib.write(source,old)
 p=SRC/'每日/2026-11-06.md';wr(p,'> 2026-11-09：用户确认本日全部17项完成。以下按自述勾选，未推断掌握程度或实际用时。\n\n'+read(p).replace('- [ ] **','- [x] **'))
 g=lib.read(ROOT/'goal.json');g['details'].update(active_plan=(OUT/'README.md').relative_to(ROOT).as_posix(),active_plan_data=(OUT/'每日任务.json').relative_to(ROOT).as_posix(),current_stage='11/6共17项用户自述完成；11/7起余下任务从11/10重排。',budget_basis='从11/10起余下19天粗估7146分钟；主体日最高440分钟；共享预算不改。');lib.write(ROOT/'goal.json',g)
 wr(ROOT/'README.md','# 雅思学习项目\n\n'+link(OUT/'README.md','当前计划：11/10起')+' · '+link(OUT/'每日/2026-11-10.md','11/10任务')+'\n\n'+link(ROOT/'MATERIALS.md','全部材料')+' · '+link(ROOT/'MAP.md','学习导航')+'\n')
sources=[{'external_path':str(OUT/'每日任务.json'),'sha256':lib.sha(OUT/'每日任务.json'),'location':'11/10—28任务清单与11/6完成抵扣'}]
for target,content in [(BASE/'README.md','# 雅思11月29日备考方案\n\n当前执行：'+link(OUT/'README.md','11/10起任务清单')+'。11/6已完成；余下任务已重排。\n\n'+link(OUT/'每日/2026-11-10.md','11/10任务')+' · '+link(OUT/'重排说明.md','剩余总量')+'\n\n历史：'+link(SRC/'README.md','11/6版')+'。\n'),(ROOT/'MAP.md','# 雅思学习导航\n\n- '+link(OUT/'README.md','当前计划：11/10—28')+'\n- '+link(OUT/'每日/2026-11-10.md','11/10任务清单')+'\n- '+link(SRC/'每日/2026-11-06.md','11/6已完成清单')+'\n- '+link(ROOT/'records','学习事实记录')+'\n- '+link(ROOT/'MATERIALS.md','全部材料')+'\n')]:
 result=api.save_note('ielts-20d',target.relative_to(ROOT).as_posix(),content,lib.sha(target),sources,True);assert result['saved']
api.record('ielts-20d',session['id'],'note','11/10重排已启用',f'剩余{len(retained)}项材料和实质练习原量保留，25份完整笔记11/10—14；19日自选听力打卡；估算7146分钟。完成17项仅依据用户自述，不推断掌握。',evidence={'plan':str(OUT/'每日任务.json'),'verification':str(OUT/'核验/验证结果.json')})
api.checkpoint('ielts-20d',session['id'],0,None,str(OUT/'每日/2026-11-10.md'),'11/6全部17项已按自述完成记录，含六份完整课程笔记；余下任务从11/10重排。',[],'从11/10清单开始；用户反馈后按实际完成登记，不再加造句/方法卡等任务。')
lib.write(OUT/'启用回执.json',{'session':session['id'],'completion_events':events,'verified_prior_record_count':len(before_records),'new_plan':g['details']['active_plan'],'date_registered':'2026-11-09'})
print(json.dumps({'completed':len(events),'retained':len(retained),'minutes':total,'mock_dates':mocks,'first_day':days[10]},ensure_ascii=False,indent=2))
