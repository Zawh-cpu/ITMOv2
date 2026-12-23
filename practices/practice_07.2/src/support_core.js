'use strict';
const SUPPORT_MODELS = ['gpt-4.1-mini','gpt-4o-mini'];
function safeModel(model) {
  if (!SUPPORT_MODELS.includes(model) || /astra/i.test(model)) throw new Error('Forbidden model');
  return model;
}
function unwrap(value) {
  const result = value.output ?? value.text ?? value;
  return typeof result === 'string' ? JSON.parse(result) : result;
}
function normalizeIssue(event, repository, reviewer) {
  const b=event.body || {};
  if(event.headers?.['x-github-event']!=='issues'||b.action!=='opened'||b.repository?.full_name!==repository||b.issue?.pull_request) return null;
  const i=b.issue;
  if(!i?.id||!Number.isSafeInteger(i.number)||!i.user?.login) throw new Error('Invalid issue metadata');
  return {issue_id:String(i.id),issue_number:i.number,repository,title:i.title||'',body:i.body||'',
    author:i.user.login,reviewer,association:i.author_association||'NONE',
    autofix:i.user.login===reviewer && (i.labels||[]).some(l=>(l.name||l)==='ai-autofix'),
    delivery_id:event.headers['x-github-delivery']||''};
}
function classification(value) {
  const r=unwrap(value);
  if(typeof r.confidence!=='number'||!Number.isFinite(r.confidence)||r.confidence<0||r.confidence>1) throw new Error('Invalid confidence');
  const recognized=['bug','task','feature'].includes(r.type);
  const route=recognized && r.confidence>=0.8 ? r.type : 'unknown';
  return {type:recognized?r.type:'unknown',confidence:r.confidence,route,label:route==='unknown'?'needs-triage':route};
}
function issueReply(ctx) {
  if(ctx.route==='unknown') throw new Error('Unknown issues must never receive comments');
  const welcome=['NONE','FIRST_TIMER','FIRST_TIME_CONTRIBUTOR'].includes(ctx.association)
    ? `Привет, @${ctx.author}! Спасибо за обращение. Рекомендации: https://github.com/${ctx.repository}/blob/HEAD/CONTRIBUTING.md\n\n` : '';
  return welcome+`AI-классификация: **${ctx.type}** (confidence ${ctx.confidence.toFixed(2)}). Обращение передано в соответствующую категорию.\n\n<!-- practice72:${ctx.issue_id} -->`;
}
function period(input, repository) {
  const end=new Date(input.period_end||input.timestamp||Date.now());
  if(!Number.isFinite(end.getTime())) throw new Error('Invalid report date');
  end.setUTCSeconds(0,0);
  const start=new Date(end.getTime()-7*86400000);
  const previousStart=new Date(start.getTime()-7*86400000);
  const key=(a,b)=>repository+'|'+a.toISOString()+'|'+b.toISOString();
  return {repository,period_start:start.toISOString(),period_end:end.toISOString(),
    snapshot_key:key(start,end),previous_key:key(previousStart,start)};
}
function searchItems(pages) {
  if(!pages.length) throw new Error('No GitHub Search response');
  const total=pages[0].total_count;
  if(!Number.isSafeInteger(total)||total>1000||pages.some(p=>p.incomplete_results||p.total_count!==total)) throw new Error('Incomplete GitHub Search results');
  const map=new Map();
  for(const page of pages) {
    if(!Array.isArray(page.items)) throw new Error('Invalid Search items');
    for(const item of page.items) map.set(String(item.id),item);
  }
  if(map.size!==total) throw new Error('Pagination did not return all matches');
  return [...map.values()];
}
function searchQuery(ctx, metric) {
  const field={issues_created:'created',issues_closed:'closed',prs_created:'created',prs_merged:'merged'}[metric];
  if(!field) throw new Error('Invalid metric');
  const last=new Date(new Date(ctx.period_end).getTime()-1000).toISOString().replace('.000Z','Z');
  const first=ctx.period_start.replace('.000Z','Z');
  return `repo:${ctx.repository} is:${metric.startsWith('issues_')?'issue':'pr'} ${field}:${first}..${last}`;
}
function issueType(issue) {
  const labels=(issue.labels||[]).map(l=>l.name||l);
  if(labels.includes('needs-triage')) return 'unknown';
  const types=['bug','task','feature'].filter(t=>labels.includes(t)||t==='feature'&&labels.includes('feature-request'));
  return types.length===1?types[0]:'unknown';
}
function statistics(datasets) {
  const metrics={issues_created:datasets.issues_created,issues_closed:datasets.issues_closed,
    prs_created:datasets.prs_created,prs_merged:datasets.prs_merged};
  const totals={},by_type={},by_author={};
  for(const [metric,items] of Object.entries(metrics)) {
    if(!Array.isArray(items)) throw new Error('Missing dataset '+metric);
    totals[metric]=items.length;
    for(const item of items) {
      const isPr=!!item.pull_request;
      if(metric.startsWith('issues_')&&isPr || metric.startsWith('prs_')&&!isPr) throw new Error('Issue/PR dataset mismatch');
      const type=isPr?'pull_request':issueType(item);
      const author=item.user?.login||'unknown';
      for(const [target,key] of [[by_type,type],[by_author,author]]) {
        target[key] ||= {issues_created:0,issues_closed:0,prs_created:0,prs_merged:0};
        target[key][metric]++;
      }
    }
  }
  return {totals,by_type,by_author};
}
function compare(current, previousRow) {
  if(!previousRow?.stats_json) return {available:false,reason:'Нет снимка предыдущего периода',totals:null,by_type:{},by_author:{}};
  const previous=JSON.parse(previousRow.stats_json);
  function subtract(a,b) {
    const out={};
    for(const k of new Set([...Object.keys(a||{}),...Object.keys(b||{})])) {
      const av=a?.[k]??0,bv=b?.[k]??0;
      out[k]=typeof av==='object'||typeof bv==='object'?subtract(av||{},bv||{}):av-bv;
    }
    return out;
  }
  return {available:true,previous_source:previousRow.source,totals:subtract(current.totals,previous.totals),
    by_type:subtract(current.by_type,previous.by_type),by_author:subtract(current.by_author,previous.by_author)};
}
function escapeHtml(text) {
  return String(text??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function reportHtml(ctx, annotation) {
  if(typeof annotation!=='string'||!annotation.trim()) throw new Error('Missing AI annotation');
  const metrics=['issues_created','issues_closed','prs_created','prs_merged'];
  const delta=v=>v>0?'+'+v:String(v);
  function table(title,rows,deltas) {
    const body=Object.entries(rows).sort(([a],[b])=>a.localeCompare(b)).map(([key,row])=>'<tr><th>'+escapeHtml(key)+'</th>'+metrics.map(m=>'<td>'+row[m]+(ctx.delta.available?' (Δ '+delta(deltas?.[key]?.[m]||0)+')':'')+'</td>').join('')+'</tr>').join('');
    return '<h2>'+title+'</h2><table border="1" cellpadding="8"><tr><th>Группа</th>'+metrics.map(m=>'<th>'+m+'</th>').join('')+'</tr>'+body+'</table>';
  }
  return '<!doctype html><html lang="ru"><meta charset="utf-8"><body style="font-family:Arial,sans-serif">'+
    '<h1>Еженедельная статистика GitHub</h1><p>'+escapeHtml(ctx.repository)+'</p><p>'+escapeHtml(ctx.period_start)+' ≤ событие &lt; '+escapeHtml(ctx.period_end)+'</p>'+
    (ctx.delta.previous_source==='simulated'?'<p><strong>Предыдущая неделя — simulated: тестовая запись, разрешённая заданием.</strong></p>':'')+
    (!ctx.delta.available?'<p>Δ недоступен: нет предыдущего снимка.</p>':'')+
    table('Итого',{total:ctx.stats.totals},{total:ctx.delta.totals})+
    table('По типам',ctx.stats.by_type,ctx.delta.by_type)+table('По авторам',ctx.stats.by_author,ctx.delta.by_author)+
    '<h2>AI-комментарий недели</h2><p>'+escapeHtml(annotation).replace(/\n/g,'<br>')+'</p></body></html>';
}
// MODULE_EXPORTS
if(typeof module!=='undefined') module.exports={safeModel,unwrap,normalizeIssue,classification,issueReply,period,searchItems,searchQuery,issueType,statistics,compare,escapeHtml,reportHtml};
