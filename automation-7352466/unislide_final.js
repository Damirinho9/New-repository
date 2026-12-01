const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright-core');
const out='automation-7352466/unislide-final';fs.mkdirSync(out,{recursive:true});
async function post(u,b){const r=await fetch(u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)});const t=await r.text();if(!r.ok)throw new Error(u+' HTTP '+r.status+' '+t.slice(0,300));try{return JSON.parse(t)}catch{return t}}
async function snap(p,n){await p.screenshot({path:path.join(out,n+'.png'),fullPage:true});}
async function saveWait(p){await p.keyboard.press('Tab').catch(()=>{});await p.waitForTimeout(900);}
async function selectType(p,name,nth=0){await p.getByRole('button',{name:'Добавить слайд'}).click();await p.waitForTimeout(250);const items=p.locator('button[role="none"]');const hits=[];for(let i=0;i<await items.count();i++){if((await items.nth(i).innerText()).trim()===name)hits.push(i);}if(hits.length<=nth)throw new Error('Slide type not found: '+name+' #'+nth+' hits='+hits.length);await items.nth(hits[nth]).click();await p.waitForTimeout(650);}
async function fillInfo(p,text){const ed=p.locator('.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(text);await saveWait(p);}
async function fillMC(p,q,opts,right){const ed=p.locator('.ql-editor[data-placeholder="Текст вопроса"],.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(q);const ans=p.locator('input[placeholder^="Вариант"]');for(let i=0;i<4;i++){await ans.nth(i).fill(opts[i]);await ans.nth(i).press('Tab');}const checks=p.locator('input[name="question"]');for(let i=0;i<await checks.count();i++){if(await checks.nth(i).isChecked())await checks.nth(i).uncheck();}await checks.nth(right).check();await saveWait(p);}
async function fillPoll(p,q,opts){const ed=p.locator('.ql-editor[data-placeholder="Текст вопроса"],.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(q);const ans=p.locator('input[placeholder^="Вариант"]');for(let i=0;i<4;i++){await ans.nth(i).fill(opts[i]);await ans.nth(i).press('Tab');}await saveWait(p);}
(async()=>{
 const email='ry7352466'+Date.now().toString(36)+crypto.randomBytes(3).toString('hex')+'@euploading.com';
 const pw='U7!'+crypto.randomBytes(14).toString('base64url');console.log('::add-mask::'+email);console.log('::add-mask::'+pw);
 await post('https://api.mail.tm/accounts',{address:email,password:pw});
 const exe=['/usr/bin/google-chrome','/usr/bin/chromium'].find(fs.existsSync);
 const b=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const p=await b.newPage({locale:'ru-RU',viewport:{width:1600,height:1200}});
 await p.goto('https://app.unislide.io/auth/register',{waitUntil:'networkidle',timeout:60000});
 await p.locator('#register-name').fill('Ряховских Людмила');await p.locator('#register-email').fill(email);await p.locator('#register-password').fill(pw);
 const news=p.locator('input[name="newsletters"]');if(await news.count()&&await news.isChecked())await news.uncheck();
 await p.getByRole('button',{name:'Зарегистрироваться'}).click();await p.waitForTimeout(3000);
 await p.goto('https://app.unislide.io/my/presentations',{waitUntil:'networkidle',timeout:60000});
 await p.getByRole('button',{name:'Новая презентация'}).click();await p.waitForTimeout(1800);
 const title=p.locator('input[placeholder="Название презентации"]');await title.fill('Внутренняя политика царя Алексея Михайловича');await saveWait(p);
 // first slide -> information
 await p.getByRole('button',{name:'Вопрос с вариантами ответов'}).first().click();await p.waitForTimeout(250);await p.locator('button[role="none"]').filter({hasText:/^Слайд с информацией$/}).first().click();await p.waitForTimeout(500);
 const infos=[
 'Внутренняя политика царя Алексея Михайловича\nИстория России, 7 класс\nОсновные события и решения середины XVII века.',
 'Начало царствования\nАлексей Михайлович вступил на престол в 1645 году. Большое влияние в первые годы имел боярин Борис Морозов - воспитатель царя и государственный деятель.',
 'Налог на соль\nВ 1646 году правительство повысило налог на соль. Соль была важным продуктом для хранения пищи, поэтому подорожание вызвало недовольство. Ожидаемые доходы не были получены: потребление соли сократилось.',
 'Соляной бунт 1648 года\nВ Москве вспыхнуло крупное городское восстание. Недовольство было связано с налоговой политикой и злоупотреблениями. Среди требований звучало удаление Бориса Морозова от управления.',
 'Соборное уложение 1649 года\nЗемский собор утвердил новый свод законов. Работой Уложенного приказа руководил князь Никита Одоевский. Уложение усилило центральную власть и закрепило бессрочный сыск беглых крестьян.',
 'Восстания 1650 года\nВ Новгороде и Пскове произошли городские выступления. Они показали сохранявшуюся социальную напряженность и стали частью общей картины внутренних конфликтов середины XVII века.'
 ];
 await fillInfo(p,infos[0]);
 for(let i=1;i<infos.length;i++){await selectType(p,'Слайд с информацией');await fillInfo(p,infos[i]);}
 const qs=[
 ['В каком году произошел Соляной бунт?',['1648 год','1645 год','1649 год','1650 год'],0],
 ['Кто был воспитателем царя Алексея Михайловича и влиятельным государственным деятелем в первые годы его правления?',['Борис Морозов','Никита Одоевский','патриарх Никон','Афанасий Ордин-Нащокин'],0],
 ['В каком году было принято Соборное уложение?',['1649 год','1648 год','1650 год','1654 год'],0],
 ['Что произошло после повышения налога на соль?',['Потребление соли сократилось, а недовольство населения выросло','Налоговые поступления сразу резко выросли','Соль стала бесплатной','Городские повинности были отменены'],0],
 ['В каких городах произошли крупные восстания в 1650 году?',['В Новгороде и Пскове','В Москве и Смоленске','В Казани и Астрахани','В Туле и Рязани'],0]
 ];
 for(const [q,opts,right] of qs){await selectType(p,'С вариантами ответов',0);await fillMC(p,q,opts,right);}
 await selectType(p,'С вариантами ответов',1);
 await fillPoll(p,'Какое последствие внутренней политики Алексея Михайловича вы считаете наиболее значимым?',['Принятие Соборного уложения 1649 года','Усиление самодержавной власти','Изменение положения посадских людей','Усиление крепостной зависимости']);
 await p.waitForTimeout(2500);
 const launch=await p.getByRole('link',{name:'Запустить'}).getAttribute('href');
 const editUrl=p.url();await snap(p,'01_editor_final');
 const pub=await b.newPage({locale:'ru-RU',viewport:{width:1600,height:1000}});await pub.goto(launch,{waitUntil:'domcontentloaded',timeout:60000});await pub.waitForTimeout(4500);await snap(pub,'02_public_launch');
 const publicText=(await pub.locator('body').innerText()).slice(0,12000);
 const verify=await pub.request.get(launch);
 const slideCount=await p.locator('div[role="button"]').evaluateAll(es=>es.filter(e=>/^\d+\./.test((e.innerText||'').trim())).length);const result={title:'Внутренняя политика царя Алексея Михайловича',editUrl,publicUrl:launch,httpStatus:verify.status(),publicTitle:await pub.title(),publicTextSample:publicText.slice(0,3000),infoSlides:6,questions:5,polls:1,expectedSlides:12,detectedSlides:slideCount};
 fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(result,null,2));
 fs.writeFileSync(path.join(out,'public_url.txt'),launch+'\n');
 console.log('FINAL_RESULT',JSON.stringify(result));await b.close();
})().catch(e=>{console.error('FATAL',e.stack||e);process.exit(1)});)}).nth(nth);await b.click();await p.waitForTimeout(650);}
async function fillInfo(p,text){const ed=p.locator('.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(text);await saveWait(p);}
async function fillMC(p,q,opts,right){const ed=p.locator('.ql-editor[data-placeholder="Текст вопроса"],.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(q);const ans=p.locator('input[placeholder^="Вариант"]');for(let i=0;i<4;i++){await ans.nth(i).fill(opts[i]);await ans.nth(i).press('Tab');}const checks=p.locator('input[name="question"]');for(let i=0;i<await checks.count();i++){if(await checks.nth(i).isChecked())await checks.nth(i).uncheck();}await checks.nth(right).check();await saveWait(p);}
async function fillPoll(p,q,opts){const ed=p.locator('.ql-editor[data-placeholder="Текст вопроса"],.ql-editor[data-placeholder="Текст слайда"]').first();await ed.fill(q);const ans=p.locator('input[placeholder^="Вариант"]');for(let i=0;i<4;i++){await ans.nth(i).fill(opts[i]);await ans.nth(i).press('Tab');}await saveWait(p);}
(async()=>{
 const email='ry7352466'+Date.now().toString(36)+crypto.randomBytes(3).toString('hex')+'@euploading.com';
 const pw='U7!'+crypto.randomBytes(14).toString('base64url');console.log('::add-mask::'+email);console.log('::add-mask::'+pw);
 await post('https://api.mail.tm/accounts',{address:email,password:pw});
 const exe=['/usr/bin/google-chrome','/usr/bin/chromium'].find(fs.existsSync);
 const b=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const p=await b.newPage({locale:'ru-RU',viewport:{width:1600,height:1200}});
 await p.goto('https://app.unislide.io/auth/register',{waitUntil:'networkidle',timeout:60000});
 await p.locator('#register-name').fill('Ряховских Людмила');await p.locator('#register-email').fill(email);await p.locator('#register-password').fill(pw);
 const news=p.locator('input[name="newsletters"]');if(await news.count()&&await news.isChecked())await news.uncheck();
 await p.getByRole('button',{name:'Зарегистрироваться'}).click();await p.waitForTimeout(3000);
 await p.goto('https://app.unislide.io/my/presentations',{waitUntil:'networkidle',timeout:60000});
 await p.getByRole('button',{name:'Новая презентация'}).click();await p.waitForTimeout(1800);
 const title=p.locator('input[placeholder="Название презентации"]');await title.fill('Внутренняя политика царя Алексея Михайловича');await saveWait(p);
 // first slide -> information
 await p.getByRole('button',{name:'Вопрос с вариантами ответов'}).first().click();await p.waitForTimeout(250);await p.getByRole('button',{name:'Слайд с информацией',exact:true}).first().click();await p.waitForTimeout(500);
 const infos=[
 'Внутренняя политика царя Алексея Михайловича\nИстория России, 7 класс\nОсновные события и решения середины XVII века.',
 'Начало царствования\nАлексей Михайлович вступил на престол в 1645 году. Большое влияние в первые годы имел боярин Борис Морозов - воспитатель царя и государственный деятель.',
 'Налог на соль\nВ 1646 году правительство повысило налог на соль. Соль была важным продуктом для хранения пищи, поэтому подорожание вызвало недовольство. Ожидаемые доходы не были получены: потребление соли сократилось.',
 'Соляной бунт 1648 года\nВ Москве вспыхнуло крупное городское восстание. Недовольство было связано с налоговой политикой и злоупотреблениями. Среди требований звучало удаление Бориса Морозова от управления.',
 'Соборное уложение 1649 года\nЗемский собор утвердил новый свод законов. Работой Уложенного приказа руководил князь Никита Одоевский. Уложение усилило центральную власть и закрепило бессрочный сыск беглых крестьян.',
 'Восстания 1650 года\nВ Новгороде и Пскове произошли городские выступления. Они показали сохранявшуюся социальную напряженность и стали частью общей картины внутренних конфликтов середины XVII века.'
 ];
 await fillInfo(p,infos[0]);
 for(let i=1;i<infos.length;i++){await selectType(p,'Слайд с информацией');await fillInfo(p,infos[i]);}
 const qs=[
 ['В каком году произошел Соляной бунт?',['1648 год','1645 год','1649 год','1650 год'],0],
 ['Кто был воспитателем царя Алексея Михайловича и влиятельным государственным деятелем в первые годы его правления?',['Борис Морозов','Никита Одоевский','патриарх Никон','Афанасий Ордин-Нащокин'],0],
 ['В каком году было принято Соборное уложение?',['1649 год','1648 год','1650 год','1654 год'],0],
 ['Что произошло после повышения налога на соль?',['Потребление соли сократилось, а недовольство населения выросло','Налоговые поступления сразу резко выросли','Соль стала бесплатной','Городские повинности были отменены'],0],
 ['В каких городах произошли крупные восстания в 1650 году?',['В Новгороде и Пскове','В Москве и Смоленске','В Казани и Астрахани','В Туле и Рязани'],0]
 ];
 for(const [q,opts,right] of qs){await selectType(p,'С вариантами ответов',0);await fillMC(p,q,opts,right);}
 await selectType(p,'С вариантами ответов',1);
 await fillPoll(p,'Какое последствие внутренней политики Алексея Михайловича вы считаете наиболее значимым?',['Принятие Соборного уложения 1649 года','Усиление самодержавной власти','Изменение положения посадских людей','Усиление крепостной зависимости']);
 await p.waitForTimeout(2500);
 const launch=await p.getByRole('link',{name:'Запустить'}).getAttribute('href');
 const editUrl=p.url();await snap(p,'01_editor_final');
 const pub=await b.newPage({locale:'ru-RU',viewport:{width:1600,height:1000}});await pub.goto(launch,{waitUntil:'domcontentloaded',timeout:60000});await pub.waitForTimeout(4500);await snap(pub,'02_public_launch');
 const publicText=(await pub.locator('body').innerText()).slice(0,12000);
 const verify=await pub.request.get(launch);
 const result={title:'Внутренняя политика царя Алексея Михайловича',editUrl,publicUrl:launch,httpStatus:verify.status(),publicTitle:await pub.title(),publicTextSample:publicText.slice(0,3000),infoSlides:6,questions:5,polls:1,totalSlides:12};
 fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(result,null,2));
 fs.writeFileSync(path.join(out,'public_url.txt'),launch+'\n');
 console.log('FINAL_RESULT',JSON.stringify(result));await b.close();
})().catch(e=>{console.error('FATAL',e.stack||e);process.exit(1)});