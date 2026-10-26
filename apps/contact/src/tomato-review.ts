/** Saved evidence only. These records never become live-session inputs/results. */
export const PUBLIC_CHECK_PATH='/tomato/public-check';
export const TOMATO_REVIEW_LABELS=['early_blight','late_blight','leaf_mold'] as const;
export type ReviewLabel=typeof TOMATO_REVIEW_LABELS[number];
export const REVIEW_NAMES=['Early blight','Late blight','Leaf mold'];
const publicIds=['eppo-3022','eppo-3021','eppo-3019','eppo-8363','bugwood-5628550','bugwood-5631716','commons-1661787','bugwood-5632433','commons-3217684','commons-61514768'];
const pins={
 'outputs/leaf_recognition/compact_case_assessment_20261015/selection.json':'fc3e01f974cad469e32acb65665fdb4e2d58b8fe4b8eb55093eeb337ff98c34d',
 'outputs/leaf_recognition/shared_error_audit_20261014/coverage.csv':'63240fed6bec368d80a6a69453a91a86e82cd6f527b16418e6ecee6369fa3f9e',
 'outputs/tomato_unseen/20261024/cohort.json':'2cf3c85f7f364832ae383def5176cc49a00789f38a950372616a8dbce1699233',
 'outputs/tomato_unseen/20261024/run-direct/predictions.jsonl':'cc673af5405d908321305aa55e55e9ba075fcdd378fa87ab2a7fbf439d7f3849',
 'outputs/tomato_unseen/20261024/run-direct/summary.json':'01d75daa7d84ea44248188bd15bfa595a02af4b681a9ca9ba1f66b960456bf99',
 'outputs/tomato_unseen/20261024/run-direct/scores.csv':'ff31c019ffbaa9e2060d61d5449d8f8a98881f15c3330351d97cb0a86169ccda',
 'outputs/tomato_unseen/20261024/verification.json':'7acac2be314ae249ccb2aea0071eac0dc5b1f5878b92bea88690d1d05e4497f2',
};
export interface HistoricalPhoto {alias:string;image_id:string;case_id:string;image_url:string;sha256:string;bytes:number;reference:ReviewLabel;compact:ReviewLabel;qwen43:ReviewLabel;probabilities:number[];source:string}
export interface PublicPhoto {id:string;title:string;reference:ReviewLabel;predicted_label:ReviewLabel;correct:boolean;probabilities:number[];group_id:string;source_id:string;reference_tier:'expert_publisher'|'community_publisher';artist:string;rights:string;source_url:string;rendition:string;label_evidence:string;image_url:string;sha256:string;bytes:number;mime:'image/jpeg'}
type ClassCounts=Record<ReviewLabel,{n:number;correct:number}>;
export interface TomatoReviewData {
 schema:'leaflab_tomato_review_v1';status:'complete';origin:'saved';live_inference:false;
 historical:{population:138;default_alias:'T007';photos:HistoricalPhoto[];scope:string};
 public_diagnostic:{class_order:ReviewLabel[];default_case_id:'eppo-3022';cases:PublicPhoto[];summary:{photos:10;groups:7;publishers:3;by_class:ClassCounts};reference_tiers:Array<{reference_tier:PublicPhoto['reference_tier'];n:number;correct:number;by_class:ClassCounts}>;limitations:string[];model:{id:string;checkpoint_sha256:string;[key:string]:unknown};recorded_utc:string};
 source:{pins:Record<string,string>};exports:{csv:string;json:string};
}
const unavailable=()=>new Error('Saved Tomato evidence is unavailable. No live result or substitute photograph was used.');
function check(value:unknown):asserts value {if(!value)throw unavailable();}
const object=(v:unknown)=>Boolean(v&&typeof v==='object'&&!Array.isArray(v));
const text=(v:unknown)=>typeof v==='string'&&v.length>0&&v.length<=3000&&!/[\x00-\x1f\x7f]/.test(v);
const hash=(v:unknown)=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const label=(v:unknown)=>TOMATO_REVIEW_LABELS.includes(v as ReviewLabel);
const scores=(v:unknown)=>Array.isArray(v)&&v.length===3&&v.every(p=>typeof p==='number'&&Number.isFinite(p)&&p>=0&&p<=1)&&Math.abs(v.reduce((a,b)=>a+b,0)-1)<1e-5;
const winner=(v:number[])=>TOMATO_REVIEW_LABELS[v.reduce((best,p,i)=>p>v[best]?i:best,0)];
function sourceUrl(v:unknown){try{if(!text(v))return false;const u=new URL(v as string);return u.protocol==='https:'&&!u.username&&!u.password;}catch{return false;}}
export function validateTomatoReview(raw:unknown):TomatoReviewData {
 const v=raw as TomatoReviewData;
 check(object(v)&&v.schema==='leaflab_tomato_review_v1'&&v.status==='complete'&&v.origin==='saved'&&v.live_inference===false);
 check(object(v.source?.pins)&&Object.entries(pins).every(([p,h])=>v.source.pins[p]===h));
 check(v.exports?.csv==='/api/tomato-review/export?format=csv'&&v.exports.json==='/api/tomato-review/export?format=json');
 check(v.historical?.population===138&&v.historical.default_alias==='T007'&&text(v.historical.scope)&&Array.isArray(v.historical.photos)&&v.historical.photos.length===10);
 const aliases=new Set<string>(),ids=new Set<string>();
 for(const p of v.historical.photos){
  check(object(p)&&/^T\d{3}$/.test(p.alias)&&/^[ES]0[1-5]$/.test(p.case_id)&&text(p.image_id)&&hash(p.sha256)&&Number.isSafeInteger(p.bytes)&&p.bytes>0&&p.bytes<=1024**2);
  check(p.image_url===`/api/tomato-review/historical/${p.alias}.jpg`&&!aliases.has(p.alias)&&!ids.has(p.image_id));
  check(label(p.reference)&&label(p.compact)&&label(p.qwen43)&&scores(p.probabilities)&&winner(p.probabilities)===p.compact&&['PlantSeg','PlantVillage'].includes(p.source));
  aliases.add(p.alias);ids.add(p.image_id);
 }
 check(aliases.has('T007'));
 const d=v.public_diagnostic;
 check(object(d)&&JSON.stringify(d.class_order)===JSON.stringify(TOMATO_REVIEW_LABELS)&&d.default_case_id==='eppo-3022');
 check(Array.isArray(d.cases)&&d.cases.length===10&&d.cases.every((c,i)=>c.id===publicIds[i]));
 for(const c of d.cases){
  check(object(c)&&label(c.reference)&&label(c.predicted_label)&&scores(c.probabilities)&&winner(c.probabilities)===c.predicted_label&&c.correct===(c.reference===c.predicted_label));
  check(c.image_url===`/api/tomato-review/public/${c.id}/image`&&hash(c.sha256)&&Number.isSafeInteger(c.bytes)&&c.bytes>0&&c.bytes<=2*1024**2&&c.mime==='image/jpeg');
  check(['expert_publisher','community_publisher'].includes(c.reference_tier)&&['EPPO','Bugwood','Wikimedia Commons'].includes(c.source_id));
  check([c.title,c.group_id,c.artist,c.rights,c.rendition,c.label_evidence].every(text)&&sourceUrl(c.source_url));
 }
 check(d.summary?.photos===10&&d.summary.groups===7&&d.summary.publishers===3&&new Set(d.cases.map(c=>c.group_id)).size===7);
 const validCounts=(counts:ClassCounts,rows:PublicPhoto[])=>object(counts)&&TOMATO_REVIEW_LABELS.every(l=>counts[l]?.n===rows.filter(c=>c.reference===l).length&&counts[l]?.correct===rows.filter(c=>c.reference===l&&c.correct).length);
 check(validCounts(d.summary.by_class,d.cases));
 check(Array.isArray(d.reference_tiers)&&d.reference_tiers.length===2);
 for(const [i,t] of d.reference_tiers.entries()){
  check(t.reference_tier===(i===0?'expert_publisher':'community_publisher'));
  const cases=d.cases.filter(c=>c.reference_tier===t.reference_tier);check(t.n===cases.length&&t.correct===cases.filter(c=>c.correct).length&&validCounts(t.by_class,cases));
 }
 check(Array.isArray(d.limitations)&&d.limitations.length>=5&&d.limitations.every(text)&&text(d.recorded_utc));
 check(d.model?.id==='tomato_compact:cross_source:20260926'&&d.model.checkpoint_sha256==='cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad');
 return v;
}
export async function loadTomatoReview(fetcher:typeof fetch=fetch,signal?:AbortSignal):Promise<TomatoReviewData>{
 try{const response=await fetcher('/api/tomato-review',{method:'GET',credentials:'same-origin',headers:{Accept:'application/json'},signal});if(!response.ok)throw unavailable();const raw=await response.text();if(raw.length>256*1024)throw unavailable();return validateTomatoReview(JSON.parse(raw));}catch{throw unavailable();}
}
export function historicalPhotoFor(data:TomatoReviewData|null|undefined,record:{alias:string;id:string;original_sha256:string}):HistoricalPhoto|undefined {
 return data?.historical.photos.find(p=>p.alias===record.alias&&p.image_id===record.id&&p.sha256===record.original_sha256);
}
export function reviewLabel(value:ReviewLabel){return REVIEW_NAMES[TOMATO_REVIEW_LABELS.indexOf(value)];}
