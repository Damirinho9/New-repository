const fs = require('fs');

async function saveFetch(name, url) {
  try {
    const res = await fetch(url, { redirect: 'follow' });
    const text = await res.text();
    fs.writeFileSync('automation-7352466/output/' + name + '.html', text);
    console.log('FETCH', name, res.status, res.url, 'len=', text.length);
    const form = text.match(/<form[\s\S]*?<\/form>/i);
    if (form) {
      fs.writeFileSync('automation-7352466/output/' + name + '-form.html', form[0]);
      console.log(name, 'FORM_HEAD=', form[0].slice(0, 12000));
    }
    const names=[...text.matchAll(/<(?:input|textarea|select|button)[^>]*(?:name|id)=["']([^"']+)["'][^>]*>/gi)].map(m=>m[1]);
    console.log(name, 'FIELDS=', JSON.stringify([...new Set(names)]));
    return text;
  } catch(e) {
    console.error('FETCH ERROR', name, url, e);
    return '';
  }
}

async function main() {
  fs.mkdirSync('automation-7352466/output', { recursive: true });
  await saveFetch('templates', 'https://learningapps.org/api?gettemplates&lang=RU');
  await saveFetch('createApp', 'https://learningapps.org/createApp.php?lang=RU');
  await saveFetch('editor70', 'https://learningapps.org/create?new=70&clear=1&lang=RU');
  await saveFetch('editor77', 'https://learningapps.org/create?new=77&clear=1&lang=RU');

  const candidates=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium','/usr/bin/chromium-browser'];
  const executablePath=candidates.find(p=>fs.existsSync(p));
  console.log('BROWSER_PATH=',executablePath||'NONE');
  if (!executablePath) return;

  const { chromium } = require('playwright-core');
  const browser=await chromium.launch({headless:true,executablePath,args:['--no-sandbox','--disable-dev-shm-usage']});
  for (const [name,url] of [['editor70','https://learningapps.org/create?new=70&clear=1&lang=RU'],['editor77','https://learningapps.org/create?new=77&clear=1&lang=RU']]) {
    const page=await browser.newPage({locale:'ru-RU',viewport:{width:1440,height:1400}});
    page.on('console', msg=>console.log(name,'BROWSER_CONSOLE',msg.type(),msg.text()));
    await page.goto(url,{waitUntil:'networkidle',timeout:60000});
    await page.screenshot({path:'automation-7352466/output/'+name+'.png',fullPage:true});
    fs.writeFileSync('automation-7352466/output/'+name+'-rendered.html',await page.content());
    const fields=await page.locator('input,textarea,select,button').evaluateAll(els=>els.map(e=>({
      tag:e.tagName,type:e.type||'',id:e.id||'',name:e.name||'',value:e.value||'',text:(e.innerText||e.textContent||'').trim(),
      placeholder:e.placeholder||'',class:e.className||''
    })));
    fs.writeFileSync('automation-7352466/output/'+name+'-fields.json',JSON.stringify(fields,null,2));
    console.log(name,'RENDERED_FIELDS=',JSON.stringify(fields.slice(0,120)));
    await page.close();
  }
  await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});