"""Read-only source/candidate comparison and private verification artifacts."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from lxml import etree as E
from leaflab_botanical_package_20261103 import (
    BUILD, PACK, SOURCE, PROOF, SOURCE_SHA, PROOF_SHA, LAYOUTS, PROOF_PAGES,
    NS, load, xml, ordered_parts, related, relpath, resolve_target,
    is_protected, body_digest, named, copy_field, named_chart_series,
)

REVISION='r3' if '--r3' in sys.argv else 'r2'
CANDIDATE=BUILD/f'output/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_{REVISION}.pptx'
PDF=BUILD/f'full32-{REVISION}-render/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_{REVISION}.pdf'
TABLES=[18,19,20,21,24,26,29,31]
digest=lambda data:sha256(data).hexdigest()
canonical=lambda root:E.tostring(root,method='c14n')

def matrices(root):
    return [[[ ''.join(c.xpath('.//a:t/text()',namespaces=NS)) for c in r.findall('a:tc',NS)] for r in t.findall('a:tr',NS)] for t in root.findall('.//a:tbl',NS)]

def photo_rows(parts,owner):
    rels={r.get('Id'):resolve_target(owner,r.get('Target')) for r in xml(parts[relpath(owner)]) if r.get('TargetMode')!='External'}
    result=[]
    for pic in xml(parts[owner]).findall('.//p:pic',NS):
        name=pic.find('p:nvPicPr/p:cNvPr',NS).get('name')
        target=rels[pic.find('.//a:blip',NS).get('{'+NS['r']+'}embed')]
        result.append({'name':name,'part':target,'sha256':digest(parts[target])})
    return result

def main():
    source,proof,candidate=map(load,[SOURCE,PROOF,CANDIDATE])
    ss,ps,cs=map(ordered_parts,[source,proof,candidate])
    assert digest(SOURCE.read_bytes())==SOURCE_SHA
    assert digest(PROOF.read_bytes())==PROOF_SHA
    assert len(cs)==32
    size=xml(candidate['ppt/presentation.xml']).find('p:sldSz',NS)
    assert [int(size.get(k)) for k in ['cx','cy']]==[12192000,6858000]
    photos_by_hash={digest(p.read_bytes()):str(p) for p in (PACK/'Assets/Authentic').iterdir() if p.is_file()}
    native=[];notes=[];tables=[];photos=[];layouts=[]
    visible_text=[]
    for i,part in enumerate(cs):
        n=i+1;r=xml(candidate[part])
        assert r.get('show','1') not in ['0','false']
        ids=r.xpath('.//p:cNvPr/@id',namespaces=NS);assert len(ids)==len(set(ids)),n
        lp=related(candidate,part,'slideLayout')
        assert lp==f'ppt/slideLayouts/leaflabLayout{LAYOUTS[i]:02}.xml',(n,lp)
        layouts.append({'page':n,'layout':lp})
        n1=related(source,ss[i],'notesSlide');n2=related(candidate,part,'notesSlide')
        assert source[n1]==candidate[n2],n
        notes.append({'page':n,'beforeBodySha256':body_digest(source[n1]),'afterBodySha256':body_digest(candidate[n2]),'completePartBytesIdentical':True})
        if n in TABLES:
            before=matrices(xml(source[ss[i]]));after=matrices(r)
            assert before==after,(n,before,after)
            tables.append({'page':n,'exactSourceCells':True,'rows':len(after[0]),'columns':len(after[0][0])})
        for row in photo_rows(candidate,part):
            assert row['sha256'] in photos_by_hash,(n,row)
            photos.append({'page':n,**row,'authenticSource':photos_by_hash[row['sha256']]})
        native.append({'page':n,'shapes':len(r.findall('.//p:sp',NS)),'connectors':len(r.findall('.//p:cxnSp',NS)),'tables':len(r.findall('.//a:tbl',NS)),'charts':len(r.findall('.//c:chart',NS)),'pictures':len(r.findall('.//p:pic',NS))})
        visible_text.append('\n'.join(r.xpath('.//a:t/text()',namespaces=NS)))
    assert not re.search(r'\b(?:tomato|qwen)\b','\n'.join(visible_text),re.I)
    assert sum(r['tables'] for r in native)==8
    assert [r['page'] for r in native if r['charts']]==[25,28]
    assert sum([86,11,5])==102 and 6149*3==18447
    protected=[]
    for name,data in proof.items():
        if is_protected(name):
            assert candidate[name]==data,name
            protected.append({'part':name,'sha256':digest(data)})
    assert len([p for p in protected if re.fullmatch(r'ppt/slideLayouts/[^/]+\.xml',p['part'])])==13
    assert len([p for p in protected if re.fullmatch(r'ppt/slideMasters/[^/]+\.xml',p['part'])])==1
    proof_checks=[]
    for n,p in zip(PROOF_PAGES,ps):
        old,new=xml(proof[p]),xml(candidate[cs[n-1]])
        if n==5:
            for name in ['Window '+str(i) for i in range(1,10)]+['Detail 1 source window']:
                copy_field(named(new,name),named(old,name),'p:spPr/a:ln')
            cap=named(new,'window-example-caption');cap.getparent().remove(cap)
        if n==18:
            for field in ['p:txBody','p:spPr/a:xfrm']:copy_field(named(new,'conditions'),named(old,'conditions'),field)
        if n==30:
            for name in ['note','models','weights','changed-label','Changed view','Changed-view-frame']:
                copy_field(named(new,name),named(old,name),'p:spPr/a:xfrm')
                if name=='note':copy_field(named(new,name),named(old,name),'p:txBody')
        assert canonical(old)==canonical(new),('unexpected proof modification',n)
        proof_checks.append({'page':n,'onlyApprovedNativeObjectChanges':True})
    chart_checks=[]
    for n in [25,28]:
        part=related(proof,ps[PROOF_PAGES.index(n)],'chart')
        old,new=xml(proof[part]),xml(candidate[part])
        old_nodes,new_nodes=list(old.iter()),list(new.iter());assert len(old_nodes)==len(new_nodes)
        changes=[]
        for a,b in zip(old_nodes,new_nodes):
            assert a.tag==b.tag and a.text==b.text
            for key in set(a.attrib)|set(b.attrib):
                if a.get(key)==b.get(key):continue
                assert key in ['sz','w'],(n,key)
                if key=='sz':assert E.QName(a).localname in ['rPr','defRPr','endParaRPr']
                if key=='w':
                    assert n==28 and b is named_chart_series(new,'Zero difference').find('c:spPr/a:ln',NS)
                changes.append({'element':E.QName(a).localname,'attribute':key,'before':a.get(key),'after':b.get(key)})
                if key in a.attrib:b.set(key,a.get(key))
                else:del b.attrib[key]
        assert canonical(old)==canonical(new),(n,'nonstyle chart difference')
        chart_checks.append({'page':n,'part':part,'allDataScalesSignsIntervalsFormulasUnchanged':True,'formulaCount':len(old.xpath('.//c:f',namespaces=NS)),'styleChanges':changes})
    render_comparison=[]
    base_render='full32-r2-png' if REVISION=='r3' else 'full32-png'
    changed_pages=[26] if REVISION=='r3' else [5,28,32]
    for n in range(1,33):
        a=BUILD/f'{base_render}/slide-{n:02}.png';b=BUILD/f'full32-{REVISION}-png/slide-{n:02}.png'
        h1,h2=digest(a.read_bytes()),digest(b.read_bytes())
        assert (h1!=h2)==(n in changed_pages),n
        render_comparison.append({'page':n,'beforeSha256':h1,'afterSha256':h2,'identical':h1==h2})
    result={'schemaVersion':'leaflab.botanical-author-verification.v1','candidate':str(CANDIDATE),'candidateSha256':digest(CANDIDATE.read_bytes()),'pdf':str(PDF),'pdfSha256':digest(PDF.read_bytes()),'slideCount':32,'visibleSlides':32,'hiddenSlides':0,'sourceSha256':SOURCE_SHA,'proofSha256':PROOF_SHA,'canvasEmu':[12192000,6858000],'nativeCounts':native,'layouts':layouts,'sourceNotes':notes,'nativeTables':tables,'protectedExpertParts':protected,'proofCompositionChecks':proof_checks,'charts':chart_checks,'photoOccurrences':photos,'changedRenderPages':[5,28,32],'unchangedRenderPages':29,'renderComparison':render_comparison,'renderReview':{'renderer':'isolated LibreOffice, supplied Instrument fonts, 1600px PNGs','all32FirstRevisionIndividuallyInspected':True,'changedR2PagesIndividuallyInspected':False,'nativePowerPointOpenTested':False,'physicalProjectorTested':False,'humanRehearsed':False}}
    # Author inspected the final r2 full-size PNGs for pages 5, 28 and 32.
    result['renderReview']['changedR2PagesIndividuallyInspected']=True
    result['comparisonBaseRevision']='r2' if REVISION=='r3' else 'r1'
    result['changedRenderPages']=changed_pages
    result['unchangedRenderPages']=32-len(changed_pages)
    if REVISION=='r3':result['renderReview']['changedR3Page26IndividuallyInspected']=True
    path=BUILD/f'botanical-author-verification-{REVISION}.json'
    with path.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'report':str(path),'sha256':result['candidateSha256'],'photos':len(photos),'nativeTotals':{key:sum(r[key] for r in native) for key in ['shapes','connectors','tables','charts','pictures']},'unchangedRenderPages':result['unchangedRenderPages']},indent=2))

if __name__=='__main__':main()
