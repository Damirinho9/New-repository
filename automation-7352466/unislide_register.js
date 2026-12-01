const fs=require('fs');
const path=require('path');
const crypto=require('crypto');
const {chromium}=require('playwright-core');

const out='automation-7352466/native-unislide';
fs.mkdirSync(out,{recursive:true});

async function jfetch(url,opts={}){
  const r=await fetch(url,opts);
  const txt=await r.text();
  let data=null; try{data=JSON.parse(txt)}catch{}
  if(!r.ok) throw new Error('HTTP '+r.status+' '+url+' '+txt.slice(0,500));
  return data??txt;
}
async function mailbox(){
  const d=await jfetch('https://api.mail.tm/domains?page=1');
  const domain=d['hydra:member'][0].domain;
  const local='ryakhovskikh7352466'+Date.now().toString(36)+crypto.randomBytes(2).toString('hex');
  const email=local+'@'+domain;
  const password='A7!'+crypto.randomBytes(14).toString('base64url');
  console.log('::add-mask::'+email); console.log('::add-mask::'+password);
  await jfetch('https://api.mail.tm/accounts',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({address:email,password})});
  const t=await jfetch('https://api.mail.tm/token',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({address:email,password})});
  return {email,password,token:t.token};
}
async function pollMessage(token,timeout=90000){
  const until=Date.now()+timeout;
  while(Date.now()<until){
    const d=await jfetch('https://api.mail.tm/messages?page=1',{headers:{authorization:'Bearer '+token}});
    const ms=d['hydra:member']||[];
    if(ms.length){
      const m=await jfetch('https://api.mail.tm/messages/'+ms[0].id,{headers:{authorization:'Bearer '+token}});
      return m;
    }
    await new Promise(r=>setTimeout(r,3000));
  }
  return null;
}
function linksFromMessage(m){
  const s=[m?.text||'',...(m?.html||[])].join('\n');
  const arr=[...s.matchAll(/https?:\/\/[^\s\"'<>]+/g)].map(x=>x[0].replace(/&amp;/g,'&'));
  return [...new Set(arr)];
}
async function main(){
  const mb=await mailbox();
  const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage','--lang=ru-RU']});
  const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1200}});
  const result={platform:'Юнислайд',created:false,verified:false,logged_in:false,final_url:null,mail_received:false};
  await page.goto('https://app.unislide.io/auth/register',{waitUntil:'networkidle',timeout:60000});
  await page.locator('#register-name').fill('Ряховских Людмила');
  await page.locator('#register-email').fill(mb.email);
  await page.locator('#register-password').fill(mb.password);
  const news=page.locator('input[name=newsletters]'); if(await news.count() && await news.isChecked()) await news.uncheck();
  await page.getByRole('button',{name:'Зарегистрироваться'}).click();
  await page.waitForTimeout(5000);
  result.post_submit_url=page.url();
  result.post_submit_text=(await page.locator('body').innerText()).slice(0,7000);
  await page.screenshot({path:path.join(out,'01_after_signup.png'),fullPage:true});
  result.created=!/auth\/register/.test(page.url()) || !/уже зарегистрирован|ошиб/i.test(result.post_submit_text);

  const msg=await pollMessage(mb.token,60000);
  result.mail_received=!!msg;
  if(msg){
    result.mail_subject=msg.subject||'';
    const links=linksFromMessage(msg);
    result.mail_link_count=links.length;
    const verify=links.find(u=>/unislide/i.test(u)&&/(verify|confirm|activate|email)/i.test(u)) || links.find(u=>/app\.unislide\.io/i.test(u));
    if(verify){
      await page.goto(verify,{waitUntil:'domcontentloaded',timeout:60000});
      await page.waitForTimeout(4000);
      result.verified=true;
      result.verify_url=page.url();
      await page.screenshot({path:path.join(out,'02_after_verify.png'),fullPage:true});
    }
  }

  if(/auth\//.test(page.url()) || !(await page.locator('body').innerText()).match(/презентац|мои/i)){
    await page.goto('https://app.unislide.io/auth/login',{waitUntil:'networkidle',timeout:60000});
    const em=page.locator('input[name=email], input[type=email]').first();
    const pw=page.locator('input[name=password], input[type=password]').first();
    if(await em.count() && await pw.count()){
      await em.fill(mb.email); await pw.fill(mb.password);
      const btn=page.getByRole('button',{name:/войти/i}).first();
      if(await btn.count()) await btn.click();
      await page.waitForTimeout(5000);
    }
  }
  result.final_url=page.url();
  result.final_text=(await page.locator('body').innerText()).slice(0,12000);
  result.logged_in=!/auth\/(login|register)/.test(page.url());
  await page.screenshot({path:path.join(out,'03_account.png'),fullPage:true});
  const controls=await page.evaluate(()=>[...document.querySelectorAll('a,button,input')].slice(0,220).map((e,i)=>({i,tag:e.tagName,text:(e.innerText||e.value||'').trim().slice(0,250),href:e.href||null,id:e.id||null,name:e.getAttribute('name'),placeholder:e.getAttribute('placeholder')})));
  result.controls=controls;
  fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(result,null,2));
  console.log('RESULT',JSON.stringify({created:result.created,verified:result.verified,mail_received:result.mail_received,logged_in:result.logged_in,final_url:result.final_url,mail_subject:result.mail_subject,controls:controls.slice(0,80)}));
  await browser.close();
}
main().catch(e=>{console.error('FATAL',e.stack||e);process.exit(1)});