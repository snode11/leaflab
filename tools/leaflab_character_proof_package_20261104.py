"""Preserve the real source template and four note parts around native authored pages."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
import json
import posixpath
import sys
from lxml import etree as E
from leaflab_botanical_package_20261103 import NS,load,xml,dump,ordered_parts,related,relpath,resolve_target,is_slide_content,body_digest,addrel

BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.character-proof-20261104.4CrpKa')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
MAP=[1,14,23,32];LAYOUTS=[1,6,9,13]
SOURCE_SHA='6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'

def discarded(name):
    return is_slide_content(name) or name.startswith(('ppt/charts/','ppt/slides/charts/','ppt/embeddings/'))

def main():
    revision=sys.argv[1] if len(sys.argv)>1 else 'v2'
    assert revision in ('v1','v2')
    assert sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA
    source=load(SOURCE);auth=load(BUILD/f'character-{revision}.artifact.pptx')
    manifest=json.loads((BUILD/f'character-{revision}-authored.json').read_text())
    ss,aa=ordered_parts(source),ordered_parts(auth);assert len(aa)==4
    out={n:b for n,b in source.items() if not discarded(n)};types={};copied={}
    def kind(name):
        tree=xml(auth['[Content_Types].xml'])
        for e in tree:
            if e.get('PartName')=='/'+name:return e.get('ContentType')
        ext=name.rsplit('.',1)[-1]
        for e in tree:
            if e.get('Extension')==ext:return e.get('ContentType')
        raise AssertionError(name)
    def dependency(name):
        if name in copied:return copied[name]
        target=posixpath.join(posixpath.dirname(name),'character_'+posixpath.basename(name));copied[name]=target
        assert target not in out
        out[target]=auth[name];types[target]=kind(name)
        rp=relpath(name)
        if rp in auth:
            rr=xml(auth[rp])
            for r in rr:
                if r.get('TargetMode')!='External':r.set('Target',posixpath.relpath(dependency(resolve_target(name,r.get('Target'))),posixpath.dirname(target)))
            out[relpath(target)]=dump(rr)
        return target
    notes=[];picture_labels=[]
    for i,(source_page,a) in enumerate(zip(MAP,aa),1):
        dest=f'ppt/slides/slide{i}.xml';slide=xml(auth[a]);rels=xml(auth[relpath(a)])
        if revision=='v2':
            image_targets={r.get('Id'):resolve_target(a,r.get('Target')) for r in rels if r.get('Type').endswith('/image')}
            for pic in slide.findall('.//p:pic',NS):
                media=auth[image_targets[pic.find('p:blipFill/a:blip',NS).get('{'+NS['r']+'}embed')]]
                point=pic.find('p:spPr/a:xfrm/a:off',NS)
                candidates=[m for m in manifest['photos'] if m['proofPage']==i and m['sha256']==sha256(media).hexdigest() and abs(int(point.get('x'))/9525-m['x'])<2 and abs(int(point.get('y'))/9525-m['y'])<2]
                assert len(candidates)==1,(i,candidates)
                name=candidates[0]['name'];meta=pic.find('p:nvPicPr/p:cNvPr',NS)
                meta.set('name',name);meta.set('descr',name)
                picture_labels.append({'proofPage':i,'name':name,'file':candidates[0]['file'],'sha256':candidates[0]['sha256']})
        out[dest]=dump(slide)
        for r in list(rels):
            typ=r.get('Type').rsplit('/',1)[-1]
            if typ=='notesSlide':rels.remove(r);continue
            if r.get('TargetMode')=='External':continue
            target=f'ppt/slideLayouts/leaflabLayout{LAYOUTS[i-1]:02}.xml' if typ=='slideLayout' else dependency(resolve_target(a,r.get('Target')))
            r.set('Target',posixpath.relpath(target,posixpath.dirname(dest)))
        original=related(source,ss[source_page-1],'notesSlide');n=f'ppt/notesSlides/notesSlide{i}.xml'
        out[n]=source[original];nr=xml(source[relpath(original)])
        for r in nr:
            target=dest if r.get('Type').endswith('/slide') else resolve_target(original,r.get('Target'))
            r.set('Target',posixpath.relpath(target,posixpath.dirname(n)))
        out[relpath(n)]=dump(nr);addrel(rels,'rIdCharacterNotes','notesSlide','../notesSlides/'+posixpath.basename(n));out[relpath(dest)]=dump(rels)
        types[dest]='application/vnd.openxmlformats-officedocument.presentationml.slide+xml';types[n]='application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml'
        notes.append({'proofPage':i,'sourcePage':source_page,'beforeBodySha256':body_digest(source[original]),'afterBodySha256':body_digest(out[n]),'completePartBytesIdentical':source[original]==out[n]})
    pres=xml(source['ppt/presentation.xml']);lst=pres.find('p:sldIdLst',NS)
    for s in list(lst):lst.remove(s)
    rels=xml(source['ppt/_rels/presentation.xml.rels'])
    for r in list(rels):
        if r.get('Type').endswith('/slide'):rels.remove(r)
    for i in range(1,5):
        rid='rIdCharacterSlide'+str(i);E.SubElement(lst,'{'+NS['p']+'}sldId',id=str(255+i),attrib={'{'+NS['r']+'}id':rid});addrel(rels,rid,'slide',f'slides/slide{i}.xml')
    out['ppt/presentation.xml']=dump(pres);out['ppt/_rels/presentation.xml.rels']=dump(rels)
    ct=xml(source['[Content_Types].xml'])
    for e in list(ct):
        if discarded(e.get('PartName','').lstrip('/')):ct.remove(e)
    seen={e.get('PartName') for e in ct}
    for name,typ in types.items():
        if '/'+name not in seen:E.SubElement(ct,'{'+NS['ct']+'}Override',PartName='/'+name,ContentType=typ)
    out['[Content_Types].xml']=dump(ct)
    if 'docProps/app.xml' in out:
        app=xml(out['docProps/app.xml'])
        for e in app.iter():
            if E.QName(e).localname=='Slides':e.text='4'
        out['docProps/app.xml']=dump(app)
    for name,data in out.items():
        if not name.endswith('.rels'):continue
        owner='' if name=='_rels/.rels' else posixpath.join(posixpath.dirname(posixpath.dirname(name)),posixpath.basename(name)[:-5])
        for r in xml(data):
            if r.get('TargetMode')!='External':assert resolve_target(owner,r.get('Target')) in out,(name,r.get('Target'))
    protected=[n for n in source if n.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/'))]
    assert all(out[n]==source[n] for n in protected)
    output=BUILD/f'character-{revision}.preserved.pptx';assert not output.exists()
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for name,data in out.items():z.writestr(name,data)
    proof={'schemaVersion':'leaflab.character-custody.v1','revision':revision,'source':str(SOURCE),'sourceSha256':SOURCE_SHA,'candidate':str(output),'candidateSha256':sha256(output.read_bytes()).hexdigest(),'sourcePages':MAP,'notes':notes,'pictureLabels':picture_labels,'templatePartsByteIdentical':protected,'removedOnlyFromNewProof':'Unselected slide pages and their orphan charts/workbooks; original deck untouched'}
    with (BUILD/f'character-{revision}-custody.json').open('x') as f:json.dump(proof,f,indent=2);f.write('\n')
    print(json.dumps({'candidate':str(output),'sha256':proof['candidateSha256'],'sourcePages':MAP,'exactNotes':len(notes),'exactTemplateParts':len(protected)},indent=2))

if __name__=='__main__':main()
