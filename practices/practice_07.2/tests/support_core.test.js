const test=require('node:test');const assert=require('node:assert/strict');
const r=require('../src/support_core.js');
test('Astra and all non-allowlisted models are rejected',()=>{
 for(const m of ['Astra','provider/astra','gpt-6'])assert.throws(()=>r.safeModel(m),/Forbidden/);
 assert.equal(r.safeModel('gpt-4.1-mini'),'gpt-4.1-mini');
});
test('Only opened Issues in the configured repo are accepted',()=>{
 const e={headers:{'x-github-event':'issues'},body:{action:'opened',repository:{full_name:'a/b'},issue:{id:123,number:2,title:'x',body:'y',user:{login:'a'},labels:[]}}};
 assert.equal(r.normalizeIssue(e,'a/b','a').issue_id,'123');
 assert.equal(r.normalizeIssue({...e,body:{...e.body,action:'reopened'}},'a/b','a'),null);
 assert.equal(r.normalizeIssue(e,'other/repo','a'),null);
 assert.equal(r.normalizeIssue({...e,body:{...e.body,issue:{...e.body.issue,pull_request:{}}}},'a/b','a'),null);
});
test('Boundary confidence, unknown type and malformed confidence',()=>{
 assert.equal(r.classification({type:'bug',confidence:.8}).route,'bug');
 assert.equal(r.classification({output:{type:'bug',confidence:.7999}}).label,'needs-triage');
 assert.equal(r.classification({type:'unexpected',confidence:1}).route,'unknown');
 for(const confidence of [-.1,1.1,'0.9',NaN])assert.throws(()=>r.classification({type:'bug',confidence}));
 assert.throws(()=>r.issueReply({route:'unknown'}),/never/);
});
test('Period is exact seven days across year changes, queries exclude next boundary second',()=>{
 const p=r.period({period_end:'2027-01-03T09:00:10Z'},'a/b');
 assert.equal(p.period_start,'2026-12-27T09:00:00.000Z');
 assert.match(r.searchQuery(p,'issues_created'),/is:issue created:2026-12-27T09:00:00Z\.\.2027-01-03T08:59:59Z/);
 assert.throws(()=>r.period({period_end:'bad'},'a/b'));
});
test('Search pagination rejects incomplete, capped and missing pages',()=>{
 const item={id:1};assert.deepEqual(r.searchItems([{total_count:1,incomplete_results:false,items:[item]}]),[item]);
 assert.throws(()=>r.searchItems([{total_count:1001,items:[]}]),/Incomplete/);
 assert.throws(()=>r.searchItems([{total_count:1,incomplete_results:true,items:[item]}]),/Incomplete/);
 assert.throws(()=>r.searchItems([{total_count:2,items:[item]}]),/Pagination/);
});
test('Grouping counts issues and PRs separately, unknown labels and authors',()=>{
 const bug={id:1,labels:[{name:'bug'}],user:{login:'alice'}};
 const unknown={id:2,labels:[{name:'bug'},{name:'needs-triage'}],user:{login:'bob'}};
 const pr={id:3,pull_request:{},user:{login:'alice'}};
 const s=r.statistics({issues_created:[bug,unknown],issues_closed:[bug],prs_created:[pr],prs_merged:[]});
 assert.equal(s.by_type.bug.issues_created,1);assert.equal(s.by_type.unknown.issues_created,1);
 assert.equal(s.by_author.alice.prs_created,1);assert.equal(s.totals.issues_closed,1);
 assert.throws(()=>r.statistics({issues_created:[pr],issues_closed:[],prs_created:[],prs_merged:[]}),/mismatch/);
});
test('Delta includes removed authors/types, missing previous week is not treated as zero',()=>{
 const s={totals:{issues_created:3},by_type:{bug:{issues_created:3}},by_author:{alice:{issues_created:3}}};
 const old={stats_json:JSON.stringify({totals:{issues_created:5},by_type:{task:{issues_created:5}},by_author:{bob:{issues_created:5}}}),source:'simulated'};
 const d=r.compare(s,old);assert.equal(d.totals.issues_created,-2);assert.equal(d.by_author.bob.issues_created,-5);
 assert.equal(d.by_type.task.issues_created,-5);assert.equal(r.compare(s,null).available,false);
});
test('HTML escapes author/model text and visibly labels simulated previous week',()=>{
 const stats={totals:{issues_created:1,issues_closed:0,prs_created:0,prs_merged:0},by_type:{},by_author:{}};
 const ctx={repository:'a/<b>',period_start:'s',period_end:'e',stats,delta:{available:true,previous_source:'simulated',totals:{issues_created:1},by_type:{},by_author:{}}};
 const h=r.reportHtml(ctx,'<script>alert(1)</script>');
 assert.match(h,/simulated/);assert.match(h,/Δ \+1/);assert.ok(!h.includes('<script>'));assert.match(h,/AI-комментарий недели/);
});
