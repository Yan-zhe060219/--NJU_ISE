"""逐项核对当前计划，生成按实际分段执行的任务说明；不登记学习完成。"""
import copy
import csv
import difflib
import importlib.util
import io
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import unquote
import fitz

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent
BASE = PLAN.parent
ROOT = BASE.parent.parent
spec = importlib.util.spec_from_file_location('learning_tools', 'D:/Desktop/学习/tools/learning.py')
lib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)
api = lib.Learning(Path('D:/Desktop/学习'))
SOURCE = PLAN/'每日任务.json'
SOURCE_HASH = lib.sha(SOURCE)
RESUME = '--resume-audit' in sys.argv
raw = lib.read(BASE/'修订历史/2026-11-05操作审计前/每日任务.json' if RESUME else SOURCE)
assert raw['version'] == '2026-11-05-replan-v1', '仅接受未审计的11/5版本，避免重复覆盖。'
data = copy.deepcopy(raw)
tasks = {t['id']: t for t in data['all_tasks']}
resources = data['resources']
events_before = {p.name: lib.sha(p) for p in (ROOT/'records').glob('*.json')}
issues = []
def ident(short): return 'ielts-20261129-'+short
def short(k): return k.replace('ielts-20261129-', '')
def link(path, label=None):
    return f'[{label or Path(path).name}](<{Path(path).as_posix()}>)'
def mat(key):
    label = key+'课程笔记' if re.fullmatch(r'(阅读|听力|写作|口语)\d+',key) else Path(resources[key]['path']).name
    return link(resources[key]['path'],label)
def remove_number(s): return re.sub(r'^\d+\.\s*', '', s.strip())
def clean(s):
    s = remove_number(s)
    s = re.sub(r'\[2026-\d\d-\d\d执行页\]\(<[^>]+>\)', '对应的原练习', s)
    s = re.sub(r'(?<!\d)(?:10|11)/\d{1,2}', '前次', s)
    s = re.sub(r'2026-(?:10|11)-\d{2}', '前次练习', s)
    s = s.replace('今天下一项', '后续的').replace('明日', '下一次').replace('昨日', '最近一次')
    return s
allocations = defaultdict(list)
for d in data['days']:
    for i,e in enumerate(d['tasks']): allocations[e['task']].append((d['date'], i, e['minutes']))

# 阅读原课笔记并核对所指定的标题；只取本计划涉及的小节。
course_text = {}
course_heads = {}
for key,r in resources.items():
    if re.fullmatch(r'(阅读|听力|写作|口语)\d+', key):
        s = Path(r['path']).read_text(encoding='utf-8-sig')
        course_text[key] = s
        course_heads[key] = re.findall(r'^##\s+(.+)$', s, re.M)
selected = {}
exercises = {}
initial = {
 '阅读1': ['一、同义替换','二、搜索定位','四、完整示范','五、把方法'],
 '听力1': ['一、基础听不懂','三、填空','四、家庭出游','六、课后训练'],
 '口语2': ['三、频率题','四、没细节','五、喜好与偏好','八、最喜欢'],
}
initial_ex = {
 '阅读1':'从本课已展示的一道填空例题抄出题干，划出用于找句子的词，再圈出用于确认答案的关系；关笔记说出为什么填这个词。不要预看今天尚未做过的新题答案。',
 '听力1':'用已有剑12T5第6题的原答，写出需要的词性和拼写；解释为什么经验要求不能只听到一个年龄数字就定答案。随后把仍需回听的题号交给今天听力复盘块，不在这里另听整段。',
 '口语2':'从频率、喜好、首选三种问法各选一个课内范例，标出“直接回答—具体场景—例外或比较”；然后用自己的情况短答其中一题。',
}
for t in tasks.values():
    if not t['title'].startswith('课程笔记'): continue
    loc = t.get('location','')
    for key in t['resources']:
        heads = course_heads[key]
        if key in initial:
            chosen = [next(h for h in heads if h.startswith(pre)) for pre in initial[key]]
        else:
            segment = re.search(re.escape(key)+r'：([^\n]+)',loc)
            proposed = segment.group(1).split('；') if segment else []
            chosen=[]
            for phrase in proposed:
                if phrase in heads: chosen.append(phrase)
                else:
                    match=difflib.get_close_matches(phrase,heads,n=1,cutoff=.72)
                    assert match,(key,phrase)
                    issues.append({'task':t['id'],'problem':'课程标题与正文不完全一致','fix':match[0]})
                    chosen.append(match[0])
            assert chosen,(key,loc)
        selected[key] = chosen
        if key in initial_ex: exercises[key] = initial_ex[key]
        else:
            # 每课的指定小练习位于该课说明后，保留其具体动作。
            marker = re.search(re.escape(key)+r'，30分钟：',t['steps'])
            assert marker,key
            section=t['steps'][marker.start():]
            match=re.search(r'小练习：(.*?)(?:\s*最后5分钟|\n\d+\.)',section,re.S)
            assert match,key
            exercises[key]=match.group(1).strip()
assert len(selected)==31

# PDF只读定位：扫描书不伪造全文检索结果；有文本层的书给出实际页段。
pdfs={};pdftext={};wr_pages={};reading_pages={}
for key,r in resources.items():
    if re.fullmatch(r'C\d+',key) or key in ['SYN','IDEAS','T2VOC','SENT1','SENT2','SENT3','SENT4','SENT5','SENT6']:
        doc=fitz.open(r['path']);pages=[p.get_text() for p in doc]
        pdfs[key]={'pages':len(doc),'native_text_chars':sum(map(len,pages))}
        pdftext[key]=pages
        if not key.startswith('C'):continue
        candidates=[i+1 for i,s in enumerate(pages[:110]) if 'WRITINGTASK1' in re.sub(r'\s+','',s).upper() and not re.search('sample answer',s,re.I)]
        if len(candidates)>=4:
            wr_pages[key]=dict(zip(range(1,5),candidates[:4]))
            prev=0;rp={}
            for test,wp in wr_pages[key].items():
                hits=[j+1 for j in range(prev,wp-1) if re.search(r'READING\s+PASSAGE\s*[1I]',pages[j],re.I) and re.search(r'You should spend',pages[j],re.I)]
                if hits:rp[test]=hits[0]
                prev=wp
            reading_pages[key]=rp

def pdfref(key,test,kind,question=None):
    base=f'{mat(key)} → Academic → Test {test} → {kind}'
    if key=='C9' and kind=='Writing' and test in [1,2,3]:
        return base+f'，Task1在PDF物理第{ {1:22,2:45,3:68}[test]}页'
    if kind=='Writing' and test in wr_pages.get(key,{}):
        p=wr_pages[key][test];return base+f'，PDF物理第{p}—{p+1}页（Task 1、Task 2各一页）'
    if kind=='Reading' and test in reading_pages.get(key,{}):
        first=reading_pages[key][test];last=wr_pages[key][test]-1
        if question:
            ranges=re.findall(r'Q(\d+)[—–－-](\d+)',question)
            located=[]
            for a,b in ranges:
                hits=[p+1 for p in range(first-1,last) if re.search(r'Questions?'+a+r'[—–－-]'+b+r'(?!\d)',re.sub(r'\s+','',pdftext[key][p]),re.I)]
                if hits:located.extend(hits)
            if len(set(located))>=len(ranges) and ranges:
                nums='、'.join(str(v) for v in sorted(set(located)))
                return base+f'；题目PDF物理第{nums}页，原文在同Test对应Passage（阅读区第{first}—{last}页）；只做{question}。'
        return base+f'，PDF物理第{first}—{last}页'+(f'，只做{question}' if question else '，Q1—40')
    return base+(f'，只做{question}' if question else '')+'。本书为扫描页时按题头翻页，不依赖Ctrl+F。'

def block_source(k):
    dt=allocations[k][-1][0]
    return link((PLAN/'练习填写'/f'{dt}.md').as_posix()+'#'+k,f'{dt}对应产物填写区')+f' → “{tasks[k]["title"]}”'
def prior_sources(keys):
    return '；'.join(block_source(ident(k)) for k in keys)

