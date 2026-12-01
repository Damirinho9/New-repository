const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

const targets = {
  wordwall: 'https://wordwall.net/account/basicsignup',
  quizlet: 'https://quizlet.com/sign-up',
  unislide: 'https://app.unislide.io/',
  joyteka: 'https://joyteka.com/ru/login',
  otp: 'https://onlinetestpad.com/ru/register',
  tilda: 'https://tilda.cc/registration/'
};

async function main() {
  const name = process.argv[2];
  if (!targets[name]) throw new Error('unknown target');
  const out = path.join('automation-7352466', 'native-probe', name);
  fs.mkdirSync(out, { recursive: true });
  const exe = ['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  const browser = await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage','--lang=ru-RU']});
  const page = await browser.newPage({ locale:'ru-RU', viewport:{width:1440,height:1200} });
  await page.goto(targets[name], { waitUntil:'domcontentloaded', timeout:60000 });
  await page.waitForTimeout(5000);
  const data = await page.evaluate(() => {
    const els = [...document.querySelectorAll('input,select,textarea,button,a')].slice(0,250);
    return {
      title: document.title,
      url: location.href,
      text: document.body.innerText.slice(0,16000),
      controls: els.map((e,i)=>({
        i, tag:e.tagName, type:e.getAttribute('type'), name:e.getAttribute('name'), id:e.id,
        placeholder:e.getAttribute('placeholder'), aria:e.getAttribute('aria-label'),
        text:(e.innerText||e.value||'').trim().slice(0,300), href:e.href||null,
        options:e.tagName==='SELECT' ? [...e.options].slice(0,30).map(o=>({text:o.text,value:o.value})) : undefined
      }))
    };
  });
  fs.writeFileSync(path.join(out,'probe.json'), JSON.stringify(data,null,2));
  fs.writeFileSync(path.join(out,'page.txt'), data.text);
  await page.screenshot({ path:path.join(out,'page.png'), fullPage:true });
  console.log('PROBE', name, JSON.stringify({title:data.title,url:data.url,controls:data.controls.slice(0,80)}));
  await browser.close();
}
main().catch(e=>{console.error('FATAL', e.stack||e);process.exit(1)});