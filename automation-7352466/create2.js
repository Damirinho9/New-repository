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
  let savedGuid='';
  page.on('console',m=>console.log('PAGE',m.type(),m.text()));
  page.on('pageerror',e=>console.log('PAGEERROR',e.message));
  await page.exposeFunction('reportLearningAppMessage', data=>{
    console.log('WINDOW_MESSAGE',String(data));
    const m=String(data).match(/^LEARNINGAPP\|SAVED\|(.+)$/);
    if(m) savedGuid=m[1];
  });
  await page.addInitScript(()=>{
    window.addEventListener('message',e=>{
      if(typeof e.data==='string' && e.data.indexOf('LEARNINGAPP')===0){
        window.reportLearningAppMessage(e.data);
      }
    });
  });
  await page.goto('https://learningapps.org/api?createapp&template=70&lang=RU',{waitUntil:'networkidle',timeout:60000});
  await page.waitForFunction(()=>window.AppCreator && typeof AppCreator.mediaTypeSelected==='function');

  await page.locator('#LearningApp_title').fill(title);
  await page.locator('#LearningApp_task').fill(task);
  await page.evaluate((target)=>{
    function visibleRows(){return [...document.querySelectorAll('[id^="param_cards_"]')].filter(e=>getComputedStyle(e).display!=='none' && !e.classList.contains('hiddenTableRow')).length;}
    while(visibleRows()<target) AppCreator.addNewListElement('cards');
  },cards.length);
  for(let i=1;i<=cards.length;i++){
    await page.evaluate((id)=>AppCreator.mediaTypeSelected(id,'text'),'c_'+i);
    await page.locator('#c_'+i+'_text').fill(cards[i-1]);
    await page.locator('#c_'+i+'_text').evaluate(el=>{el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));el.blur();});
  }
  const feedback=page.locator('#feedback');
  if(await feedback.count()) await feedback.fill('Верно! События расположены в правильной последовательности.');
  await page.screenshot({path:'automation-7352466/output2/before-submit.png',fullPage:true});
  await page.evaluate(()=>AppCreator.submitForm());
  await page.waitForTimeout(5000);
  console.log('PREVIEW_URL',page.url());
  const save=page.locator('#saveBtn');
  if(await save.count()) await save.click();
  await page.waitForTimeout(7000);
  console.log('AFTER_SAVE_URL',page.url(),'SAVED_GUID',savedGuid);
  if(!savedGuid){
    const g=await page.locator('#LearningApp_GUID').count()?await page.locator('#LearningApp_GUID').inputValue():'';
    if(g && g!=='null') savedGuid=g;
  }
  let publicUrl=savedGuid?'https://learningapps.org/display?v='+savedGuid:'';
  let verify={};
  if(publicUrl){
    const res=await page.request.get(publicUrl);
    const body=await res.text();
    verify={status:res.status(),url:res.url(),hasTitle:body.includes(title),len:body.length};
    fs.writeFileSync('automation-7352466/output2/public.html',body);
  }
  await page.screenshot({path:'automation-7352466/output2/final.png',fullPage:true});
  const result={title,task,cards,guid:savedGuid,publicUrl,verify,finalUrl:page.url()};
  fs.writeFileSync('automation-7352466/output2/result.json',JSON.stringify(result,null,2));
  console.log('RESULT_JSON',JSON.stringify(result));
  await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});
