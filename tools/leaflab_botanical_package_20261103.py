"""Targeted OOXML custody repair after public Artifact Tool authoring.

Keep the actual expert master/layouts, accepted proof compositions and chart
workbooks. Only declared authored refinements enter those eight proof pages.
New scientific slides remain the Artifact Tool-authored native objects.
"""
from copy import deepcopy
from hashlib import sha256
import json
import posixpath
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','rel':'http://schemas.openxmlformats.org/package/2006/relationships','ct':'http://schemas.openxmlformats.org/package/2006/content-types','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
BUILD=ROOT/'.botanical-editorial-20261103.aVKg0c'
PACK=Path('/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx')
PROOF=PACK/'LeafLab_8_Editable_Proof_Slides.pptx'
SOURCE_SHA='d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2'
PROOF_SHA='4c3002064d0003b6f412108515920c0b0ec7c2f15ecda9e935a68d8ba37a6268'
PROOF_PAGES=[1,5,8,18,23,25,28,30]
LAYOUTS=[1,2,3,4,4,5,5,5,6,6,5,6,6,6,4,6,6,7,8,8,8,5,9,8,10,10,11,11,8,12,8,13]

def resolve_target(owner,target):
    return posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(posixpath.dirname(owner),target))

def is_protected(name):
    return name.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/','ppt/embeddings/'))

def is_slide_content(name):
    # A proof may store chart parts below ppt/slides/charts. Those are chart
    # dependencies, not slide pages, and must remain in expert custody.
    return re.fullmatch(r'ppt/(?:slides|notesSlides)/(?:_rels/)?[^/]+\.xml(?:\.rels)?',name) is not None

def body_digest(xml):
    root=E.fromstring(xml)
    bodies=root.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=NS)
    assert len(bodies)==1
    return sha256(E.tostring(bodies[0],method='c14n')).hexdigest()

def load(path):
    with ZipFile(path) as z:return {n:z.read(n) for n in z.namelist()}

def xml(data):return E.fromstring(data)
def dump(root):return E.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
def relpath(owner):return posixpath.join(posixpath.dirname(owner),'_rels',posixpath.basename(owner)+'.rels')
def relationship_root():return E.Element('{'+NS['rel']+'}Relationships',nsmap={None:NS['rel']})
def addrel(root,rid,kind,target):return E.SubElement(root,'{'+NS['rel']+'}Relationship',Id=rid,Type=NS['r']+'/'+kind,Target=target)

def ordered_parts(parts):
    p=xml(parts['ppt/presentation.xml']);rels=xml(parts['ppt/_rels/presentation.xml.rels'])
    targets={r.get('Id'):resolve_target('ppt/presentation.xml',r.get('Target')) for r in rels}
    return [targets[s.get('{'+NS['r']+'}id')] for s in p.find('p:sldIdLst',NS)]

def related(parts,owner,kind):
    rows=xml(parts[relpath(owner)])
    hits=[resolve_target(owner,r.get('Target')) for r in rows if r.get('Type').endswith('/'+kind)]
    assert len(hits)==1,(owner,kind,hits)
    return hits[0]

def named(root,name):
    hits=root.xpath('.//*[p:nvSpPr/p:cNvPr[@name=$n] or p:nvPicPr/p:cNvPr[@name=$n] or p:nvGraphicFramePr/p:cNvPr[@name=$n]]',namespaces=NS,n=name)
    assert len(hits)==1,(name,len(hits))
    return hits[0]

def named_chart_series(root,name):
    hits=root.xpath('.//c:scatterChart/c:ser[c:tx/c:v=$n]',namespaces=NS,n=name)
    assert len(hits)==1,(name,len(hits))
    return hits[0]

def copy_field(dest,src,query):
    old=dest.find(query,NS);new=src.find(query,NS)
    assert old is not None and new is not None,query
    old.getparent().replace(old,deepcopy(new))

def refinements(page,original,authored):
    out=xml(original);edited=xml(authored)
    if page==5:
        for name in ['Window '+str(i) for i in range(1,10)]+['Detail 1 source window']:
            copy_field(named(out,name),named(edited,name),'p:spPr/a:ln')
        caption=edited.xpath('.//p:sp[p:nvSpPr/p:cNvPr[@name="window-example-caption"]]',namespaces=NS)
        if caption:out.find('p:cSld/p:spTree',NS).append(deepcopy(caption[0]))
    if page==18:
        for field in ['p:txBody','p:spPr/a:xfrm']:copy_field(named(out,'conditions'),named(edited,'conditions'),field)
    if page==30:
        for name in ['note','models','weights','changed-label','Changed view','Changed-view-frame']:
            copy_field(named(out,name),named(edited,name),'p:spPr/a:xfrm')
            if name=='note':copy_field(named(out,name),named(edited,name),'p:txBody')
    return dump(out)

