"""Build PDF and static HTML from one LaTeX manuscript, without publishing.

Uses installed TeX/Pandoc. Deterministic formatting and link checks replace manual
conversion work; no service, account access, or publication is performed.
"""
from pathlib import Path
import hashlib
import html
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'paper'
import tempfile
BUILD=Path(tempfile.mkdtemp(prefix='artist-critic-paper-'))
PANDOC=shutil.which('pandoc')
TEX=shutil.which('pdflatex')
if not PANDOC or not TEX:
    raise SystemExit('Install Pandoc and a TeX distribution with IEEEtran.')
ROMAN=['I','II','III','IV','V','VI','VII','VIII']

def convert(text):
    return subprocess.run([PANDOC,'-f','latex','-t','html5','--mathml'],input=text,text=True,capture_output=True,check=True,cwd=OUT).stdout

for stem in ['paper']:
    for _ in range(2):
        r=subprocess.run([TEX,'-no-shell-escape','-interaction=nonstopmode','-halt-on-error',f'-output-directory={BUILD}',stem+'.tex'],cwd=OUT,capture_output=True,text=True)
        if r.returncode:
            raise RuntimeError(r.stdout[-5000:])
    log=(BUILD/(stem+'.log')).read_text()
    assert not re.search(r'(undefined references|Citation .+ undefined|Reference .+ undefined|Overfull \\hbox)',log),log[-5000:]
    shutil.copy2(BUILD/(stem+'.pdf'),OUT/(stem+'.pdf'))
    source=(OUT/(stem+'.tex')).read_text()
    title=re.search(r'\\title\{(.*?)\}',source).group(1).replace('--','–').replace(chr(92)*2,' ')
    body=source.split(r'\begin{document}',1)[1].split(r'\end{document}',1)[0].replace(r'\maketitle','')
    body=body.replace(r'\begin{figure*}',r'\begin{figure}').replace(r'\end{figure*}',r'\end{figure}')
    body=body.replace(r'\begin{abstract}',r'\section*{Abstract}').replace(r'\end{abstract}','')
    body=body.replace(r'\begin{IEEEkeywords}',r'\paragraph{Index Terms}').replace(r'\end{IEEEkeywords}','')
    refs=[]
    bib=re.search(r'\\begin\{thebibliography\}.*?\n(.*?)\\end\{thebibliography\}',body,re.S)
    if bib:
        refs=re.findall(r'\\bibitem\{([^}]+)\}\s*(.*?)(?=\\bibitem|\Z)',bib.group(1),re.S)
        body=body[:bib.start()]+body[bib.end():]
    bibnums={k:str(i+1) for i,(k,v) in enumerate(refs)}
    body=re.sub(r'\\cite\{([^}]+)\}',lambda m:''.join(r'\href{#ref-'+k+'}{['+bibnums[k]+']}' for k in m.group(1).split(',')),body)
    aux=(BUILD/(stem+'.aux')).read_text()
    labels=dict(re.findall(r'\\newlabel\{([^}]+)\}\{\{([^}]+)\}',aux))
    body=re.sub(r'\\ref\{([^}]+)\}',lambda m:r'\href{#'+m.group(1)+'}{'+labels[m.group(1)]+'}',body)
    page=convert(body)
    # HTML figures and tables retain the PDF's exact numbering.
    figcount=[0]
    def figure(m):
        figcount[0]+=1
        return m.group(0).replace('<figcaption aria-hidden="true">',f'<figcaption>Fig. {figcount[0]}. ')
    page=re.sub(r'<figure>.*?</figure>',figure,page,flags=re.S)
    tablecount=[0]
    def table(m):
        tablecount[0]+=1
        return m.group(0).replace('<caption>',f'<caption>TABLE {ROMAN[tablecount[0]-1]}<br>')
    page=re.sub(r'<table>.*?</table>',table,page,flags=re.S)
    sec=[0];sub=[0]
    def heading(m):
        tag,attrs,text=m.groups()
        if tag=='1':
            if 'unnumbered' not in attrs:
                sec[0]+=1;sub[0]=0;text=ROMAN[sec[0]-1]+'. '+text
            return f'<h2{attrs}>{text}</h2>'
        sub[0]+=1
        return f'<h3{attrs}>{chr(64+sub[0])}. {text}</h3>'
    page=re.sub(r'<h([12])([^>]*)>(.*?)</h[12]>',heading,page)
    eq=[0]
    def equation(m):
        eq[0]+=1
        label=re.search(r'\\label\{([^}]+)\}',m.group(0))
        identity=f' id="{label.group(1)}"' if label else ''
        return f'<span class="equation"{identity}>'+m.group(0)+f'<span class="equation-number">({eq[0]})</span></span>'
    page=re.sub(r'<math display="block".*?</math>',equation,page,flags=re.S)
    if refs:
        page+='<h2 id="references">References</h2><ol class="references">'
        for key,tex in refs:
            page+=f'<li id="ref-{key}">'+convert(tex.strip())+'</li>'
        page+='</ol>'
    page=page.replace('width:93.0%','width:100%')
    # Full figures can be opened without an image viewer script.
    page=re.sub(r'(<img src="([^"]+)"[^>]*>)',lambda m:f'<a class="figure-link" href="{m.group(2)}">{m.group(1)}</a>',page)
    assert 'data-cites=' not in page
    assert 'figure*' not in page
    nav='<a href="index.html">Paper</a><a href="paper.pdf">Paper PDF</a><a href="../data/evidence/results.json">Results</a>'
    document=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="author" content="Jordan Pattee"><meta name="description" content="A research report on human-directed artist–critic agents and the creation of the Round 2 copper-relief collection."><title>{html.escape(title)}</title><link rel="stylesheet" href="paper.css"></head>
<body><nav aria-label="Document navigation">{nav}<a href="../data/index.html">Candidates</a><a href="https://github.com/sharkzilla666/dark-agent-skills/tree/main/research/artist-critic-generative-art">Repository</a></nav><main><article><header><p class="status">December 15, 2026</p><h1>{html.escape(title)}</h1><p class="author">Jordan Pattee</p><p class="credentials">B.S. Electrical Engineering</p><p class="report-type">Independent technical report</p></header>{page}</article></main><footer><a href="{stem}.tex">LaTeX source</a> · <a href="../data/evidence/source-manifest.json">Figure provenance</a> · <a href="../data/evidence/decisions.json">Decision records</a></footer></body></html>'''
    name='index.html'
    (OUT/name).write_text(document)
    print(stem, re.search(r'Output written on[\s\S]*?\((\d+) pages?',r.stdout).group(1),'pages')

class Links(HTMLParser):
    def __init__(self):super().__init__();self.targets=[];self.ids=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.add(a['id'])
        for k in ['src','href']:
            if k in a:self.targets.append(a[k])

for name in ['index.html']:
    p=Links();p.feed((OUT/name).read_text())
    for target in p.targets:
        if target.startswith(('https://','http://','mailto:')):continue
        if target.startswith('#'):
            assert target[1:] in p.ids,(name,target)
        else:assert (OUT/target.split('#')[0]).is_file(),(name,target)

print('Verified local links. Rebuild changes must be reviewed before regenerating the release manifest.')
shutil.rmtree(BUILD)
