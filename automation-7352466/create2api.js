const fs=require('fs');

const title='Внутренняя политика Алексея Михайловича - хронология';
const task='Расположите события внутренней политики царя Алексея Михайловича в правильной последовательности.';
const cards=[
'1645 - начало царствования Алексея Михайловича',
'Рост налоговой нагрузки и недовольства населения',
'1648 - Соляной бунт',
'1649 - принятие Соборного уложения',
'1650 - восстания в Новгороде и Пскове'
];

async function fillEditor(frame){
  await frame.waitForFunction(()=>window.AppCreator && typeof AppCreator.mediaTypeSelected==='function',{timeout:30000});
  await frame.locator('#LearningApp_title').fill(title);
  await frame.locator('#LearningApp_task').fill(task);
  await frame.evaluate((target)=>{
    function visibleRows(){
      return [...document.querySelectorAll('[id^="param_cards_"]')].filter(e=>getComputedStyle(e).display!=='none'&&!e.classList.contains('hiddenTableRow')).length;
    }
    while(visibleRows()<target) AppCreator.addNewListElement('cards');
  },cards.length);
  for(let i=1;i<=cards.length;i++){
    await frame.evaluate(id=>AppCreator.mediaTypeSelected(id,'text'),'c_'+i);
    await frame.waitForFunction(id=>{
      const c=document.getElementById(id+'_mediacontent');
      return c && [...c.querySelectorAll('input,textarea')].some(e=>e.type!=='hidden');
    },'c_'+i);
    const loc=frame.locator('#c_'+i+'_mediacontent input:not([type="hidden"]), #c_'+i+'_mediacontent textarea').first();
    await loc.fill(cards[i-1]);
    await loc.evaluate(el=>{
      el.dispatchEvent(new Event('input',{bubbles:true}));
      el.dispatchEvent(new Event('change',{bubbles:true}));
      el.blur();
    });
  }
  if(await frame.locator('#feedback').count()) await frame.locator('#feedback').fill('Верно! События расположены в правильной последовательности.');
}

async function main(){
 fs.mkdirSync('automation-7352466/output-api',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1400}});
 const messages=[];
 await page.exposeFunction('recordLAMessage',msg=>{messages.push(String(msg));console.log('POSTMESSAGE',String(msg));});
 await page.addInitScript(()=>window.addEventListener('message',e=>window.recordLAMessage(e.data).catch(()=>{})));
 page.on('console',m=>console.log('CONSOLE',m.type(),m.text()));
 page.on('request',r=>{if(/learningapps\.org/i.test(r.url()) && /api|create|save|app/i.test(r.url())) console.log('REQ',r.method(),r.url(),(r.postData()||'').slice(0,1200));});
 page.on('response',async r=>{
   if(/learningapps\.org/i.test(r.url()) && /api|create|save|app/i.test(r.url())){
     let body=''; try{body=(await r.text()).slice(0,2000)}catch(e){}
     console.log('RESP',r.status(),r.url(),body.replace(/\s+/g,' ').slice(0,2000));
   }
 });
 await page.goto('https://learningapps.org/api?createapp&template=70&lang=RU',{waitUntil:'networkidle',timeout:60000});
 console.log('TOP_URL',page.url());
 console.log('FRAMES',page.frames().map(f=>f.url()));
 await page.screenshot({path:'automation-7352466/output-api/open.png',fullPage:true});
 const frame=page.frames().find(f=>f.url().includes('/create')) || page.mainFrame();
 console.log('EDITOR_FRAME',frame.url());
 await fillEditor(frame);
 await page.screenshot({path:'automation-7352466/output-api/filled.png',fullPage:true});
 await frame.evaluate(()=>AppCreator.submitForm());
 await page.waitForTimeout(5000);
 console.log('AFTER_PREVIEW',page.url(),frame.url());
 await page.screenshot({path:'automation-7352466/output-api/preview.png',fullPage:true});
 // Use official API editor save function.
 await frame.evaluate(()=>AppCreator.saveApp());
 for(let n=0;n<12;n++){
   if(messages.some(x=>x.startsWith('LEARNINGAPP|SAVED|'))) break;
   await page.waitForTimeout(1000);
 }
 console.log('MESSAGES',JSON.stringify(messages));
 console.log('AFTER_SAVE',page.url(),frame.url());
 await page.screenshot({path:'automation-7352466/output-api/after-save.png',fullPage:true});
 let guid='';
 for(const m of messages){
   const z=m.match(/^LEARNINGAPP\|SAVED\|(.+)$/);
   if(z){guid=z[1].trim();break;}
 }
 if(!guid){
   const urls=[page.url(),...page.frames().map(f=>f.url())];
   for(const u of urls){
     const z=u.match(/[?&](?:v|edit)=([a-zA-Z0-9_-]+)/);
     if(z){guid=z[1];break;}
   }
 }
 let verify={};
 if(guid){
   const publicUrl='https://learningapps.org/display?v='+guid;
   const res=await page.request.get(publicUrl);
   const body=await res.text();
   verify={publicUrl,status:res.status(),hasTitle:body.includes(title),len:body.length};
   fs.writeFileSync('automation-7352466/output-api/public.html',body);
 }
 const result={guid,messages,verify,topUrl:page.url(),frameUrl:frame.url()};
 fs.writeFileSync('automation-7352466/output-api/result.json',JSON.stringify(result,null,2));
 console.log('RESULT_JSON',JSON.stringify(result));
 await browser.close();
}
main().catch(e=>{console.error('FATAL',e);process.exit(1)});