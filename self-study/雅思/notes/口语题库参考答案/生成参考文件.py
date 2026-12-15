"""合并逐题原创答案，生成可编辑Markdown及带目录PDF；不登记学习完成。"""
from pathlib import Path
import re,json,hashlib,html
from collections import Counter
from xml.sax.saxutils import escape
from reportlab.platypus import BaseDocTemplate,PageTemplate,Frame,Paragraph,Spacer,PageBreak,KeepTogether
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
import fitz

HERE=Path(__file__).resolve().parent
SRC=HERE.parent.parent/'materials/口语/26年S2口语完整题库-Robb.pdf'
questions=json.loads((HERE/'原题结构.json').read_text(encoding='utf-8'))
def blocks(part):
 s=(HERE/f'Part{part}答案.txt').read_text(encoding='utf-8')
 result={}
 for block in re.split(r'^@@',s,flags=re.M)[1:]:
  heading,text=block.split('\n',1);bits=heading.split('|',1);number=int(bits[0])
  assert number not in result
  result[number]={'outline':bits[1] if len(bits)>1 else '', 'answers':[a.strip() for a in text.splitlines() if a.strip()]}
 return result
answers={part:blocks(part) for part in [1,2,3]}
assert list(answers[1])==list(range(1,47))
assert list(answers[2])==list(range(1,68))==list(answers[3])
for t in questions['1']:assert len(t['questions'])==len(answers[1][t['number']]['answers'])
for t in questions['2']:assert len(t['questions'])==len(answers[3][t['number']]['answers'])
words=lambda s:len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*",s))
special={19:'本篇广告情境为虚构示例；不代表已核实存在对应的姚明代言广告。',51:'本篇校园运动员及比赛经历为虚构示例，可替换为自己熟悉的运动员。',65:'本篇电影为虚构情境示例，未指向某部真实上映影片。',55:'本篇是希望体验的工作情境，不代表已有职位或已取得工作资格。',33:'法规背景已核对上海市政府公开页面；接触该法规的个人经历为示例。'}
intro=[
 '本文件严格对应用户指定的《26年S2口语完整题库-Robb.pdf》。原书标注2026年5—8月，并附部分旧题及海外题；本文件保留这些分区含义，不把它称为11月现行官方题库。',
 '覆盖：Part 1共46个话题、255道问答；Part 2共67张题卡、67篇完整长答；Part 3共355道追问。合计677份答案。Part 2提示点合并进每篇长答中，未另拆成碎片式回答。',
 '定位：原创“7分目标参考答案”，不是官方范文或评分结果。英文尽量自然、具体，包含解释、细节与适量复杂句；实际口语还要结合流利连贯、词汇、语法和发音表现，单靠背熟文字不能确定分数。',
 '示例背景：主要采用一位在苏州读计算机的大学生口吻，家乡设为南京。姓名、家人、住房、旅行和私人经历均为写作示例，不是已核实的用户事实；请换成自己能自然解释的情况。Part 1的Work分支为另一套职场示例，和Study分支二选一。',
 '记诵抓重点：Part 1先记直接回答和一个具体细节；Part 2每篇配一行中文思路；Part 3注意观点后怎样补理由、例子或条件。可记好用的表达，遇到追问时仍按真实情况回答，无须把每一字都背成固定台词。',
 '长度：Part 1约28—38词，适合作为首轮简答；Part 2约170—190词，按自己的语速练习，允许自然补充细节；Part 3约43—55词，提供一轮有解释的回答，考官追问时可继续展开。这些不是官方字数要求。',
 '格式：每题保留原英文题目、原题编号及来源页码。PDF有可点击目录和书签；Markdown版本可搜索、修改并替换个人细节。重复题和海外题也分别保留答案，避免查找时跳转遗漏。',
]
official='https://ielts.org/cdn/ielts-guides/ielts-speaking-band-descriptors.pdf'
law='https://english.shanghai.gov.cn/en-LocalRules/20240904/3169307f43954478bbbb90bd9a83e434.html'
sha=hashlib.sha256(SRC.read_bytes()).hexdigest()
expressions=[
 ('keep an open mind about ...','对……保持开放态度，尚未作最终决定','P1-01-Q05'),
 ('taken up with ...','时间主要被……占用','P1-01-Q01'),
 ('clear my head','让思绪放松、理清思路','P1-05-Q04'),
 ('put me at ease / feel at ease','使我自在／感觉放松；正文使用feel at ease','P1-03-Q04'),
 ('wind me up','让我烦躁；适用于轻度不满，非正式表达','P1-10-Q04'),
 ('make an evening of it','把一项活动安排成一整晚的社交出行','P1-24-Q04'),
 ('a sense of direction','方向感、做事有所指向','P1-13-Q05'),
 ('work towards the same goal','朝同一个目标努力','P1-34-Q02'),
 ('get carried away','一时兴奋而做过头；正文为got slightly carried away','P2-53'),
 ('take something for granted','把某事视为理所当然','P2-22'),
 ('narrow a problem down','逐步缩小问题范围；正文为narrowing them down','P2-20'),
 ('leave room for ...','为变化、余量或其他选择留空间','P2-35'),
 ('the trade-off is ...','需要付出的代价／取舍是……','P3-14-Q05'),
 ('not necessarily','不一定；适合纠正过度概括','P3-11-Q05'),
 ('That depends on ...','取决于……；后面补明确条件，不停在depends','P3-41-Q05'),
 ('For me, ...','就我个人而言；把个人偏好与普遍判断区分开','P1-02-Q08'),
]
allrows=[]
md=['# Robb口语题库｜7分目标逐题参考答案','', '编写日期：2026-11-12','']
for s in intro:md.extend([s,''])
md.extend([f'评分口径参考：[IELTS官方口语评分描述]({official})。法规背景参考：[上海市政府条例英文页面]({law})。两处来源用于核对标准或背景，答案文本均为本次原创。','',f'原题来源：[{SRC.name}](<{SRC.as_posix()}>)；SHA-256：`{sha}`。','','## 目录',''])
for t in questions['1']:md.append(f'- [P1-{t["number"]:02d} {t["title"]}](#p1-{t["number"]:02d})')
for t in questions['2']:md.append(f'- [P2/P3-{t["number"]:02d} {t["title"]}](#p2-{t["number"]:02d})')
md.extend(['','---','','# Part 1｜255道逐题短答',''])
for t in questions['1']:
 n=t['number'];md+= [f'<a id="p1-{n:02d}"></a>',f'## P1-{n:02d} {t["title"]}','',f'原题第{t["page"]}页。'+('原书海外题区。' if n>=43 else ''),'']
 for q,a in zip(t['questions'],answers[1][n]['answers']):
  key=f'P1-{n:02d}-Q{q["number"]:02d}';label='（Study学生分支）' if n==1 and 2<=q['number']<=8 else '（Work职场分支）' if n==1 and q['number']>=9 else ''
  md += [f'### {key} {q["question"]}{label}','',a,'']
  allrows.append({'id':key,'part':1,'topic':t['title'],'question':q['question'],'source_page':q['page'],'answer':a,'words':words(a)})
