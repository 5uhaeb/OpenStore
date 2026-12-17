import {spawnSync} from 'node:child_process';
import {mkdirSync,existsSync,readFileSync,writeFileSync,readdirSync,statSync} from 'node:fs';
import path from 'node:path';
const pin='27a4f9cbb2bd566e20a5208617829cdb722d513f';
const dir=path.resolve('upstream');
function run(cmd,args,cwd=process.cwd()){const p=spawnSync(cmd,args,{cwd,stdio:'inherit',env:{PATH:process.env.PATH,HOME:process.env.HOME,CI:'1',PUPPETEER_SKIP_DOWNLOAD:'true',NODE_ENV:'development'},timeout:240000});if(p.status!==0)throw Error(cmd+' failed: '+p.status);}
if(existsSync(dir))throw Error('Expected a clean build');
mkdirSync(dir);run('git',['init','-q'],dir);run('git',['remote','add','origin','https://github.com/bilawalsidhu/gods-eye-view.git'],dir);run('git',['fetch','--depth','1','origin',pin],dir);run('git',['checkout','--detach','FETCH_HEAD'],dir);
run('npm',['ci','--ignore-scripts','--no-audit','--no-fund','--include=dev'],dir);
run('npm',['run','build','--','--manifest'],dir);
let files=0,bytes=0;function walk(p){for(const n of readdirSync(p)){const a=path.join(p,n),s=statSync(a);if(s.isDirectory())walk(a);else{files++;bytes+=s.size;}}}walk(path.join(dir,'dist'));
writeFileSync('build-info.json',JSON.stringify({commit:pin,files,bytes,sourcePreserved:true,builtAt:new Date().toISOString()}));
