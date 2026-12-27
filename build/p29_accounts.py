# Email accounts that work on every device, and the Sync page.
# Uses the app owner's Firebase project (build/firebase.json). While that file is
# empty, accounts are off and the app behaves exactly as it did before this patch.
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

JS = r"""
/* ================= ACCOUNTS + SYNC (Firebase) =================
   FB      the app owner's Firebase project. Both values are public by design; the
           database rules (firestore.rules) are what keep each person's work private.
   ACCT    who is signed in on this device: {email,uid,refresh,auto}
   BASE    fingerprints of everything as it was at the last sync. Comparing this device
           and the account against it shows which side changed, so both sides' edits
           can be combined instead of one replacing the other. */
const FB=/*FBCONF*/;
const ACCT_ON=!!(FB.projectId&&FB.apiKey);
let ACCT=null,BASE=null,PENDING_ACCT=null;
const SY={tok:'',exp:0,busy:null,tm:null,again:false,msg:'',err:'',last:0,sig:'',typed:0};
const acctKey=()=>idbKey()+'|acct',baseKey=()=>idbKey()+'|base';

/* ---- talking to Firebase ---- */
const FBERR={EMAIL_EXISTS:'There’s already an account with that email. Sign in instead.',EMAIL_NOT_FOUND:'That email or password isn’t right.',INVALID_PASSWORD:'That email or password isn’t right.',INVALID_LOGIN_CREDENTIALS:'That email or password isn’t right.',INVALID_EMAIL:'Please enter a valid email address.',WEAK_PASSWORD:'Please use a password with at least 6 characters.',USER_DISABLED:'This account has been turned off.',TOO_MANY_ATTEMPTS_TRY_LATER:'Too many tries. Please wait a few minutes and try again.',NETWORK:'Can’t reach the internet right now. Please try again when you’re online.',ACCESS:'The desktop app needs your OK to connect. Press “Allow access” on the Sync page.',NODESK:'Open the installed desktop app to use your account.',TOO_BIG:'Your work is too big to sync (over 8 MB). Try deleting some old notes.'};
const fbErr=e=>FBERR[e&&e.code]||'Something went wrong while connecting. Please try again.';
/* The Claude desktop app blocks web requests from the page, so there they go through curl.
   Everything, passwords included, is passed on stdin so it never shows in the process list. */
function curlPost(url,headers,body){return new Promise((res,rej)=>{
 const q=s=>'"'+String(s).replace(/\\/g,'\\\\').replace(/"/g,'\\"')+'"';
 const conf=['silent','max-time = 60','url = '+q(url),...Object.entries(headers).map(([k,v])=>'header = '+q(k+': '+v)),'data-raw = '+q(body),'write-out = "\\n%{http_code}"'].join('\n')+'\n';
 let cp,out='';try{cp=DESK.childProcess.spawn('curl',['-K','-']);}catch(e){return rej({code:'NETWORK'});}
 cp.stdout.on('data',c=>{out+=c;});cp.stderr.on('data',()=>{});
 cp.on('error',e=>rej({code:/^EPERM/.test(String(e&&e.message))?'ACCESS':'NETWORK'}));
 cp.on('close',code=>{if(code!==0)return rej({code:'NETWORK'});const i=out.lastIndexOf('\n');res({status:+out.slice(i+1),text:out.slice(0,i)});});
 (async()=>{for(let i=0;i<conf.length;i+=262144)await cp.stdin.write(conf.slice(i,i+262144));await cp.stdin.end();})().catch(()=>{});
});}
async function fbPost(url,data,token){
 const headers={'Content-Type':'application/json'};if(token)headers.Authorization='Bearer '+token;
 const body=JSON.stringify(data).replace(/[\u0080-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
 let r;
 if(CRSA){try{const x=await fetch(url,{method:'POST',headers,body,cache:'no-store'});r={status:x.status,text:await x.text()};}catch(e){throw{code:'NETWORK'};}}
 else{if(!hasDesk())throw{code:'NODESK'};let p='';try{p=await DESK.permissions.state('full-access');}catch(e){}if(p!=='granted')throw{code:'ACCESS'};r=await curlPost(url,headers,body);}
 let j=null;try{j=JSON.parse(r.text);}catch(e){}
 if(r.status>=200&&r.status<300)return j;
 const er=(Array.isArray(j)?j[0]&&j[0].error:j&&j.error)||{};
 throw{code:String(er.message||'').split(/[ :]/)[0],status:r.status,state:er.status||''};
}
const fbAuth=(what,data)=>fbPost('https://identitytoolkit.googleapis.com/v1/accounts:'+what+'?key='+FB.apiKey,data);
const fbDocs='projects/'+FB.projectId+'/databases/(default)/documents';
const fbStore=async(what,data)=>fbPost('https://firestore.googleapis.com/v1/'+fbDocs+':'+what,data,await fbToken());
async function fbToken(){
 if(SY.tok&&Date.now()<SY.exp)return SY.tok;
 let j;try{j=await fbPost('https://securetoken.googleapis.com/v1/token?key='+FB.apiKey,{grant_type:'refresh_token',refresh_token:ACCT.refresh});}
 catch(e){if(e.status===400||e.status===401||e.status===403)throw{code:'SIGNIN'};throw e;}
 SY.tok=j.id_token;SY.exp=Date.now()+(+j.expires_in-120)*1000;
 if(j.refresh_token&&j.refresh_token!==ACCT.refresh){ACCT.refresh=j.refresh_token;await acctSave();}
 return SY.tok;
}
const acctFrom=(j,email)=>{SY.tok=j.idToken;SY.exp=Date.now()+(+j.expiresIn-120)*1000;SY.err='';SY.sig='';return{email:email.toLowerCase(),uid:j.localId,refresh:j.refreshToken,auto:true};};
const fbSignIn=async(email,pw)=>acctFrom(await fbAuth('signInWithPassword',{email,password:pw,returnSecureToken:true}),email);
const fbSignUp=async(email,pw)=>acctFrom(await fbAuth('signUp',{email,password:pw,returnSecureToken:true}),email);
const fbReset=email=>fbAuth('sendOobCode',{requestType:'PASSWORD_RESET',email}).catch(e=>{if(e.code!=='EMAIL_NOT_FOUND')throw e;});

/* ---- kept on this device (encrypted when there's a profile) ---- */
async function kvPut(k,v){try{const x=v==null?null:CRKEY?await encStr(JSON.stringify(v)):v;await idb('kv','readwrite',s=>x==null?s.delete(k):s.put(x,k));}catch(e){}}
async function kvGet(k){try{const v=await idb('kv','readonly',s=>s.get(k));return v?await decStr(v):null;}catch(e){return null;}}
const acctSave=()=>kvPut(acctKey(),ACCT),baseSave=()=>kvPut(baseKey(),BASE);

/* ---- combining two copies ---- */
const SLISTS=['classes','folders','notes','maps','decks','tasks','plans','links'];
const SKIPK=new Set(['view','mode','layout','open','updated','cards']);
const steady=(o,top)=>Array.isArray(o)?'['+o.map(x=>steady(x)).join()+']':o&&typeof o==='object'?'{'+Object.keys(o).sort().filter(k=>o[k]!==undefined&&!(top&&SKIPK.has(k))).map(k=>JSON.stringify(k)+':'+steady(o[k])).join()+'}':JSON.stringify(o===undefined?null:o);
function wprint(s){let a=0xdeadbeef,b=0x41c6ce57;for(let i=0;i<s.length;i++){const c=s.charCodeAt(i);a=Math.imul(a^c,2654435761);b=Math.imul(b^c,1597334677);}a=Math.imul(a^(a>>>16),2246822507)^Math.imul(b^(b>>>13),3266489909);b=Math.imul(b^(b>>>16),2246822507)^Math.imul(a^(a>>>13),3266489909);return(4294967296*(2097151&b)+(a>>>0)).toString(36);}
const ih=x=>wprint(steady(x,true));
const bag=a=>{const m={};(a||[]).forEach(x=>{const k=steady(x);m[k]=(m[k]||0)+1;});return m;};
/* fingerprints of the work in a copy (looks and comfort settings are left out) */
function prints(s){
 const p={l:{},c:{},m:{},n:{points:s.points||0,log:Object.assign({},s.anki.log),dex:{},timer:bag(s.timer.log),tests:bag(s.study.tests)}};
 SLISTS.forEach(k=>{const o=p.l[k]={};(s[k]||[]).forEach(x=>{o[x.id]=ih(x);});});
 (s.decks||[]).forEach(d=>{const o=p.c[d.id]={};d.cards.forEach(c=>{o[c.id]=ih(c);});});
 const maps={files:s.burrow.files,learn:s.study.learn,best:s.study.best,pods:s.study.pods};
 Object.entries(maps).forEach(([k,v])=>{const o=p.m[k]={};Object.entries(v||{}).forEach(([i,x])=>{o[i]=ih(x);});});
 Object.entries(s.fam.dex||{}).forEach(([k,v])=>{p.n.dex[k]={n:v.n||0,xp:v.xp||0,nick:v.nick||''};});
 p.n.hatched=s.fam.hatched||0;return p;
}
/* the part of S that is synced */
function workOf(s){const o={v:s.v,name:s.name,points:s.points,streak:s.streak,anki:s.anki,timer:Object.assign({},s.timer,{taskId:''}),fam:s.fam,study:s.study,burrow:s.burrow};SLISTS.forEach(k=>{o[k]=s[k];});
 ['house','theme','font','fs','lh','ls','ws','tint','ruler','big','calm','still','hideGame','hiddenNav'].forEach(k=>{o[k]=s[k];});return JSON.parse(JSON.stringify(o));}
/* three-way choice for one item: 'L' keep ours, 'R' take theirs, '' gone, 'both' changed on both sides */
function pick3(l,r,b){
 if(l===r)return'L';
 if(l==null)return b!=null&&r===b?'':'R';
 if(r==null)return b!=null&&l===b?'':'L';
 if(b!=null&&l===b)return'R';if(b!=null&&r===b)return'L';return'both';
}
function mergeList(L,R,b,newer,onBoth){
 L=L||[];R=R||[];b=b||{};const rm=new Map(R.map(x=>[x.id,x])),out=[],seen=new Set();
 L.forEach(x=>{seen.add(x.id);const y=rm.get(x.id),w=pick3(ih(x),y?ih(y):null,b[x.id]);
  if(w==='L')out.push(x);else if(w==='R')out.push(y);
  else if(w==='both'){const rw=newer(x,y);out.push(rw?y:x);if(onBoth&&b[x.id]!=null)onBoth(rw?x:y,out);}});
 R.forEach(y=>{if(!seen.has(y.id)&&pick3(null,ih(y),b[y.id])==='R')out.push(y);});
 return out;
}
function mergeMap(L,R,b,both){L=L||{};R=R||{};b=b||{};const o={};
 new Set([...Object.keys(L),...Object.keys(R)]).forEach(k=>{const w=pick3(k in L?ih(L[k]):null,k in R?ih(R[k]):null,b[k]);if(w==='L')o[k]=L[k];else if(w==='R')o[k]=R[k];else if(w==='both')o[k]=both(L[k],R[k]);});return o;}
/* counters: add up what each side gained since the last sync */
const num3=(l,r,b)=>b==null?Math.max(l||0,r||0):Math.max(0,(l||0)+(r||0)-b);
function mergeLog(L,R,b){const l=bag(L),r=bag(R),out=[];new Set([...Object.keys(l),...Object.keys(r)]).forEach(k=>{const n=num3(l[k],r[k],b?b[k]||0:null);for(let i=0;i<n;i++)out.push(JSON.parse(k));});return out.sort((x,y)=>x.d<y.d?-1:x.d>y.d?1:0);}
const emptyWork=s=>!['notes','maps','decks','tasks','plans','links'].some(k=>(s[k]||[]).length);
/* most of the work vanished here since the last sync: treat it as lost, not deleted on purpose */
function looksLost(s,b){let had=0,gone=0;['notes','maps','decks','tasks','plans','links'].forEach(k=>{const ids=new Set((s[k]||[]).map(x=>x.id));Object.keys(b.l[k]||{}).forEach(i=>{had++;if(!ids.has(i))gone++;});});return gone>=5&&gone>had*.6;}
function mergeWork(L,R,b,lAt,rAt){
 const bl=b?b.l:{},bn=b?b.n:null,rNew=(x,y)=>x.updated&&y.updated?y.updated>x.updated:rAt>lAt,o={copies:0};
 const keepBoth=(lost,out)=>{const c=JSON.parse(JSON.stringify(lost));c.id=uid();c.title=(c.title||'Untitled')+' (copy from the other device)';out.push(c);o.copies++;};
 SLISTS.forEach(k=>{if(k!=='decks')o[k]=mergeList(L[k],R[k],bl[k],rNew,k==='notes'||k==='maps'?keepBoth:null);});
 const ld=new Map((L.decks||[]).map(d=>[d.id,d])),rd=new Map((R.decks||[]).map(d=>[d.id,d]));
 const cardsOf=id=>mergeList((ld.get(id)||{}).cards,(rd.get(id)||{}).cards,b&&b.c[id],rNew);
 o.decks=mergeList(L.decks,R.decks,bl.decks,rNew).map(d=>Object.assign({},d,{cards:cardsOf(d.id)}));
 /* a deck deleted on one side but given new or changed cards on the other is kept */
 const have=new Set(o.decks.map(d=>d.id));[...ld.values(),...rd.values()].forEach(d=>{if(have.has(d.id)||ld.has(d.id)&&rd.has(d.id))return;const cs=cardsOf(d.id);if(cs.length){have.add(d.id);o.decks.push(Object.assign({},d,{cards:cs}));}});
 const bm=b?b.m:{};
 o.files=mergeMap(L.burrow.files,R.burrow.files,bm.files,(x,y)=>rAt>lAt?y:x);
 o.learn=mergeMap(L.study.learn,R.study.learn,bm.learn,(x,y)=>{const z=Object.assign({},x);Object.entries(y||{}).forEach(([k,v])=>{z[k]=Math.max(z[k]||0,v);});return z;});
 o.best=mergeMap(L.study.best,R.study.best,bm.best,(x,y)=>Math.min(x,y));
 o.pods=mergeMap(L.study.pods,R.study.pods,bm.pods,(x,y)=>rAt>lAt?y:x);
 o.points=num3(L.points,R.points,bn?bn.points:null);
 o.log={};new Set([...Object.keys(L.anki.log),...Object.keys(R.anki.log||{})]).forEach(d=>{o.log[d]=num3(L.anki.log[d],R.anki.log[d],bn?bn.log[d]||0:null);});
 o.timer=mergeLog(L.timer.log,R.timer.log,bn&&bn.timer).slice(-600);o.tests=mergeLog(L.study.tests,R.study.tests,bn&&bn.tests).slice(-200);
 o.dex={};new Set([...Object.keys(L.fam.dex),...Object.keys(R.fam.dex||{})]).forEach(k=>{const x=L.fam.dex[k],y=(R.fam.dex||{})[k],z=bn?bn.dex[k]||{n:0,xp:0,nick:''}:null;
  if(!x||!y){o.dex[k]=x||y;return;}o.dex[k]=Object.assign({},x,{n:num3(x.n,y.n,z&&z.n),xp:num3(x.xp,y.xp,z&&z.xp),first:x.first<y.first?x.first:y.first,nick:z&&(x.nick||'')===z.nick?y.nick||'':x.nick||y.nick||''});});
 o.hatched=num3(L.fam.hatched,R.fam.hatched,bn?bn.hatched:null);
 const ls=L.streak||{last:'',n:0},rs=R.streak||{last:'',n:0};o.streak=rs.last>ls.last||rs.last===ls.last&&rs.n>ls.n?rs:ls;
 /* nothing may point at a folder or deck that is gone */
 const fs=new Set(o.folders.map(f=>f.id)),ds=new Set(o.decks.map(d=>d.id));
 o.folders=o.folders.map(f=>f.parent&&!fs.has(f.parent)?Object.assign({},f,{parent:''}):f);
 o.notes=o.notes.map(n=>n.folderId&&!fs.has(n.folderId)?Object.assign({},n,{folderId:''}):n);
 o.decks=o.decks.map(d=>d.parent&&!ds.has(d.parent)?Object.assign({},d,{parent:''}):d);
 return o;
}
function useMerged(o){
 SLISTS.forEach(k=>{S[k]=o[k];});
 S.burrow.files=o.files;Object.assign(S.study,{learn:o.learn,best:o.best,pods:o.pods,tests:o.tests});
 S.points=o.points;S.streak=o.streak;S.anki.log=o.log;S.timer.log=o.timer;S.fam.dex=o.dex;S.fam.hatched=o.hatched;
}

/* ---- packing: one account is one small header plus up to 9 text parts ---- */
const PARTN=900000;
async function pipe(bytes,T){return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(T)).arrayBuffer());}
async function packWork(w){let u=new TextEncoder().encode(JSON.stringify(w)),z='raw';if(window.CompressionStream){u=await pipe(u,new CompressionStream('gzip'));z='gz';}
 const s=b64e(u),parts=[];for(let i=0;i<s.length;i+=PARTN)parts.push(s.slice(i,i+PARTN));if(parts.length>9)throw{code:'TOO_BIG'};return{z,parts};}
async function unpackWork(z,s){let u=b64d(s);if(z==='gz')u=await pipe(u,new DecompressionStream('gzip'));return JSON.parse(new TextDecoder().decode(u));}
const uDoc=()=>fbDocs+'/users/'+ACCT.uid,pDoc=i=>uDoc()+'/parts/p'+i;
async function pullWork(){
 const get=async names=>{const m={};(await fbStore('batchGet',{documents:names})||[]).forEach(x=>{if(x.found)m[x.found.name]=x.found;});return m;};
 const head=(await get([uDoc()]))[uDoc()];if(!head)return null;
 const hv=h=>({aid:h.fields.aid.stringValue,rev:+h.fields.rev.integerValue,n:+h.fields.n.integerValue,at:+h.fields.at.integerValue,z:h.fields.z.stringValue,time:h.updateTime});
 let h=hv(head);if(BASE&&BASE.uid===ACCT.uid&&BASE.aid===h.aid&&BASE.rev===h.rev)return Object.assign(h,{same:true});
 for(let t=0;t<4;t++){const names=[uDoc()];for(let i=0;i<h.n;i++)names.push(pDoc(i));
  const m=await get(names);if(!m[uDoc()])return null;const h2=hv(m[uDoc()]);
  if(h2.rev===h.rev&&names.every(n=>m[n]))return Object.assign(h2,{work:await unpackWork(h2.z,names.slice(1).map(n=>m[n].fields.d.stringValue).join(''))});h=h2;}
 throw{code:'RETRY'};
}
async function pushWork(w,head){
 const{z,parts}=await packWork(w),aid=head?head.aid:uid()+uid(),rev=head?head.rev+1:1;
 const writes=[{update:{name:uDoc(),fields:{aid:{stringValue:aid},rev:{integerValue:String(rev)},n:{integerValue:String(parts.length)},at:{integerValue:String(S.savedAt||Date.now())},z:{stringValue:z}}},currentDocument:head?{updateTime:head.time}:{exists:false}}];
 parts.forEach((d,i)=>writes.push({update:{name:pDoc(i),fields:{d:{stringValue:d}}}}));
 for(let i=parts.length;i<(head?head.n:0);i++)writes.push({delete:pDoc(i)});
 await fbStore('commit',{writes});return{aid,rev};
}

/* ---- one sync ---- */
const BUSYV=new Set(['study','learn','match','test','podcast','burrow','planner','add','map']);
const midTask=()=>!!$('.ov')||BUSYV.has(view.name)||Date.now()-SY.typed<15000||typeof dragN!=='undefined'&&!!dragN;
document.addEventListener('input',()=>{SY.typed=Date.now();},true);document.addEventListener('keydown',()=>{SY.typed=Date.now();},true);
function syncLabel(m){SY.msg=m;const e=$('#systat');if(e)e.textContent=m;}
/* returns true when this device and the account match */
function syncNow(manual){if(SY.busy){SY.again=true;return SY.busy;}
 SY.busy=doSync(manual).finally(()=>{SY.busy=null;if(SY.again){SY.again=false;syncSoon();}drawSync();});return SY.busy;}
async function doSync(manual){
 if(!ACCT_ON||!ACCT||!S)return false;syncLabel('Syncing…');const who=ACCT.uid;
 try{
  let lost=false;if(BASE&&BASE.uid===who&&looksLost(S,BASE)){BASE=null;lost=true;}
  for(let t=0;t<5;t++){
   const head=await pullWork();if(!ACCT||ACCT.uid!==who)return false;
   const base=BASE&&BASE.uid===who&&head&&BASE.aid===head.aid?BASE:null;
   let extra='';
   if(head&&!head.same){
    if(!manual&&midTask()){syncLabel('New work is ready. It will arrive when you pause.');syncSoon(20000);return false;}
    const R=migrate(Object.assign(defaults(),head.work)),before=JSON.stringify(S),pre=prints(S);
    if(!base&&emptyWork(S)){const keep={};DEVKEYS.concat('files').forEach(k=>{keep[k]=S[k];});S=migrate(Object.assign(defaults(),head.work,keep));if(PROF&&S.name&&S.name!==PROF.name){PROF.name=S.name;profSave(profList().map(x=>x.id===PROF.id?Object.assign(x,{name:S.name}):x));}}
    else{const o=mergeWork(S,R,base,S.savedAt||0,head.at);useMerged(o);
     if(o.copies)extra=' '+o.copies+(o.copies===1?' item was':' items were')+' changed on two devices, so both versions were kept.';
    }
    if(lost)extra+=' Lots of work was missing on this device, so it was brought back.';
    if(steady(prints(S))!==steady(pre)){
     await kvPut(snapPre()+'before-sync',JSON.parse(before));
     await saveNow(true);applyTheme();updProf();updBuddy();render();
    }
    BASE=Object.assign(prints(R),{uid:who,aid:head.aid,rev:head.rev});await baseSave();
   }
   const w=workOf(S),p=prints(w),sig=steady(p);
   const bsig=BASE&&BASE.uid===who&&head&&BASE.aid===head.aid?steady({l:BASE.l,c:BASE.c,m:BASE.m,n:BASE.n}):'';
   if(sig!==bsig){
    let r;try{r=await pushWork(w,head);}catch(e){if(['FAILED_PRECONDITION','ALREADY_EXISTS','ABORTED'].includes(e.state)){await new Promise(f=>setTimeout(f,300+Math.random()*900));continue;}throw e;}
    BASE=Object.assign(p,{uid:who,aid:r.aid,rev:r.rev});await baseSave();
   }
   SY.sig=sig;SY.last=Date.now();SY.err='';ACCT.last=SY.last;await acctSave();syncLabel('Everything is synced.'+extra);if(extra&&!manual)toast('🔄'+extra);return true;
  }
  throw{code:'RETRY'};
 }catch(e){
  SY.err=e&&e.code||'?';
  syncLabel(SY.err==='SIGNIN'?'Please sign in again to keep syncing.':SY.err==='NETWORK'?'You’re offline. Your work is safe here and will sync later.':fbErr(e));
  if(SY.err==='RETRY')syncSoon(30000);return false;
 }
}
function syncSoon(ms){if(!ACCT_ON||!ACCT||!ACCT.auto||SY.err==='SIGNIN')return;clearTimeout(SY.tm);SY.tm=setTimeout(()=>syncNow(),ms||6000);}
/* called after every save */
function cloudSoon(){if(!ACCT||!ACCT.auto)return;clearTimeout(SY.ck);SY.ck=setTimeout(()=>{if(S&&steady(prints(S))!==SY.sig)syncSoon();},1500);}
document.addEventListener('visibilitychange',()=>{if(ACCT&&S&&ACCT.auto&&(document.hidden?SY.sig!==steady(prints(S)):Date.now()-SY.last>20000)&&SY.err!=='SIGNIN')syncNow();});
window.addEventListener('online',()=>syncSoon(1500));
setInterval(()=>{if(!document.hidden&&Date.now()-SY.last>170000)syncSoon(10);},60000);
async function syncBoot(){
 if(!ACCT_ON)return;ACCT=PENDING_ACCT||await kvGet(acctKey());BASE=await kvGet(baseKey());
 if(PENDING_ACCT){PENDING_ACCT=null;await acctSave();toast('Bringing in your work…');syncNow(true);}
 else if(ACCT){SY.last=ACCT.last||0;if(ACCT.auto&&CRSA)syncNow();}
 if(view.name==='sync')render();
}

/* ---- the Sync page ---- */
const canConnect=()=>CRSA||hasDesk();
VIEWS.sync=m=>{
 const why='<p class="sub">Use one account on all your devices. Sign in with the same email on your phone, tablet and laptop, and your work follows you.</p>';
 const priv='<p class="mut small">Synced: classes, notes, flashcards, mind maps, tasks, study plans, links and progress. Uploaded files and pictures stay on the device you added them to. Your work is stored online in this app’s private database. Only your account can open it in the app, but the person who runs the app could technically see it, so don’t keep passwords or other secrets in your notes.</p>';
 let h='<h1>🔄 Sync</h1>'+why;
 if(!canConnect())h+='<div class="card"><h2>Open the desktop app</h2><p>Accounts work in the installed app. Use <b>⬇ Install as app</b> in the sidebar, then open The Common Room from your apps.</p></div>';
 else if(!ACCT||SY.err==='SIGNIN'){
  const em=ACCT?ACCT.email:PROF?emailOf(PROF):'';
  h+=`<div class="card" id="syperm" hidden><h2>Allow access first</h2><p>The desktop app needs your OK before it can connect to your account.</p><button class="pri" data-a="syallow">Allow access</button></div>
  <div class="card"><h2>${ACCT?'Sign in again':'Sign in or create an account'}</h2>${ACCT?'<p>Your password changed or your sign-in ran out. Your work on this device is safe.</p>':PROF?'<p>Use the same password as on this device, so there’s only one to remember.</p>':''}
  <form id="syform" class="frm" style="grid-template-columns:1fr;max-width:420px"><label>Email<input name="email" type="email" autocomplete="email" value="${esc(em)}"${ACCT||PROF&&em?' readonly':''} required></label><label>Password<input name="pw" type="password" autocomplete="current-password" minlength="6" required></label>
  <p class="over" id="syerr" role="alert" style="margin:0"></p><div class="hrow"><button class="pri" name="how" value="in">Sign in</button>${ACCT?'':'<button class="btn" name="how" value="up">Create account</button>'}<button type="button" class="ghost" data-a="syforgot">Forgot password?</button></div></form></div>`;
 }else h+=`<div class="card"><h2>${esc(ACCT.email)}</h2><p id="systat" role="status" style="font-size:1.1rem;margin:0 0 4px">${esc(SY.msg||'Ready to sync.')}</p><p class="mut" id="sylast" style="margin-top:0">Last synced: ${esc(ago(SY.last||ACCT.last))}</p>
  <div class="hrow"><button class="pri" data-a="synow">🔄 Sync now</button>${SY.err==='ACCESS'?'<button class="btn" data-a="syallow">Allow access</button>':''}</div>
  <label class="tg"><input type="checkbox" data-c="syauto"${ACCT.auto?' checked':''}> <span>Sync by itself<br><small class="mut">Sends changes a few seconds after you make them. Turn it off to sync only when you press the button.</small></span></label></div>
  <div class="card"><h2>Use it on another device</h2><p style="margin:0">Open The Common Room there and sign in with <b>${esc(ACCT.email)}</b> and your password. If something looks wrong after a sync, go to <a href="#settings">Settings</a> → Daily snapshots → <b>Before your last sync</b>.</p></div>
  <div class="card"><h2>Account</h2><div class="hrow"><button class="btn" data-a="syout">Stop syncing on this device</button><button class="btn danger" data-a="sydel">Delete my account</button></div></div>`;
 m.innerHTML=h+priv;
 if(!CRSA&&hasDesk())DESK.permissions.state('full-access').then(p=>{const e=$('#syperm');if(e)e.hidden=p==='granted';}).catch(()=>{});
};
function drawSync(){if(view.name==='sync'&&!$('.ov')&&!(document.activeElement&&document.activeElement.closest('#syform')))render();}
A.synow=()=>syncNow(true);
C.syauto=el=>{ACCT.auto=el.checked;acctSave();if(el.checked)syncSoon(100);else clearTimeout(SY.tm);};
A.syallow=async()=>{let r={};try{r=await DESK.permissions.request(['full-access']);}catch(e){}if(r['full-access']==='denied'){try{await DESK.permissions.manage();}catch(e){}}SY.err='';render();if(ACCT)syncNow(true);};
A.syforgot=async()=>{const f=$('#syform'),e=f.email.value.trim().toLowerCase(),o=$('#syerr');if(!goodEmail(e)){o.textContent='Type your email first.';return;}
 try{await fbReset(e);o.textContent='If there’s an account for '+e+', a reset email is on its way. Check your spam folder too.';}catch(x){o.textContent=fbErr(x);}};
document.addEventListener('submit',async e=>{const f=e.target;if(f.id!=='syform')return;e.preventDefault();
 const up=!!(e.submitter&&e.submitter.value==='up'),email=f.email.value.trim().toLowerCase(),pw=f.pw.value,o=$('#syerr');o.textContent='Please wait…';
 try{
  if(BASE&&!emptyWork(S)){/* a different account than this device used before */
   const a=up?null:await fbSignIn(email,pw);
   if((up||a.uid!==BASE.uid)&&!await ask('This device was synced with a different account. Add the work on this device to '+email+'?','Add it')){SY.tok='';o.textContent='';return;}
   ACCT=a||await fbSignUp(email,pw);
  }else ACCT=await(up?fbSignUp:fbSignIn)(email,pw);
  await acctSave();if(document.activeElement)document.activeElement.blur();SY.msg='';render();toast(up?'Account created 🎉':'Signed in ✨');syncNow(true);
 }catch(x){o.textContent=fbErr(x);}
});
A.syout=async()=>{if(!await ask('Stop syncing on this device? Your work stays here and in your account.','Stop syncing'))return;await acctDrop();render();};
async function acctDrop(){clearTimeout(SY.tm);ACCT=null;SY.tok='';SY.msg='';SY.err='';await kvPut(acctKey(),null);}
A.sydel=()=>modal({title:'Delete your account?',ok:'Delete account',fields:[{k:'pw',label:'This removes your account and everything stored online. Work already on your devices stays there. Type your password to confirm:',type:'password',req:true}],onOk:async v=>{
 try{if(SY.busy)await SY.busy;const keep=ACCT.auto,a=await fbSignIn(ACCT.email,v.pw);ACCT.auto=false;clearTimeout(SY.tm);
  try{const w=[{delete:uDoc()}];for(let i=0;i<9;i++)w.push({delete:pDoc(i)});await fbStore('commit',{writes:w});await fbAuth('delete',{idToken:SY.tok});}catch(e){ACCT.auto=keep;throw e;}
  await acctDrop();BASE=null;await baseSave();render();toast('Account deleted');}catch(e){toast(fbErr(e));}}});
"""

