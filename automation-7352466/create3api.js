const fs=require('fs');

const title='Внутренняя политика Алексея Михайловича - викторина';
const task='Выберите один правильный ответ в каждом вопросе.';
const qs=[
 {q:'В каком году произошёл Соляной бунт?', a:['1648 год','1645 год','1649 год','1650 год'], right:0},
 {q:'В каком году было принято Соборное уложение?', a:['1649 год','1648 год','1650 год','1654 год'], right:0},
 {q:'Кем был Борис Морозов?', a:['Боярином и воспитателем царя, влиятельным государственным деятелем','Патриархом Московским','Воеводой Новгорода','Иностранным послом'], right:0},
 {q:'Какое последствие Соборного уложения относится к положению крестьян?', a:['Усиление крепостной зависимости','Отмена крепостной зависимости','Освобождение крестьян от повинностей','Переход крестьян в посадское сословие'], right:0},
 {q:'Кого в XVII веке называли посадскими людьми?', a:['Городское население, несшее государственные повинности','Только дворян на военной службе','Духовенство крупных монастырей','Крестьян, живших исключительно в дворцовых сёлах'], right:0},
 {q:'Какая тенденция была характерна для внутренней политики Алексея Михайловича?', a:['Усиление самодержавной власти','Отказ царя от центрального управления','Передача всей власти Земскому собору','Ликвидация приказной системы'], right:0},
 {q:'В каких городах произошли крупные восстания в 1650 году?', a:['В Новгороде и Пскове','В Москве и Смоленске','В Казани и Астрахани','В Туле и Рязани'], right:0},
 {q:'Что было одной из причин городского недовольства и выступлений?', a:['Рост налоговой нагрузки и ухудшение положения населения','Полная отмена государственных налогов','Ликвидация всех городских повинностей','Передача городам полной политической независимости'], right:0}
];

async function setText(frame,id,text){
  await frame.evaluate(id=>AppCreator.mediaTypeSelected(id,'text'),id);
  await frame.waitForFunction(id=>{
    const c=document.getElementById(id+'_mediacontent');
    return c && [...c.querySelectorAll('input,textarea')].some(e=>e.type!=='hidden');
  },id);
  const loc=frame.locator('#'+id+'_mediacontent input:not([type="hidden"]), #'+id+'_mediacontent textarea').first();
  await loc.fill(text);
  await loc.evaluate(el=>{
    el.dispatchEvent(new Event('input',{bubbles:true}));
    el.dispatchEvent(new Event('change',{bubbles:true}));
    el.blur();
  });
}
async function ensureVisible(frame,listName,prefix,target){
  await frame.evaluate(({listName,prefix,target})=>{
    function visible(){
      return [...document.querySelectorAll('[id^="param_'+prefix+'_"]')].filter(e=>getComputedStyle(e).display!=='none'&&!e.classList.contains('hiddenTableRow')).length;
    }
    while(visible()<target) AppCreator.addNewListElement(listName);
  },{listName,prefix,target});
}

async function main(){
 fs.mkdirSync('automation-7352466/output-quiz',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1600}});
 const messages=[];
 await page.exposeFunction('recordLAMessage',msg=>{messages.push(String(msg));console.log('POSTMESSAGE',String(msg));});
 await page.addInitScript(()=>window.addEventListener('message',e=>window.recordLAMessage(e.data).catch(()=>{})));
 page.on('console',m=>console.log('CONSOLE',m.type(),m.text()));
 await page.goto('https://learningapps.org/api?createapp&template=77&lang=RU',{waitUntil:'networkidle',timeout:60000});
 const frame=page.frames().find(f=>f.url().includes('learningapps.org')) || page.mainFrame();
 await frame.waitForFunction(()=>window.AppCreator && typeof AppCreator.mediaTypeSelected==='function',{timeout:30000});
 await frame.locator('#LearningApp_title').fill(title);
 await frame.locator('#LearningApp_task').fill(task);

 // Ensure eight question blocks are visible.
 await ensureVisible(frame,'questions','questions',qs.length);

 for(let qi=1; qi<=qs.length; qi++){
   const item=qs[qi-1];
   await setText(frame,'question'+qi,item.q);
   await ensureVisible(frame,'answers'+qi,'answers'+qi,4);
   for(let ai=1; ai<=4; ai++){
     await setText(frame,'answer'+qi+'_'+ai,item.a[ai-1]);
     const rid='right'+qi+'_'+ai;
     await frame.evaluate(({rid,val})=>{
       const el=document.getElementById(rid);
       if(el){el.value=val?'true':'false';el.dispatchEvent(new Event('change',{bubbles:true}));}
       const b=document.getElementById(rid+'_btn');
       if(b){
         if(val) b.classList.add('active');
         else b.classList.remove('active');
       }
     },{rid,val:ai-1===item.right});
   }
 }
 if(await frame.locator('#feedback').count()) await frame.locator('#feedback').fill('Верно! Вы хорошо знаете внутреннюю политику Алексея Михайловича.');
 await page.screenshot({path:'automation-7352466/output-quiz/filled.png',fullPage:true});
 await frame.evaluate(()=>AppCreator.submitForm());
 for(let n=0;n<15;n++){
   if(messages.some(x=>x.startsWith('LEARNINGAPP|PREVIEW|')||x.startsWith('LEARNINGAPP|SAVED|'))) break;
   await page.waitForTimeout(1000);
 }
 console.log('MESSAGES',JSON.stringify(messages));
 await page.screenshot({path:'automation-7352466/output-quiz/preview.png',fullPage:true});
 let guid='';
 for(const m of messages){
   let z=m.match(/^LEARNINGAPP\|(?:PREVIEW|SAVED)\|(.+)$/);
   if(z){guid=z[1].trim();break;}
 }
 let verify={};
 if(guid){
   const publicUrl='https://learningapps.org/display?v='+guid;
   const res=await page.request.get(publicUrl);
   const body=await res.text();
   verify={publicUrl,status:res.status(),hasTitle:body.includes(title),len:body.length};
   fs.writeFileSync('automation-7352466/output-quiz/public.html',body);
 }
 const result={guid,messages,verify,title,questions:qs};
 fs.writeFileSync('automation-7352466/output-quiz/result.json',JSON.stringify(result,null,2));
 console.log('RESULT_JSON',JSON.stringify(result));
 await browser.close();
}
main().catch(e=>{console.error('FATAL',e);process.exit(1)});