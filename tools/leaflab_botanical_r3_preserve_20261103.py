"""Apply only the Artifact-authored cell alignment to the reviewed native deck."""
from hashlib import sha256
import json
from zipfile import ZipFile, ZIP_DEFLATED
from leaflab_botanical_package_20261103 import BUILD,NS,load,xml,dump,ordered_parts

source=BUILD/'output/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_r2.pptx'
assert sha256(source.read_bytes()).hexdigest()=='299648453a428be9a1ced88cd2fbd3039fdfe58c83d5079e511bb9f173dc436f'
original=load(source);authored=load(BUILD/'full32-r3.artifact.pptx')
part=ordered_parts(original)[25];newpart=ordered_parts(authored)[25]
root=xml(original[part]);edited=xml(authored[newpart])
rows=root.find('.//a:tbl',NS).findall('a:tr',NS)
newrows=edited.find('.//a:tbl',NS).findall('a:tr',NS)
assert len(rows)==len(newrows)==2
for r,(old,new) in enumerate(zip(rows,newrows)):
    before=old.findall('a:tc',NS)[0];after=new.findall('a:tc',NS)[0]
    assert ''.join(before.xpath('.//a:t/text()',namespaces=NS))==['Improved','86'][r]
    assert ''.join(before.xpath('.//a:t/text()',namespaces=NS))==''.join(after.xpath('.//a:t/text()',namespaces=NS))
    p=before.find('a:txBody/a:p/a:pPr',NS);q=after.find('a:txBody/a:p/a:pPr',NS)
    assert p is not None and q is not None and q.get('algn')=='ctr'
    p.set('algn',q.get('algn'))
out=dict(original);out[part]=dump(root)
changed=[n for n in out if out[n]!=original[n]]
assert changed==[part],changed
output=BUILD/'full32-r3.preserved.pptx';assert not output.exists()
with ZipFile(output,'x',ZIP_DEFLATED) as z:
    for n,data in out.items():z.writestr(n,data)
proof={'schemaVersion':'leaflab.botanical-r3-targeted-repair.v1','source':str(source),'sourceSha256':sha256(source.read_bytes()).hexdigest(),'output':str(output),'outputSha256':sha256(output.read_bytes()).hexdigest(),'changedParts':changed,'onlyChange':'slide26 first-column header/count paragraph alignment l to ctr','allOtherPackagePartsByteIdentical':True}
with (BUILD/'full32-r3-targeted-repair.json').open('x') as f:json.dump(proof,f,indent=2);f.write('\n')
print(json.dumps(proof,indent=2))