def apply(d):
    conf = json.load(open(os.path.join(HERE, 'firebase.json'), encoding='utf-8'))
    conf = {k: str(conf.get(k, '')).strip() for k in ('projectId', 'apiKey')}
    d.rep("/* No cloud: everything stays on this device. Use backup files to move work. */\nfunction cloudSoon(){}\n",
          JS.replace('/*FBCONF*/', json.dumps(conf)))
    # confirm boxes must open above the sign-in screen
    d.rep('/* sign-in gate (phone app) */', '/* sign-in gate (phone app) */\n.ov{z-index:100!important}')
    # menu + boot
    d.rep("['settings','⚙️','Settings']];", "['settings','⚙️','Settings']];\nif(ACCT_ON_())NAV.splice(-1,0,['sync','🔄','Sync']);\nfunction ACCT_ON_(){return %s;}" % ('true' if conf['projectId'] and conf['apiKey'] else 'false'))
    d.rep(" desktopInit();\n})();", " desktopInit();syncBoot();\n})();")
    d.rep("if(DESK.app&&DESK.app.dock){DESK.app.dock.setIcon(appIcon()).catch(()=>{});",
          "if(DESK.app&&DESK.app.dock){DESK.app.dock.setIcon(appIcon()).catch(()=>{});if(view.name==='sync')render();if(ACCT&&ACCT.auto)syncNow();")
    # snapshots: undo for a sync
    d.rep("if(k.endsWith('|before-restore'))return'Before your last restore';", "if(k.endsWith('|before-restore'))return'Before your last restore';if(k.endsWith('|before-sync'))return'Before your last sync';")
    d.rep("const x=a.endsWith('before-restore'),y=b.endsWith('before-restore');", "const x=/before-\\w+$/.test(a),y=/before-\\w+$/.test(b);")
    # restoring a file or erasing must not be read as "deleted everything on purpose"
    d.rep("S=migrate(Object.assign(defaults(),j.S));", "S=migrate(Object.assign(defaults(),j.S));BASE=null;await kvPut(baseKey(),null);")
    d.rep("S=defaults();await saveNow();", "if(ACCT)await acctDrop();BASE=null;await kvPut(baseKey(),null);S=defaults();await saveNow();")
    d.rep("'Erase ALL notes, maps, decks, plans, tasks and files? This cannot be undone.'", "'Erase ALL notes, maps, decks, plans, tasks and files on this device? This cannot be undone.'+(ACCT?' Syncing stops here, and the copy in your account is kept.':'')")
    # sign-in screen
    d.rep("""    if(!local)return fail('There’s no account for this email on this device yet. Create one, or 📦 restore a backup from your other device.');
    const k=await deriveKeys(pw,local.salt,local.iters);
    if(k.check!==local.check)return fail('That password isn’t right. Try again.');
    return finish(local,k,f.keep.checked);}""",
"""    if(!local){if(!ACCT_ON)return fail('There’s no account for this email on this device yet. Create one, or 📦 restore a backup from your other device.');
     let a;try{a=await fbSignIn(email,pw);}catch(e){return fail(fbErr(e));}
     const r=await newProfile(email,'',pw);PENDING_ACCT=a;return finish(r.p,r.k,f.keep.checked);}
    const k=await deriveKeys(pw,local.salt,local.iters);
    if(k.check!==local.check){let a=null;if(ACCT_ON){try{a=await fbSignIn(email,pw);}catch(e){}}
     if(!a)return fail('That password isn’t right. Try again.');
     /* new password from another device or a reset email: the copy here is still locked with the old one */
     if(!await ask('Your password has changed, but the copy on this device is still locked with your old one. Load your work from your account instead? The old copy stays on the sign-in screen, and your old password still opens it.','Load from my account'))return fail('Sign in with your old password to open the copy on this device.');
     profSave(profList().map(x=>x.id===local.id?Object.assign(x,{email:'',cloudEmail:'',name:x.name+' (old copy)'}):x));
     const r=await newProfile(email,local.name,pw,{emoji:local.emoji});PENDING_ACCT=a;return finish(r.p,r.k,f.keep.checked);}
    return finish(local,k,f.keep.checked);}""")
    d.rep("""    const r=await newProfile(email,name,pw,{imp:!!(f.imp&&f.imp.checked)});""",
"""    let a=null;if(ACCT_ON){try{a=await fbSignUp(email,pw);}catch(e){return fail(fbErr(e));}}
    const r=await newProfile(email,name,pw,{imp:!!(f.imp&&f.imp.checked)});PENDING_ACCT=a;""")
    d.rep("Your private study space on this device.", "${ACCT_ON?'One account for all your devices.':'Your private study space on this device.'}")
    d.rep("🔒 Your password encrypts your notes on this device. If you forget it, this device’s copy can’t be unlocked.",
          "🔒 Your password also locks your notes on this device.${ACCT_ON?' Your work syncs to this app’s private online database, so you can sign in on any device.':' If you forget it, this device’s copy can’t be unlocked.'}")
    d.rep("  else if(mode==='forgot'){g.innerHTML=`<div class=\"gbox\"><h1>Forgot your password?</h1>",
          "  else if(mode==='forgot'){g.innerHTML=`<div class=\"gbox\"><h1>Forgot your password?</h1>${ACCT_ON?`<form id=\"gmail\"><p class=\"gsub\">We’ll email you a link to choose a new one. Then sign in here with it.</p><label>Email<input name=\"email\" type=\"email\" autocomplete=\"email\" value=\"${esc(lastEmail)}\" required></label><p class=\"gerr\">${esc(err||'')}</p><button class=\"pri\" style=\"width:100%\">Email me a link</button></form><h2 style=\"font-size:1.05rem\">Only on this device</h2>`:''}")
    d.rep("   if(f.id==='gleg'){", "   if(f.id==='gmail'){const email=f.email.value.trim().toLowerCase();lastEmail=email;if(!goodEmail(email))return fail('Please enter a valid email address.');try{await fbReset(email);}catch(e){return fail(fbErr(e));}return fail('If there’s an account for '+email+', the link is on its way. Check your spam folder too.');}\n   if(f.id==='gleg'){")
    # profile: one email and one password everywhere
    d.rep("if(em)PROF.email=em;", "if(ACCT&&em!==ACCT.email){toast('Your email is your account, so it can’t be changed here');return;}if(em)PROF.email=em;")
    d.rep("v.pw.length<4){toast('New passwords don’t match (or too short)');return;}",
          "v.pw.length<(ACCT?6:4)){toast('New passwords don’t match (or too short)');return;}\n if(ACCT){try{const a=await fbSignIn(ACCT.email,v.old),j=await fbAuth('update',{idToken:SY.tok,password:v.pw,returnSecureToken:true});ACCT=Object.assign(a,acctFrom(j,a.email),{auto:ACCT.auto,uid:a.uid});}catch(e){toast(fbErr(e));return;}}")
    d.rep("await saveNow();try{const ses=await idb('kv','readonly',s=>s.get('session'));if(ses)", "await saveNow();if(ACCT)await acctSave();await baseSave();try{const ses=await idb('kv','readonly',s=>s.get('session'));if(ses)")
    d.rep("and all its data on this device? This can’t be undone.'", "and all its data on this device? This can’t be undone.'+(ACCT?' Your online account is kept.':'')")
    d.rep("const id=PROF.id;profSave(profList().filter(x=>x.id!==id));", "const id=PROF.id;await kvPut(acctKey(),null);await kvPut(baseKey(),null);profSave(profList().filter(x=>x.id!==id));")
    d.rep("async function signOut(){await saveNow();", "async function signOut(){await saveNow();if(ACCT&&ACCT.auto&&steady(prints(S))!==SY.sig)await Promise.race([syncNow(true),new Promise(r=>setTimeout(r,5000))]);")
    # settings card points to the Sync page
    d.rep("To move your work to another device, save a backup file and restore it there.</p>", "${ACCT_ON?'To use your work on another device, open <a href=\"#sync\">🔄 Sync</a>.':'To move your work to another device, save a backup file and restore it there.'}</p>")
