import http from 'node:http';import {spawn} from 'node:child_process';import {readFileSync} from 'node:fs';import {once} from 'node:events';
const info=JSON.parse(readFileSync('build-info.json','utf8'));
const port=Number(process.env.PORT||10000),internal=4173;
const child=spawn(process.execPath,['node_modules/vite/bin/vite.js','preview','--host','127.0.0.1','--port',String(internal),'--strictPort'],{cwd:'upstream',stdio:'inherit',env:{PATH:process.env.PATH,HOME:process.env.HOME,NODE_ENV:'production',CI:'1',HOST:'127.0.0.1'}});
let state={ready:false,originalFrontend:false,providerSettings:null,apiHeaders:false,usgs:null};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function boot(){for(let i=0;i<45;i++){try{const r=await fetch('http://127.0.0.1:'+internal+'/',{signal:AbortSignal.timeout(2000)});const html=await r.text();if(r.ok&&html.includes('God\'s Eye View')){state.originalFrontend=true;state.apiHeaders=!!r.headers.get('content-security-policy');const setup=await fetch('http://127.0.0.1:'+internal+'/api/setup/status',{signal:AbortSignal.timeout(3000)});state.providerSettings=setup.status;state.ready=true;break}}catch{}await sleep(1000)}
if(!state.ready){console.error('Original preview failed');process.exit(1)}
try{const r=await fetch('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson',{signal:AbortSignal.timeout(12000),redirect:'error'});if(!r.ok)throw Error('HTTP');const data=await r.json();state.usgs={ok:Array.isArray(data.features),count:data.features?.length,generated:data.metadata?.generated};}catch{state.usgs={ok:false}}
console.log('R2A_TEST_RESULT '+JSON.stringify({build:info,...state}));}

async function openSourceSuite(){
 const results=[];
 const run=async(name,fn)=>{const started=Date.now();try{results.push({name,...await fn(),ms:Date.now()-started})}catch(e){results.push({name,pass:false,error:String(e.message).slice(0,160),ms:Date.now()-started})}};
 async function body(url,limit=6*1024*1024){
  const r=await fetch(url,{signal:AbortSignal.timeout(22000),redirect:'error',headers:{'User-Agent':'OpenStore-R2A-test/1.0 (https://github.com/5uhaeb/OpenStore)'}});
  const reader=r.body.getReader();let chunks=[],bytes=0;try{while(true){let {done,value}=await reader.read();if(done)break;bytes+=value.length;if(bytes>limit)throw Error('response exceeds test budget');chunks.push(Buffer.from(value))}}finally{await reader.cancel().catch(()=>{})}
  return {status:r.status,bytes,contentType:r.headers.get('content-type'),raw:Buffer.concat(chunks)}
 }
 const local='http://127.0.0.1:'+internal;
 async function weather(product){const a=await body(local+'/api/weather/manifest?product='+product);const j=JSON.parse(a.raw);if(a.status!==200||j.unavailable||!j.latest)return {pass:false,status:a.status,reason:j.reason??'no current observation'};const b=await body(local+'/api/weather/image?product='+product+'&time='+encodeURIComponent(j.latest)+'&size=1024x512');const png=b.raw.length>=24&&b.raw.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]));return {pass:b.status===200&&png&&b.raw.readUInt32BE(16)===1024&&b.raw.readUInt32BE(20)===512,status:b.status,bytes:b.bytes,observedAt:j.latest}}
 for(const product of ['radar','clouds'])await run('Original NOAA '+product,()=>weather(product));
 await run('Original cyclone route',async()=>{const r=await body(local+'/api/cyclones');const j=JSON.parse(r.raw);return {pass:r.status===200&&!j.unavailable&&!j.stale&&Array.isArray(j.storms),status:r.status,records:j.storms?.length,stale:j.stale,reason:j.reason}});
 await run('Original fire perimeters',async()=>{const r=await body(local+'/api/fire-perimeters',12*1024*1024);const j=JSON.parse(r.raw);return {pass:r.status===200&&!j.stale&&(Array.isArray(j.rows)||Array.isArray(j.features)),status:r.status,count:j.rows?.length??j.features?.length,stale:j.stale,error:j.error}});
 await run('Original FIRMS missing key handling',async()=>{const r=await body(local+'/api/firms');const j=JSON.parse(r.raw);return {pass:r.status===503&&j.error==='no_key',status:r.status,kind:'expected missing credential',error:j.error}});
 await run('NASA FIRMS public CSV (alternative feed only)',async()=>{const r=await body('https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv',20*1024*1024);const s=r.raw.toString('utf8');const n=s.trimEnd().split('\n').length-1;return {pass:r.status===200&&s.startsWith('latitude,longitude,')&&n>0,status:r.status,rows:n,bytes:r.bytes}});
 await run('NWS public alert feed (alternative feed only)',async()=>{const r=await body('https://api.weather.gov/alerts/active?status=actual');const j=JSON.parse(r.raw);return {pass:r.status===200&&Array.isArray(j.features),status:r.status,records:j.features?.length,bytes:r.bytes}});
 await run('Unknown original API fails closed',async()=>{const r=await body(local+'/api/r2a-unknown');return {pass:r.status===404&&r.contentType.includes('application/json'),status:r.status}});
 await run('Original weather rejects invalid product',async()=>{const r=await body(local+'/api/weather/manifest?product=invalid');return {pass:r.status===400,status:r.status}});
 state.suite=results;state.suiteComplete=true;console.log('R2A_OPEN_SOURCE_SUITE '+JSON.stringify(results));
}

child.on('exit',()=>process.exit(1));boot().then(openSourceSuite).catch(e=>console.error('suite failure',e.message));
const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; frame-ancestors 'none'",'Referrer-Policy':'no-referrer'};
function json(res,code,obj){res.writeHead(code,{...headers,'Content-Type':'application/json'});res.end(JSON.stringify(obj))}
const page='<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>R2A HTTPS integration probe</title><h1>R2A integration probe</h1><p>Temporary test only. Not the original application.</p><button id="test">Run test</button><pre id="result">Ready</pre><script src="/probe.js"></script>';
const script="document.getElementById('test').onclick=async()=>{const el=document.getElementById('result');try{const h=await fetch('/api/probe').then(r=>r.json());const p=await fetch('/api/echo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({probe:'r2a'})}).then(r=>r.json());el.textContent=JSON.stringify({https:location.protocol==='https:',backend:h,post:p},null,2)}catch(e){el.textContent=String(e)}};";
const server=http.createServer(async(req,res)=>{const pathname=new URL(req.url,'http://localhost').pathname;
if(req.method==='GET'&&pathname==='/healthz')return json(res,state.ready?200:503,{ready:state.ready});
if(req.method==='GET'&&pathname==='/api/probe')return json(res,state.ready?200:503,{build:info,...state});
if(req.method==='GET'&&pathname==='/'){res.writeHead(200,{...headers,'Content-Type':'text/html; charset=utf-8'});return res.end(page)}
if(req.method==='GET'&&pathname==='/probe.js'){res.writeHead(200,{...headers,'Content-Type':'application/javascript'});return res.end(script)}
if(req.method==='POST'&&pathname==='/api/echo'){let raw='';for await(const c of req){raw+=c;if(raw.length>128)return json(res,413,{error:'too large'})}try{if(JSON.parse(raw).probe==='r2a')return json(res,200,{ok:true,probe:'r2a'})}catch{}return json(res,400,{error:'invalid test'})}
json(res,404,{error:'not exposed'});});server.requestTimeout=15000;server.listen(port,'0.0.0.0');process.on('SIGTERM',()=>{child.kill();server.close(()=>process.exit(0))});
