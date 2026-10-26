import {accessSync,constants} from 'node:fs';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';

/** Same Python selection as the teammate setup, with no private-worktree path.
 * An explicit invalid override must fail, not silently choose another runtime. */
export function resolveFixturePython(root:string,configured=process.env.LEAF_PYTHON){
 if(configured)return configured;
 const local=join(root,'.venv','bin','python');
 try{accessSync(local,constants.X_OK);return local;}catch{return 'python3';}
}

/** Read the genuine pinned saved evidence. Missing pack/runtime remains an
 * error; this helper never generates, mocks or skips a scientific result. */
export function readTomatoReviewFixture(root:string){
 return JSON.parse(execFileSync(resolveFixturePython(root),['-B','-c',
  'import json; from leaflab.app.tomato_review import TomatoReviewService; print(json.dumps(TomatoReviewService(".").read()))',
 ],{cwd:root,env:{...process.env,PYTHONPATH:join(root,'src'),PYTHONDONTWRITEBYTECODE:'1'},encoding:'utf8'}));
}
