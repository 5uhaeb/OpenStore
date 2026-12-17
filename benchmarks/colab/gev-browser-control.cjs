
const puppeteer=require(process.argv[2]);
(async()=>{const browser=await puppeteer.launch({executablePath:process.argv[3],headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--disable-background-networking','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
const page=await browser.newPage();await page.setViewport({width:390,height:844,deviceScaleFactor:1,isMobile:true,hasTouch:true});await page.setRequestInterception(true);
const errors=[],localFailures=[];let blocked=0;page.on('pageerror',e=>errors.push(String(e).slice(0,200)));
page.on('request',r=>{let url=r.url();if(url.startsWith('data:')||url.startsWith('blob:'))return r.continue();if(url.startsWith('http://127.0.0.1:4290/')&&!new URL(url).pathname.startsWith('/api/'))return r.continue();blocked++;return r.abort();});
page.on('response',r=>{if(r.url().startsWith('http://127.0.0.1:4290/')&&r.status()>=400)localFailures.push(r.status());});
await page.goto('http://127.0.0.1:4290/',{waitUntil:'domcontentloaded',timeout:90000});await new Promise(r=>setTimeout(r,8000));
const info=await page.evaluate(()=>({title:document.title,canvases:document.querySelectorAll('canvas').length,buttons:document.querySelectorAll('button').length,bodyWidth:document.documentElement.scrollWidth,viewport:innerWidth,onboarding:document.body.innerText.includes('MISSION CONTROL'),webgl2:!!document.createElement('canvas').getContext('webgl2')}));
console.log(JSON.stringify({info,errors:errors.slice(0,15),localFailures,blocked}));
} finally {await browser.close();}})().catch(e=>{console.error(e.message);process.exitCode=1});