md+=['---','','# Part 2与Part 3｜67张题卡与355道追问','']
for t in questions['2']:
 n=t['number'];key=f'P2-{n:02d}';a=answers[2][n];body='\n\n'.join(a['answers'])
 md += [f'<a id="p2-{n:02d}"></a>',f'## {key} {t["title"]}','',f'原题第{t["page"]}页。'+('原书海外题区。' if n>=65 else '原书附列旧题区。' if n>=60 else ''),'','**原题与提示点**','',t['cue_text'].replace(' | ','\n- '),'','**中文思路：** '+a['outline'],'']
 if n in special:md += ['示例说明：'+special[n],'']
 md+=['**参考答案**','',body,'','### Part 3逐题追问','']
 allrows.append({'id':key,'part':2,'topic':t['title'],'question':t['cue_text'],'source_page':t['page'],'outline_zh':a['outline'],'answer':body,'words':words(body)})
 for q,ans in zip(t['questions'],answers[3][n]['answers']):
  qkey=f'P3-{n:02d}-Q{q["number"]:02d}'
  md += [f'#### {qkey} {q["question"]}（原题第{q["page"]}页）','',ans,'']
  allrows.append({'id':qkey,'part':3,'topic':t['title'],'question':q['question'],'source_page':q['page'],'answer':ans,'words':words(ans)})
