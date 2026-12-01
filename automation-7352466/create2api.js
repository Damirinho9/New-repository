const fs=require('fs');

const quiz=[
 {q:'В каком году произошёл Соляной бунт?',a:['1648','1649','1650','1662']},
 {q:'В каком году было принято Соборное уложение?',a:['1649','1645','1650','1670']},
 {q:'Кто был боярином и воспитателем Алексея Михайловича, чья политика вызывала недовольство?',a:['Борис Морозов','Степан Разин','Аввакум','Фёдор Ртищев']},
 {q:'Какое последствие Соборного уложения особенно затронуло крестьян?',a:['Бессрочный сыск беглых крестьян','Отмена налогов','Право свободного перехода','Освобождение от повинностей']},
 {q:'Кто такие посадские люди?',a:['Городское население, связанное государственными повинностями','Дворцовая знать','Только духовенство','Иностранные купцы']},
 {q:'Какая тенденция усиливалась во внутренней политике Алексея Михайловича?',a:['Укрепление самодержавной власти','Отказ от центральной власти','Ликвидация приказов','Передача власти городам']},
 {q:'В каком городе в 1650 году произошло крупное восстание?',a:['Новгород','Тула','Смоленск','Казань']},
 {q:'Какой ещё город вместе с Новгородом был охвачен восстанием в 1650 году?',a:['Псков','Ярославль','Владимир','Рязань']}
];

async function setMediaText(frame, baseId, text){
  await frame.evaluate(id=>AppCreator.mediaTypeSelected(id,'text'),baseId);
  await frame.waitForFunction(id=>{
    const c=document.getElementById(id+'_mediacontent');
    return c && [...c.querySelectorAll('input,textarea')].some(e=>e.type!=='hidden');
  },baseId,{timeout:10000});
  const loc=frame.locator('#'+baseId+'_mediacontent input:not([type="hidden"]), #'+baseId+'_mediacontent textarea').first();
  await loc.fill(text);
  await loc.evaluate(el=>{el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));el.blur();});
}

async function main(){
 fs.mkdirSync('automation-7352466/output-quiz',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1500}});
 const messages=[];
 await page.exposeFunction('recordLAMessage',msg=>{messages.push(String(msg));console.log('POSTMESSAGE',String(msg));});
 await page.addInitScript(()=>window.addEventListener('message',e=>window.recordLAMessage(e.data).catch(()=>{})));
 page.on('console',m=>console.log('CONSOLE',m.type(),m.text()));
 await page.goto('https://learningapps.org/api?createapp&template=77&lang=RU',{waitUntil:'networkidle',timeout:60000});
 await page.waitForFunction(()=>window.AppCreator && AppCreator.parametersXML);
 const schema=await page.evaluate(()=>AppCreator.parametersXML);
 console.log('SCHEMA',JSON.stringify(schema));
 fs.writeFileSync('automation-7352466/output-quiz/schema.json',JSON.stringify(schema,null,2));
 await page.locator('#LearningApp_title').fill('Внутренняя политика Алексея Михайловича - викторина');
 await page.locator('#LearningApp_task').fill('Выберите правильный ответ на каждый вопрос.');

 const outer=await page.evaluate(()=>{
   const ps=AppCreator.parametersXML.parameters||AppCreator.parametersXML.parameter||[];
   const arr=Array.isArray(ps)?ps:[ps];
   const p=arr.find(x=>x && x.t==='list');
   return p?p.name:'';
 });
 console.log('OUTER_LIST',outer);
 if(!outer) throw new Error('No outer list');
 await page.evaluate(({name,target})=>{
   function vis(name){return [...document.querySelectorAll('[id^="param_'+name+'_"]')].filter(e=>getComputedStyle(e).display!=='none'&&!e.classList.contains('hiddenTableRow')).length;}
   let guard=0; while(vis(name)<target && guard++<20) AppCreator.addNewListElement(name);
 },{name:outer,target:quiz.length});
 await page.waitForTimeout(500);
 const rows=page.locator('[id^="param_'+outer+'_"]:visible');
 console.log('ROW_COUNT',await rows.count());

 for(let i=0;i<quiz.length;i++){
   const row=rows.nth(i);
   const rowId=await row.getAttribute('id');
   console.log('ROW',i+1,rowId);
   // Try to expand nested answer lists to 4 via add buttons scoped to this row.
   const addButtons=row.locator('button,a,input[type="button"]').filter({hasText:/добавить|weiteres|add/i});
   for(let k=0;k<5;k++){
     const cnt=await addButtons.count();
     if(!cnt) break;
     try{await addButtons.last().click(); await page.waitForTimeout(100);}catch(e){break;}
   }
   const mediaBases=await row.locator('[id$="_mediacontent"]').evaluateAll(es=>es.map(e=>e.id.replace(/_mediacontent$/,'')));
   console.log('MEDIA_BASES',i+1,JSON.stringify(mediaBases));
   if(mediaBases.length<2) throw new Error('Too few media fields in row '+(i+1));
   await setMediaText(page,mediaBases[0],quiz[i].q);
   for(let j=1;j<mediaBases.length;j++){
     const val=quiz[i].a[(j-1)%quiz[i].a.length];
     await setMediaText(page,mediaBases[j],val);
   }
   // Mark first available answer correctness control; prefer radio, then checkbox.
   const radios=row.locator('input[type="radio"]:visible');
   if(await radios.count()) await radios.first().check().catch(()=>{});
   else {
     const checks=row.locator('input[type="checkbox"]:visible');
     if(await checks.count()) await checks.first().check().catch(()=>{});
   }
 }
 await page.screenshot({path:'automation-7352466/output-quiz/filled.png',fullPage:true});
 await page.evaluate(()=>AppCreator.submitForm());
 for(let n=0;n<15;n++){
   if(messages.some(x=>x.startsWith('LEARNINGAPP|PREVIEW|'))) break;
   await page.waitForTimeout(1000);
 }
 const pm=messages.find(x=>x.startsWith('LEARNINGAPP|PREVIEW|'))||'';
 const guid=pm.split('|')[2]||'';
 let verify={};
 if(guid){
   const publicUrl='https://learningapps.org/display?v='+guid;
   const res=await page.request.get(publicUrl);
   const body=await res.text();
   verify={publicUrl,status:res.status(),hasTitle:body.includes('Внутренняя политика Алексея Михайловича - викторина'),len:body.length};
   fs.writeFileSync('automation-7352466/output-quiz/public.html',body);
 }
 await page.screenshot({path:'automation-7352466/output-quiz/preview.png',fullPage:true});
 const result={guid,messages,verify};
 fs.writeFileSync('automation-7352466/output-quiz/result.json',JSON.stringify(result,null,2));
 console.log('RESULT_JSON',JSON.stringify(result));
 await browser.close();
}
main().catch(e=>{console.error('FATAL',e);process.exit(1)});