# 需要自己先想再看范例的写作题：把题面单独列出，避免为了找题先读了论证。
essay_topics={
 '1103-05':('写作5','七、完整案例：网课会取代传统教学吗',
 '练习命题（课程笔记只保留核心命题）：Traditional teaching program will be replaced by online program. Do you agree or disagree? 这是据笔记整理的练习题，不能称为已核实完整原题。'),
 '1105-06':('写作6','三、选课题：先守住题目范围',
 'Some people think the students should take the subjects which are decided by the schools. Others think that students can apply for the subjects they prefer. Discuss the two situations and give your opinion?'),
 '1107-06':('写作7','一、报告类先把两个任务分开',
 'Nowadays it is difficult for university graduates to find a job. What causes the problem? Make some recommendations.'),
 '1109-06':('写作7','九、机械化题：outweigh要求比较结论',
 'Nowadays, more and more jobs and tasks are done by machines which involve hard physical work. Do these positive effects of this trend outweigh the negative effects?'),
 '1111-04':('写作8','二、先检验两个理由是否真的不同',
 'Do you agree or disagree with the following statement? Grades (marks) encourage students to learn.'),
}
for k,(c,h,text) in essay_topics.items():assert h in course_text[c]

# 非重复任务逐项的具体目的、材料和动作。其他类别在下方独立生成，禁止默认落入空泛模板。
special={
 '1028-02':('输入与回译','Ideas物理第16—17页；句型1只查已选句。',[
 '先通读指定两页的教育观点，给每个小标题写一个中文意思；只查会影响理解的词。',
 '挑4—6句新句：读英文→自己说中文意思→遮英文复述→揭开核对；没有旧句就不假装复习。',
 '留下2个搭配，把2句改成自己的事实；按“主张、原因、具体例子、限制”各写一行，最后口述45—60秒。']),
 '1029-02':('补回译与输出','Ideas物理第19—20页，Home-schooling两个小标题；已自述读过，今天不重新算首读。',[
 '先关原文，用中文说出在家教育的一项优点和一项缺点，再打开第19—20页核含义。',
 '选择最多4个新句做“自己释义→遮英文复述→对照修正”；有旧句则加旧句至最多10句，没有就只做4新句，不为凑数扩读。记录实际句数，其中2句改成自己的事实或判断。',
 '把两个观点整理成四行卡并口述45—60秒；保存2个搭配和2句自主改写。']),
 '1028-05':('考试与资源核对','本人已保存的报名通知、外教预约入口、培训老师联系渠道；不需要把账户或证件号写入记录。',[
 '核对Academic、11月29日、考点、笔试场次和口试最终通知；未公布的项目写“待确认”。',
 '由你本人查看10节30分钟外教的可预约时段，以及作文批改需要几天；在记录里写已约课次或待办，不把计划当已预约。',
 '打开今天全部材料试一次：PDF能翻页、音频能播放、文档能打字；记一个技术问题及下一步。']),
 '1028-08':('分析口语范例','口语2：频率、分类、偏好、例外和首选五种路线。',[
 '打开口语2，分别找一个“具体场景、最近一次、分类、一般与例外、有主次列举”的范例，共5个。',
 '每个只划三部分：直接回答、补充细节、连接方式；记录3个自己之前没想到的细节。',
 '关范例，挑一个自己的真实情境口头试一句；今天以分析为主，不要求密集录音。']),
 '1029-07':('建立个人口语事实卡','口语3“十、把本课方法用于每日练习”；以下问题是补充练习，不是官方预测题。',[
 '建四栏study、work、hometown、home。每栏先写3条真实中文事实，再各提炼3—5个英文关键词，不写整段背稿。没有工作就写目前是学生，不编工作经历。',
 'study：What do you study? Why did you choose that subject? What do you enjoy about it? home：What is your home like? Who do you live with? What do you like about it? hometown：Where is your hometown? What is it known for? What do you like about it? work：Do you work? What kind of work do you do? What do you like about it?',
 '从适用栏目选3问，各关稿说20—30秒；录最卡的一问，听回只改一个问题，再重答。家乡与当前住处分开。']),
 '1101-09':('检查前一轮产物','原词汇记录、剑12T5听力结果、剑9T3年龄图和剑11T3 CO₂两篇初稿。',[
 '遮释义抽最近练过的20词，记正确数；汇总已有听力首遍正确数/总题数，不用重做分覆盖原分。',
 '打开年龄图初稿：标出概述，再核两处数据和年份。打开CO₂初稿：标出总体趋势并核比较对象。',
 '每篇各写一条具体问题和下次动作；老师未反馈就写“自查”。没产物的记缺项，不用本块替代整篇独立作文。']),
 '1104-07':('先列双边讨论提纲','学校决定科目／学生自主选科题；题面见下方。',[
 '只看题面，不看写作6完整论证。用中文各解释两方主张，再写自己的总体判断。',
 '学校决定课程写2条不同理由；自主选课也写2条。每条都补“为什么→具体影响→例子”，不能四条都只说提高成绩。',
 '把理由放进引言、双方主体、结尾四栏；核题目没有限定大学生，不擅自缩成大学必选修。保存提纲，暂不写全文。']),
 '1108-06':('先列利弊比较提纲','重体力劳动机械化题；题面见下方。',[
 '先说明积极影响是否大于消极影响，题目范围仅重体力工作。',
 '独立列2条不同支持方向，各补原因、后果和例子；再列1条反方代价及回应。',
 '用一句中文概括每条理由；若两条都只是效率高或成本低，就合并并另找一个作用机制。保存提纲，不抄范文。']),
 '1110-08':('闭卷讲阅读方法','阅读8第七、八节；自己的已做题。',[
 '用5分钟读“七、复习先完成三件事，再做整套战略训练”和“八、用套题统计自己的顺序和时间策略”，列定位/确认、词到解释、排除、借相邻题四点。',
 '关笔记10分钟，每点找一道自己做过的题，写题号和证据；找不到自己的题可用课内例子，但标“范例分析”。',
 '最后5分钟对照，补一个漏步并记录仍不会解释的地方，不据此宣布阅读达标。']),
 '1112-08':('熟悉机考操作','本人报名网站的公开机考样题入口；不用保留模考卷。',[
 '用前5分钟从本人报名网站进入公开机考样题。找不到就停止寻找，用本地PDF＋空白文档练操作，并写“未体验官方界面”。',
 '用15分钟依次试滚动、跳题返回、输入答案、修改答案、作文打字和查看字数；界面不提供的功能写“不支持/未找到”，不假定所有功能都有。',
 '最后5分钟记入口名称、实际完成的动作和一个最不熟的动作，不在这里做整套真题。']),
 '1116-05':('两图概述与比较段','剑9T2电话图（物理45页）＋剑10T3毕业去向图（物理70页）。',[
 '两图各用10分钟：只看图题，圈对象、年份、单位，各写1—2句概述，并列两个主体段各要比较什么。',
 '用20分钟选更难的一图写一个比较主体段，用图上的数据支持，不补成整篇。',
 '最后10分钟逐一对照数值、单位、时态。留下两份概述/分组和一个主体段，不算两篇完整作文。']),
 '1117-05':('一图概述与比较段','剑11Test1 Writing Task1，物理第29页，六地区用水。',[
 '用10分钟列六地区及农业、工业、家庭三类用水；圈各地区最大用途，找共同点和例外。',
 '用10分钟写1—2句概述并把六地区分两组；不是按图片顺序逐个机械报数。',
 '用15分钟选一组写一个有百分比比较的主体段并核数值，只交概述、分组和一段。']),
 '1118-06':('闭卷重写一篇Task2','从网课、选课、就业、机械化、分数五篇自己的初稿中选一篇。',[
 '先根据已有反馈选问题最多的一篇；无反馈则按切题和解释是否完整选。只复制题面到新文档，写两条本次待修问题后关旧稿。',
 '从开始计时算40分钟，独立重写完整Task2；到时保存，不用旧稿补字数。',
 '后20分钟打开旧稿和反馈，核两条问题是否改善，保存对照和至少一处原句→新句→理由。']),
 '1119-05':('三张观点卡整合','自己的教育、工作、技术卡；缺卡分别参考Ideas物理16、49、42页。',[
 '前10分钟找三张卡。缺卡就在指定页各取最多4个相关要点，写主张、原因、例子、限制，明确标“本次新建”。',
 '用10分钟关材料，每张口述45—60秒；卡住再看，并圈出卡点。',
 '用15分钟选最弱主题独立写约100词段落；最后5分钟回原材料核含义，去掉没有来源的统计。']),
 '1119-06':('模考前修补三个动作','自己的拼写错词、两篇Task1概述、人物或地点关键词卡。',[
 '用15分钟从已错过的词挑10个，先用中文提示默写；有词典原音才做听写，不能自己默写却记“听写”。',
 '用15分钟遮旧稿，重说两篇已写Task1的总体特征，再打开题图核查。',
 '用15分钟抽人物或地点卡，准备1分钟后说1—2分钟；只保留两条最易执行的防错提醒，不临时背长稿。']),
 '1122-04':('连续限时写作','剑17Test4 Writing，Task1和Task2；PDF物理93—94页。',[
 '打开题面和两个空白文档，关范文。计时20分钟做Task1；到时保存，立即转Task2。',
 '再计时40分钟做Task2，保留原稿、词数、实际用时和未写完范围。',
 '最后15分钟分别核Task1概述/分组/单位、Task2立场/完整回应/两条不同理由，修改另存。']),
 '1122-07':('核口试和交通','本人最新口试通知、准考证或报名页面；由你本人使用地图。',[
 '用5分钟核最终口试日期、时间、校区地址和到达要求；未公布就记“待确认”，不把旧预约当最终通知。',
 '用10分钟从实际出发地查通勤路线、进校时间和缓冲，再备一条路线。',
 '最后5分钟记非敏感的地址、出发时间和待确认项，不记录证件号码。']),
 '1124-05':('七篇图型回忆与重写','已做的年龄、CO₂、岛屿、三文鱼、能源、咖啡香蕉、语言能力七篇图题。',[
 '前15分钟看七道题的图题，遮原稿，每图写一句总体特征；不会的标星，不靠背旧概述。',
 '选最弱的一图，重新限时20分钟写完整Task1，保存本次稿并标重写，不能替代首稿记录。',
 '最后5分钟核概述、分组和关键数据，留一条改进点。']),
 '1124-07':('收回可用表达','自己的观点卡、词块表和已写句子；不新开主题。',[
 '前5分钟选已经见过、确实想用的10个搭配；记录不够就取实际有的，最多5个也可以，写真实数量。',
 '用15分钟遮例句，每个搭配口头造一个符合自己事实的句子；回原材料核义和搭配，卡住的打星。',
 '最后5分钟把不会用的表达从“考前主动使用”清单移到“待复习”，原记录保留；用会说的简单表达替代。']),
 '1128-04':('考前轻热身','自己已经练熟的音频片段、个人写作检查卡。',[
 '用5分钟只听熟悉音频约2分钟，复述两句；若从未练过Home音频，就选自己确实练过的片段，不开新材料。',
 '用5分钟短答What do you study? 和 What do you like about your home?，每题20—30秒，自然语速即可。',
 '用5分钟看自己的写作检查卡：Task1概述/分组/单位，Task2立场/不同理由/解释例子；余下10分钟收好资料并停止密集纠错。']),
}

