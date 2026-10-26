import test from 'node:test';
import assert from 'node:assert/strict';

async function presentation(){return import('../src/result-effects/presentation');}
async function motion(){return import('../src/result-effects/motion');}
const command='a'.repeat(32);

test('per-original reveal and per-command input selection are UI-only',async()=>{
 const {ResultPresentationStore}=await presentation(),store=new ResultPresentationStore();
 assert.equal(store.setReveal('leaf:sha:828:500',true),true);
 assert.equal(store.selectInput(command,7),true);
 assert.equal(store.selectClass('score:'+command,2),true);
 assert.equal(store.getSnapshot().reveals['leaf:sha:828:500'],true);
 assert.equal(store.getSnapshot().inputs[command],7);
 assert.equal(store.getSnapshot().classes['score:'+command],2);
 assert.deepEqual(Object.keys(store.getSnapshot()).sort(),['classes','inputs','panels','references','replays','reveals','version']);
 assert.ok(Object.isFrozen(store.getSnapshot()));
 assert.ok(Object.isFrozen(store.getSnapshot().inputs));
});

test('invalid references and out-of-contract choices do not change state',async()=>{
 const {ResultPresentationStore}=await presentation(),s=new ResultPresentationStore(),before=s.getSnapshot();
 for(const index of [-1,10,1.5,NaN])assert.equal(s.selectInput(command,index),false);
 assert.equal(s.selectInput('not-a-command',0),false);
 assert.equal(s.selectClass('binding',3),false);
 assert.equal(s.setReveal('',true),false);
 assert.equal(s.selectReference('binding',''),false);
 assert.equal(s.setPanel('binding','not valid',true),false);
 assert.equal(s.getSnapshot(),before);
});

test('choices are bounded and preserve recently used identities',async()=>{
 const {ResultPresentationStore}=await presentation(),s=new ResultPresentationStore();
 for(let i=0;i<70;i++)s.setReveal('original-'+i,true);
 assert.equal(Object.keys(s.getSnapshot().reveals).length,64);
 assert.equal(s.getSnapshot().reveals['original-0'],undefined);
 assert.equal(s.getSnapshot().reveals['original-69'],true);
 s.setReveal('original-6',true);s.setReveal('original-70',true);
 assert.equal(s.getSnapshot().reveals['original-6'],true);
 assert.equal(s.getSnapshot().reveals['original-7'],undefined);
});

test('panels and method references retain full binding identities',async()=>{
 const {ResultPresentationStore}=await presentation(),s=new ResultPresentationStore();
 s.setPanel('command-A','inputs',true);s.setPanel('command-B','inputs',false);
 s.selectReference('bridge:macro:seed17','bridge:VM');
 assert.equal(s.isPanelOpen('command-A','inputs'),true);
 assert.equal(s.isPanelOpen('command-B','inputs'),false);
 assert.equal(s.getSnapshot().references['bridge:macro:seed17'],'bridge:VM');
});

test('motion claims avoid return autoplay but allow explicit visual replay',async()=>{
 const {ResultPresentationStore}=await presentation(),s=new ResultPresentationStore();
 assert.equal(s.claimMotion('score:one'),true);
 assert.equal(s.claimMotion('score:one'),false);
 assert.equal(s.replay('score:one'),true);
 assert.equal(s.claimMotion('score:one',s.getSnapshot().replays['score:one']),true);
 assert.equal(s.claimMotion('score:one',s.getSnapshot().replays['score:one']),false);
});

test('clear discards presentation only and notifies subscribers',async()=>{
 const {ResultPresentationStore}=await presentation(),s=new ResultPresentationStore();let notices=0;
 const off=s.subscribe(()=>notices++);s.selectInput(command,3);s.clear();off();s.setReveal('later',true);
 assert.equal(notices,2);assert.deepEqual(s.getSnapshot().inputs,{});
 assert.equal(s.claimMotion('score:one'),true);
});

test('new binding cancels only visual resources and rejects stale completion',async()=>{
 const {VisualEffectCoordinator}=await motion(),c=new VisualEffectCoordinator();let cancelA=0,stale=0,current=0;
 const a=c.begin('A');c.track(a,{cancel:()=>cancelA++});const b=c.begin('B');
 assert.equal(cancelA,1);assert.equal(c.settle(a,()=>stale++),false);
 assert.equal(c.settle(b,()=>current++),true);assert.equal(stale,0);assert.equal(current,1);
});

test('late visual attachment cancels immediately and explicit cleanup is idempotent',async()=>{
 const {VisualEffectCoordinator}=await motion(),c=new VisualEffectCoordinator();let count=0;
 const a=c.begin('A');c.begin('B');assert.equal(c.track(a,{cancel:()=>count++}),false);
 const b=c.begin('C');c.track(b,{cancel:()=>count++});c.cancel();c.cancel();
 assert.equal(count,2);assert.equal(c.isCurrent(b),false);
});
