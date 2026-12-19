const main = document.querySelector('#main');
const esc = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const json = value => '<pre>' + esc(JSON.stringify(value, null, 2)) + '</pre>';
const option = (value, label) => '<option value="' + esc(value) + '">' + esc(label) + '</option>';
const table = (heads, rows) => '<div class="scroll"><table><thead><tr>' + heads.map(h => '<th>'+esc(h)+'</th>').join('') +
  '</tr></thead><tbody>' + rows.map(row => '<tr>'+row.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const status = value => value ? '✓ poprawny' : '✗ błąd';
const edgeKey = e => JSON.stringify([e.from,e.event,e.guard,e.to]);
let data, runs;
let selectedScaffold = 'S01';
let graphCounter = 0;
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw Error(result.error || response.statusText);
  return result;
}
const showError = (element, error) => element.innerHTML = '<div class="error">'+esc(error.message)+'</div>';
function scaffoldSelect() {
  return '<label>Scaffold<select id="scaffold">'+data.scaffolds.map(s=>option(s.id,s.id+' · '+s.title)).join('')+'</select></label>';
}
const policySelect = () => '<label>Polityka<select id="policy">'+option('minimal_repair','Minimalna rewizja')+option('append_detect','Dopisanie i wykrycie')+'</select></label>';
function bindScaffold(callback) {
  const select = document.querySelector('#scaffold');
  select.value = selectedScaffold;
  select.onchange = () => {selectedScaffold=select.value; callback();};
}
function graph(nodes, edges, {positions={}, fsm=false, changed=new Map()}={}) {
  const id = 'graph'+(++graphCounter);
  const W=1080,H=fsm?660:490, nw=fsm?142:170, nh=fsm?44:62;
  const loc={};
  nodes.forEach((n,i)=>{
    const a=2*Math.PI*i/nodes.length-Math.PI/2;
    const fallback=[.5+.39*Math.cos(a),.5+.36*Math.sin(a)];
    const p=positions[n.id]||fallback;
    loc[n.id]=[nw/2+20+p[0]*(W-nw-40),nh/2+25+(1-p[1])*(H-nh-50)];
  });
  const grouped = new Map();
  edges.forEach(e=>{const key=[e.from,e.to].sort().join('|'); const list=grouped.get(key)||[];list.push(e);grouped.set(key,list);});
  const paths=edges.map(e=>{
    const from=loc[e.from],to=loc[e.to];if(!from||!to)return '';
    const [x,y]=from,[u,v]=to;
    const group=grouped.get([e.from,e.to].sort().join('|'));
    const offset=(group.indexOf(e)-(group.length-1)/2)*28;
    const col=e.color||changed.get(edgeKey(e))||'#647c76';
    const mark=col==='#b43e39'?'red':col==='#16834e'?'green':col==='#be7a21'?'orange':'gray';
    const marker=' marker-end="url(#'+id+mark+')"';
    const dash=e.dash?' stroke-dasharray="7 5"':'';
    const label=esc(e.label||e.event||'');
    let path,lx,ly;
    if(e.from===e.to){path='M '+(x+nw/2-5)+' '+(y-12)+' C '+(x+nw/2+65)+' '+(y-68-offset)+' '+(x+nw/2+65)+' '+(y+68+offset)+' '+(x+nw/2-5)+' '+(y+12);lx=x+nw/2+36;ly=y-18-offset;}
    else {
      const dx=u-x,dy=v-y,len=Math.hypot(dx,dy)||1;
      const scale=Math.min(nw/2/Math.max(Math.abs(dx),1),nh/2/Math.max(Math.abs(dy),1));
      const sx=x+dx*scale,sy=y+dy*scale,ex=u-dx*scale,ey=v-dy*scale;
      const bend=(e.from<e.to?1:-1)*offset;
      const cx=(x+u)/2-dy/len*bend,cy=(y+v)/2+dx/len*bend;
      path='M '+sx+' '+sy+' Q '+cx+' '+cy+' '+ex+' '+ey;lx=(sx+ex+2*cx)/4;ly=(sy+ey+2*cy)/4-7;
    }
    return '<path d="'+path+'" stroke="'+col+'" fill="none" stroke-width="1.7"'+dash+marker+'/>'+
      '<text x="'+lx+'" y="'+ly+'" fill="'+col+'" text-anchor="middle" font-size="10" paint-order="stroke" stroke="#fafcfb" stroke-width="4">'+label+'</text>';
  }).join('');
  const boxes=nodes.map(n=>{const [x,y]=loc[n.id];return '<g class="node" data-node="'+esc(n.id)+'" tabindex="0" role="button" aria-label="'+esc(n.id)+'"><rect x="'+(x-nw/2)+'" y="'+(y-nh/2)+'" width="'+nw+'" height="'+nh+'" rx="8" fill="'+(n.fill||'#fff')+'" stroke="'+(n.stroke||'#8ca39a')+'"/><text x="'+x+'" y="'+(y-2)+'" text-anchor="middle" font-size="'+(fsm?12:11)+'" fill="#203238">'+esc(n.id)+'</text><text x="'+x+'" y="'+(y+14)+'" font-size="10" text-anchor="middle" fill="#506c63">'+esc(n.caption||'')+'</text></g>';}).join('');
  const marks = Object.entries({red:'#b43e39',green:'#16834e',orange:'#be7a21',gray:'#647c76'}).map(([k,c])=>'<marker id="'+id+k+'" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="'+c+'"/></marker>').join('');
  return '<svg class="graph" viewBox="0 0 '+W+' '+H+'" aria-label="Graf"><defs>'+marks+'</defs>'+paths+boxes+'</svg>';
}
function bindNodes(container, callback) {
  container.querySelectorAll('[data-node]').forEach(n=>{
    n.onclick=()=>callback(n.dataset.node);
    n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();callback(n.dataset.node);}};
  });
}
function fsmGraph(machine, edges=machine.transitions, changed=new Map()) {
  const states = [...new Set(edges.flatMap(e=>[e.from,e.to]))];
  return graph((states.length?states:machine.states).map(id=>({id,caption:id===machine.initial?'początkowy':machine.final.includes(id)?'końcowy':''})),edges.map(e=>({...e,label:e.event+(e.guard?' ['+e.guard+']':'')})),{fsm:true,changed});
}
function assumeGraph(scaffold, state, removed=[]) {
  const assumptions=state.A, proofs=state.D.conclusions, conflicts=new Set(state.D.conflicts.flatMap(c=>c.assumption_ids));
  const nodes=scaffold.nodes.map(id=>{
    const yes='fact:'+id+':true' in proofs,no='fact:'+id+':false' in proofs;
    const facts=assumptions.filter(a=>a.statement.type==='fact'&&a.statement.node===id);
    const fresh=facts.some(a=>a.id==='DELTA');
    return {id,caption:(facts.map(a=>a.id).join(', ')||'wniosek')+' · '+(yes&&no?'true / false':yes?'true':no?'false':'?'),
      fill:yes&&no?'#fce0dd':fresh?'#d9f3dd':yes?'#e7f2eb':no?'#ffebd4':'#fff',stroke:yes&&no?'#b43e39':fresh?'#16834e':'#8ca39a'};
  });
  const relations=[...assumptions,...scaffold.assumptions.filter(a=>removed.includes(a.id))].filter(a=>a.statement.type!=='fact');
  const audit=['audit_event_received','audit_recorded','audit_trace_available'];
  const fresh=data.cases.find(c=>c.scaffold===scaffold.id&&c.kind==='compatible')?.change.statement.node;
  const effect=scaffold.assumptions.find(a=>a.statement.type==='requires'&&a.statement.from===fresh)?.statement.to;
  const positions={};
  audit.forEach((id,i)=>positions[id]=[.12+i*.38,.22]);
  if(fresh&&effect){positions[fresh]=[.25,.04];positions[effect]=[.75,.04];}
  const rest=scaffold.nodes.filter(n=>!audit.includes(n)&&n!==fresh&&n!==effect);
  rest.forEach((id,i)=>{
    const angle=Math.PI/2+i*2*Math.PI/rest.length;
    positions[id]=[.5+.35*Math.cos(angle),.66+.23*Math.sin(angle)];
  });
  Object.assign(positions,scaffold.layout||{});
  return graph(nodes,relations.map(a=>({...a.statement,label:a.id+' '+a.statement.type+(a.statement.when?' · '+a.statement.when:''),dash:a.status==='inferred'||removed.includes(a.id)||!!(a.statement.when&&!proofs['fact:'+a.statement.when+':true']),color:conflicts.has(a.id)||removed.includes(a.id)?'#b43e39':a.status==='inferred'?'#be7a21':'#647c76'})),{positions});
}
function datasetView() {
  const s=data.system,m=s.model;
  main.innerHTML='<h1>Dataset zamówień</h1><p class="muted">Jedna maszyna stanów i lokalne grafy ograniczeń.</p><div class="metrics">'+
    [[m.states.length,'stanów'],[s.vocabulary.events.length,'akcji'],[m.transitions.length,'przejść'],[data.scaffolds.length,'scaffoldów'],[data.cases.length,'zgłoszeń']].map(([n,l])=>'<div class="metric"><b>'+n+'</b>'+l+'</div>').join('')+'</div>'+
    '<section class="panel"><h2>Maszyna stanów</h2><div class="controls"><label>Stan<select id="state">'+option('','Wszystkie stany')+m.states.map(v=>option(v,v)).join('')+'</select></label><label>Akcja<select id="event">'+option('','Wszystkie akcje')+s.vocabulary.events.map(v=>option(v,v)).join('')+'</select></label>'+scaffoldSelect()+'<button id="scope">Powiązane przejścia scaffoldu</button></div><div id="fsm"></div><div class="detail" id="nodeinfo">Kliknij stan, aby zobaczyć jego przejścia.</div></section>'+
    '<section class="panel"><h2>Przypadki testowe</h2>'+table(['ID','Scaffold','Rodzaj','Zgłoszenie','Nowy fakt'],data.cases.map(c=>[c.id,c.scaffold,c.kind,data.requests[c.scaffold].tickets[c.kind],c.change.statement.node+' = '+c.change.statement.value]))+'</section>';
  let scoped=true;document.querySelector('#scope').classList.add('selected');
  function draw(){
    const state=document.querySelector('#state').value,event=document.querySelector('#event').value;
    const linked=new Set(data.system.nodes.filter(n=>data.scaffolds.find(s=>s.id===selectedScaffold).nodes.includes(n.id)).map(n=>n.state).filter(Boolean));
    for(const p of data.procedures[selectedScaffold])for(const e of [...p.add,...p.remove])linked.add(e[0]);
    const edges=m.transitions.filter(e=>(!state||[e.from,e.to].includes(state))&&(!event||e.event===event)&&(!scoped||linked.has(e.from)));
    const panel=document.querySelector('#fsm');panel.innerHTML=fsmGraph(m,edges)+table(['Z','Akcja','Warunek','Do'],edges.map(e=>[e.from,e.event,e.guard,e.to]));
    bindNodes(panel,id=>{document.querySelector('#state').value=id;draw();document.querySelector('#nodeinfo').textContent=id+' · '+m.transitions.filter(e=>e.from===id).length+' przejść wychodzących';});
  }
  bindScaffold(draw);document.querySelector('#state').onchange=draw;document.querySelector('#event').onchange=draw;
  document.querySelector('#scope').onclick=e=>{scoped=!scoped;e.target.classList.toggle('selected',scoped);draw();};draw();
}
function revisionView(scaffoldOnly=false) {
  main.innerHTML='<h1>'+(scaffoldOnly?'Scaffoldy':'Rewizja krok po kroku')+'</h1><div class="controls">'+scaffoldSelect()+
    '<label>Przypadek<select id="case"></select></label>'+policySelect()+'</div><div id="revision-content"></div>';
  const cases=document.querySelector('#case');
  async function draw(){
    const panel=document.querySelector('#revision-content');panel.textContent='Obliczanie rewizji…';
    try {
      const r=await api('/api/revision',{case:cases.value,policy:document.querySelector('#policy').value});
      if(!panel.isConnected)return;
      renderRevision(panel,r,scaffoldOnly);
    }catch(e){showError(panel,e);}
  }
  function update(){cases.innerHTML=data.cases.filter(c=>c.scaffold===selectedScaffold).map(c=>option(c.id,c.kind)).join('');draw();}
  bindScaffold(update);cases.onchange=draw;document.querySelector('#policy').onchange=draw;update();
}
function renderRevision(panel,r,scaffoldOnly=false) {
  const s=r.scaffold,v=r.revision,d=r.directive;
  // Base evaluation is supplied by the backend for all views.
  const stages=[r.base_graph,v.candidate_before,v.candidate_after,v.approved];
  const labels=['Baza','Po dodaniu faktu','Po próbie naprawy','Zatwierdzony graf'];
  panel.innerHTML='<section class="panel"><h2>'+esc(s.id+' · '+s.title)+'</h2><p>'+esc(r.ticket||data.requests[s.id].tickets[r.case.kind])+'</p>'+
   '<div class="stepbar">'+labels.map((l,i)=>'<button data-step="'+i+'">'+l+'</button>').join('')+'</div><div id="assume"></div><div class="detail" id="assumeinfo">Kliknij węzeł, aby zobaczyć jego definicję.</div>'+
   '<div class="legend"><span>🟠 hipoteza (linia przerywana)</span><span>🔴 konflikt lub wycofanie</span><span>🟢 nowy fakt</span><span>? brak dowodu</span></div></section>'+
   '<div class="grid"><section class="panel"><h2>Wynik rewizji</h2><strong>'+esc(d.decision)+' · '+esc(d.conflict)+'</strong>'+json(d)+'<p>Koszt: '+esc(v.repair_cost)+'</p><h3>Wszystkie minimalne naprawy</h3>'+json(v.optimal_repairs)+'<h3>Rdzenie konfliktu</h3>'+json(v.candidate_before.D.conflicts)+'</section>'+
   '<section class="panel"><h2>Aktywna procedura</h2><p>'+esc(r.procedure?.instruction||'Zmiana wstrzymana')+'</p>'+
   (r.procedure?table(['Operacja','Z','Akcja','Guard','Do'],['add','remove'].flatMap(k=>r.procedure[k].map(e=>[k,...e]))):'')+'</section></div>'+
   '<section class="panel"><h2>Zmiana FSM '+(r.attempts.length?'z odpowiedzi modelu':'według procedury')+'</h2><div id="diff"></div></section>'+
   (r.attempts.length?'<section class="panel"><h2>Próby modelu</h2><p class="'+(r.attempts.at(-1).errors.length?'bad':'good')+'">'+(r.attempts.at(-1).errors.length?'Edycja odrzucona. Maszyna bazowa zachowana.':'Edycja zgodna z procedurą i walidacją FSM.')+'</p>'+r.attempts.map((a,i)=>'<details '+(i===r.attempts.length-1?'open':'')+'><summary>Próba '+(i+1)+' · '+status(!a.errors.length)+'</summary>'+json(a.errors)+json(a.call)+'<details><summary>Prompt</summary>'+json(a.prompt)+'</details></details>').join('')+'</section>':'');
  function step(index){
    const state=stages[index];if(!state)return;
    const el=panel.querySelector('#assume');el.innerHTML=assumeGraph(s,state,index>=2?v.removed:[])+
      '<p class="'+(state.D.consistent?'good':'bad')+'">'+(state.D.consistent?'Graf spójny':'Konflikt')+'</p>'+
      table(['ID','Status','Założenie'],state.A.map(a=>[a.id,a.status,JSON.stringify(a.statement)]));
    panel.querySelectorAll('[data-step]').forEach(b=>b.classList.toggle('selected',Number(b.dataset.step)===index));
    bindNodes(el,id=>panel.querySelector('#assumeinfo').textContent=JSON.stringify(data.system.nodes.find(n=>n.id===id)));
  }
  panel.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>step(Number(b.dataset.step)));step(scaffoldOnly?0:1);
  const baseEdges=r.base_machine.transitions;
  let adds=[],drops=[];
  if(r.attempts.length){
    const old=new Map(baseEdges.map(e=>[edgeKey(e),e])),next=new Map(r.approved_machine.transitions.map(e=>[edgeKey(e),e]));
    adds=[...next].filter(([k])=>!old.has(k)).map(([,e])=>e);drops=[...old].filter(([k])=>!next.has(k)).map(([,e])=>e);
  }else if(r.procedure){const convert=e=>({from:e[0],event:e[1],guard:e[2],to:e[3]});adds=r.procedure.add.map(convert);drops=r.procedure.remove.map(convert);}
  const changed=new Map([...adds.map(e=>[edgeKey(e),'#16834e']),...drops.map(e=>[edgeKey(e),'#b43e39'])]);
  panel.querySelector('#diff').innerHTML=adds.length||drops.length?fsmGraph(r.base_machine,[...adds,...drops],changed)+table(['Operacja','Z','Akcja','Warunek','Do'],[...adds.map(e=>['Dodaj',e.from,e.event,e.guard,e.to]),...drops.map(e=>['Usuń',e.from,e.event,e.guard,e.to])]):'<p>Brak zmian w zatwierdzonej maszynie.</p>';
}
async function compareView() {
  main.innerHTML='<h1>Porównanie eksperymentów</h1><p class="muted">Zapisane odpowiedzi i metryki poszczególnych prób.</p><div class="controls"><label>Przebieg<select id="run">'+Object.keys(runs).reverse().map(n=>option(n,n)).join('')+'</select></label><button id="refresh">Odśwież</button></div><div id="run-detail"></div>';
  if(!Object.keys(runs).length){document.querySelector('#run-detail').textContent='Brak zapisanych eksperymentów.';return;}
  const select=document.querySelector('#run');
  if(runs.gemma_revised_full)select.value='gemma_revised_full';
  async function load(){
    const panel=document.querySelector('#run-detail');panel.textContent='Wczytywanie prób…';
    try {
      const r=await api('/api/run?name='+encodeURIComponent(select.value));if(!panel.isConnected)return;
      const contexts=r.config.contexts;
      let baselineSummary='';
      if(contexts.includes('graph_guided')&&runs.gemma_revised_full&&select.value!=='gemma_revised_full'){
        const baseline=await api('/api/run?name=gemma_revised_full');
        if(!panel.isConnected)return;
        const sameModel=JSON.stringify(baseline.config.llm)===JSON.stringify(r.config.llm);
        const sameCases=JSON.stringify(baseline.data.cases)===JSON.stringify(r.data.cases);
        const sameSystem=JSON.stringify(baseline.data.system)===JSON.stringify(r.data.system);
        const sameScaffolds=JSON.stringify(baseline.data.scaffolds)===JSON.stringify(r.data.scaffolds);
        if(sameModel&&sameCases&&sameSystem&&sameScaffolds){
          const key=x=>[x.case,x.policy,x.seed].join('|');
          const previous=new Map(baseline.records.filter(x=>x.context==='graph_revised').map(x=>[key(x),x]));
          const pairs=r.records.filter(x=>x.context==='graph_guided'&&previous.has(key(x))).map(x=>[previous.get(key(x)),x]);
          baselineSummary='<h3>Porównanie z pełnym przebiegiem graph_revised</h3>'+table(['Pary','Oba poprawne','Tylko guided','Tylko revised','Oba błędne'],[[pairs.length,
            ...[[true,true],[false,true],[true,false],[false,false]].map(([a,b])=>pairs.filter(([x,y])=>x.metrics.success===a&&y.metrics.success===b).length)]]);
        }
      }
      panel.innerHTML='<section class="panel"><h2>Wyniki zbiorcze</h2><p>'+esc(r.config.llm.model)+' · '+r.records.length+' zapisanych prób</p>'+
        contexts.map(c=>{const a=r.records.filter(x=>x.context===c),n=a.filter(x=>x.metrics.success).length;return '<p><strong>'+esc(c)+'</strong> · '+n+'/'+a.length+'</p><div class="bar"><i style="width:'+(a.length?100*n/a.length:0)+'%"></i></div>';}).join('')+
        table(['Wariant','Polityka','Klasa zmiany','Sukces'],contexts.flatMap(c=>r.config.policies.flatMap(p=>['compatible','inferred','required'].map(k=>{const a=r.records.filter(x=>x.context===c&&x.policy===p&&x.kind===k);return[c,p,k,a.filter(x=>x.metrics.success).length+'/'+a.length];}))))+
        baselineSummary+'</section><section class="panel"><h2>Szczegóły prób</h2><div class="controls"><label>Przypadek<select id="trial-case">'+r.data.cases.map(c=>option(c.id,c.id)).join('')+'</select></label><label>Polityka<select id="trial-policy">'+r.config.policies.map(p=>option(p,p)).join('')+'</select></label><label>Powtórzenie<select id="trial-rep">'+Array.from({length:r.config.reps},(_,i)=>option(i,i)).join('')+'</select></label></div><div id="trial-detail"></div></section>';
      const draw=()=>{
        const c=panel.querySelector('#trial-case').value,p=panel.querySelector('#trial-policy').value,rep=Number(panel.querySelector('#trial-rep').value);
        const a=r.records.filter(x=>x.case===c&&x.policy===p&&x.rep===rep);
        panel.querySelector('#trial-detail').innerHTML=table(['Wariant','Klasa','Decyzja','Rewizja','FSM','Sukces','Czas (s)'],a.map(x=>[x.context,...['classification_correct','decision_correct','graph_correct','fsm_correct','success'].map(k=>status(x.metrics[k])),x.call.seconds]))+
        a.map(x=>{
          const adds=x.proposal?.add||[],drops=x.proposal?.remove||[];
          const changes=new Map([...adds.map(e=>[edgeKey(e),'#16834e']),...drops.map(e=>[edgeKey(e),'#b43e39'])]);
          const visual=adds.length||drops.length?fsmGraph(r.data.system.model,[...adds,...drops],changes):'<p>Brak proponowanych edycji przejść.</p>';
          return '<details><summary>'+esc(x.context)+' · '+status(x.metrics.success)+'</summary>'+visual+json(x.proposal)+
          '<h3>Wzorzec FSM (dla wdrożenia)</h3>'+json(r.data.fsm_gold[c])+'<h3>Różnice i walidacja</h3>'+json(x.metrics)+json(x.errors)+
          '<details><summary>Prompt i odpowiedź</summary>'+json(x.prompt)+json(x.call)+json(x.attempts||[])+'</details></details>';}).join('');
      };
      for(const id of ['trial-case','trial-policy','trial-rep'])panel.querySelector('#'+id).onchange=draw;
      if(r.records.length)panel.querySelector('#trial-case').value=r.records[0].case;draw();
    }catch(e){showError(panel,e);}
  }
  select.onchange=load;document.querySelector('#refresh').onclick=async()=>{runs=await api('/api/runs');compareView();};load();
}
function customView() {
  main.innerHTML='<h1>Własne zgłoszenie</h1><p class="muted">Wpisz zmianę w obszarze zamówień. Gemma rozpozna fakt, a algorytm oceni jego skutki.</p>'+
    '<section class="panel"><label for="ticket">Treść zgłoszenia</label><textarea id="ticket" maxlength="4000" placeholder="Chcemy wysyłać paczki za pobraniem, bez potwierdzenia płatności."></textarea><div class="controls">'+policySelect()+'<button class="primary" id="interpret">Interpretuj zgłoszenie</button></div>'+
    '<div id="interpretation"></div></section><div id="custom-result"></div>';
  const ticket=document.querySelector('#ticket'),button=document.querySelector('#interpret'),panel=document.querySelector('#interpretation'),out=document.querySelector('#custom-result');
  button.onclick=async()=>{
    button.disabled=true;panel.textContent='Gemma interpretuje zgłoszenie…';out.innerHTML='';
    const text=ticket.value;
    try {
      const r=await api('/api/interpret',{ticket:text});if(!panel.isConnected)return;
      if(r.status!=='recognized'){panel.innerHTML='<p class="bad">'+esc(r.message)+'</p><details><summary>Obsługiwane zgłoszenia</summary>'+table(['Scaffold','Przykład'],data.cases.map(c=>[c.scaffold,data.requests[c.scaffold].tickets[c.kind]]))+'</details>';return;}
      panel.innerHTML='<h2>Interpretacja do zatwierdzenia</h2>'+json({scaffold:r.scaffold,node:r.node,value:r.value})+'<p>'+esc(r.message)+'</p><button class="primary" id="confirm">Zatwierdź i wykonaj próbę</button>';
      panel.querySelector('#confirm').onclick=async e=>{
        if(ticket.value!==text){panel.textContent='Treść zmieniła się. Ponownie zinterpretuj zgłoszenie.';return;}
        e.target.disabled=true;button.disabled=true;out.textContent='Rewizja i generowanie edycji FSM…';
        try {const result=await api('/api/apply',{intent:r,ticket:text,policy:document.querySelector('#policy').value});if(out.isConnected)renderRevision(out,result);}
        catch(error){showError(out,error);}finally{e.target.disabled=false;button.disabled=false;}
      };
    }catch(e){showError(panel,e);}finally{button.disabled=false;}
  };
}
async function navigate(view) {
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('selected',b.dataset.view===view));
  if(view==='dataset')datasetView();
  if(view==='scaffold'||view==='revision')revisionView(view==='scaffold');
  if(view==='compare')compareView();
  if(view==='custom')customView();
}
(async()=>{
  try { [data,runs]=await Promise.all([api('/api/data'),api('/api/runs')]);document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>navigate(b.dataset.view));navigate('dataset'); }
  catch(e){showError(main,e);}
})();
