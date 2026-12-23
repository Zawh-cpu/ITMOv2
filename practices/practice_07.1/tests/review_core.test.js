const test = require('node:test');
const assert = require('node:assert/strict');
const r = require('../src/review_core.js');
const cfg = {primary:'gpt-4.1-mini', secondary:'gpt-4o-mini', repository:'owner/repo', reviewer:'owner'};
const base = {repository:{full_name:'owner/repo'}, action:'opened', number:7, pull_request:{id:123,number:7}};
const ctx = {repository:'owner/repo', pr_number:7, pr_id:'123', slot:'main', model:cfg.primary,
  head_sha:'abc', title:'Example', reviewer:'owner', review_key:'practice71:123:main', source:'opened'};
const comment = body => ({headers:{'x-github-event':'issue_comment'},body:{repository:base.repository,
  action:'created', issue:{number:7,pull_request:{}},
  comment:{id:90,body,author_association:'OWNER',user:{login:'owner',type:'User'}}}});

test('Astra and all non-allowlisted models are blocked before request construction', () => {
  for (const model of ['Astra','astra-mini','provider/Astra','gpt-5','']) {
    assert.throws(()=>r.assertModels({...cfg,primary:model}),/Forbidden/);
    assert.throws(()=>r.completionRequest({...ctx,model}),/Forbidden/);
  }
  assert.throws(()=>r.assertModels({...cfg,secondary:cfg.primary}),/distinct/);
});

test('Only opening a PR triggers automatic review', () => {
  assert.equal(r.normalizeEvent({headers:{'x-github-event':'pull_request'},body:base},cfg).slot,'main');
  for (const action of ['closed','edited','synchronize','reopened']) {
    assert.equal(r.normalizeEvent({headers:{'x-github-event':'pull_request'},body:{...base,action}},cfg),null);
  }
});

test('Exact commands choose different models; issues, bots and strangers are ignored', () => {
  assert.equal(r.normalizeEvent(comment(' /make_ai_review\n'),cfg).model,cfg.primary);
  assert.equal(r.normalizeEvent(comment('/make_other_ai_review'),cfg).model,cfg.secondary);
  for (const text of ['hello','/make_ai_review extra','Please /make_ai_review']) {
    assert.equal(r.normalizeEvent(comment(text),cfg),null);
  }
  const issue=comment('/make_ai_review'); delete issue.body.issue.pull_request;
  assert.equal(r.normalizeEvent(issue,cfg),null);
  const bot=comment('/make_ai_review');bot.body.comment.user.type='Bot';
  assert.equal(r.normalizeEvent(bot,cfg),null);
  const stranger=comment('/make_ai_review');stranger.body.comment.author_association='NONE';
  assert.equal(r.normalizeEvent(stranger,cfg),null);
});

test('State deduplicates the PR for primary and the event for secondary', () => {
  const rows=[{pr_id:'123',review_key:'practice71:123:other:90'}];
  assert.equal(r.needsReview(ctx,rows),false);
  assert.equal(r.needsReview({...ctx,pr_id:'456'},rows),true);
  assert.equal(r.needsReview({...ctx,slot:'other',review_key:'practice71:123:other:91'},rows),true);
  assert.equal(r.needsReview({...ctx,slot:'other',review_key:rows[0].review_key},rows),false);
});

test('Deletion-only hunks use LEFT and replacements use real new-side coordinates', () => {
  assert.deepEqual(r.parsePatch('a.py','@@ -10,2 +10 @@\n-bad\n keep')[0].anchor,{line:10,side:'LEFT'});
  assert.deepEqual(r.parsePatch('a.py','@@ -10,2 +10,2 @@\n-bad\n+good\n keep')[0].anchor,{line:10,side:'RIGHT'});
  assert.deepEqual(r.parsePatch('new.py','@@ -0,0 +1,2 @@\n+a\n+b')[0].anchor,{line:1,side:'RIGHT'});
});

test('Multiple hunks, no-newline marker and paths after rename preserve anchors', () => {
  const hunks=r.parsePatch('renamed.py','@@ -1 +1 @@\n-a\n+b\n@@ -50 +50 @@\n-c\n+d\n\\ No newline at end of file\n');
  assert.equal(hunks.length,2); assert.equal(hunks[1].anchor.line,50);
  assert.equal(hunks[1].path,'renamed.py');
});

test('Truncated patch, incomplete pagination and oversized input fail explicitly', () => {
  assert.throws(()=>r.parsePatch('a.py','@@ -1,3 +1,3 @@\n-a\n+b'),/Incomplete/);
  assert.throws(()=>r.prepareHunks([],{...ctx,changed_files:1}),/incomplete/);
  assert.throws(()=>r.prepareHunks([{filename:'a',patch:'@@ -0,0 +1 @@\n+'+'x'.repeat(12001)}],{...ctx,changed_files:1}),/limit/);
});

test('Binary patches are reported and every available hunk gets a validated comment', () => {
  const prepared=r.prepareHunks([{filename:'a.py',patch:'@@ -1 +1 @@\n-a\n+b'},
    {filename:'image.png'}],{...ctx,changed_files:2});
  const response={choices:[{finish_reason:'stop',message:{content:JSON.stringify({comment:'Проверено.',severity:'info',line:999999})}}],usage:{total_tokens:50}};
  const review=r.buildReview(ctx,prepared,[response]);
  assert.equal(review.comments.length,1); assert.equal(review.comments[0].line,1);
  assert.match(review.body,/Неполное покрытие/); assert.match(review.body,/image.png/);
  assert.throws(()=>r.buildReview(ctx,prepared,[]),/Missing/);
  assert.throws(()=>r.buildReview(ctx,prepared,[{choices:[{finish_reason:'length'}]}]),/incomplete/);
});

test('Publication recovery trusts only own submitted reviews and reconstructs table metadata', () => {
  const prepared={blocks:[],skipped:[]};
  const body=r.buildReview(ctx,prepared,[]).body;
  const review={id:88,html_url:'https://github.com/owner/repo/pull/7#review-88',body,
    user:{login:'owner'},state:'COMMENTED',commit_id:'abc'};
  assert.equal(r.recoverReview(ctx,[review]),review);
  assert.equal(r.recoverReview(ctx,[{...review,user:{login:'stranger'}}]),null);
  assert.equal(r.recoverReview(ctx,[{...review,state:'PENDING'}]),null);
  const record=r.reviewRecord(ctx,review,'42');
  assert.equal(record.review_id,'88');assert.equal(record.execution_id,'42');
  assert.throws(()=>r.reviewRecord(ctx,{},'42'),/confirm/);
});
