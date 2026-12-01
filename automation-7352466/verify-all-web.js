const fs=require('fs');

const items=[
 {key:'learningapps-1',url:'https://learningapps.org/display?v=pvinjfx5326',kind:'learningapps'},
 {key:'learningapps-2',url:'https://learningapps.org/display?v=p3hoxnnu526',kind:'learningapps'},
 {key:'learningapps-3',url:'https://learningapps.org/display?v=p5puhw2yj26',kind:'learningapps'},
 {key:'cards',url:'https://rawcdn.githack.com/Damirinho9/New-repository/4ee8ec11802dc59346b9008765ae90e02062ecc1/automation-7352466/online-cards/index.html',kind:'cards'},
 {key:'presentation',url:'https://rawcdn.githack.com/Damirinho9/New-repository/ce91d60f53183a5f56514d7c70674221478c218d/automation-7352466/interactive-presentation/index.html',kind:'presentation'},
 {key:'wordwall',url:'https://rawcdn.githack.com/Damirinho9/New-repository/aa40f3d53e023f3bee59c8282a1a48dc5998d670/automation-7352466/wordwall-alternative/index.html',kind:'wordwall'},
 {key:'quest',url:'https://rawcdn.githack.com/Damirinho9/New-repository/1d640b4bb1415a60a0522eca12ee2beb02a402ff/automation-7352466/joyteka-alternative/index.html',kind:'quest'},
 {key:'test',url:'https://rawcdn.githack.com/Damirinho9/New-repository/0d20262068ab7343cab95cb6ae16894ec7fc5f37/automation-7352466/online-test/index.html',kind:'test'},
 {key:'lesson',url:'https://rawcdn.githack.com/Damirinho9/New-repository/fa7da435b28cf40642f6fa20817da31b4af8546e/automation-7352466/online-lesson/index.html',kind:'lesson'},
 {key:'site',url:'https://rawcdn.githack.com/Damirinho9/New-repository/d8d6ebf68b1f56147abcdcec31b9c4ab30d12371/automation-7352466/educational-site/index.html',kind:'site'}
];

async function main(){
 fs.mkdirSync('automation-7352466/web-qa',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 if(!exe) throw new Error('Chrome not found');
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const ctx=await browser.newContext({locale:'ru-RU',viewport:{width:1440,height:1100}});
 await ctx.addCookies([{name:'__Http-phish',value:'1',url:'https://rawcdn.githack.com/',secure:true,httpOnly:true}]);
 const results=[];
 for(const item of items){
   const page=await ctx.newPage();
   let rec={...item};
   try{
     const res=await page.goto(item.url,{waitUntil:'domcontentloaded',timeout:60000});
     await page.waitForTimeout(2500);
     rec.status=res?res.status():null; rec.finalUrl=page.url(); rec.title=await page.title();
     if(item.kind==='cards'){
       rec.count=await page.evaluate(()=>Array.isArray(window.original)?window.original.length:null);
       rec.term=await page.locator('#term').innerText();
       await page.locator('#flip').click(); await page.waitForTimeout(700);
       rec.flipped=await page.locator('#card').evaluate(e=>e.classList.contains('flipped'));
       rec.answer=await page.locator('#definition').innerText();
     }else if(item.kind==='presentation'){
       rec.slides=await page.locator('.slide').count();
       rec.active=await page.locator('.slide.active').count();
       await page.locator('#next').click(); rec.counter=await page.locator('#counter').innerText();
     }else if(item.kind==='wordwall'){
       rec.links=await page.locator('main a').count();
     }else if(item.kind==='quest'){
       rec.tasks=await page.locator('[data-task]').count();
       rec.doorLocked=await page.locator('#door').evaluate(e=>e.classList.contains('locked'));
     }else if(item.kind==='test'){
       rec.questions=await page.locator('form .q').count();
       rec.hasResult=await page.locator('#result').count();
     }else if(item.kind==='lesson'){
       rec.blocks=await page.locator('.block').count();
       rec.video=await page.locator('iframe.video').getAttribute('src');
     }else if(item.kind==='site'){
       rec.resources=await page.locator('.resource').count();
       rec.cover=await page.locator('img.cover').getAttribute('src');
     }else if(item.kind==='learningapps'){
       rec.body=(await page.locator('body').innerText().catch(()=>'' )).slice(0,1000);
     }
     await page.screenshot({path:'automation-7352466/web-qa/'+item.key+'.png',fullPage:true});
     rec.ok=rec.status===200 && !/404|not found/i.test(rec.title);
   }catch(e){rec.ok=false;rec.error=String(e && e.stack || e);}
   console.log('QA',JSON.stringify(rec));
   results.push(rec);
   await page.close();
 }
 fs.writeFileSync('automation-7352466/web-qa/results.json',JSON.stringify(results,null,2));
 console.log('RESULTS_JSON',JSON.stringify(results));
 await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});