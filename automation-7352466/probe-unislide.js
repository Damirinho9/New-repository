const fs=require('fs');

async function main(){
  fs.mkdirSync('automation-7352466/unislide-probe',{recursive:true});
  const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  if(!exe) throw new Error('No Chrome');
  const {chromium}=require('playwright-core');
  const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
  const context=await browser.newContext({locale:'ru-RU',viewport:{width:1440,height:1400}});
  const page=await context.newPage();
  const requests=[], responses=[];
  page.on('request',r=>{
    const u=r.url();
    if(/unislide|usld/i.test(u)){
      const x={method:r.method(),url:u,postData:(r.postData()||'').slice(0,3000)};
      requests.push(x);
      if(/api|graphql|auth|present|slide|project/i.test(u)) console.log('REQ',JSON.stringify(x));
    }
  });
  page.on('response',async r=>{
    const u=r.url();
    if(/unislide|usld/i.test(u)){
      const h=r.headers();
      const x={status:r.status(),url:u,contentType:h['content-type']||''};
      if(/api|graphql|auth|present|slide|project/i.test(u)){
        try{
          const ct=x.contentType;
          if(/json|javascript|text/.test(ct)) x.body=(await r.text()).slice(0,6000);
        }catch(e){}
        console.log('RESP',JSON.stringify(x));
      }
      responses.push(x);
    }
  });

  const urls=[
    'https://app.unislide.ru/',
    'https://app.unislide.ru/auth/register',
    'https://app.unislide.ru/auth/login',
    'https://unislide.ru/ai'
  ];
  for(let i=0;i<urls.length;i++){
    try{
      const res=await page.goto(urls[i],{waitUntil:'networkidle',timeout:60000});
      console.log('PAGE',i,res&&res.status(),page.url(),await page.title());
      await page.screenshot({path:'automation-7352466/unislide-probe/page-'+i+'.png',fullPage:true});
      fs.writeFileSync('automation-7352466/unislide-probe/page-'+i+'.html',await page.content());
      const scripts=await page.locator('script[src]').evaluateAll(es=>es.map(e=>e.src));
      fs.writeFileSync('automation-7352466/unislide-probe/scripts-'+i+'.json',JSON.stringify(scripts,null,2));
      console.log('SCRIPTS',i,JSON.stringify(scripts));
      const dom=await page.locator('body').innerText().catch(()=> '');
      console.log('BODY',i,dom.slice(0,5000).replace(/\s+/g,' '));
    }catch(e){ console.log('PAGEERR',i,String(e)); }
  }

  // Fetch JS bundles from the registration page and grep endpoint-like strings.
  const scripts=JSON.parse(fs.readFileSync('automation-7352466/unislide-probe/scripts-1.json','utf8'));
  const endpoints=[];
  for(let i=0;i<scripts.length;i++){
    try{
      const res=await context.request.get(scripts[i]);
      const body=await res.text();
      fs.writeFileSync('automation-7352466/unislide-probe/bundle-'+i+'.js',body);
      const found=[];
      for (const token of body.split(' ')) {
        const t=token.split('\\n').join('').split('\\r').join('').split('\\t').join('').replaceAll('"','').replaceAll("'",'').replaceAll('<','').replaceAll('>','').replaceAll('(','').replaceAll(')','').replaceAll(',','').replaceAll(';','');
        const low=t.toLowerCase();
        if(low.startsWith('http://')||low.startsWith('https://')||low.startsWith('/api/')||low.startsWith('api.')||low.startsWith('graphql')) found.push(t.slice(0,500));
      }
      endpoints.push(...found);
    }catch(e){}
  }
  const uniq=[...new Set(endpoints)].filter(x=>/api|auth|present|slide|project|generate/i.test(x)).slice(0,2000);
  fs.writeFileSync('automation-7352466/unislide-probe/endpoints.json',JSON.stringify(uniq,null,2));
  fs.writeFileSync('automation-7352466/unislide-probe/requests.json',JSON.stringify(requests,null,2));
  fs.writeFileSync('automation-7352466/unislide-probe/responses.json',JSON.stringify(responses,null,2));
  console.log('ENDPOINTS',JSON.stringify(uniq.slice(0,400)));
  await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});