"""11/6数量清单版。只生成计划，不写任何学习完成事件。"""
import json,re,math,csv,hashlib
from pathlib import Path
from collections import Counter
from datetime import date,timedelta
import fitz

ROOT=Path('D:/Desktop/学习/self-study/雅思')
BASE=ROOT/'notes/2026-11-29备考方案'
OUT=BASE/'2026-11-06重排'
OLD=json.loads((BASE/'2026-11-05重排/每日任务.json').read_text(encoding='utf-8-sig'))
T={t['id'].replace('ielts-20261129-',''):t for t in OLD['all_tasks']}
R=OLD['resources']
for f in ['每日','练习记录','口语对练','材料清单']: (OUT/f).mkdir(exist_ok=True)
def write(p,s): p.write_text(s,encoding='utf-8')
def js(p,o):write(p,json.dumps(o,ensure_ascii=False,indent=2)+'\n')
def link(p,label=None):return f'[{label or Path(p).name}](<{Path(p).as_posix()}>)'
def mat(k):return link(R[k]['path'], k+'课程笔记' if re.fullmatch(r'(听力|阅读|写作|口语)\d+',k) else Path(R[k]['path']).name)
def span(a,b):return str(a) if a==b else f'{a}—{b}'
def clean(s):return s.replace('PDF物理第','第').replace('物理第','第').replace('物理','').replace('PDF第','第')
D={i:dict(date=f'2026-11-{i:02d}',tasks=[]) for i in range(6,29)}
def add(day,id,title,category,minutes,detail='',source=None,units=None):
 o=dict(id=id,title=title,category=category,estimated_minutes=minutes,location=detail,source_ids=source or [],status='planned_not_completed')
 if units:o['units']=units
 D[day]['tasks'].append(o);return o

# DOC正文按英文起始条目编号；短语、重复词不同义项保持原次序，不冒充独立词汇数。
rows=json.loads((OUT/'核验/必刷词汇条目.json').read_text(encoding='utf-8'))
assert len(rows)==2630
wordpaths={}
for j,day in enumerate(range(6,27)):
 a=j*len(rows)//21+1;b=(j+1)*len(rows)//21
 p=OUT/'材料清单'/f'必刷词汇-{a:04d}-{b:04d}.md';wordpaths[day]=p
 write(p,f'# 必刷词汇：第{a}—{b}条\n\n来源：{mat("VOC")}。按原顺序编号，含单词、短语和分列义项；认识的勾选，不熟的在该条加★。\n\n'+'\n'.join(f'- [ ] {n}. {re.sub(chr(9)," ",rows[n-1])}' for n in range(a,b+1))+'\n')
 add(day,f'voc-{day}',f'必刷词汇：第{a}—{b}条（{b-a+1}条）','词汇',25,link(p,'本日编号词表'),units={'material':'VOC','first':a,'last':b})
# 原DOC附录也纳入，不把它算作词条。
full=(OUT/'核验/必刷词汇提取.txt').read_text(encoding='utf-8')
appendix=full.split('附：构词法')[1].split('\x13')[0].strip()
write(OUT/'材料清单/必刷词汇-构词法.md','# 必刷词汇：构词法附录\n\n'+appendix+'\n')
add(26,'voc-appendix','必刷词汇：构词法附录','词汇',5,link(OUT/'材料清单/必刷词汇-构词法.md'))
for day in range(6,29):
 if day==6:
  add(day,'star-6','复习10/29不熟词清单：20组、22个词/表达','词汇复习',10,link(BASE/'生词/2026-10-29同义替换不熟词.md'))
 else:
  add(day,f'star-{day}','复习上一天及前三天清单中的★词（全部已标记项）','词汇复习',10,'；'.join(link(OUT/'每日'/f'2026-11-{n:02d}.md',f'11/{n}标记位置') for n in sorted(set([day-1,max(6,day-3)]))))
 if day<=18:
  p=day-4;label='第1—20组，第2页' if day==6 else f'第{p}页（整页）'
  add(day,f'syn-{day}','同义替换：'+label,'词汇',10,mat('SYN'),units={'material':'SYN','first':p,'last':p,'round':1})
 elif day<=22:
  p=day-4;add(day,f'syn-{day}',f'同义替换：总表第{p}页（整页）','词汇',10,mat('SYN'),units={'material':'SYN','first':p,'last':p,'round':1})
 elif day<=26:
  a=2+(day-23)*13//4;b=1+(day-22)*13//4
  add(day,f'syn-{day}',f'同义替换复习：第{span(a,b)}页','词汇',15,mat('SYN'),units={'material':'SYN','first':a,'last':b,'round':2})
 add(day,f'listen20-{day}','自选听力20分钟','听力打卡',20)

# 完整笔记前置六天，输入和练习分栏。
courses=[k for k in R if re.fullmatch(r'(阅读|听力|写作|口语)\d+',k)]
assert len(courses)==31
course_dates={}
for j,k in enumerate(courses):
 day=6+j*6//31;course_dates[k]=day
 add(day,'note-'+k,k+'课程笔记：整份','课程笔记',35,mat(k),units={'material':k,'whole_file':True})

