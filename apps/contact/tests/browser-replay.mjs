// Browser-only QA transport. Never imported by the application or build.
// Reuses one retained native result; request rebinding is explicitly a fixture.
export function replayInstaller(retained, geometryFixtures = []) {
  if (location.hostname !== '127.0.0.1') throw new Error('QA replay is localhost-only');
  const originalFetch = window.fetch.bind(window);
  const ids = new Set([retained.request_id, ...JSON.parse(sessionStorage.getItem('contact-qa-replay-ids') || '[]')]);
  const geometry = new Map(geometryFixtures.map(result => [result.request_id, result]));
  const state = { postsIntercepted: 0, nativePostsForwarded: 0, jobReads: 0, hold: false, release: null };
  window.__contactReplay = state;
  const response = (value, status = 200) => new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
  const job = id => {
    const result = structuredClone(retained);
    result.request_id = id;
    result.views.forEach(view => { view.id = id + ':' + view.index; });
    return { id, task_id: result.task_id, status: 'completed', result, wall_seconds: result.timing.total_seconds };
  };
  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    const method = String(init.method || 'GET').toUpperCase();
    if (url.origin === location.origin && url.pathname.startsWith('/api/demo/')) {
      if (method !== 'GET') {
        state.postsIntercepted++;
        if (url.pathname !== '/api/demo/jobs' || method !== 'POST') return response({error:'QA blocks all native mutations'}, 403);
        const body = JSON.parse(init.body || '{}');
        const bytes = Uint8Array.from(atob(body.data_base64 || ''), x => x.charCodeAt(0));
        const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), x => x.toString(16).padStart(2, '0')).join('');
        if (body.task_id !== retained.task_id || digest !== retained.input.sha256 || !/^[a-f0-9]{32}$/.test(body.command_id || '')) return response({error:'QA fixture does not match this input'}, 422);
        ids.add(body.command_id);
        sessionStorage.setItem('contact-qa-replay-ids', JSON.stringify([...ids].slice(-8)));
        if (state.hold) await new Promise(resolve => { state.release = resolve; });
        return response(job(body.command_id));
      }
      if (url.pathname.startsWith('/api/demo/jobs/')) {
        state.jobReads++;
        const id = url.pathname.split('/').at(-1);
        if (geometry.has(id)) {
          const result = geometry.get(id);
          return response({id, task_id:result.task_id, status:'completed', result, wall_seconds:0});
        }
        return ids.has(id) ? response(job(id)) : response({error:'No retained QA fixture for this job'}, 404);
      }
    }
    return originalFetch(input, init);
  };
  document.addEventListener('DOMContentLoaded', () => {
    const note = document.createElement('div');
    note.id = 'qa-replay-notice';
    note.textContent = geometryFixtures.length ? 'SYNTHETIC geometry QA · no inference · not research evidence' : 'QA replay · retained output · no new inference';
    note.style.cssText = 'position:fixed;right:8px;bottom:2px;z-index:99999;font:10px monospace;color:#594e6a;background:#f2edf5;padding:2px 5px;pointer-events:none';
    document.body.append(note);
  });
}

export function measurePage() {
  const rect = node => {
    if (!node) return null;
    const r = node.getBoundingClientRect();
    return { x:r.x, y:r.y, width:r.width, height:r.height, bottom:r.bottom, right:r.right, visible:r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth };
  };
  const h = document.querySelector('h1');
  const style = h && getComputedStyle(h);
  const rows = [...document.querySelectorAll('tr[data-stage-id]')];
  const list = document.querySelector('.ev-atlas-index');
  const lr = list?.getBoundingClientRect();
  const main = document.getElementById('main-workspace');
  const mr = main?.getBoundingClientRect();
  const visibleInWork = node => {
    const r = node.getBoundingClientRect();
    return r.top >= Math.max(mr?.top || 0, 0) && r.bottom <= Math.min(mr?.bottom || innerHeight, innerHeight) && r.left >= 0 && r.right <= innerWidth;
  };
  return {
    route:location.hash, viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio},
    body:{width:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight},
    workspace:{rect:rect(main),scrollTop:main?.scrollTop,scrollHeight:main?.scrollHeight},
    heading:{rect:rect(h),family:style?.fontFamily,size:style?.fontSize,weight:style?.fontWeight,fontStyle:style?.fontStyle},
    fonts:[...document.fonts].map(f=>({family:f.family,style:f.style,status:f.status})),
    strip:rect(document.querySelector('.working-strip')),
    effects:[...document.querySelectorAll('.ev-effect-row')].map(rect),
    visibleEffects:[...document.querySelectorAll('.ev-effect-row')].filter(visibleInWork).length,
    outcome:rect(document.querySelector('.ev-teaching-ledger, .ev-paired-outcomes, .ev-outcome-ledger')),
    teaching:{scope:rect(document.querySelector('.ev-teaching-scope')),chart:rect(document.querySelector('.ev-teaching-chart')),interpretation:rect(document.querySelector('.ev-teaching-interpretation')),counts:[...document.querySelectorAll('[data-paired-outcome]')].map(rect),context:document.querySelector('.ev-teaching-scope')?.textContent},
    atlas:{rows:rows.length,fullyVisible:rows.filter(n=>{const r=n.getBoundingClientRect();return visibleInWork(n)&&r.top>=Math.max(lr?.top||0,0)&&r.bottom<=Math.min(lr?.bottom||innerHeight,innerHeight);}).length,firstRows:rows.slice(0,14).map(rect),list:rect(list),detail:rect(document.querySelector('.ev-atlas-detail'))},
    views:{workspace:rect(document.querySelector('.view-workspace')),source:rect(document.querySelector('.source-plate')),inputs:[...document.querySelectorAll('.view-plate')].map(rect),branch:rect(document.querySelector('.branch-ledger'))},
    replay:window.__contactReplay ? {postsIntercepted:window.__contactReplay.postsIntercepted,nativePostsForwarded:window.__contactReplay.nativePostsForwarded,jobReads:window.__contactReplay.jobReads} : null
  };
}
