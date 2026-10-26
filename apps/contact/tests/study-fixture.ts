import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {validateCatalog} from '../src/evidence/data';
const root=new URL('../../../',import.meta.url);
export function catalogFixture(){const path='catalog/research-studies.json',blob=readFileSync(new URL(path,root));return validateCatalog({...JSON.parse(blob.toString()),status:'complete',evidence_kind:'retained',source:{path,bytes:blob.length,sha256:createHash('sha256').update(blob).digest('hex')}});}