# Ideas/专业词汇/句型两轮均覆盖全文，不含强制造句、回译、方法卡。
sentpages=[(f'SENT{k}',p) for k,n in enumerate([25,18,19,23,23,8],1) for p in range(1,n+1)]
for rnd,days in [(1,list(range(6,17))),(2,list(range(17,27)))]:
 for j,day in enumerate(days):
  for key,start,count,mins in [('IDEAS',10,43,22),('T2VOC',1,25,12)]:
   a=start+j*count//len(days);b=start+(j+1)*count//len(days)-1
   add(day,f'{key}-r{rnd}-{day}',f'{"Ideas" if key=="IDEAS" else "Task2专业词汇"}第{rnd}轮：第{span(a,b)}页','材料阅读',mins,mat(key),units={'material':key,'round':rnd,'first':a,'last':b})
  chunks=sentpages[j*116//len(days):(j+1)*116//len(days)]
  for key in dict.fromkeys(k for k,p in chunks):
   pp=[p for k,p in chunks if k==key]
   add(day,f'{key}-r{rnd}-{day}',f'{Path(R[key]["path"]).stem}第{rnd}轮：第{span(min(pp),max(pp))}页（含例句）','材料阅读',len(pp)*3,mat(key),units={'material':key,'round':rnd,'first':min(pp),'last':max(pp)})
add(6,'ideas-front','Ideas：说明与目录第1—9页','材料阅读',8,mat('IDEAS'),units={'material':'IDEAS','first':1,'last':9,'round':1})
for day,a,b in [(7,1,6),(8,7,11)]:add(day,f't1exp-{day}',f'Task1表达：第{span(a,b)}页','材料阅读',15,mat('T1EXP'))
for day,a,b in [(9,1,4),(10,5,7)]:add(day,f't1sample-{day}',f'Task1样文资料：第{span(a,b)}页','材料阅读',15,link(ROOT/'materials/写作/task 1-sample.pdf'))
for day,a,b in [(6,1,25),(7,26,51)]:add(day,f'ppt-{day}',f'Writing Lecture 1：第{span(a,b)}张','材料阅读',20,link(ROOT/'materials/写作/Writing Lecture 1.pptx'))
for day in range(6,12):
 add(day,f'sp1-{day}',f'Part1核心提分讲义：第{span(2*(day-6)+1,2*(day-5))}页','材料阅读',10,mat('SP1'))
 add(day,f'robb-{day}',f'Robb口语题库：第{span(6*(day-6)+1,6*(day-5))}页（题目阅读）','材料阅读',10,mat('SROBB'))
for day in range(12,27):
 a=1+(day-12)*32//15;b=(day-11)*32//15
 add(day,f'sbook-{day}',f'9—12月口语题库：第{span(a,b)}页（题目阅读）','材料阅读',8,mat('SBOOK'))

# 题页：文本层按题头定位；扫描本使用已渲染核对的页码，不套统一偏移。
pdf={};texts={};wp={};rp={};lp={}
for key in ['C4','C5','C6','C7','C8','C10','C11','C12','C13','C14','C17']:
 doc=fitz.open(R[key]['path']);texts[key]=[p.get_text() for p in doc]
 ss=texts[key];w=[i+1 for i,s in enumerate(ss[:110]) if 'WRITINGTASK1' in re.sub(r'\s+','',s).upper() and 'sample answer' not in s.lower()][:4]
 nums=range(5,9) if key=='C12' else range(1,5)
 wp[key]=dict(zip(nums,w));prev=0
 for test,p in wp[key].items():
  hits=[i+1 for i in range(prev,p-1) if re.search(r'READING\s+PASSAGE\s*[1I]',ss[i],re.I) and re.search('You should spend',ss[i],re.I)]
  assert hits,(key,test)
  r=hits[0];rp[key,test]=(r,p-1)
  part={}
  for sec in range(1,5):
   h=[i+1 for i in range(prev,r-1) if re.search(r'(?:PART|SECTION)'+str(sec)+r'(?:QUESTIONS|Question)',re.sub(r'\s+','',ss[i]),re.I)]
   if h:part[sec]=h[0]
  lp[key,test]=part;prev=p+1
wp['C9']={1:22,2:45,3:68,4:93}
wp['C18']={1:31,2:54};wp['C19']={2:55}
rp['C18',1]=(18,30);rp['C18',2]=(41,53);rp['C19',2]=(42,53)
scan_l={('C19',1,1):(11,11),('C19',1,2):(12,13),('C19',2,0):(35,41),('C18',2,0):(34,40),('C20',1,0):(12,17),('C20',2,0):(34,39),('C20',3,0):(55,60),('C20',4,1):(77,77)}
answerstart={'C4':153,'C5':153,'C6':152,'C7':157,'C8':151,'C10':144,'C11':123,'C13':119,'C14':120,'C17':119,'C18':121,'C19':123,'C20':120}
def ans(k,t,typ):
 if k=='C12':return 117+(t-5)*2+(typ=='R')
 return answerstart[k]+2*(t-1)+(typ=='R')
samples={('C9',1):'154',('C9',2):'156',('C9',3):'158（Band 6样文）',('C9',4):'160',('C10',2):'156',('C10',3):'158',('C10',4):'160',('C11',1):'131',('C11',2):'133',('C11',3):'135',('C17',2):'130—132',('C17',4):'137—138',('C18',2):'132—133',('C19',2):'133—135'}
def audio(k,test,parts=None):
 keys=[q for q in R if re.fullmatch(k+'T'+str(test)+r'L[1-4]',q) and (parts is None or int(q[-1]) in parts)]
 return '；'.join(link(R[q]['path'],f'Part {q[-1]}音频') for q in keys)
def loc_read(k,test,q='Q1—40'):
 a,b=rp[k,test];hits=[]
 ranges=re.findall(r'(?:Q)?(\d+)[—–-](\d+)',q)
 if q!='Q1—40' and k in texts:
  for lo,hi in ranges:
   h=[i+1 for i in range(a-1,b) if re.search('Questions?'+lo+r'[—–-]'+hi+r'(?!\d)',re.sub(r'\s+','',texts[k][i]),re.I)]
   hits.extend(h)
 pages='、'.join(map(str,sorted(set(hits)))) if len(hits)>=len(ranges) and ranges else span(a,b)
 if (k,test,q)==('C10',1,'Q6—13'):pages='12—13'
 if q=='Q1—40':return f'{mat(k)}；题目及原文第{pages}页；答案第{ans(k,test,"R")}页。'
 passage_starts=[]
 if k in texts:
  passage_starts=[i+1 for i in range(a-1,b) if re.search(r'READING\s+PASSAGE\s*[123I]',texts[k][i],re.I) and re.search('You should spend',texts[k][i],re.I)]
 selected=sorted(set(1 if int(lo)<=13 else 2 if int(lo)<=26 else 3 for lo,hi in ranges))
 src='、'.join(span(passage_starts[n-1],(passage_starts[n] if n<len(passage_starts) else b+1)-1) for n in selected) if len(passage_starts)==3 else span(a,b)
 return f'{mat(k)}；题目第{pages}页；对应原文及题组第{src}页；答案第{ans(k,test,"R")}页。'
def loc_listen(k,test,parts):
 if (k,test,0) in scan_l and len(parts)==4:a,b=scan_l[k,test,0]
 elif k in ['C19','C20']:
  rr=[scan_l[k,test,p] for p in parts];a=min(v[0] for v in rr);b=max(v[1] for v in rr)
 else:
  starts=lp[k,test];a=starts[min(parts)];last=max(parts);b=starts[last+1]-1 if last<4 else rp[k,test][0]-1
 return f'{mat(k)}；题目第{span(a,b)}页；答案第{ans(k,test,"L")}页。音频：{audio(k,test,parts)}'
def loc_write(k,test,both=False):
 p=wp[k][test];return f'{mat(k)}；题目第{span(p,p+1) if both else p}页；样文第{samples[k,test]}页。'

schedule={
9:'1028-06 1028-07 1029-06',
10:'1029-05 1030-06',
11:'1030-05 1031-05 1031-06',
12:'1101-05 1101-06 1101-07 1102-05 1102-06',
13:'1103-05 1103-06 1104-05 1104-06 1105-05',
14:'1105-06 1106-05 1106-06 1106-07 1107-05',
15:'1107-06 1108-05 1108-07 1109-05 1109-06',
16:'1110-05 1110-06 1110-07 1111-04 1111-06',
17:'1111-05 1112-04 1112-05 1112-06 1113-04 1113-05 1113-06',
18:'1114-04',19:'1115-04 1115-05 1116-04 1116-05 1116-06',
20:'1117-04 1117-05 1117-06 1118-04 1118-05 1118-06',
21:'1118-07 1119-04',22:'1120-04',
23:'1121-04 1121-05 1122-04 1122-05',
24:'1123-04 1123-05 1123-06',25:'1125-04',
26:'1124-04 1124-05 1126-04 1126-05',
27:'1127-04 1127-05',28:'1128-04'}
scheduled={s:day for day,ss in schedule.items() for s in ss.split()}
readspec={'1028-07':('C4',4,'Q24—27'),'1029-06':('C5',1,'Q4—7'),'1030-06':('C10',1,'Q6—13'),'1101-07':('C10',2,'Q27—31'),'1102-05':('C17',1,'Q1—40'),'1104-05':('C6',1,'Q18—22'),'1106-05':('C10',1,'Q1—5'),'1108-05':('C6',1,'Q1—7、Q14—17'),'1110-05':('C17',3,'Q1—40'),'1111-06':('C7',2,'Q14—17'),'1112-05':('C8',1,'Q14—19'),'1116-06':('C10',3,'Q11—13、Q19—22'),'1117-04':('C17',4,'Q1—40'),'1119-04':('C6',2,'Q6—10、Q32—40'),'1123-05':('C18',1,'Q1—40')}
writespec={'1029-05':('C9',3),'1031-06':('C11',3),'1102-06':('C9',1),'1106-06':('C10',4),'1110-06':('C9',4),'1112-04':('C10',2),'1113-05':('C11',2),'1117-05':('C11',1),'1122-04':('C17',4)}
reviewrefs={'1104-06':['1102-05'],'1106-07':['1103-05'],'1108-07':['1105-06'],'1110-07':['1107-06'],'1111-05':['1110-05','1109-05'],'1112-06':['1109-06'],'1113-06':['1111-04'],'1115-04':['1114-04'],'1115-05':['1114-04'],'1117-06':['1116-04'],'1118-07':['1117-04'],'1121-04':['1120-04'],'1121-05':['1120-04'],'1122-05':['1120-04'],'1123-06':['1122-04'],'1124-04':['1123-04','1123-05'],'1126-04':['1125-04'],'1126-05':['1125-04'],'1127-04':['1126-07','1126-05'],'1127-05':['1125-04'],'1124-05':['1029-05','1031-06','1102-06','1106-06','1110-06','1112-04','1113-05'],'1118-06':['1103-05','1105-06','1107-06','1109-06','1111-04']}
def rec(short):return OUT/'练习记录'/f'{short}.md'
essay={
'1103-05':('写作5','七、完整案例：网课会取代传统教学吗','Traditional teaching program will be replaced by online program. Do you agree or disagree?','网课取代传统教学'),
'1105-06':('写作6','三、选课题：先守住题目范围','Some people think the students should take the subjects which are decided by the schools. Others think that students can apply for the subjects they prefer. Discuss the two situations and give your opinion?','学校选课与自主选课'),
'1107-06':('写作7','一、报告类先把两个任务分开','Nowadays it is difficult for university graduates to find a job. What causes the problem? Make some recommendations.','毕业生求职'),
'1109-06':('写作7','九、机械化题：outweigh要求比较结论','Nowadays, more and more jobs and tasks are done by machines which involve hard physical work. Do these positive effects of this trend outweigh the negative effects?','机械化利弊'),
'1111-04':('写作8','二、先检验两个理由是否真的不同','Do you agree or disagree with the following statement? Grades (marks) encourage students to learn.','成绩鼓励学习')}
objects={}
for short,day in scheduled.items():
 t=T[short];title=t['title'];cat=t['audit_category'];detail='';minutes=30
 if short in readspec:
  k,test,q=readspec[short];ps=sorted(set(1 if int(a)<=13 else 2 if int(a)<=26 else 3 for a,b in re.findall(r'(\d+)[—–-](\d+)',q)));label='完整Reading' if q=='Q1—40' else 'Passage '+ '、'.join(map(str,ps));title=f'{k}阅读：T{test} {label} {q}';detail=loc_read(k,test,q);minutes=60 if q=='Q1—40' else 15
  if short=='1028-07':title='复盘C4 T4 Passage2 Q24—27（已有4/4原答）';detail+=' 原记录：'+link(ROOT/'records/64f66ce00c6349b8babeea8c3765c83b.json');minutes=10;cat='复盘'
 elif cat=='听力首练':
  k,test=re.search(r'(C\d+)T(\d+)',title).groups();test=int(test)
  parts=sorted(int(q[-1]) for q in t['resources'] if re.fullmatch(k+'T'+str(test)+r'L[1-4]',q))
  title=f'{k}听力：T{test} Part '+ '、'.join(map(str,parts))+'；核答与错题复盘';detail=loc_listen(k,test,parts);minutes=45 if len(parts)==4 else 15*len(parts)
  if short=='1028-06':title='复盘C12 T5 Part1：Q3、6、8、9、10';detail=f'{mat("C12")}；题目第11—12页，答案第117页，文字稿第96—97页；音频：{audio("C12",5,[1])}；原记录：'+link(ROOT/'records/b0a397f37747411e973ed09967b5b864.json');cat='复盘';minutes=20
 elif short in writespec:
  k,test=writespec[short];both=short=='1122-04';title=f'{k} T{test}：'+('Task1＋Task2，各1篇' if both else 'Task1，1篇');detail=loc_write(k,test,both);minutes=60 if both else 35
  if short=='1117-05':title='C11 T1 Task1：概述＋1个主体段';minutes=20
 elif short=='1116-05':
  title='C9 T2＋C10 T3 Task1：各1份概述/分组；选1图写1个主体段';detail=loc_write('C9',2)+' '+loc_write('C10',3);minutes=35
 elif short in essay:
  k,section,prompt,label=essay[short];title=f'Task2：{label}，1篇';detail=f'题目：{prompt}\n\n参考论证：{mat(k)}，“{section}”。本地仅有课程示例，不冒充完整官方样文。';minutes=60
  if short=='1103-05':detail+=' 此题面据课程笔记整理。'
 elif cat=='完整模考':
  k,test=re.search(r'(C\d+)T(\d+)',title).groups();test=int(test);title=f'完整模考：{k} T{test}听力40题＋阅读40题＋写作2篇';minutes=165
  detail='听力：'+loc_listen(k,test,[1,2,3,4])+'\n\n阅读：'+loc_read(k,test)+'\n\n写作：'+loc_write(k,test,True)
 elif short in reviewrefs:
  cat='复盘';minutes=30
  labels={'1104-06':'复盘C17 T1阅读错题','1106-07':'修订网课Task2，1篇','1108-07':'修订选课Task2，1篇','1110-07':'修订求职Task2，1个主体段','1111-05':'复盘C17 T3阅读错题＋C20 T1 Part3','1112-06':'修订机械化Task2，1个主体段','1113-06':'修订成绩Task2，1篇','1115-04':'复盘C17 T2听读错题','1115-05':'C17 T2作文反馈＋Task2重写1段','1117-06':'复盘C20 T2 Part3、4错题','1118-07':'复盘C17 T4阅读：最多8道错题','1118-06':'重写5篇课程Task2中反馈最弱的1篇','1121-04':'复盘C18 T2听读错题','1121-05':'修订C18 T2作文，2篇','1122-05':'复做C18 T2听读最难6题','1123-06':'C17 T4作文反馈＋重写1段','1124-04':'复盘C20 T3听力＋C18 T1阅读错题','1124-05':'重写已写Task1中最弱的1篇','1126-04':'复盘C19 T2听读错题','1126-05':'C19 T2作文反馈＋重写1段','1127-04':'回看第10次外教反馈＋最后模考作文反馈','1127-05':'听读轻复习：各5道旧错题'}
  title=labels[short]
  if short in ['1115-04','1121-04','1126-04']:minutes=60
  if short=='1118-06':minutes=50
 elif short=='1128-04':title='轻量热身：熟悉听力2分钟＋P1两题';detail='听力沿用已做C12 T5 Part1：'+audio('C12',5,[1])+'；口语：What do you study? / What is your home like?';minutes=5
 else:raise ValueError(short)
 o=add(day,short,title,cat,minutes,detail,[t['id']]);objects[short]=o

# 每次自练直接给题目和AI反馈目标，不要求另写卡片、回听或重录。
speaking=[(s,t) for s,t in T.items() if t['audit_category']=='口语自练']
sdates=[10,11,12,13,14,15,16,17,19,20,21,23,24,26,27,28]
assert len(speaking)==len(sdates),(len(speaking),len(sdates))
for (short,t),day in zip(speaking,sdates):
 s=t['legacy_steps'];m=re.search(r'本次问题直接用下面这些[^：]*：(.*?)。\n',s,re.S);assert m,short
 questions=m.group(1).strip();ks=[k for k in t['resources'] if re.fullmatch(r'口语\d+',k)]
 section=re.search(r'找“(.*?)”（多节',s)
 material='；'.join(mat(k) for k in ks)+(('：'+section.group(1)) if section else '（已读整份；本次按题目回看）')
 if not ks:material=mat('SP1')+'：第1—12页中的对应问法；无须重读整份'
 p=OUT/'口语对练'/f'{short}.md'
 feedback='是否切题、回答是否连贯、明显语法与用词问题；只有实际听到音频时才反馈发音'
 write(p,f'# 11/{day} 口语对练\n\n讲义/笔记：{material}\n\n练习问题：{questions}\n\nAI反馈：{feedback}。\n\n复制下面内容发给GPT语音对话：\n\n```text\n请当我的雅思口语教练，围绕下面的问题和我对练，一次只问一道，等我答完再继续。不要先给范文。\n问题：{questions}\n每题回答后简短反馈：{feedback}。最多指出2处优先改进，用我的原句举例，不额外布置造句、卡片或录音作业。\n结束时给我一段简短总结：练过哪些问题、最需要改的2点，方便我复制保存。\n```\n')
 title='口语对练：'+('；'.join(questions.split('；')[:1]))+f'等{len(questions.split("；"))}题'
 o=add(day,short,title,'口语对练',20,link(p,'题目、讲义与可复制提示词'),[t['id']]);objects[short]=o;scheduled[short]=day
 # 文本对话无法打开本地链接，问题已完整嵌入；本地笔记只供本人查阅。

# 保留原10次外教额度，不擅自取消或冒充已预约；GPT可作未约到时的替代，不叠加。
tutors=[(s,t) for s,t in T.items() if t['audit_category']=='外教']
themes=['基础问答','事实与经历','解释原因','人物','地点与物品','完整口语模拟','Part3比较与建议','完整口语模拟','换题练习','最后口语反馈']
question_sets=[
 ['What do you study?','Why did you choose your subject?','What is your home like?'],
 ['Where did you grow up?','What did you enjoy doing there as a child?','How has your hometown changed?'],
 ['What qualities should a good doctor have?','Why are these qualities important?','What are the advantages and disadvantages of living in a tall building?'],
 ['Describe a person who is good at learning languages.','Describe a person who runs a successful business.','What can young people learn from successful people?'],
 ['Describe a place you enjoyed visiting.','Describe a useful object you own.','Why do people keep objects they no longer use?'],
 ['What do you usually do in your free time?','Describe a time when you had to change your plans.','Why do some people dislike making plans?'],
 ['How is studying alone different from studying with others?','What can schools do to help students learn better?','Who should help children develop good study habits?'],
 ['Do you enjoy using technology?','Describe a time when an electronic device stopped working.','How has technology changed the way people work?'],
 ['Describe a person you would like to work with.','Describe a city you would like to visit.','How can travelling change a person?'],
 ['What do you like about your hometown?','Describe a place where you like to relax.','Why is it important to balance work and leisure?']]
for (short,t),day,theme in zip(tutors,[11,13,15,17,18,20,22,24,25,26],themes):
 num=tutors.index((short,t))+1
 questions=question_sets[num-1]
 p=OUT/'口语对练'/f'{short}.md'
 write(p,f'# 外教第{num}次：{theme}\n\n30分钟；已有预约按实际课时使用，未约到可用下面的GPT对练替代本次练习，不另加一遍。预约尚未核实，也不列为学习任务。\n\n参考：{mat("SP1")}；{mat("SBOOK")}。\n\n```text\n请作为雅思口语教练，和我进行约30分钟的{theme}练习。一次问一题，先让我答，不先提供范文。\n起始问题：'+ '；'.join(questions)+f'\n随后围绕{theme}追问。结束反馈切题、流利连贯、用词和语法；只有听到音频才评价发音。最后用3行总结已练问题和最需要改的2点。不要布置额外作业。\n```\n')
 o=add(day,short,f'外教第{num}次：{theme}，30分钟','外教',30,link(p,'本次主题与GPT替代提示词'),[t['id']]);objects[short]=o;scheduled[short]=day

# 复盘链接到新计划内的同题记录和题目/答案/音频，不沿用失效的旧日期。
for short,refs in reviewrefs.items():
 o=objects[short];o['depends_on']=refs
 lines=[]
 for ref in refs:
  origin=objects[ref];lines.append('原记录：'+link(rec(ref),origin['title'])+'；题目/答案/样文/音频：'+origin['location'])
 o['location']='\n\n'.join(lines)
 # 只保留一层原材料指针，避免复盘嵌套成长篇。
 if short=='1127-04':o['location']='原反馈位置：'+link(rec('1126-07'),'第10次外教反馈')+'；'+link(rec('1126-05'),'C19 T2作文反馈')+'。'+loc_write('C19',2,True)

# 记录空位只给助手落盘，不把表单填写增加为用户任务。
for short,o in objects.items():
 p=rec(short)
 blank_tail='状态：尚未收到结果；此空位不代表完成。\n\n用户反馈后由助手在此保存原答、作文或口语总结，并按需追加records事件。\n'
 if not p.exists() or (p.read_text(encoding='utf-8').endswith(blank_tail) and len(p.read_text(encoding='utf-8').splitlines())==7):
  write(p,f'# {o["title"]}\n\n计划日期：11/{scheduled[short]}。\n\n'+blank_tail)
 o['record_path']=str(p)

# 旧307项逐项说明去向；删除的是附加操作和行政任务，不伪报原总分钟仍守恒。
mapping=[]
for short,t in T.items():
 if short in objects:status='保留实质任务，改为数量与位置清单';target=f'11/{scheduled[short]} '+objects[short]['title']
 elif t['audit_category']=='课程笔记':status='重组';target='31份整份阅读，11/6—11；不再选读，不附加练习或方法卡'
 elif t['audit_category'] in ['Ideas','专业词汇','句型','词汇','轻复习']:status='重组';target='按全材料页码/词条安排；取消造句、回译、观点卡和强制改写'
 elif t['audit_category']=='跟读':status='自行安排';target='不计强制任务；新增独立每天20分钟自选听力'
 elif t['audit_category']=='回忆记录':status='取消重复工作';target='每日页勾选＋★词；练习结果反馈后助手记录'
 elif short in ['1028-02','1029-02']:status='合并';target='Ideas全文两轮覆盖；保留10/29第19—20页已读事实，不追加回译'
 elif short in ['1028-08','1029-07']:status='合并';target='口语2/3完整笔记＋口语对练；取消分析表和事实卡'
 elif short in ['1104-07','1108-06']:status='合并';target='对应Task2完整作文内包含构思，不另设提纲作业'
 elif short in ['1114-05','1120-05','1125-05']:status='合并';target='模考结果反馈后助手评分记录，不列学习者登记任务'
 elif short in ['1115-06','1118-08']:status='合并';target='后续口语对练的反馈环节，不额外要求重录'
 elif short in ['1119-06','1124-07']:status='合并';target='每日★词及后续写作/口语反馈复习'
 else:status='取消';target='移除资源/考试核对、额外方法复述、观点卡、阶段表单或行政检查'
 mapping.append({'old_id':t['id'],'old_title':t['title'],'disposition':status,'destination':target})
assert len(mapping)==307
js(OUT/'核验/旧任务去向.json',mapping)

order={'课程笔记':0,'材料阅读':1,'词汇':2,'词汇复习':3,'阅读首练':4,'听力首练':4,'Task1':4,'Task2':4,'指定任务':4,'完整模考':4,'定向复盘':5,'复盘':5,'口语对练':6,'外教':7,'听力打卡':8}
for day,d in D.items():
 d['tasks'].sort(key=lambda o:order.get(o['category'],4));d['estimated_minutes']=sum(t['estimated_minutes'] for t in d['tasks'])
 lines=[f'# 11月{day}日任务清单','',f'大致用时：{round(d["estimated_minutes"]/60,1)}小时，不含休息。','', '完成后勾选，不熟词加★。听读结果、作文和AI反馈发给我，由我记录。','']
 last_group=None
 for o in d['tasks']:
  rank=order.get(o['category'],4);group={0:'课程笔记',1:'材料阅读',2:'词汇',3:'词汇',4:'练习',5:'复盘',6:'口语',7:'口语',8:'听力打卡'}[rank]
  if group!=last_group:lines.extend(['','## '+group,'']);last_group=group
  lines.append(f'- [ ] **{o["title"]}**'+('  \n  '+o['location'].replace('\n\n','  \n  ') if o['location'] else ''))
 lines+=['','★词：','', '跟读：自行安排。','',link(OUT/'README.md','返回总计划')]
 write(OUT/'每日'/f'2026-11-{day:02d}.md','\n'.join(lines)+'\n')

data={'version':'2026-11-06-quantity-checklist-v1','goal':'ielts-20d','start':'2026-11-06','exam_date':'2026-11-29','timezone':'Asia/Shanghai','status':'proposed_not_completed','source_plan':str(BASE/'2026-11-05重排/每日任务.json'),'days':list(D.values()),'resources':R,'old_task_dispositions':mapping,'completion_policy':'未报告完成不抵扣；勾选是自述完成，不等于掌握；听读练习结果由助手记录。','budget_note':'按任务数量重新粗估，不沿用旧10350分钟；未承诺学习效果。','historical_facts':['11/5未学习；用户11/6自述已报名','10/28 C12T5P1原答5/10，C4T4P2Q24—27原答4/4，保留为复盘','10/29 Ideas19—20页已读；本轮安排为再读，不作首次完成','10/29不熟词20组22词保留']}
js(OUT/'每日任务.json',data)
coverage=[('31份课程笔记','31份完整阅读','11/6—11'),('同义替换','第2—18页全覆盖；第2—14页再复习；封面不算任务','11/6—26'),('必刷词汇','2630条＋构词法附录；含短语、分列义项，非2630个不同单词','11/6—26'),('Ideas','第1—9页说明/目录1遍；第10—52页2遍（86正文页次）','11/6—26'),('Task2专业词汇','25页×2遍＝50页次','11/6—26'),('6份句型资料','116页×2遍＝232页次，含例句','11/6—26'),('Task1表达/样文资料','11页＋7页完整阅读','11/7—10'),('Writing Lecture 1','51张完整阅读','11/6—7'),('Part1核心提分讲义','12页完整阅读','11/6—11'),('两份口语题库','Robb36页＋9—12月32页题目阅读；对练另列','11/6—26'),('外教额度','10次×30分钟；未约到时可GPT替代，不叠加','11/11—27'),('自选听力','23天×20分钟＝460分钟，只打卡','11/6—28')]
count=Counter(o['category'] for d in D.values() for o in d['tasks'])
report='# 总量与本次调整\n\n'+ '\n'.join(f'- **{a}**：{b}；{c}。' for a,b,c in coverage)+'\n\n实质练习与复盘共'+str(len(objects))+'项（含口语和外教），另有材料阅读、词汇和听力打卡。三套完整模考为11/18 C17T2、11/22 C18T2、11/25 C19T2。\n\n覆盖边界：上述核心学习材料按全文/整份列入；剑雅题库按原计划指定题目使用，并非要求刷完C4—C20全部试卷。课程原视频及音频、截图、转写是31份笔记的来源，按需回查，不再重复当作完整新课程。旧季口语题库作题材补充，不当作现行官方题库。\n\n删除：同义替换造句、强制回译与改写、方法卡、观点卡、三词扫描、口头解释定位技巧、睡前表单、资源核对、报名与交通核对。合并：作文构思、模考计分登记、口语反馈。保留：原题范围、完整作文与修订、听读复盘、三套模考、10次外教额度。\n\n旧307项已逐项列出去向：'+link(OUT/'核验/旧任务去向.json')+'。旧分钟不再作为任务量，不能一边删掉加戏一边声称10350分钟原封不动。\n\n记录：清单勾选＋★词；听读结果由助手写入对应练习记录；作文保留原稿与AI反馈；口语可保存GPT结束总结。每天自选听力只勾选，不填记录表。\n\n用时是规划估计，按完整笔记每份35分钟、必刷词汇每日25分钟、句型每页3分钟等重新粗估；不是限时指令，也不是吸收/提分保证。原材料中的疑似错字仍按原文保留，不把材料表述自动视为正确。\n\n核验方法：本地PDF文本题头定位；C9/18/19/20扫描页已逐张查看有关页码；C19插入广告页，未使用统一偏移。Git状态因上级仓库路径访问失败无法读取；保留旧版文件，未提交。\n'
write(OUT/'总量与调整.md',report)
counts={'reading_new_questions_excluding_mocks':sum(sum(int(b)-int(a)+1 for a,b in re.findall(r'(\d+)[—–-](\d+)',q)) for s,(k,t,q) in readspec.items() if s!='1028-07'),'listening_new_questions_excluding_mocks':sum(10*len([k for k in T[s]['resources'] if re.fullmatch(r'C\d+T\d+L[1-4]',k)]) for s in scheduled if s in T and T[s]['audit_category']=='听力首练' and s!='1028-06'),'mock_sets':3,'first_draft_full_essays_including_mocks':20,'task1_partial_graphs':3,'full_rewrites':2,'speaking_self_practice_sessions':16,'tutor_sessions':10}
assert counts['reading_new_questions_excluding_mocks']==229
assert counts['listening_new_questions_excluding_mocks']==290
write(OUT/'总量与调整.md',(OUT/'总量与调整.md').read_text(encoding='utf-8')+'\n实质题量（复做不重复算新题）：\n\n- 阅读：分项229题＋3套模考120题＝349道新题；另保留10/28已有4题的复盘。\n- 真题听力：分项290题＋3套模考120题＝410道新题；另保留10/28已有10题的复盘。每天20分钟自选听力单独计算。\n- 写作：20篇完整初稿（含3套模考6篇及C17T4两篇）；另有3张图的局部练习、2篇整篇重写，以及逐项安排的反馈修订。\n- 口语：16次指定题对练＋10次30分钟外教额度；未约到的外教可按同次提示词用GPT替代，不算已消耗外教课。\n')
js(OUT/'核验/实质题量.json',counts)
summary=['# 11月6日起备考清单','', '当前执行版：11/6—11/28，11/29考试。11/5没有完成任务，不计完成。','', '只列材料、数量、题目/答案/样文位置；不再附加造句、回译、方法卡和资源核对。','',link(OUT/'每日/2026-11-06.md','今天11/6做什么')+' ｜ '+link(OUT/'总量与调整.md','总量、覆盖范围与调整'),'','前6天读完31份完整笔记；11/9起逐步加入练习，11/12起以练习和复盘为主。跟读自行安排；每天另有20分钟自选听力。','','| 日期 | 主要安排 | 粗估净用时 |','|---|---|---|']
for day,d in D.items():
 focus=[o['title'] for o in d['tasks'] if o['category']=='课程笔记' or o['id'] in objects]
 summary.append('| '+link(OUT/'每日'/f'2026-11-{day:02d}.md',f'11/{day}')+' | '+'；'.join(focus)+f' | {round(d["estimated_minutes"]/60,1)}小时 |')
summary+=['','记录只需勾选和★词。练习结果发给我，我会保存到本版“练习记录”及学习事实记录；空白记录页不表示已经做过。','', 'AI作文反馈可直接保存到同题记录。样文含不同分数的考生作文，不默认等于高分范文。']
write(OUT/'README.md','\n'.join(summary)+'\n')

# 结构验证：日期、材料页次、题量范围、先练后复盘、全旧任务去向、所有本地链接。
alltasks=[o for d in D.values() for o in d['tasks']]
assert len({o['id'] for o in alltasks})==len(alltasks)
for key,n in [('IDEAS',43),('T2VOC',25)]+[(f'SENT{i}',n) for i,n in enumerate([25,18,19,23,23,8],1)]:
 for rnd in [1,2]:
  seen=[p for o in alltasks if (u:=o.get('units',{})).get('material')==key and u.get('round')==rnd for p in range(u['first'],u['last']+1)]
  expect=list(range(1,n+1)) if key!='IDEAS' else list(range(1,53)) if rnd==1 else list(range(10,53))
  assert sorted(seen)==expect,(key,rnd)
assert sum(o['units']['last']-o['units']['first']+1 for o in alltasks if o.get('units',{}).get('material')=='VOC')==2630
for short,refs in reviewrefs.items():
 for ref in refs:assert scheduled[ref]<=scheduled[short],(short,ref)
for key,day in course_dates.items():assert day<=11
broken=[];links=0
for p in OUT.rglob('*.md'):
 for path in re.findall(r'\]\(<([^>]+)>\)',p.read_text(encoding='utf-8')):
  links+=1
  if not Path(path.split('#')[0]).exists():broken.append({'file':str(p),'path':path})
assert not broken,broken
result={'old_tasks_accounted_for':len(mapping),'new_checkboxes':len(alltasks),'practice_review_speaking_tutor_items':len(objects),'course_notes_whole':len(course_dates),'daily_listening_days':23,'days':23,'local_links_checked':links,'broken_links':broken,'estimated_total_minutes':sum(d['estimated_minutes'] for d in D.values()),'peak_minutes':max(d['estimated_minutes'] for d in D.values()),'categories':dict(count),'daily_minutes':{d['date']:d['estimated_minutes'] for d in D.values()},'no_completion_written':True}
js(OUT/'核验/验证结果.json',result)
print(json.dumps(result,ensure_ascii=False,indent=2))
