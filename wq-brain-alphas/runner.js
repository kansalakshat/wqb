// 1) START — paste into one browser_evaluate in the dedicated job tab. Edit IDEAS.
//    Each idea: string, or {expr, settings:{...overrides}}.
async () => {
  const IDEAS = [
    // 'group_rank(ts_backfill(FIELD, 60) / close, subindustry) * rank(ts_rank(ts_backfill(FIELD, 60), 120))',
  ];
  const API = 'https://api.worldquantbrain.com';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  window.__S = window.__S || {instrumentType:'EQUITY', region:'USA', universe:'TOP3000', delay:1, decay:0,
    neutralization:'SUBINDUSTRY', truncation:0.08, pasteurization:'ON', unitHandling:'VERIFY',
    nanHandling:'OFF', language:'FASTEXPR', visualization:false};
  window.__res = window.__res || [];
  window.__queue = window.__queue || [];
  window.__runOne = async it => {
    try {
      for (;;) {
        const r = await fetch(API + '/simulations', {method:'POST', credentials:'include',
          headers:{'Content-Type':'application/json'},
          body: JSON.stringify({type:'REGULAR', settings:{...window.__S, ...(it.settings||{})}, regular:it.expr})});
        if (r.status === 429) { it.status = 'waiting slot'; await sleep(10000); continue; }
        it.loc = r.headers.get('Location');
        if (!it.loc) { it.status = 'post ' + r.status + ' ' + (await r.text()).slice(0, 200); return; }
        break;
      }
      it.status = 'running';
      for (;;) {
        await sleep(5000);
        const p = await fetch(it.loc, {credentials:'include'});
        if (p.status === 429) continue;
        const j = await p.json().catch(() => ({}));
        if (j.alpha) { it.alpha = j.alpha; break; }
        if (j.status && !['RUNNING','COMPLETE','WARNING'].includes(j.status)) {
          it.status = 'sim ' + j.status + ' ' + (j.message || '').slice(0, 200); return; }
      }
      let a;
      for (let t = 0; t < 5 && !a; t++) {
        const q = await fetch(API + '/alphas/' + it.alpha, {credentials:'include'});
        if (q.status === 200) a = await q.json(); else await sleep(3000);
      }
      const is = a.is || {};
      Object.assign(it, {sharpe:is.sharpe, fitness:is.fitness, turnover:is.turnover, returns:is.returns,
        fails:(is.checks||[]).filter(c => c.result === 'FAIL').map(c => c.name + ':' + c.value + '/' + c.limit),
        status:'done'});
    } catch (e) { it.status = 'error ' + e; }
  };
  const add = IDEAS.map(x => ({status:'queued', ...(typeof x === 'string' ? {expr:x} : x)}));
  window.__queue.push(...add); window.__res.push(...add);
  if (!window.__workers) {
    window.__workers = 3; // ponytail: matches the ~3-slot account limit; raise if the account gets more
    for (let i = 0; i < 3; i++) (async () => { for (;;) {
      const it = window.__queue.find(x => x.status === 'queued');
      if (!it) { await sleep(5000); continue; }
      it.status = 'claimed'; await window.__runOne(it);
    } })();
  }
  return 'started';
}

// 2) POLL — re-run as often as needed; returns as soon as a new result lands (max ~110 s).
async () => {
  window.__res.forEach(r => { if (r.status === 'done') r.seen = true; });
  const t = Date.now();
  while (Date.now() - t < 110000 && !window.__res.some(r => r.status === 'done' && !r.seen))
    await new Promise(r => setTimeout(r, 3000));
  return window.__res.map(r => [r.status.slice(0, 60), r.sharpe, r.fitness, r.turnover, r.returns,
    (r.fails || []).join(';'), r.alpha, r.expr]);
}

// 3) QUEUE MORE at the front:  window.__queue.unshift(...items); window.__res.push(...items);
//    SKIP:                     item.status = 'skipped'   (workers only pick 'queued')
