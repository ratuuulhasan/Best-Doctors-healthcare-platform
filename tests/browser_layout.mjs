// Start Chrome with an isolated profile and --remote-debugging-port=8795.
import {writeFile} from 'node:fs/promises';
import {join} from 'node:path';

const output = process.argv[2];
const tabs = await (await fetch('http://127.0.0.1:8795/json/list')).json();
const tab = tabs.find(t => t.type === 'page' && (t.url === 'about:blank' || t.url.startsWith('http://127.0.0.1:878')));
if (!tab) throw Error('Open an isolated blank page for the layout test.');
const ws = new WebSocket(tab.webSocketDebuggerUrl);
const waiting = new Map();
let seq = 0;
ws.onmessage = ({data}) => {
  const reply = JSON.parse(data);
  if (waiting.has(reply.id)) {
    const {resolve,reject} = waiting.get(reply.id);
    waiting.delete(reply.id);
    if(reply.error) reject(Error(reply.error.message)); else resolve(reply.result);
  }
};
await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
function call(method,params={}) {
  return new Promise((resolve,reject)=>{
    waiting.set(++seq,{resolve,reject});ws.send(JSON.stringify({id:seq, method, params}));
  });
}
async function inspect(expression) {
  const reply = await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(reply.exceptionDetails) throw Error(reply.exceptionDetails.text);
  return reply.result.value;
}
async function visit(url) {
  await call('Page.navigate',{url});
  for(let i=0;i<80;i++) {
    if(await inspect("location.href === "+JSON.stringify(url)+" && document.readyState === 'complete'")) break;
    await new Promise(r=>setTimeout(r,100));
  }
  await inspect('document.fonts.ready.then(()=>true)');
}
async function picture(name) {
  const {data}=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
  await writeFile(join(output,name+'.png'),Buffer.from(data,'base64'));
}
const origin=process.env.BEST_DOCTORS_PREVIEW || 'http://127.0.0.1:8786';
try {
  for(const [width,height,mode] of [[1440,900,'desktop'],[390,844,'mobile']]) {
    await call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:mode==='mobile'});
    await visit('http://127.0.0.1:8783/');
    await picture('before-'+mode);
    await visit(origin+'/');
    for(const route of ['home','profile','calendar','listing','pricing']) {
      if(route==='listing'){
        await visit(origin+'/doctors/');
        if(mode==='mobile'){
          await inspect("document.querySelector('[data-open-filters]').click()");
          if(!await inspect("document.querySelector('#filter-dialog').open")) throw Error('Filter drawer did not open');
          await inspect("document.querySelector('#filter-dialog select[name=rating]').value='4';document.querySelector('[data-apply-filters]').click()");
          for(let i=0;i<25 && !await inspect("location.search.includes('rating=4')");i++) await new Promise(r=>setTimeout(r,100));
          if(!await inspect("location.search.includes('rating=4')")) throw Error('Filter selection was lost');
        }
      } else if(route==='pricing'){
        await visit(origin+'/shop/');
      } else if(route==='profile'){
        const url=await inspect("document.querySelector('a[href*=hasna-hosen-akhi]')?.href");
        if(!url) throw Error('Missing doctor card');
        await visit(url);
      } else if(route==='calendar') {
        const url=await inspect("document.querySelector('#booking a[href*=request]')?.href");
        if(!url) throw Error('Missing booking link');
        await visit(url);
        await inspect("new Promise(resolve=>{let n=0;const id=setInterval(()=>{if(document.querySelector('.cal-dates button')||n++>60){clearInterval(id);resolve(true)}},100)})");
      }
      const state = await inspect("({heading:document.querySelector('h1')?.textContent.trim(),width:document.documentElement.clientWidth,doc:document.documentElement.scrollWidth,error:!!document.querySelector('#traceback')})");
      console.log(mode,route,JSON.stringify(state));
      if(!state.heading||state.error||state.doc>width) {
        console.log(await inspect("Array.from(document.querySelectorAll('body *')).filter(e=>e.getBoundingClientRect().right>document.documentElement.clientWidth+2 && getComputedStyle(e).position!=='fixed').slice(0,36).map(e=>[e.tagName,e.className,Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().right)])"));
        throw Error('Layout or page failure: '+route);
      }
      await picture(route+'-'+mode);
    }
  }
} finally {ws.close();}
