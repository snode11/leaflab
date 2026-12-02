"""Read-only final evidence audit; writes only its new private receipt."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys,re
from lxml import etree as E
from leaflab_botanical_package_20261103 import load,xml,ordered_parts,related,relpath,NS
from leaflab_botanical_polish_package_20261104 import BUILD,SOURCE,SOURCE_SHA,position,notes_body,spoken_end,c14n,name

revision=sys.argv[1];reviewed=[int(x) for x in sys.argv[2].split(',')]
assert reviewed==list(range(1,33)),'Run only after full-size visual review of all32 final pages'
final=BUILD/f'output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_{revision}.pptx'
pdf=BUILD/f'{revision}-render/LeafLab_Botanical_Refined_32_Slides_2026-11-04_{revision}.pdf'
source=load(SOURCE);parts=load(final);slides=ordered_parts(parts);originals=ordered_parts(source)
receipt=json.loads((BUILD/f'polish-{revision}-finalization.validation.json').read_text())
custody=json.loads((BUILD/f'polish-{revision}-custody.json').read_text())
comparison=json.loads((BUILD/f'polish-{revision}-render-comparison.json').read_text())
digest=lambda data:sha256(data).hexdigest()
assert digest(SOURCE.read_bytes())==SOURCE_SHA
assert digest(final.read_bytes())==receipt['finalSha256']
assert slides==originals and len(slides)==32
changed=[1,4,5,6,13,14,15,24,30,32]
assert custody['changedPages']==changed
assert [r['page'] for r in comparison['comparisons'] if not r['identical']]==changed
native=Counter();notes=[];protected=[];tables=[]
for i,(a,b) in enumerate(zip(originals,slides),1):
    r=xml(parts[b]);s=xml(source[a]);assert r.get('show','1') not in ['0','false']
    for key,xpath in [('shapes','.//p:sp'),('pictures','.//p:pic'),('connections','.//p:cxnSp'),('tables','.//a:tbl'),('charts','.//c:chart')]:native[key]+=len(r.findall(xpath,NS))
    if i not in changed:
        assert source[a]==parts[b] and source[relpath(a)]==parts[relpath(b)]
    oldnotes=source[related(source,a,'notesSlide')];newnotes=parts[related(parts,b,'notesSlide')]
    oldbody=list(notes_body(oldnotes));newbody=list(notes_body(newnotes));boundary=spoken_end(oldbody)
    assert [c14n(x) for x in oldbody[:boundary]]==[c14n(x) for x in newbody[:boundary]]
    if i not in changed:assert oldnotes==newnotes
    notes.append({'page':i,'spokenAndOperatorPrefixExact':True,'fullPartIdentical':oldnotes==newnotes,'finalBodySha256':digest(c14n(notes_body(newnotes)))})
    if s.findall('.//a:tbl',NS):
        assert r.xpath('.//a:tbl//a:t/text()',namespaces=NS)==s.xpath('.//a:tbl//a:t/text()',namespaces=NS)
        if i!=24:assert [c14n(x) for x in r.findall('.//a:tbl',NS)]==[c14n(x) for x in s.findall('.//a:tbl',NS)]
        tables.append({'page':i,'allCellsExact':True,'geometryChanged':i==24})
for key in source:
    if key.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/','ppt/charts/','ppt/slides/charts/','ppt/embeddings/')):
        assert parts[key]==source[key];protected.append({'part':key,'sha256':digest(parts[key])})
assert native['tables']==8 and native['charts']==3
for row in custody['imageChanges']:
    assert digest(parts[row['packageMedia']])==row['assetSha256']
    r=xml(parts[slides[row['page']-1]]);matches=[p for p in r.findall('.//p:pic',NS) if name(p)==row['nativePictureName']];assert len(matches)==1
    x,y,w,h=position(matches[0]);assert abs(w/h-row['assetWidth']/row['assetHeight'])<.002
    crop=matches[0].find('p:blipFill/a:srcRect',NS)
    assert crop is None or all(int(v)==0 for v in crop.attrib.values())
assert len(custody['imageChanges'])==50
teaching=json.loads((BUILD/'teaching-inputs.json').read_text());r=xml(parts[slides[4]])
for view in teaching['views'][1:]:
    sh=next(x for x in r.find('p:cSld/p:spTree',NS) if name(x)=='polish-window-'+str(view['index']))
    x0,y0,x1,y1=view['bounds'];expected=[48+x0*.8,220+y0*.8,(x1-x0)*.8,(y1-y0)*.8]
    assert all(abs(a-b)<.001 for a,b in zip(position(sh),expected))
r=xml(parts[slides[13]]);id_names={x.get('id'):x.get('name') for x in r.findall('.//p:cNvPr',NS)}
pairs=[]
for edge in r.findall('.//p:cxnSp',NS):pairs.append([id_names[edge.find('.//a:stCxn',NS).get('id')],id_names[edge.find('.//a:endCxn',NS).get('id')]])
expected_pairs=[]
for prefix in ['overview','detail-03']:
    expected_pairs.extend([[f'polish-{prefix}-photo-anchor',f'polish-{prefix}-logits'],[f'polish-{prefix}-teacher',f'polish-{prefix}-logits']])
assert sorted(pairs)==sorted(expected_pairs)
chart=xml(parts['ppt/charts/botanicalPolishPaired24.xml']);data=[]
for series in chart.findall('.//c:scatterChart/c:ser',NS):
    xs=[float(v) for v in series.xpath('c:xVal//c:pt/c:v/text()',namespaces=NS)];ys=[float(v) for v in series.xpath('c:yVal//c:pt/c:v/text()',namespaces=NS)];data.append([xs,ys])
assert data==[[[86.35,91.09],[3,3]],[[87.01,91.35],[2,2]],[[87.09,91.2],[1,1]]]
assert not any(digest(b)=='b2b68fd90403749728d42af277fc88c146dd19be5aa65f95daa8b1c211bf1c0b' for b in parts.values())
workbooks=[{'part':n,'sha256':digest(b),'sourceOriginal':n in source} for n,b in parts.items() if n.endswith('.xlsx')]
assert len(workbooks)==3
result={'schemaVersion':'leaflab.botanical-polish-final-verification.v1','revision':revision,'candidate':str(final),'candidateSha256':digest(final.read_bytes()),'previewPdf':str(pdf),'previewPdfSha256':digest(pdf.read_bytes()),'source':str(SOURCE),'sourceSha256':SOURCE_SHA,'visibleSlides':32,'hiddenSlides':0,'changedPages':changed,'byteIdenticalUnchangedSlides':22,'pixelIdenticalUnchangedSlides':22,'nativeCounts':dict(native),'notes':notes,'tables':tables,'protectedOriginalParts':protected,'embeddedWorkbooks':workbooks,'newChartData':data,'newChartPointCount':6,'methodPairConnections':pairs,'actualCropWindowsVerified':9,'newPhotoOccurrencesVerified':50,'newPhotoAspectRatiosVerified':50,'generatedDecorationExcluded':True,'all32FullSizeVisualReview':reviewed,'visualRenderer':'isolated LibreOffice, source Instrument fonts,1600x900PNG','renderDirectory':str(BUILD/f'{revision}-png'),'montage':str(BUILD/f'polish-{revision}-montage.png'),'changedComparison':str(BUILD/f'polish-{revision}-changed-comparison.png'),'renderComparison':str(BUILD/f'polish-{revision}-render-comparison.json'),'finalizerReceipt':str(BUILD/f'polish-{revision}-finalization.validation.json'),'custodyReceipt':str(BUILD/f'polish-{revision}-custody.json'),'nativePowerPointTest':'pending Main, not performed by author','projectorTested':False,'humanRehearsed':False,'newInference':False,'demoModified':False,'originalModified':False}
target=BUILD/f'polish-{revision}-verification.json'
with target.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'verification':str(target),'candidateSha256':result['candidateSha256'],'previewPdfSha256':result['previewPdfSha256'],'nativeCounts':result['nativeCounts'],'unchangedPages':22,'spokenNotesExact':32,'photoOccurrencesVerified':50},indent=2))