def main(stage):
    assert stage in ['first10','full32','full32-r2','full32-r2-final']
    assert sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA
    assert sha256(PROOF.read_bytes()).hexdigest()==PROOF_SHA
    current,proof,authored=load(SOURCE),load(PROOF),load(BUILD/(stage+'.artifact.pptx'))
    current_slides,proof_slides,authored_slides=map(ordered_parts,[current,proof,authored])
    count=10 if stage=='first10' else 32
    assert len(authored_slides)==count
    out={n:b for n,b in proof.items() if not is_slide_content(n)}
    cts={}
    def content_type(parts,name):
        tree=xml(parts['[Content_Types].xml'])
        for e in tree:
            if e.tag.endswith('Override') and e.get('PartName')=='/'+name:return e.get('ContentType')
        ext=name.rsplit('.',1)[-1]
        for e in tree:
            if e.tag.endswith('Default') and e.get('Extension')==ext:return e.get('ContentType')
        raise AssertionError('No content type '+name)
    copied={}
    def dependency(parts,name,prefix):
        key=(prefix,name)
        if key in copied:return copied[key]
        new=posixpath.join(posixpath.dirname(name),prefix+'_'+posixpath.basename(name));copied[key]=new
        assert new not in out
        out[new]=parts[name];cts[new]=content_type(parts,name)
        rp=relpath(name)
        if rp in parts:
            rr=xml(parts[rp])
            for r in rr:
                if r.get('TargetMode')=='External':continue
                target=dependency(parts,resolve_target(name,r.get('Target')),prefix)
                r.set('Target',posixpath.relpath(target,posixpath.dirname(new)))
            out[relpath(new)]=dump(rr)
        return new
    notes=[]
    for i in range(count):
        page=i+1;dest=f'ppt/slides/slide{page}.xml';a=authored_slides[i]
        if page in PROOF_PAGES:
            p=proof_slides[PROOF_PAGES.index(page)]
            out[dest]=refinements(page,proof[p],authored[a])
            rels=xml(proof[relpath(p)])
            oldowner=p
            for r in list(rels):
                if r.get('Type').endswith('/notesSlide'):rels.remove(r)
                elif r.get('TargetMode')!='External':r.set('Target',posixpath.relpath(resolve_target(p,r.get('Target')),posixpath.dirname(dest)))
        else:
            out[dest]=authored[a];rels=xml(authored[relpath(a)])
            for r in list(rels):
                kind=r.get('Type').rsplit('/',1)[-1]
                if kind=='notesSlide':rels.remove(r);continue
                if kind=='slideLayout':target=f'ppt/slideLayouts/leaflabLayout{LAYOUTS[i]:02}.xml'
                elif r.get('TargetMode')=='External':continue
                else:target=dependency(authored,resolve_target(a,r.get('Target')),'auth')
                r.set('Target',posixpath.relpath(target,posixpath.dirname(dest)))
        nsource=related(current,current_slides[i],'notesSlide');ndest=f'ppt/notesSlides/notesSlide{page}.xml'
        out[ndest]=current[nsource]
        nr=xml(current[relpath(nsource)])
        for r in nr:
            if r.get('Type').endswith('/slide'):target=dest
            else:target=dependency(current,resolve_target(nsource,r.get('Target')),'notesrc')
            r.set('Target',posixpath.relpath(target,posixpath.dirname(ndest)))
        out[relpath(ndest)]=dump(nr)
        addrel(rels,'rIdBotanicalNotes','notesSlide','../notesSlides/'+posixpath.basename(ndest))
        out[relpath(dest)]=dump(rels)
        cts[dest]='application/vnd.openxmlformats-officedocument.presentationml.slide+xml'
        cts[ndest]='application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml'
        notes.append({'page':page,'before':body_digest(current[nsource]),'after':body_digest(out[ndest]),'completePartBytesIdentical':out[ndest]==current[nsource]})
    # The original charts retain every range, sign, scale and workbook byte.
    # Only projection readability properties authored above are materialized.
    chart_changes=[]
    for page in [25,28]:
        if page>count:continue
        cp=related(proof,proof_slides[PROOF_PAGES.index(page)],'chart');root=xml(out[cp])
        changes={'x':2250,'y':1950,'labels':2550} if page==25 else {'x':2100}
        axes=root.xpath('.//c:catAx|.//c:valAx',namespaces=NS)
        for axis in axes:
            pos=axis.find('c:axPos',NS).get('val');key='x' if pos in ['b','t'] else 'y'
            if key not in changes:continue
            for r in axis.xpath('.//a:defRPr|.//a:rPr|.//a:endParaRPr',namespaces=NS):r.set('sz',str(changes[key]))
        if page==25:
            for r in root.xpath('.//c:dLbls//a:defRPr|.//c:dLbls//a:rPr|.//c:dLbls//a:endParaRPr',namespaces=NS):r.set('sz',str(changes['labels']))
        else:
            series=named_chart_series(root,'Zero difference')
            line=series.find('c:spPr/a:ln',NS);assert line is not None;line.set('w','25718')
        before_f=xml(out[cp]).xpath('.//c:f/text()',namespaces=NS)
        assert before_f==root.xpath('.//c:f/text()',namespaces=NS)
        out[cp]=dump(root);chart_changes.append({'page':page,'part':cp,'formulasUnchanged':True,'onlyFontOrZeroLineWidthChanged':True})
    # Logical visible order, not source XML filenames, governs slide numbering.
    pres=xml(proof['ppt/presentation.xml']);lst=pres.find('p:sldIdLst',NS)
    for child in list(lst):lst.remove(child)
    prels=xml(proof['ppt/_rels/presentation.xml.rels'])
    for r in list(prels):
        if r.get('Type').endswith('/slide'):prels.remove(r)
    for page in range(1,count+1):
        rid='rIdBotanicalSlide'+str(page)
        E.SubElement(lst,'{'+NS['p']+'}sldId',id=str(255+page),attrib={'{'+NS['r']+'}id':rid})
        addrel(prels,rid,'slide',f'slides/slide{page}.xml')
    out['ppt/presentation.xml']=dump(pres);out['ppt/_rels/presentation.xml.rels']=dump(prels)
    ct=xml(proof['[Content_Types].xml'])
    for e in list(ct):
        if is_slide_content(e.get('PartName','').lstrip('/')):ct.remove(e)
    existing={e.get('PartName') for e in ct if e.tag.endswith('Override')}
    for name,kind in cts.items():
        if '/'+name not in existing:E.SubElement(ct,'{'+NS['ct']+'}Override',PartName='/'+name,ContentType=kind)
    out['[Content_Types].xml']=dump(ct)
    # Stored app slide count is metadata, never hidden-slide padding.
    if 'docProps/app.xml' in out:
        app=xml(out['docProps/app.xml'])
        for e in app.iter():
            if E.QName(e).localname=='Slides':e.text=str(count)
        out['docProps/app.xml']=dump(app)
    for name in out:
        if name.endswith('.rels'):
            owner=posixpath.join(posixpath.dirname(posixpath.dirname(name)),posixpath.basename(name)[:-5])
            if name=='_rels/.rels':owner=''
            for r in xml(out[name]):
                if r.get('TargetMode')!='External':assert resolve_target(owner,r.get('Target')) in out,(name,r.get('Target'))
    for name,data in proof.items():
        if is_protected(name):assert out[name]==data,name
    assert all(n['before']==n['after'] and n['completePartBytesIdentical'] for n in notes)
    output=BUILD/(stage+'.preserved.pptx');assert not output.exists()
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for name,data in out.items():z.writestr(name,data)
    verification={'output':str(output),'sha256':sha256(output.read_bytes()).hexdigest(),'slides':count,'notes':notes,'allNoteBodiesBytePreserved':True,'expertMasterLayoutsThemesWorkbooksBytePreserved':True,'protectedExpertParts':sum(is_protected(n) for n in proof),'chartReadabilityChanges':chart_changes,'sourceSha256':SOURCE_SHA,'proofSha256':PROOF_SHA}
    (BUILD/(stage+'.custody.json')).write_text(json.dumps(verification,indent=2)+'\n')
    print(json.dumps(verification))

if __name__=='__main__':main(sys.argv[1])