md.extend(['---','','# 附录：好用表达速查','','这些表达来自答案或是其中表达的原形；按意思选用，不需要每题都加。','','| 表达 | 中文意思 | 对应答案 |','|---|---|---|'])
for en,zh,loc in expressions:md.append(f'| {en} | {zh} | {loc} |')
MD=HERE/'Robb口语题库-7分目标逐题参考答案.md';MD.write_text('\n'.join(md)+'\n',encoding='utf-8')
(HERE/'逐题答案.json').write_text(json.dumps({'source_pdf':str(SRC),'source_sha256':sha,'written_on':'2026-11-12','answers':allrows},ensure_ascii=False,indent=2),encoding='utf-8')

# 嵌入中文字体；英文正文独立用无衬线字体，长篇阅读清晰。
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
pdfmetrics.registerFont(TTFont('CNBold','C:/Windows/Fonts/msyhbd.ttc',subfontIndex=0))
blue=colors.HexColor('#174A67');ink=colors.HexColor('#182A35');grey=colors.HexColor('#5B6972')
styles={
 'cover':ParagraphStyle('cover',fontName='CNBold',fontSize=26,leading=39,textColor=blue,spaceAfter=20),
 'h1':ParagraphStyle('h1',fontName='CNBold',fontSize=20,leading=29,textColor=blue,spaceBefore=8,spaceAfter=18,keepWithNext=True),
 'topic':ParagraphStyle('topic',fontName='CNBold',fontSize=15,leading=22,textColor=blue,spaceBefore=16,spaceAfter=8,keepWithNext=True),
 'cn':ParagraphStyle('cn',fontName='CN',fontSize=10,leading=17,textColor=ink,spaceAfter=9),
 'meta':ParagraphStyle('meta',fontName='CN',fontSize=8.5,leading=13,textColor=grey,spaceAfter=7,keepWithNext=True),
 'q':ParagraphStyle('q',fontName='Helvetica-Bold',fontSize=10.4,leading=15.8,textColor=ink,spaceBefore=10,spaceAfter=5,keepWithNext=True),
 'a':ParagraphStyle('a',fontName='Helvetica',fontSize=10.5,leading=16,textColor=ink,leftIndent=10,spaceAfter=9),
 'cue':ParagraphStyle('cue',fontName='Helvetica',fontSize=10,leading=15,textColor=blue,backColor=colors.HexColor('#F0F5F8'),borderPadding=9,spaceAfter=14,spaceBefore=5),
 'sub':ParagraphStyle('sub',fontName='CNBold',fontSize=11,leading=17,textColor=blue,spaceBefore=12,spaceAfter=7,keepWithNext=True),
 'exprq':ParagraphStyle('exprq',fontName='Helvetica-Bold',fontSize=9.5,leading=13,textColor=ink,spaceBefore=5,spaceAfter=2,keepWithNext=True),
 'exprcn':ParagraphStyle('exprcn',fontName='CN',fontSize=9,leading=13,textColor=ink,spaceAfter=4),
}
class Book(BaseDocTemplate):
 def __init__(self,path):
  super().__init__(str(path),pagesize=A4,leftMargin=48,rightMargin=48,topMargin=48,bottomMargin=45,title='Robb口语题库｜7分目标逐题参考答案',author='本地学习参考资料',allowSplitting=1)
  frame=Frame(self.leftMargin,self.bottomMargin,self.width,self.height,id='normal',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
  self.addPageTemplates(PageTemplate(id='main',frames=frame,onPage=self.decorate))
 def decorate(self,c,doc):
  c.saveState();c.setStrokeColor(colors.HexColor('#D9E3E8'));c.line(48,35,A4[0]-48,35)
  c.setFont('Helvetica',8);c.setFillColor(grey);c.drawString(48,23,'ROBB SPEAKING | ORIGINAL PRACTICE ANSWERS')
  c.drawRightString(A4[0]-48,23,str(doc.page));c.restoreState()
 def afterFlowable(self,f):
  if isinstance(f,Paragraph) and hasattr(f,'anchor_key'):
   name=f.anchor_key;title=f.getPlainText();self.canv.bookmarkPage(name)
   self.canv.addOutlineEntry(title,name,level=0 if f.style.name=='h1' else 1,closed=False)
   self.notify('TOCEntry',(0 if f.style.name=='h1' else 1,title,self.page,name))
def para(s,style='cn'):return Paragraph(escape(s).replace('\n','<br/>'),styles[style])
def heading(s,key,style='topic'):
 p=para(s,style);p.anchor_key=key;return p
flow=[Spacer(1,45),para('Robb口语题库<br/>7分目标逐题参考答案'.replace('<br/>','\n'),'cover'),para('255道Part 1 · 67篇Part 2 · 355道Part 3','cn'),para('完整覆盖指定36页题库｜含原书海外题与重复题｜附原题页码','cn'),Spacer(1,20)]
for text in intro:flow.append(para(text))
flow.extend([para('来源与口径','sub'),Paragraph(f'IELTS speaking band descriptors: <link href="{official}" color="#174A67">official public descriptors</link>',styles['a']),Paragraph(f'P2-33 waste-management background: <link href="{law}" color="#174A67">Shanghai municipal government</link>',styles['a']),para('编写：2026-11-12。答案原创；材料生成不等于已学习或已掌握。','meta'),PageBreak(),para('目录','h1')])
toc=TableOfContents();toc.levelStyles=[ParagraphStyle('toc0',fontName='CNBold',fontSize=11,leading=17,leftIndent=0,firstLineIndent=0,spaceBefore=8),ParagraphStyle('toc1',fontName='CN',fontSize=9,leading=14,leftIndent=12,firstLineIndent=0,spaceBefore=3)];flow.extend([toc,PageBreak(),heading('Part 1｜255道逐题短答','part1','h1')])
for t in questions['1']:
 n=t['number'];flow.extend([heading(f'P1-{n:02d}  {t["title"]}',f'p1-{n:02d}'),para(f'来源第{t["page"]}页'+('｜原书海外题' if n>=43 else ''),'meta')])
 if n==1:flow.append(para('Q2—8为学生分支；Q9—16为职场分支。按自身身份选择，示例不代表同时在校又全职工作。','cn'))
 for q,a in zip(t['questions'],answers[1][n]['answers']):
  flow.extend([para(f'Q{q["number"]}. '+q['question'],'q'),para(a,'a')])
flow.extend([PageBreak(),heading('Part 2与Part 3｜逐题长答与追问','part23','h1')])
for t in questions['2']:
 n=t['number'];a=answers[2][n]
 if n>1:flow.append(PageBreak())
 flow.extend([heading(f'P2-{n:02d}  {t["title"]}',f'p2-{n:02d}'),para(f'来源第{t["page"]}页'+('｜原书海外题' if n>=65 else '｜原书附列旧题' if n>=60 else ''),'meta'),para(t['cue_text'].replace(' | ','\n• '),'cue'),para('中文思路：'+a['outline'],'cn')])
 if n in special:flow.append(para('示例说明：'+special[n],'cn'))
 flow.append(para('参考答案','sub'))
 for text in a['answers']:flow.append(para(text,'a'))
 flow.append(para('Part 3｜逐题追问','sub'))
 for q,ans in zip(t['questions'],answers[3][n]['answers']):
  flow.extend([para(f'Q{q["number"]}. '+q['question'],'q'),para(f'原题第{q["page"]}页','meta'),para(ans,'a')])
flow.extend([PageBreak(),heading('附录｜好用表达速查','phrases','h1'),para('这些表达来自答案或是其中表达的原形。按意思选用，不需要每题都加。')])
for en,zh,loc in expressions:flow.extend([para(en,'exprq'),para(zh+'｜'+loc,'exprcn')])
PDF=HERE/'Robb口语题库-7分目标逐题参考答案.pdf'
Book(PDF).multiBuild(flow,maxPasses=4)

# 核验覆盖、题号、词数、PDF所有页边界、正文尾句与最终题答案。
doc=fitz.open(PDF);text='\n'.join(p.get_text() for p in doc);full=re.sub(r'\s+','',text)
missing=[]
for a in allrows:
 # 英文首句和尾部均应存在；换行空格与弯引号正规化。
 for fragment in [a['answer'].split('\n\n')[0][:65],a['answer'][-65:]]:
  if re.sub(r'\s+','',fragment) not in full:missing.append(a['id']);break
badboxes=[]
for i,p in enumerate(doc):
 for b in p.get_text('blocks'):
  if b[0]<35 or b[2]>p.rect.width-35 or b[1]<20 or b[3]>p.rect.height-15:badboxes.append({'page':i+1,'box':b[:4]})
assert len(allrows)==677 and Counter(a['part'] for a in allrows)=={1:255,2:67,3:355}
assert not missing,missing
assert not badboxes,badboxes
stats={part:{'answers':len(v:=[a for a in allrows if a['part']==part]),'min_words':min(a['words'] for a in v),'max_words':max(a['words'] for a in v),'total_words':sum(a['words'] for a in v)} for part in [1,2,3]}
validation={'source_pages':36,'source_sha256':sha,'answer_count':677,'counts':stats,'pdf_pages':len(doc),'outline_entries':len(doc.get_toc()),'missing_answer_fragments':missing,'out_of_page_text_boxes':badboxes,'generated_not_studied':True,'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest()}
(HERE/'覆盖与排版核验.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),encoding='utf-8')
# 导出代表页与全书缩略图，供视觉复核。
from PIL import Image,ImageDraw
preview=HERE/'排版核验';preview.mkdir(exist_ok=True)
sample=sorted(set([0,1,2,3,5,len(doc)//3,len(doc)//2,len(doc)-2,len(doc)-1]+[x[2]-1 for x in doc.get_toc() if re.match('P2-(01|19|33|55|67) ',x[1])]))
for i in sample:
 pix=doc[i].get_pixmap(matrix=fitz.Matrix(1.1,1.1));pix.save(preview/f'page-{i+1:03d}.png')
for first in range(0,len(doc),30):
 n=min(30,len(doc)-first);sheet=Image.new('RGB',(1200,290*((n+5)//6)),'#e4e8eb');draw=ImageDraw.Draw(sheet)
 for j in range(n):
  pix=doc[first+j].get_pixmap(matrix=fitz.Matrix(.3,.3));im=Image.frombytes('RGB',[pix.width,pix.height],pix.samples);im.thumbnail((194,265));x=j%6*200;y=j//6*290;sheet.paste(im,(x,y+20));draw.text((x+4,y+3),str(first+j+1),fill='black')
 sheet.save(preview/f'contact-{first+1:03d}.png')
print(json.dumps(validation,ensure_ascii=False,indent=2))
