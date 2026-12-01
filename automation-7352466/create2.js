const fs = require('fs');

const title='Внутренняя политика Алексея Михайловича - хронология';
const task='Расположите события внутренней политики царя Алексея Михайловича в правильной последовательности.';
const cards=[
  '1645 - начало царствования Алексея Михайловича',
  'Рост налоговой нагрузки и недовольства населения',
  '1648 - Соляной бунт',
  '1649 - принятие Соборного уложения',
  '1650 - восстания в Новгороде и Пскове'
];

async function main(){
  fs.mkdirSync('automation-7352466/output2',{recursive:true});
  const candidates=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium','/usr/bin/chromium-browser'];
  const executablePath=candidates.find(p=>fs.existsSync(p));
  if(!executablePath) throw new Error('No system Chrome');
  const {chromium}=require('playwright-core');
  const browser=await chromium.launch({headless:true,executablePath,args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1400}});
  page.on('console',m=>console.log('PAGE',m.type(),m.text()));
  page.on('pageerror',e=>console.log('PAGEERROR',e.message));
  await page.goto('https://learningapps.org/create?new=70&clear=1&lang=RU',{waitUntil:'networkidle',timeout:60000});
  await page.waitForFunction(()=>window.AppCreator && typeof AppCreator.mediaTypeSelected==='function');

  await page.locator('#LearningApp_title').fill(title);
  await page.locator('#LearningApp_task').fill(task);

  // Reveal exactly five card rows.
  await page.evaluate((target)=>{
    function visibleRows(){
      return [...document.querySelectorAll('[id^="param_cards_"]')].filter(e=>getComputedStyle(e).display!=='none' && !e.classList.contains('hiddenTableRow')).length;
    }
    while(visibleRows()<target) AppCreator.addNewListElement('cards');
  },cards.length);

  for(let i=1;i<=cards.length;i++){
    await page.evaluate((id)=>AppCreator.mediaTypeSelected(id,'text'),'c_'+i);
    await page.waitForFunction((id)=>{
      const c=document.getElementById(id+'_mediacontent');
      return c && [...c.querySelectorAll('input,textarea')].some(e=>e.type!=='hidden');
    },'c_'+i);
    const loc=page.locator('#c_'+i+'_mediacontent input:not([type="hidden"]), #c_'+i+'_mediacontent textarea').first();
    await loc.fill(cards[i-1]);
    await loc.evaluate(el=>{
      el.dispatchEvent(new Event('input',{bubbles:true}));
      el.dispatchEvent(new Event('change',{bubbles:true}));
      el.blur();
    });
    const state=await page.evaluate((id)=>({
      hidden:document.getElementById(id)?.value,
      html:document.getElementById(id+'_mediacontent')?.innerHTML
    }),'c_'+i);
    console.log('CARD',i,JSON.stringify(state));
  }

  // Make ordering clear and use positive feedback.
  const feedback=page.locator('#feedback');
  if(await feedback.count()) await feedback.fill('Верно! События расположены в правильной последовательности.');
  const display=page.locator('#display');
  if(await display.count()){
    await display.evaluate(el=>{el.value='Карточки размещены вертикально (сверху вниз)';el.dispatchEvent(new Event('change',{bubbles:true}));});
  }

  await page.screenshot({path:'automation-7352466/output2/before-submit.png',fullPage:true});
  await page.evaluate(()=>AppCreator.submitForm());

  await page.waitForTimeout(7000);
  console.log('AFTER_SUBMIT_URL',page.url());
  console.log('GUID_AFTER_SUBMIT',await page.locator('#LearningApp_GUID').count()?await page.locator('#LearningApp_GUID').inputValue():'NOFIELD');
  const previewText=await page.locator('#AppCreatorPreview').count()?await page.locator('#AppCreatorPreview').innerText().catch(()=> ''):'';
  console.log('PREVIEW_TEXT',previewText.slice(0,5000));
  const controls=await page.locator('a,button,input[type=button],input[type=submit]').evaluateAll(els=>els.map(e=>({
    tag:e.tagName,id:e.id||'',text:(e.innerText||e.value||e.textContent||'').trim(),href:e.href||'',onclick:e.getAttribute('onclick')||''
  })).filter(x=>x.text||x.href||x.onclick));
  fs.writeFileSync('automation-7352466/output2/controls-after-submit.json',JSON.stringify(controls,null,2));
  console.log('SAVE_CONTROLS',JSON.stringify(controls.filter(x=>/сохран|save|готов|finish|упражнен/i.test(x.text+' '+x.onclick+' '+x.href)).slice(0,50)));

  await page.screenshot({path:'automation-7352466/output2/after-submit.png',fullPage:true});

  // Click a save/publish control if one is present.
  const candidatesText=['Сохранить приложение','Сохранить упражнение','Сохранить','Save App','save app'];
  let clicked=false;
  for(const txt of candidatesText){
    const l=page.getByText(txt,{exact:false}).filter({visible:true}).first();
    if(await l.count()){
      try{ await l.click({timeout:3000}); clicked=true; console.log('CLICKED_SAVE',txt); break; }catch(e){}
    }
  }
  if(!clicked){
    const l=page.locator('a,button').filter({hasText:/сохран|save/i}).first();
    if(await l.count()) try{await l.click({timeout:3000});clicked=true;console.log('CLICKED_SAVE_FALLBACK');}catch(e){}
  }

  if(clicked) await page.waitForTimeout(6000);
  console.log('FINAL_URL',page.url());
  await page.screenshot({path:'automation-7352466/output2/final.png',fullPage:true});

  let guid='';
  const m=page.url().match(/[?&](?:v|edit)=([a-zA-Z0-9_-]+)/);
  if(m) guid=m[1];
  if(!guid && await page.locator('#LearningApp_GUID').count()) {
    const g=await page.locator('#LearningApp_GUID').inputValue();
    if(g && g!=='null') guid=g;
  }
  let publicUrl=guid?'https://learningapps.org/display?v='+guid:'';
  let verify={};
  if(publicUrl){
    const res=await page.request.get(publicUrl);
    const body=await res.text();
    verify={status:res.status(),url:res.url(),hasTitle:body.includes(title),len:body.length};
    fs.writeFileSync('automation-7352466/output2/public.html',body);
  }
  const result={title,task,cards,guid,publicUrl,clickedSave:clicked,verify,finalUrl:page.url()};
  fs.writeFileSync('automation-7352466/output2/result.json',JSON.stringify(result,null,2));
  console.log('RESULT_JSON',JSON.stringify(result));

  await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});