# 逐项复盘：前置产物、核心修订动作和数量都明确，不以补写新整篇冒充复盘。
reviews={
 '1104-06':(['1102-05'],'阅读复盘','优先超时、定位失败和判断关系错误的题，最多8题；逐题写原答、书后答案、完整证据句、错因。最后遮答案再解释2题。'),
 '1106-07':(['1103-05'],'作文修订','各用一句中文概括网课作文两个主体段；重复就重写其中一段。核让步后是否真正回应“取代传统教学”，保存原段与改段。'),
 '1108-07':(['1105-06'],'作文修订','分别划出学校选科、学生选科两方的理由、解释和例子；缺一方就补一条因果链，再重写较弱主体段。'),
 '1110-07':(['1107-06'],'作文修订','把就业作文每个原因连到一项措施，写“谁→行动→解决哪个原因”；删除没有对应原因的空泛建议，重写最弱一段。'),
 '1111-05':(['1110-05','1109-05'],'听读复盘','前半块复盘剑17T3阅读最多5题，写完整证据和错因；后半块练剑20T1 Part3最多3条答案句，核稿、关稿跟读3遍、复述并记干扰。'),
 '1112-06':(['1109-06'],'作文修订','把机械化两个支持段各概括一句；检查是否都只在说效率高，重写其中重复的一段，并核利弊比较结论。'),
 '1113-06':(['1111-04','1107-07','1109-07'],'作文与口语复查','前30分钟改分数作文一个问题最多的主体段，核两条理由是否不同；后15分钟各挑人物、地点一题短答，核改题后对象、事件归属和时态。'),
 '1114-05':(['1114-04'],'模考登记','只核剑17T2听力和阅读，各记__/40；保留空题、猜对题、超时、污染和中断。两篇作文只存原稿，列最多3个高影响问题交给后续深复盘。'),
 '1115-04':(['1114-04'],'听读复盘','听力与阅读各40分钟，每科最多5道错题/猜对题。听力选3句核稿、关稿跟读3遍、复述；阅读写完整证据句和错误原因。'),
 '1115-05':(['1114-04'],'作文修订','打开剑17T2两篇原稿，按切题、组织、用词、语法各标一处有原句依据的问题；优先重写Task2最弱主体段，再检查Task1概述。'),
 '1117-06':(['1116-04'],'听力精听','只用剑20T2 Part3、4。挑3道错题/猜对题，每条先听→核原稿→关稿听→跟读3遍→复述，写3组题干表达→原文表达及干扰项。'),
 '1118-07':(['1117-04'],'阅读复盘','剑17T4阅读最多8题，优先超时、定位失败和关系判断；每题保留原答→答案→证据→错因→下一次动作，最后遮答案复做2题。'),
 '1118-08':(['1117-07'],'外教反馈验证','取第7次外教两条有原句的反馈，旧题各重答一次；再答How have learning methods changed? 和 What should schools do to help students?，检查同样的问题是否重现。'),
 '1120-05':(['1120-04'],'模考登记','只核剑18T2听读各__/40及未答、超时、污染，保留两篇作文；把最多3个问题分为听读证据、作文段落两栏。'),
 '1121-04':(['1120-04'],'听读复盘','听力、阅读各40分钟，各最多5道错题/猜对题；Part3选3条答案句核稿、关稿跟读3遍，阅读每题写完整证据和错因。'),
 '1121-05':(['1120-04'],'作文修订','打开剑18T2两篇原稿和实际反馈，优先改一段，再核Task1概述；把最影响理解的两类问题各抄一条自己的原句、修订句和修订理由，不把模型反馈当官方分数。'),
 '1122-05':(['1120-04','1121-04'],'听读迁移','从剑18T2上次记录选最难的6题，遮答案重做并口头解释；听力听原片段、阅读回原文找证据，再核答案。仍不懂的标未知，不靠记答案算通过。'),
 '1123-06':(['1122-04'],'作文修订','核剑17T4两篇原稿实际用时，按老师反馈或自查选最影响理解的一段重写；保留原句、改句和理由，另查Task1概述。'),
 '1124-04':(['1123-04','1123-05'],'听读复盘','听力和阅读各35分钟，材料为剑20T3听力和剑18T1阅读；各选最多5题，找出两类重复错误，每类用2题证据说明。听力至少处理3条关键答案句。'),
 '1125-05':(['1125-04'],'模考登记','只核剑19T2听读各__/40，记录空题、超时、污染，保留两篇作文；列后续最值得修的听力3句、阅读最多5题、写作1段。'),
 '1126-04':(['1125-04'],'听读复盘','听读各35分钟，优先拼写、漏单位、误读限定条件；阅读最多5题写证据，Part3选3条答案句核稿、关稿跟读3遍，其余列待办。'),
 '1126-05':(['1125-04'],'作文修订','按剑19T2实际反馈或自查，重写最弱一段；核Task1总体特征和Task2完整回应，最后只留两条考场检查动作。'),
 '1127-04':(['1126-07','1125-04'],'反馈轻复测','前20分钟按最后外教两条反馈短答What do you like about your home? 和 Why did you choose your subject?；后20分钟看自己最常错的5个作文原句，口头修正，不写新整篇。'),
 '1127-05':(['1125-04','1126-04'],'听读轻复习','听力、阅读各20分钟，各挑5个已处理过的高频错点，遮答案解释依据；听力最多两条原句各跟读3遍，不开新卷。'),
}

