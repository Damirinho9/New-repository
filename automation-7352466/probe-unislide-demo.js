const fs=require('fs');
async function main(){
  const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  const {chromium}=require('playwright-core');
  const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1200}});
  const reqs=[];
  page.on('request',r=>{const u=r.url(); if(/unislide|usld|ainox/i.test(u)){const x={method:r.method(),url:u,post:(r.postData()||'').slice(0,1000)};reqs.push(x); if(/present|slide|session|player|theme|template|api/i.test(u)) console.log('REQ',JSON.stringify(x));}});
  page.on('response',async r=>{const u=r.url(); if(/unislide|usld|ainox/i.test(u)&&/present|slide|session|player|theme|template|api/i.test(u)){console.log('RESP',r.status(),u);}});
  await page.goto('https://app.unislide.ru/demo',{waitUntil:'networkidle',timeout:60000});
  console.log('URL',page.url(),'TITLE',await page.title());
  console.log('PROCESS_ENV',await page.evaluate(()=>({api:globalThis.process?.env?.NEXT_PUBLIC_API_ORIGIN||null,env:globalThis.process?.env||null})));
  console.log('NEXT_DATA',JSON.stringify(await page.evaluate(()=>window.__NEXT_DATA__||null)).slice(0,8000));
  console.log('BODY',(await page.locator('body').innerText()).slice(0,5000).replace(/\s+/g,' '));
  console.log('REQUESTS',JSON.stringify(reqs));
  await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});