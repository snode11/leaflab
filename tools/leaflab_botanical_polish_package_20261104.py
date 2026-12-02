"""Keep source OOXML custody while applying declared public-Artifact edits."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
import json,posixpath,sys
from lxml import etree as E
from leaflab_botanical_package_20261103 import NS,load,xml,dump,ordered_parts,related,relpath,resolve_target,addrel,named
BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
SOURCE_SHA='6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'
DRAW={f'{{{NS["p"]}}}{x}' for x in ['sp','pic','cxnSp','graphicFrame','grpSp']}
def c14n(x):return E.tostring(x,method='c14n')
def notes_body(data):return xml(data).xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=NS)[0]
def meta(x):return x.find('.//p:cNvPr',NS)
def name(x):return meta(x).get('name','') if meta(x) is not None else ''
def position(x):
    t=x.find('p:spPr/a:xfrm',NS)
    if t is None:t=x.find('p:xfrm',NS)
    off=t.find('a:off',NS);ext=t.find('a:ext',NS)
    return tuple(int(v)/9525 for v in [off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy')])
def spoken_end(body):return next((i for i,x in enumerate(body) if 'Sources (not spoken):' in ''.join(x.itertext())),len(body))
def update_notes(data,text,patterns):
    root=xml(data);body=root.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=NS)[0];before=list(body);boundary=spoken_end(body);removed=[]
    for x in before[boundary:]:
        if any(p in ''.join(x.itertext()) for p in patterns):removed.append(''.join(x.itertext()));body.remove(x)
    for line in ('\n'+text).split('\n'):
        p=E.SubElement(body,'{'+NS['a']+'}p')
        if line:E.SubElement(E.SubElement(p,'{'+NS['a']+'}r'),'{'+NS['a']+'}t').text=line
    assert [c14n(x) for x in list(body)[:boundary]]==[c14n(x) for x in before[:boundary]]
    return dump(root),removed
def main(revision):
    assert sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA
    source=load(SOURCE);auth=load(BUILD/f'polish-{revision}.artifact.pptx');m=json.loads((BUILD/f'polish-{revision}-authored.json').read_text());ss=ordered_parts(source);aa=ordered_parts(auth);assert len(ss)==len(aa)==32
    out=dict(source);content=xml(source['[Content_Types].xml']);acontent=xml(auth['[Content_Types].xml']);known={x.get('PartName') for x in content};changes=[];notes=[];connections=[];chart_parts=[];table_changes=[]
    pages=sorted({x['page'] for x in m['imageChanges']}|{x['page'] for x in m['textEdits']}|set(m.get('bodyPages',[]))|set(m.get('tablePages',[]))|set(m.get('chartPages',[])))
    def ctype(part,typ):
        if '/'+part not in known:E.SubElement(content,'{'+NS['ct']+'}Override',PartName='/'+part,ContentType=typ);known.add('/'+part)
    def import_chart(part,dest,visited):
        if part in visited:return visited[part]
        visited[part]=dest;out[dest]=auth[part];chart_parts.append(dest);typ=next((x.get('ContentType') for x in acontent if x.get('PartName')=='/'+part),None)
        if dest=='ppt/charts/botanicalPolishPaired24.xml':
            # Artifact's public point-label override omits showLegendKey. LibreOffice
            # otherwise draws a spurious extra grey marker beside each seed label.
            # This explicit display flag changes no native data, workbook or geometry.
            cr=xml(out[dest])
            for label in cr.findall('.//c:dLbls/c:dLbl',NS):
                flag=label.find('c:showLegendKey',NS)
                if flag is None:
                    flag=E.Element('{'+NS['c']+'}showLegendKey');first_show=next((i for i,x in enumerate(label) if E.QName(x).localname.startswith('show')),len(label));label.insert(first_show,flag)
                flag.set('val','0')
            out[dest]=dump(cr)
        if typ is None:typ=next(x.get('ContentType') for x in acontent if x.get('Extension')==Path(part).suffix[1:])
        ctype(dest,typ)
        if relpath(part) in auth:
            rr=xml(auth[relpath(part)])
            for r in rr:
                if r.get('TargetMode')=='External':continue
                src=resolve_target(part,r.get('Target'));dst=f'ppt/embeddings/botanicalPolish24_{Path(src).name}';r.set('Target',posixpath.relpath(import_chart(src,dst,visited),posixpath.dirname(dest)))
            out[relpath(dest)]=dump(rr);chart_parts.append(relpath(dest))
        return dest
    for page in pages:
        owner=ss[page-1];root=xml(source[owner]);original=xml(source[owner]);st=root.find('p:cSld/p:spTree',NS);rels=xml(source[relpath(owner)]);ar=xml(auth[aa[page-1]]);ast=ar.find('p:cSld/p:spTree',NS);arels=xml(auth[relpath(aa[page-1])]);targets={r.get('Id'):resolve_target(aa[page-1],r.get('Target')) for r in arels}
        original_pics=root.findall('.//p:pic',NS);edited_ids=set();deleted_ids=set();nextid=max(int(x.get('id')) for x in root.findall('.//p:cNvPr',NS))+1;edits=[x for x in m['imageChanges'] if x['page']==page]
        def bind_picture(pic,edit):
            blob=Path(edit['assetPath']).read_bytes();assert sha256(blob).hexdigest()==edit['assetSha256'];ext=Path(edit['assetPath']).suffix.lower();media=f'ppt/media/botanical_polish_{edit["assetId"]}{ext}'
            if media in out:assert out[media]==blob
            out[media]=blob;ctype(media,'image/png' if ext=='.png' else 'image/jpeg');rid='rIdPolishImage'+str(len(changes)+1);assert not any(r.get('Id')==rid for r in rels);addrel(rels,rid,'image',posixpath.relpath(media,posixpath.dirname(owner)));pic.find('p:blipFill/a:blip',NS).set('{'+NS['r']+'}embed',rid)
            rect=pic.find('p:blipFill/a:srcRect',NS)
            if rect is not None:
                for a in ['l','t','r','b']:rect.set(a,'0')
            meta(pic).set('name',edit['name']);meta(pic).set('descr',edit['name']+'; '+edit['assetRole']);x,y,w,h=position(pic);assert abs(w/h-edit.get('assetWidth',w)/edit.get('assetHeight',h))<.002,(page,edit['name'],'aspect ratio');changes.append({**edit,'packageMedia':media,'nativePictureName':edit['name'],'packageFrame':[x,y,w,h],'aspectRatioExact':True})
        def match_picture(pic):
            rid=pic.find('p:blipFill/a:blip',NS).get('{'+NS['r']+'}embed');h=sha256(auth[targets[rid]]).hexdigest();pos=position(pic);candidates=[e for e in edits if e['assetSha256']==h];assert candidates,(page,h)
            e=min(candidates,key=lambda e:sum(abs(a-b) for a,b in zip(pos,[e['frame'][x] for x in ['left','top','width','height']])));assert sum(abs(a-b) for a,b in zip(pos,[e['frame'][x] for x in ['left','top','width','height']]))<.1,(page,e['name'],pos);return e
        def append_objects(objects):
            nonlocal nextid
            objects=[deepcopy(x) for x in objects];mapping={}
            for obj in objects:
                for q in obj.findall('.//p:cNvPr',NS):mapping[q.get('id')]=str(nextid);q.set('id',str(nextid));nextid+=1
            for obj in objects:
                for q in obj.findall('.//a:stCxn',NS)+obj.findall('.//a:endCxn',NS):assert q.get('id') in mapping;q.set('id',mapping[q.get('id')])
                for pic in ([obj] if obj.tag=='{'+NS['p']+'}pic' else obj.findall('.//p:pic',NS)):bind_picture(pic,match_picture(pic))
                st.append(obj)
        if page in m.get('bodyPages',[]):
            for obj in list(st):
                if obj.tag in DRAW and name(obj) not in ['title','folio']:
                    if meta(obj) is not None:deleted_ids.add(meta(obj).get('id'))
                    st.remove(obj)
            body_objects=[x for x in ast if x.tag in DRAW and name(x) not in ['title','folio']]
            # Native source links sit above photographs so the selected-window origin is visible.
            append_objects([x for x in body_objects if x.tag!='{'+NS['p']+'}cxnSp']+[x for x in body_objects if x.tag=='{'+NS['p']+'}cxnSp'])
        else:
            for edit in [x for x in m.get('deleteObjects',[]) if x['page']==page]:
                obj=original_pics[edit['sourcePictureIndex']] if edit['kind']=='image' else named(root,edit['name']);deleted_ids.add(meta(obj).get('id'));obj.getparent().remove(obj)
            for edit in edits:
                candidates=[pic for pic in ar.findall('.//p:pic',NS) if sha256(auth[targets[pic.find('p:blipFill/a:blip',NS).get('{'+NS['r']+'}embed')]]).hexdigest()==edit['assetSha256']];desired=[edit['frame'][x] for x in ['left','top','width','height']];authored=min(candidates,key=lambda x:sum(abs(a-b) for a,b in zip(position(x),desired)))
                if edit['mode']=='replace':
                    target=original_pics[edit['sourcePictureIndex']];edited_ids.add(meta(target).get('id'))
                    for path in ['p:blipFill','p:spPr/a:xfrm']:
                        old=target.find(path,NS);old.getparent().replace(old,deepcopy(authored.find(path,NS)))
                    bind_picture(target,edit)
                else:append_objects([authored])
            for edit in [x for x in m['textEdits'] if x['page']==page]:
                target=named(root,edit['name']);new=named(ar,edit['name']);edited_ids.add(meta(target).get('id'))
                for path in ['p:txBody']+(['p:spPr/a:xfrm'] if edit.get('position') else []):
                    old=target.find(path,NS);old.getparent().replace(old,deepcopy(new.find(path,NS)))
            append_objects([named(ar,x['name']) for x in m.get('addShapes',[]) if x['page']==page])
        if page in m.get('tablePages',[]):
            target=root.find('.//a:tbl',NS).getparent().getparent().getparent();new=ar.find('.//a:tbl',NS).getparent().getparent().getparent();edited_ids.add(meta(target).get('id'));assert target.xpath('.//a:t/text()',namespaces=NS)==new.xpath('.//a:t/text()',namespaces=NS)
            for path in ['p:xfrm','a:graphic']:
                old=target.find(path,NS);old.getparent().replace(old,deepcopy(new.find(path,NS)))
            for obj in list(st):
                if name(obj).startswith('table-rule-'):deleted_ids.add(meta(obj).get('id'));st.remove(obj)
            append_objects([x for x in ast if name(x).startswith('polish-')]);table_changes.append({'page':page,'cellTextExact':True,'nativeTableRetained':True})
        if page in m.get('chartPages',[]):
            chart=ar.find('.//c:chart',NS);assert chart is not None;part=targets[chart.get('{'+NS['r']+'}id')];dest=import_chart(part,'ppt/charts/botanicalPolishPaired24.xml',{});frame=deepcopy(chart.getparent().getparent().getparent());rid='rIdPolishChart24';addrel(rels,rid,'chart',posixpath.relpath(dest,posixpath.dirname(owner)));frame.find('.//c:chart',NS).set('{'+NS['r']+'}id',rid);meta(frame).set('id',str(nextid));meta(frame).set('name','Native paired macro recall, all three fitted seeds');nextid+=1;st.append(frame)
        final_by_id={meta(x).get('id'):x for x in st if meta(x) is not None}
        for obj in original.find('p:cSld/p:spTree',NS):
            if meta(obj) is None:continue
            oid=meta(obj).get('id')
            if oid not in edited_ids|deleted_ids:assert c14n(obj)==c14n(final_by_id[oid]),(page,name(obj))
        native_ids={x.get('id') for x in root.findall('.//p:cNvPr',NS)}
        for edge in root.findall('.//p:cxnSp',NS):
            for q in edge.findall('.//a:stCxn',NS)+edge.findall('.//a:endCxn',NS):assert q.get('id') in native_ids
        connections.append({'page':page,'nativeConnections':len(root.findall('.//p:cxnSp',NS)),'allEndpointsResolved':True});out[owner]=dump(root);out[relpath(owner)]=dump(rels)
    out['[Content_Types].xml']=dump(content)
    for page,owner in enumerate(ss,1):
        note=related(source,owner,'notesSlide');addition=m['noteAddenda'].get(str(page));removed=[]
        if addition:out[note],removed=update_notes(source[note],addition,m.get('noteRemovePatterns',{}).get(str(page),[]))
        before=list(notes_body(source[note]));after=list(notes_body(out[note]));boundary=spoken_end(before);notes.append({'page':page,'originalSpokenPrefixExact':[c14n(x) for x in before[:boundary]]==[c14n(x) for x in after[:boundary]],'originalPrefixExact':[c14n(x) for x in before]==[c14n(x) for x in after[:len(before)]],'completePartBytesIdentical':source[note]==out[note],'removedObsoleteNonspokenCitations':removed,'beforeBodySha256':sha256(c14n(notes_body(source[note]))).hexdigest(),'afterBodySha256':sha256(c14n(notes_body(out[note]))).hexdigest()})
    protected=[n for n in source if n.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/','ppt/charts/','ppt/slides/charts/','ppt/embeddings/'))];assert all(out[n]==source[n] for n in protected);assert all(out[n]==source[n] for i,n in enumerate(ss,1) if i not in pages)
    for n,b in out.items():
        if not n.endswith('.rels'):continue
        owner='' if n=='_rels/.rels' else posixpath.join(posixpath.dirname(posixpath.dirname(n)),posixpath.basename(n)[:-5])
        for r in xml(b):
            if r.get('TargetMode')!='External':assert resolve_target(owner,r.get('Target')) in out,(n,r.get('Target'))
    output=BUILD/f'polish-{revision}.preserved.pptx';assert not output.exists()
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for n,b in out.items():z.writestr(n,b)
    proof={'schemaVersion':'leaflab.botanical-polish-custody.v2','source':str(SOURCE),'sourceSha256':SOURCE_SHA,'candidate':str(output),'candidateSha256':sha256(output.read_bytes()).hexdigest(),'changedPages':pages,'byteIdenticalPages':[i for i in range(1,33) if i not in pages],'notes':notes,'imageChanges':changes,'connections':connections,'tableChanges':table_changes,'addedChartParts':chart_parts,'protectedPartsByteIdentical':protected,'changedPackageParts':[n for n in out if n not in source or source[n]!=out[n]]}
    with (BUILD/f'polish-{revision}-custody.json').open('x') as f:json.dump(proof,f,indent=2);f.write('\n')
    print(json.dumps({'candidate':str(output),'sha256':proof['candidateSha256'],'changedPages':pages,'exactSpokenNotePrefixes':sum(n['originalSpokenPrefixExact'] for n in notes),'exactProtectedParts':len(protected),'nativeNewChartParts':chart_parts},indent=2))
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'v3')