def timed(parts,minutes):
    """给保留的具体动作分配明确且守恒的分钟，最后一段包含保存。"""
    if len(parts)==1:return [{'minutes':minutes,'action':parts[0]}]
    weights=[1]*len(parts)
    ns=[minutes//len(parts)]*len(parts)
    for i in range(minutes-sum(ns)):ns[i]+=1
    return [{'minutes':n,'action':s} for n,s in zip(ns,parts)]

def category(t):
    s=t['title'];k=short(t['id'])
    if s.startswith('词汇与间隔'):return '词汇'
    if s.startswith(('日常自选','短句跟读')):return '跟读'
    if s.startswith('睡前复习'):return '回忆记录'
    if s.startswith('课程笔记'):return '课程笔记'
    if s.startswith('Ideas第'):return 'Ideas'
    if s.startswith('专业词汇第'):return '专业词汇'
    if s.startswith('句型第'):return '句型'
    if s.startswith('模考/考前轻复习'):return '轻复习'
    if re.match(r'^外教第\d+次',s):return '外教'
    if k in reviews:return '定向复盘'
    if k in special:return '指定任务'
    if s.startswith(('完整模拟','最后完整模拟')):return '完整模考'
    if '首次练习与局部精听' in s:return '听力首练'
    if re.match(r'^C\d+ 阅读',s):return '阅读首练'
    if '独立Task1' in s or ('Task1' in s and s.startswith('W-')) or k in ['1102-06','1106-06','1110-06','1112-04']:return 'Task1'
    if k in essay_topics:return 'Task2'
    if k in ['1115-07','1121-07']:return '阶段检查'
    if k in ['1126-06','1127-03','1128-03']:return '考试准备'
    if '本次问题直接用下面这些' in t['steps'] or k in ['1115-06','1121-06','1124-06']:return '口语自练'
    raise AssertionError(('未逐项归类',k,s))

def old_core(t):
    return [clean(s) for s in t['steps'].splitlines() if s.strip() and not any(q in s for q in ['与GPT自练时','先打开[2026','没有前次产物','留下原答/原句','本项原有15分钟'])]

def build(k,dt,minutes,prior,day_caps,position):
    t=tasks[k];kind=category(t);s=short(k)
    title=t['title'];loc=t.get('location','');use=t.get('resources',[])[:];source_keys=[];steps=[]
    ownrecord=PLAN/'练习填写'/f'{dt}.md'
    record_anchor='#'+k
    record_link=link(str(ownrecord)+record_anchor,'本日填写页')
    output=t['acceptance']
    blocker='计时到先保存实际停点。没做完的页、题或步骤列出来；它们仍未完成，不能只因排过计划就勾选。'
    if kind=='词汇':
        cap=day_caps[dt];num=re.search(r'编号(\d+[—－–-]\d+)',loc)
        groups=num.group(1) if num else ('1—20' if s=='1028-01' else '自己已标错的最多20组')
        loc=f'{mat("SYN")}：左侧编号{groups}，不是PDF页码；同义表达只在对应语境里成立。'
        if s=='1028-01':loc+=' PDF物理第2页；先复习'+link(BASE/'生词/2026-10-29同义替换不熟词.md','10/29不熟词清单')+'。'
        if position['vocab']>1:cap=0;title='旧词巩固：同义替换'+groups+'（本日第二块，不另加新词）'
        else:title=f'词汇：先复习，再练同义替换{groups}；当天新词上限{cap}个'
        n1=min(15,max(5,minutes//3));n3=min(10,max(3,minutes//5));n2=minutes-n1-n3
        steps=[{'minutes':n1,'action':'打开你正在用的背词软件，做实际到期复习；没有软件就用上次打星词。遮释义说意思，错误的打星，写到期数/实际完成数。'},
               {'minutes':n2,'action':f'打开上述编号，遮右栏逐组说中文义和一个替换，再揭开核对；打星不熟的表达。'+(f'有余时才从今天材料选真正不熟词，总计不超{cap}个；读发音、核当前义项和搭配，加入同一词表。' if cap else '本块不加新词；把时间用于旧词的读音、搭配和短句。')},
               {'minutes':n3,'action':'选5个想主动用的词各说一句（减量日选2个）；再选2组替换放回完整语境，写实际编号、错词和句子。'}]
        output='到期/完成数；实际练过的组号；打星词；2组语境对应；自己的短句；当天实际新增总数。'
        blocker='到期复习占满本块就停止新增，尚未练的组号明确留空；不能把上限当必须凑满的数量。'
    elif kind=='跟读':
        use=[];loc='默认用今天已经打开的听力音频＋书后对应文字稿；今天没有听力，就用最近练过且带稿的同一段。自选新材料最多找2分钟，找不到立刻用旧片段。'
        title=('自选跟读20分钟' if position['shadow']==1 else '第二段跟读：另选30—60秒，不重复第一段')
        steps=[{'minutes':2,'action':'记材料名和实际片段；只截30—60秒、约4—6句，确认手上有对应文字稿。没有可听原音时只能记朗读，不能记听辨。'},
               {'minutes':4,'action':'先不看稿听主旨，再看稿核意思；圈一个不熟表达。'},
               {'minutes':10,'action':'一句一句听、跟读至少3遍，再关稿复述。若今天听力块已做了10分钟跟读，这10分钟改做换句冷读/复述，只计一次跟读时长。'},
               {'minutes':4,'action':'自录20—30秒，回听只改重音、词尾或停顿中的一个；保存原录音、修改点和重录。'}]
        output='材料/实际片段；原录音和重录；一个修改点；是否抵扣听力内已做跟读。'
    elif kind=='回忆记录':
        title='当天收尾：闭卷回忆并记实际完成' if position['lastlog'] else '中途回忆：检验刚练的内容'
        loc='今天的练习填写页。这里只记录实际发生的事。';use=[]
        steps=timed(['关材料，说出今天2个表达和1个防错动作；说不出的才翻记录核对。',
                     '填写实际分钟、产物、原答/词数、停点与未完成原因。最后只写下一项最值得处理的事；其他任务仍保留在剩余清单。'],minutes)
        if not position['lastlog']:steps=timed(['遮住刚练的材料，回忆2个表达和1个方法步骤，不新增题。','打开原材料核对，标记卡住处；本块只作阶段检查，真正日终记录在当天最后。'],minutes)
        output='实际完成范围、产物、卡点和下一步；不填“全部完成”占位。'
    elif kind=='课程笔记':
        steps=[];chosen=[];lo=prior;hi=prior+minutes
        for j,key in enumerate(use):
            a=max(lo,j*30);b=min(hi,(j+1)*30)
            if a>=b:continue
            chosen.append(key);aa=a-j*30;bb=b-j*30;heads=selected[key]
            phases=[(0,3,'打开'+mat(key)+'，用Ctrl+F分别搜索：'+'；'.join('“'+h+'”' for h in heads)+'。只看这些小节。'),
                    (3,20,'读上述小节的方法和其中1个例子；在例子里标“题目问什么→材料给什么→怎样得到答案/结论”。此前已读过的部分从自己保存的停点续读，不重新从头读。'),
                    (20,25,'题面可以保留，遮住方法说明与范例答案，独立做这个小练习：'+exercises[key]),
                    (25,30,'写三行方法卡：什么情况用；先后做哪几步；最容易错在哪。再记实际小节和没看完的部分。')]
            for left,right,action in phases:
                overlap=min(bb,right)-max(aa,left)
                if overlap>0:steps.append({'minutes':overlap,'action':f'{key}：'+action})
        use=chosen;title='课程笔记：'+('、'.join(chosen))+'（只做本页列出的部分）'
        loc='；'.join(key+'：'+ '、'.join('“'+h+'”' for h in selected[key]) for key in chosen)+'。按完整小节标题搜索，不是视频分钟。'
        output='本次实际读到的小节/句子；指定小练习；本课收尾时再交三行方法卡。跨日只做今天列出的阶段。'
        if prior or minutes<t['minutes']:
            blocker='课程被分到不同日期：今天结束写“课名＋小节＋最后一句/当前步骤”。下一页只接剩余阶段；方法卡和小练习按下方步骤出现时才做，不每次重复一整课。'
    elif kind in ['Ideas','专业词汇','句型']:
        rnd=2 if k.endswith('-r2') else 1
        if kind=='Ideas':
            steps=timed([f'打开{mat("IDEAS")}，只读{loc.replace("Ideas","")}。'+('先看小标题，遮正文回忆首轮观点，再打开核遗漏。' if rnd==2 else '从每页首条到末条逐条读，给小标题写简短中文意思；只查影响理解的词。'),
                '本范围每个小标题和观点都过一遍，读不完明确记页和条目。页首承接上页只回看那一句，页末承接下页只补完该句，不扩读整章。',
                '选2个搭配和2条观点：自己释义→遮英文复述→核对；每条改写一句。写一张主张/原因/例子/限制四行卡，不抄整章、不编统计。'],minutes)
            if s=='1030-ideas-r1':steps[0]['action']='前3分钟快速看说明第1页及目录第2—9页；这3分钟包含在第一步里。随后'+steps[0]['action']
            output='本范围实际页/条目；2个搭配；2句改写；四行观点卡。'
        elif kind=='专业词汇':
            steps=timed([f'打开{mat("T2VOC")}，按{loc}从首条到末条逐项过。'+('先遮英文看中文说英文，再揭开核对首轮打星项。' if rnd==2 else '标认识、眼熟、陌生，不逐项抄写整页。'),
                         '选最多5个真正可能用到的词块，说中文义、核发音，再各造一个符合自己事实的短句；不熟词纳入当天同一新增上限，不另加配额。',
                         '记实际最后条目和自己的句子；表内拼写或搭配有疑问打“待核”，不强背。'],minutes)
            output='实际页/最后条目；主动词块及自己的短句；疑问项。'
        else:
            steps=timed([f'按{loc}打开对应句型PDF。每页先看功能分组和全部编号主句型；每页只读1个代表例句/例段，不精读所有长例段。',
                         ('先遮英文，按功能回忆一种说法，再对照同页，查首轮遗漏。' if rnd==2 else '给主句型标用途：引入、比较、反驳、分析、举例或衔接。')+'从本范围挑2个简洁且意思合适的句型，替换主题词，各写一句自己的句子。',
                         '说清2句各在表达什么逻辑，核语法；记实际最后页/编号。读过主句型不等于例段全部读过或背熟。'],minutes)
            output='实际页/主句型编号；2句自主改写及其用途。'
    elif kind=='轻复习':
        use=[];loc='自己已做的观点卡、词块和句型改写，不开新页。'
        steps=[{'minutes':5,'action':'抽2张观点卡，只看标题说主张、原因、例子；说不出才翻原文。'},
               {'minutes':5,'action':'抽5个打星词块，看中文说英文，错的回到复习表。'},
               {'minutes':5,'action':'抽2个已改写句型，用今天话题各说一句。缺旧记录就标缺项，不临时开启整章新输入。'}]
    elif kind=='阅读首练':
        match=re.match(r'^C(\d+) 阅读：T(\d+)',title);assert match,title
        key,test='C'+match[1],int(match[2]);full='完整Reading' in title
        q=title.split('：',1)[1];loc=pdfref(key,test,'Reading',None if full else q);use=[key]
        if full:
            steps=[{'minutes':60,'action':'只看题面，建立Q1—40答案表。三篇连续完成，电脑输入，不查词、不看答案；60分钟到停笔，保存原答和空题。'},
                   {'minutes':15,'action':f'再翻{key}书后同Test Reading答案，逐题核对，记__/40、每篇用时、猜对/未答/超时及是否见过答案；只列5—8道待复盘题，不在这里展开全卷解析。'}]
        else:
            practice=minutes//2;left=minutes-practice
            ranges=re.findall(r'Q(\d+)[—–－-](\d+)',title)
            denominator=sum(int(b)-int(a)+1 for a,b in ranges)
            assert denominator>0,title
            method='每个判断拆成主语、动作、限定/比较关系；一致填题面要求的TRUE/YES，明确矛盾填FALSE/NO，缺必要关系才NOT GIVEN。' if '判断' in title or 'NG' in title else ('先读各段主旨，再核标题是否覆盖整段完整观点；同词只能当候选，不直接定答案。' if '标题' in title else ('用题干最有区分度的信息找段落，核整条信息和段落字母是否可重复。' if '信息包含' in title else '填空先预判词性和单复数，核题面字数；选项填空再核意思，不自行用近义词改原文答案。'))
            steps=[{'minutes':practice,'action':'只做上述题号，先读题面字数/选项规则，独立作答、不查词；保存原答和实际用时。'+method},
                   {'minutes':max(1,left-5),'action':f'翻{key}书后同Test Reading答案，记正确__/{denominator}；先保留原答，再写每道错题/猜对题的“原答｜答案｜原文完整证据｜错因”。'+method},
                   {'minutes':5,'action':'用1分钟说清已划出的2组题干→原文替换；用已做题的3个定位词练2组扫描，每组1分钟；再用1分钟说3句概括，最后1分钟记未处理题和下次一个动作。'}]
        output='原答和用时；正确数/总题数；污染标记；错题证据与原因；指定替换/待复盘清单。'
        if s=='1028-07':
            title='补复盘：剑4T4 Passage2 Q24—27（已有原答4/4）';loc=mat('C4')+'：原文物理94页，题目96页，书后答案160页。'
            steps=timed(['打开已有原答记录（records/64f66ce00c6349b8babeea8c3765c83b.json），不重做为首次；回原文给Q24—27逐题划完整证据。','取2组题干→原文替换，说明词义和语法如何确认答案；用3句概括已练部分，写下仍需确认的一点。'],minutes)
    elif kind=='听力首练':
        mm=re.match(r'^C(\d+)T(\d+)',title);assert mm,title
        key,test='C'+mm[1],int(mm[2]);audio=[r for r in use if re.fullmatch(r'C\d+T\d+L\d+',r)]
        assert audio,(s,use)
        loc=pdfref(key,test,'Listening')+'；题号：'+('1—40' if len(audio)==4 else '、'.join(f'{(int(r[-1])-1)*10+1}—{int(r[-1])*10}' for r in audio))+'。'
        atext=' → '.join(mat(r) for r in audio)
        core=['打开上列题面和空白答案表，关书后答案与文字稿。按顺序播放：'+atext+'。正常速度，首遍不暂停、不回放；漏听留空继续。',
              f'录音结束先保存原答，再翻{key}书后同Test Listening答案，记正确__/{len(audio)*10}和是否听过；拼写、单复数、单位也按答案核。',
              '剩余时间最多选3道错题/猜对题：再听→核书后同Test同Part文字稿→标答案句及转折→关稿再听→跟读3遍→复述。写题干→原文表达及干扰项，时间位置由播放器实际定位。']
        steps=timed(core,minutes)
        # 录音首遍时长不可人为压进均分的小段；此块以音频为准，其余时间用于核答/精听。
        steps=[{'minutes':minutes,'action':'连续执行下列三步；首遍按音频实际长度，余时才核答、精听，不能为了凑时跳播。\n'+ '\n'.join(f'   - {p}' for p in core)}]
        if s=='1028-06':
            title='补复盘：剑12T5 Part1已有原答，处理5道错题';loc=mat('C12')+'：题面物理11—12页；文字稿96—97页；答案117页；音频 '+mat('C12T5L1')
            steps=timed(['打开自己已有原答及5/10记录，圈Q3、6、8、9、10。先回听这些位置，写自己当时听成什么/为什么空白；暂不归因到听辨能力。','最多选3条关键答案句，先听→对96—97页文字稿→关稿听→跟读3遍→复述。核experience拼写；未处理的题号保留，不重新算首遍成绩。'],minutes)
        output='首遍原答（已有的保留）；正确数；实际处理的答案句/干扰；未处理题号；实际播放条件。'
    elif kind=='Task1':
        m=re.search(r'C(\d+)T(\d+)',title);assert m,title
        key,test='C'+m[1],int(m[2]);use=[key];loc=pdfref(key,test,'Writing')+'；只做Task 1。'
        prep=5;write=minutes-20
        concept=old_core(t)[1].split('然后独立')[0] if len(old_core(t))>1 else ''
        concept=re.sub(r'^先用5分钟列提纲：','',concept)
        steps=[{'minutes':5,'action':'只打开图题，关样文。圈对象、时间、单位，列总体特征和分组。'+concept},
               {'minutes':write,'action':'独立电脑写Task1，目标至少150词；到时先保存原稿及词数，未完如实记，不用样文补成独立完成。'},
               {'minutes':15,'action':'另存修订版：核是否概述主要特征；图表核分组、比较、单位和时态，地图核方位与变化，流程核阶段、箭头和关键数值。写两条具体待反馈问题。'}]
        if s=='1029-05':steps[-1]['action']+='初稿保存后，可用这15分钟中的10分钟看'+link(BASE/'写作对照/剑9T3年龄图-写后样文定位.md','年龄图写后样文指针')+'，只对照一条改进，不提前看。'
        output='独立初稿、实际用时与词数；另存的自查/修订；两条针对本题的问题。'
    elif kind=='Task2':
        c,h,topic=essay_topics[s];use=[];loc='下列题面来自'+mat(c)+'的“'+h+'”；先只看题面，关同题论证和范例。'
        steps=[{'minutes':5,'action':'题面：'+topic+'\n圈对象和问法，写自己的判断；列两条不同理由（原因—措施题则分原因和措施），每条接解释/例子。'},
               {'minutes':minutes-20,'action':'独立电脑写Task2，目标至少250词。到时保存原稿、词数、实际用时，不能看原范例补成首稿。'},
               {'minutes':15,'action':'自查是否回应全部问法、立场一致、理由不重复、解释/例子支持观点。另存修订，写两条有具体段落依据的问题；老师未批就标自查或AI练习反馈，非官方评分。'}]
        output='完整独立初稿、用时和词数；提纲；另存修订和两条具体问题。'
    elif kind=='完整模考':
        mm=re.search(r'C(\d+)T(\d+)',title);key,test='C'+mm[1],int(mm[2]);audio=[r for r in use if re.fullmatch(r'C\d+T\d+L\d+',r)];assert len(audio)==4
        loc=pdfref(key,test,'Listening')+'；'+pdfref(key,test,'Reading')+'；'+pdfref(key,test,'Writing')
        core=['开始前只打开文件不预读题：准备Q1—40两张答案表和Task1、Task2两个空白文档；关答案、文字稿和样文，记录污染或中断。',
              '连续做听力，顺序为 '+' → '.join(mat(a) for a in audio)+'；首遍正常速度、不暂停不回放，按音频实际长度及指令结束。',
              '听力结束立即计时阅读60分钟，Q1—40连续完成；再立即写作60分钟（Task1约20＋Task2约40）。科目间不核答案、不查词、不复盘。',
              '余时只保存原答、空题、两篇原稿和实际条件；下一项登记块再对答案。165分钟是预留窗口；音频/技术中断导致超窗就记真实耗时，不假记完整限时通过。']
        steps=[{'minutes':165,'action':'按下面顺序连续完成，不拆成几个短块：\n'+'\n'.join('   - '+v for v in core)}]
        output='听力/阅读原答各40题；Task1、Task2原稿和词数；实际用时、污染/中断记录。'
    elif kind=='外教':
        n=int(re.search(r'外教第(\d+)次',title)[1]);title=f'外教第{n}次：准备15＋真人课30＋整理15分钟（待预约）'
        source=[remove_number(z) for z in t['steps'].splitlines()]
        before=next(z for z in source if z.startswith('课前15分钟'))
        during=next(z for z in source if z.startswith('课堂30分钟'))
        after=next(z for z in source if z.startswith('课后15分钟'))
        loc=link(BASE/'10次外教一对一课程安排.md',f'原第{n}课主题')+'。本次实际建议日期为'+dt+'；原文旧日期只保留作历史来源。'
        steps=[{'minutes':15,'action':clean(before).replace('今天目标：','目标：')+' 只带关键词，不写背诵稿。'},
               {'minutes':30,'action':clean(during)},
               {'minutes':15,'action':clean(after)+' 保存教师原句和自己重答，不只记分数。'}]
        blocker='如果未约上：这60分钟可以做15分钟准备、15分钟自录、15分钟自查、15分钟重答，但只记自练，真人第'+str(n)+'课仍未完成。以后需把同主题自练块等时换为真人课，不增加或虚减原任务量；本计划不保证外教可约。'
        output='实际预约/上课时间；教师两条带原句反馈；自己的重答；下课目标。'
    elif kind=='定向复盘':
        keys,sub,action=reviews[s];source_keys=[ident(v) for v in keys];use=[]
        loc='取这些已保存产物：'+prior_sources(keys)
        title=re.sub(r'^(?:11/\d+|按11/\d+证据)\s*','',title)
        intro='打开上述填写区对应的原答/初稿/录音及实际反馈，保留原版。'
        ending='各部分结束时保存原题号/原句→证据或反馈→修订/重答→原因及未处理范围；老师未给反馈就标自查。'
        if re.search(r'(?:前|后|各)\d+分钟',action):
            steps=[{'minutes':minutes,'action':intro+action+ending+'上面的分项分钟都包含打开、整理和保存，不另加时。'}]
        else:
            steps=[{'minutes':5,'action':intro},{'minutes':minutes-10,'action':action},{'minutes':5,'action':ending}]
        blocker='缺少前置产物时，先回上列任务核实际停点，标“前置未完成”；不要在本块偷偷补一整篇/整卷再算复盘完成。可先整理已存在的一部分，其余仍待补。'
        output=action+'；保留原版和修订对照。'
        if '外教' in sub:blocker+=' 真人课未上时可用自己的最近录音做自查，但不能记教师反馈或消费课次。'
    elif kind=='口语自练':
        qs=re.search(r'本次问题直接用下面这些.*?：(.+?)(?:\n|$)',t['steps'])
        if qs:questions=qs[1].strip()
        elif s=='1124-06':questions='What do you like about your hometown?；Describe a useful object you own.'
        else:raise AssertionError(('缺口语题',s))
        loc='本次题目直接列在下面，属于补充练习，不称最新官方题或预测。'
        methods=[z for z in t['steps'].splitlines() if '先用5分钟打开' in z or '先拿自己的真实' in z]
        method=clean(methods[0]) if methods else '拿自己的人物/地点/物品关键词卡；没有就先写5个真实关键词，不编经历、不写整段稿。'
        use=[]
        feedback_source={'1115-06':'1114-06','1121-06':'1120-06','1124-06':'1123-07'}
        if s in feedback_source:
            source_keys=[ident(feedback_source[s])];loc+=' 先看'+prior_sources([feedback_source[s]])+'中的反馈；未上真人课则用自己的最近录音，标自查。'
        steps=[{'minutes':5,'action':method},
               {'minutes':minutes-10,'action':'练这些题：'+questions+'\n每题先判断问什么和时态，再直接回答＋一个原因/例子。P1每题20—30秒；P3每题40—60秒；Describe题准备1分钟，只写关键词，再说1—2分钟。'},
               {'minutes':5,'action':'只录最卡的一题，听回写一条原句或停顿；只改一个问题再录同题，再换一问检验方法。不为录齐每题超时。'}]
        output='实际题目和关键词；一段原录音与重录；原句/停点和一个修改点。'
    elif kind=='阶段检查':
        use=[];loc='此前自己的词汇记录、听读原答/用时、作文、口语录音，不读旧版删任务规则。'
        steps=timed(['汇总实际已做样本，未做、污染题、重做分单独标明，不给四科凭感觉估分。',
                     '每个问题找一个题号、原句或录音位置作证据；按重复次数和影响选最多2个优先问题。',
                     '在不删原量的前提下，写下一块如何优先处理这两个问题的建议；若需要换日期/减任务，把建议带回聊天重排，不能自己把未完成任务划掉。'],minutes)
        output='两条有题号/原句证据的问题；对应处理建议；缺失样本。'
    elif kind=='考试准备':
        use=[];loc='本人最新报名页面、考试通知及出行安排；不把旧预约时刻当最终通知。'
        steps=timed(['核口试、笔试最终日期时刻、具体校区地址、到达/截止要求；不确定的写待发布或待确认。',
                     '准考证开放时由你本人下载并按通知准备；未开放就登记待办。核证件有效性，不把号码、账号或密码写进学习文件。',
                     '核实际路线、出发时刻、入校缓冲和备用交通；按通知整理证件及允许携带物品，记已核/未核。'],minutes)
        output='非敏感的最终时间、地址、出发安排、物品/准考证核对状态。'
    elif kind=='指定任务':
        newtitle,loc,actions=special[s];title=newtitle;steps=timed(actions,minutes)
        explicit_times={'1110-08':[5,10,5], '1112-08':[5,15,5], '1116-05':[20,20,10],
                        '1117-05':[10,10,15], '1119-05':[10,10,20], '1119-06':[15,15,15],
                        '1122-04':[20,40,15], '1122-07':[5,10,5], '1124-05':[15,20,5],
                        '1124-07':[5,15,5], '1128-04':[5,5,15]}
        if s in explicit_times:steps=[{'minutes':n,'action':a} for n,a in zip(explicit_times[s],actions)]
        if s=='1118-06':steps=[{'minutes':60,'action':actions[0]+' 随后'+actions[1]+' '+actions[2]+'本块按40分钟独立重写＋20分钟对照计时，不额外叠加步骤。'}]
        if s in ['1104-07','1108-06']:
            topic=essay_topics['1105-06' if s=='1104-07' else '1109-06'][2]
            steps[0]['action']='题面：'+topic+'\n'+steps[0]['action']
        if s=='1029-02':output='2个搭配；实际练过的回译句/页码；2句自主改写；四行观点卡和一次关稿口述；不重复登记已读部分。'
    else: raise AssertionError(kind)
    assert steps and sum(z['minutes'] for z in steps)==minutes,(s,kind,steps,minutes)
    # 采用可检查的动作语言，保留完整原要求在机器文件的legacy字段中。
    return {'title':title,'category':kind,'minutes':minutes,'materials':use,'location':loc,
            'steps':steps,'output':output,'if_blocked':blocker,'source_tasks':source_keys,
            'record_path':ownrecord.as_posix(),'record_anchor':record_anchor,
            'remaining_policy':'仅按实际产出记录，计划不是完成证据。'}

def cap_for(dt):
    if dt in ['2026-11-18','2026-11-22','2026-11-25'] or dt>='2026-11-26':return 0
    if dt<='2026-11-07':return 30
    if dt>='2026-11-22':return 20
    return 40

# 快照只复制当前计划文档；原件、记录和缓存不挪动。
backup=BASE/'修订历史/2026-11-05操作审计前'
assert RESUME or not backup.exists(),'已有审计前快照，停止以免覆盖。'
if not RESUME:
    for file in [SOURCE,PLAN/'README.md',PLAN/'输入材料两轮日期表.md',PLAN/'任务映射.csv',PLAN/'验证结果.json',*(PLAN/'每日').glob('*.md')]:
        dest=backup/file.relative_to(PLAN)
        lib.atomic_text(dest,file.read_text(encoding='utf-8-sig'))

session=api.open_session('ielts-20d','11月5日：全任务可执行性审计')
sid=session['id']
sources=[{'external_path':str(backup/'每日任务.json'),'sha256':lib.sha(backup/'每日任务.json'),'location':'307项原任务及314个日期分段，保留原ID、分钟、日期与原验收'}]
def save(path,content):
    result=api.save_note('ielts-20d',path.relative_to(ROOT).as_posix(),content,lib.sha(path) if path.exists() else None,sources,True)
    assert result['saved'],result
    return result

previous=Counter();ledger=[];daily_caps={d['date']:cap_for(d['date']) for d in data['days']}
for day in data['days']:
    dt=day['date'];counts=Counter();logs=[i for i,e in enumerate(day['tasks']) if category(tasks[e['task']])=='回忆记录'];lastlog=logs[-1] if logs else -1
    for i,e in enumerate(day['tasks']):
        k=e['task'];kind=category(tasks[k]);counts[kind]+=1
        position={'vocab':counts['词汇'],'shadow':counts['跟读'],'lastlog':i==lastlog}
        execution=build(k,dt,e['minutes'],previous[k],daily_caps,position)
        e['execution']=execution;previous[k]+=e['minutes']
        ledger.append({'task':k,'date':dt,'minutes':e['minutes'],'category':kind,'specific_location':bool(execution['location']),
                       'steps':len(execution['steps']),'timing_sum':sum(z['minutes'] for z in execution['steps']),
                       'output_defined':bool(execution['output']),'blocked_path_defined':bool(execution['if_blocked']),
                       'course_names':execution['materials'] if kind=='课程笔记' else [],'status':'操作说明审计通过；未代表执行'})

assert len(ledger)==314
assert len(previous)==307
for k,t in tasks.items():
    assert previous[k]+data['credits'].get(k,0)==t['minutes']
    t['legacy_steps']=t['steps']
    t['legacy_location']=t.get('location','')
    t['audit_category']=category(t)
    t['execution_dates']=[d for d,_,_ in allocations[k]]
    parts=[(d['date'],e['execution']) for d in data['days'] for e in d['tasks'] if e['task']==k]
    t['steps']='\n\n'.join(dt+'：'+ex['title']+'\n定位：'+ex['location']+'\n'+'\n'.join(f"{j}. {step['minutes']}分钟：{step['action']}" for j,step in enumerate(ex['steps'],1))+'\n产物：'+ex['output'] for dt,ex in parts)
    t['action_steps']=[dt+'：'+step['action'] for dt,ex in parts for step in ex['steps']]
    t['location']='；'.join(dt+'：'+ex['location'] for dt,ex in parts)
data['version']='2026-11-05-action-audit-v2'
data['audit']={'scope':'307原任务/314执行块/24日页','date':'2026-11-05','source_sha256':SOURCE_HASH,
               'dates_and_minutes_unchanged':True,'no_learning_completion_added':True,
               'daily_new_word_caps':daily_caps,'known_limits':['外教未预约','扫描PDF未全文OCR校验','音频仅核文件，未逐段听辨','执行持续性未验证']}
assert lib.sha(SOURCE)==SOURCE_HASH,'生成期间源计划发生变化，请先合并。'
lib.write(SOURCE,data)

quick='''# 打开当天这一页就能开始

1. 点击当天执行页，按序做第一项；文件名、页码/章节、题号都写在任务里。PDF“物理页”指阅读器跳页框里的页数，不是纸面印刷页。
2. 点击当天“练习填写页”，选择自己习惯的编辑器填写。它是空白表，不是完成证明。作文/录音可以放你自己的位置，在表里记文件路径即可。
3. 每个步骤旁边的分钟相加就是该块总时长。一次只开本块需要的材料；先做题/写初稿，保存后才看答案和样文。
4. 计时到先保存，休息10—15分钟再做下一块。没做完写准确停点，不猜完成、不擅自删任务；需要重排时直接把实际范围告诉助手。

词汇：“到期词”是背词软件今天要求复习的旧词；没有软件就用上次打星词。“词块”是能一起用的一小串词，如 stem from。“题干→原文替换”是记录题目和原文表达同一个意思的两种说法。

“四行观点卡”只写：我主张什么；为什么；一个具体例子；什么情况下不适用。“三行方法卡”只写：何时用；先后步骤；最易错处。各写一句即可，不抄整篇。

编号读法：C9=剑桥雅思第9册，T3=Test 3（第三套），Part/Section=听力第几部分，Passage=阅读第几篇；Task1=小作文，Task2=大作文。P1/P2/P3在口语任务里指口语第一/二/三部分；Q4—7=题号4至7。

“三词定位练习”：只用已经做过的一组题，挑3个有区分度的词（如人名、地点、具体名词），计时在原文找到它们，最多2分钟，标出相关句；这是练找位置，不是找到同词就直接确定答案。

录音以自己原答和重答为准；自查/AI反馈不等于官方评分。外教未上课时可先自练，但真人课仍待完成。
'''
save(PLAN/'先读这个-怎么开始.md',quick)

for day in data['days']:
    dt=day['date'];page=PLAN/'每日'/f'{dt}.md';form=PLAN/'练习填写'/f'{dt}.md'
    assert RESUME or not form.exists(),'不覆盖已经填写的练习页。'
    lines=[f'# {dt}｜按顺序直接做','',f"净学习 **{day['core_minutes']}分钟（{day['core_minutes']//60}小时{day['core_minutes']%60}分钟）**；休息另计。当天合计新增词最多 **{daily_caps[dt]}个**，多块不累加。",'',
           '[完整计划](../README.md) · [第一次用先看这里](../先读这个-怎么开始.md) · '+link(form,'今天的练习填写页'),'',
           '每做45—60分钟休息10—15分钟。课程只做本页写出的课和阶段；本页没有列出的完整旧任务不额外叠加。','',
           '|顺序|现在做什么|净分钟|','|---|---|---:|']
    for i,e in enumerate(day['tasks'],1):lines.append(f"|{i}|{e['execution']['title'].replace('|','／')}|{e['minutes']}|")
    lines += ['']
    forms=[f'# {dt}｜练习填写页','', '**以下全部为空白待填写。生成本页不表示已做、已理解或已掌握。**','',link(page,'回当天任务页'),'',
           '实际开始：____；实际结束：____；净分钟：____；当天实际新增词合计：____。','']
    for i,e in enumerate(day['tasks'],1):
        k=e['task'];ex=e['execution']
        lines += [f"## {i}. {ex['title']}｜{e['minutes']}分钟",'', '**打开并找到：** '+ex['location'],'']
        if ex['materials']:
            lines += ['**本块文件：** '+'；'.join(mat(key) for key in ex['materials']),'']
        for j,z in enumerate(ex['steps'],1):lines += [f"{j}. **{z['minutes']}分钟：** {z['action']}"]
        lines += ['', '**做完留下：** '+ex['output'],'', '**卡住/没做完：** '+ex['if_blocked'],'',
                  '**写在哪里：** '+link(form.as_posix()+'#'+k,f'直接填本日第{i}项')+'。', '',
                  f'<details><summary>原任务编号（仅用于助手衔接）</summary>\n\n`{k}`\n\n</details>','']
        forms += [f'<a id="{k}"></a>',f'## {i}. {ex["title"]}','',
                  '- 实际净分钟：____；实际做到的位置（页/小节/题号/步骤）：____。',
                  '- 原答/独立初稿/原录音及实际条件：____。',
                  '- 核对/反馈依据（没获得就写未获得）：____。',
                  '- 自己的改写/方法卡/观点卡/证据句/修订及理由：____。',
                  '- 未完成范围及下一步：____。','']
    if not form.exists():save(form,'\n'.join(forms)+'\n')
    save(page,'\n'.join(lines)+'\n')

out=io.StringIO(newline='');writer=csv.writer(out)
writer.writerow(['日期','原任务ID','本次任务','类别','分钟','具体位置','按分钟的操作','产物','缺前置/卡住处理'])
for d in data['days']:
    for e in d['tasks']:
        ex=e['execution'];writer.writerow([d['date'],e['task'],ex['title'],ex['category'],e['minutes'],ex['location'],
            '\n'.join(f"{z['minutes']}分钟：{z['action']}" for z in ex['steps']),ex['output'],ex['if_blocked']])
lib.atomic_text(PLAN/'逐项操作清单.csv','\ufeff'+out.getvalue())
lib.write(PLAN/'逐项审计台账.json',{'source_sha256':SOURCE_HASH,'original_tasks':307,'execution_blocks':ledger,'issues':issues})

report=['# 11月5日：全部任务操作审计','',
 '范围：原307项任务、314个实际执行块、24份每日页。不是只检查文件存在，也不是把旧完整任务再贴一遍。',
 '', '## 已修正的执行障碍','',
 '- 多课块只列今天实际分到的课，按“打开/阅读/闭卷小练习/方法卡”分配本次分钟；跨日续读明确阶段，不再贴超过当天分钟的整课说明。',
 '- 所有314块都有材料定位、计时动作、产物、卡住/未完成处理和填写入口；原题号/原验收保留在机器文件。',
 '- 复盘链接本版真实日期下的空白填写区，指明应找哪份原答、初稿或录音；不是让人返回过期执行页。没有原稿不假称复盘完成。',
 '- 题目、资料、时间和保存分开写。选课/就业/机械化/分数题直接列题面，避免找题时先读范例；网课笔记只含核心命题，整理题明确标为补充练习。',
 '- 听读复盘去掉误混入的每日口语提示词；口语题直接放进本块，不要求复制旧日期整日提示词。',
 '- 给每次执行建立空白练习填写页；不预填成绩、不预写完成、不生成用户答案。',
 '- 同日词汇统一新增上限，第二块以旧词巩固为主；听力/跟读重叠分钟只记一次，空出预算用于冷读、换句复述或未处理错题。',
 '- 取消“缺初稿就在复盘块顺便写整篇”的误导；前置缺失必须登记，不能把新练习冒充复盘。',
 '', '## 核对证据与范围','',
 f'已读取31课本计划涉及的小节，核对实际标题和小练习。课程标题修正{len(issues)}处。PDF页数与文本层状态见审计工具/PDF元信息.json；当天剑9T3年龄图及同义替换页已回看图像。',
 '', '可搜索PDF按实际物理页段定位；剑9/18/19/20扫描页未做全量OCR，不能宣称逐页文字校对。剑18在读取部分页面时有PDF结构警告，所抽查页面能渲染，但不等于每页已验收。音频路径已核，未逐段听辨内容。',
 '', '## 时间与完成边界','',
 '任务ID、原分钟、全部分配日期和每天总分钟保持；总剩余10350分钟。三次165分钟模考、10个真人外教块及原两轮材料范围保留。实际读不完必须记停点，不能以计时结束冒充完成范围。',
 '', '本版不提高已学/理解/掌握状态。外教未约、教师批改未确认、扫描页与音频内容限制、每日投入持续性仍需实际验证。',
 '', '[今天执行页](每日/2026-11-05.md) · [从哪里开始](先读这个-怎么开始.md) · [逐项操作CSV](逐项操作清单.csv) · [逐项审计台账](逐项审计台账.json)']
save(PLAN/'全任务操作审计报告.md','\n'.join(report)+'\n')
readme=PLAN/'README.md'
banner='> **2026-11-05全任务操作审计已完成：** '+link(PLAN/'每日/2026-11-05.md','从今天第1项开始')+'；'+link(PLAN/'先读这个-怎么开始.md','第一次用的简短说明')+'；'+link(PLAN/'全任务操作审计报告.md','审计范围与证据')+'。本版日页仅显示当天实际操作，旧日页不再作为执行说明。\n\n'
if banner not in readme.read_text(encoding='utf-8'):save(readme,banner+readme.read_text(encoding='utf-8'))
for p in [BASE/'README.md',ROOT/'MAP.md']:
    nav='> **任务说明已逐项审计：** '+link(PLAN/'README.md','当前入口')+' · '+link(PLAN/'每日/2026-11-05.md','11/5执行页')+'。\n\n'
    if nav not in p.read_text(encoding='utf-8'):save(p,nav+p.read_text(encoding='utf-8'))

# 独立回读验证，而不只检查生成时的内存对象。
checked=lib.read(SOURCE);sumby=Counter();links=0;broken=[]
for d,oldd in zip(checked['days'],raw['days']):
    assert d['date']==oldd['date'] and d['core_minutes']==oldd['core_minutes']
    assert [(e['task'],e['minutes']) for e in d['tasks']]==[(e['task'],e['minutes']) for e in oldd['tasks']]
    for e in d['tasks']:
        assert sum(z['minutes'] for z in e['execution']['steps'])==e['minutes']
        sumby[e['task']]+=e['minutes']
for k,t in tasks.items():assert sumby[k]+raw['credits'].get(k,0)==t['minutes']
for p in [*(PLAN/'每日').glob('*.md'),*(PLAN/'练习填写').glob('*.md'),PLAN/'README.md',PLAN/'全任务操作审计报告.md',PLAN/'先读这个-怎么开始.md']:
    text=p.read_text(encoding='utf-8')
    for a,b in re.findall(r'\]\((?:<([^>]+)>|([^\n)]+))\)',text):
        target=unquote(a or b);filepart,_,anchor=target.partition('#')
        if not filepart or '://' in filepart:continue
        q=Path(filepart);q=q if q.is_absolute() else p.parent/q
        links+=1
        if not q.exists():broken.append((str(p),str(q)))
        elif anchor.startswith('ielts-') and q.suffix=='.md':assert f'id="{anchor}"' in q.read_text(encoding='utf-8')
assert not broken,broken
for k,pars in checked['dependencies'].items():
    for parent,lag in pars:assert date.fromisoformat(allocations[k][0][0])>=date.fromisoformat(allocations[parent][-1][0])+timedelta(days=lag)
counts=Counter(t['audit_category'] for t in tasks.values())
verification={'original_tasks':307,'audited_execution_blocks':len(ledger),'daily_pages':24,'blank_forms':24,
 'minutes':sum(sumby.values()),'all_ids_dates_and_minutes_preserved':True,'every_block_timing_sums':True,
 'course_notes_checked':len(selected),'categories':dict(counts),'local_links_checked':links,'broken_links':broken,
 'no_learning_completion_added':True,'known_limits':checked['audit']['known_limits'],
 'git':'外层Git目录不可访问，未完成Git差异核对，未提交。'}
lib.write(PLAN/'操作审计验证结果.json',verification)
api.record('ielts-20d',sid,'note','307任务全量操作审计完成','已审计307项/314执行块，重写24日执行页及24空白填写页，保留ID、原量、日期与每天分钟；未登记用户学习完成。',evidence={'basis':'逐项类型和具体来源核对；最终文件回读核验','output':str(PLAN/'全任务操作审计报告.md')})
api.checkpoint('ielts-20d',sid,0,None,str(PLAN/'每日/2026-11-05.md'),'当前11/5计划已升级为按实际分段的可执行步骤；全部307项已审计，尚无本轮学习产出报告。',checked['audit']['known_limits'],'打开11/5执行页第一项，按步骤做并在空白填写页留下实际产物。')
print(json.dumps(verification,ensure_ascii=False,indent=2))
