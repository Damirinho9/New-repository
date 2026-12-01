const fs=require('fs');
async function main(){
 fs.mkdirSync('automation-7352466/cards-qa',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const context=await browser.newContext({locale:'ru-RU',viewport:{width:1400,height:1000}});
 await context.addCookies([{name:'__Http-phish',value:'1',url:'https://rawcdn.githack.com/',secure:true,httpOnly:true}]);
 const page=await context.newPage();
 const res=await page.goto('https://rawcdn.githack.com/Damirinho9/New-repository/4ee8ec11802dc59346b9008765ae90e02062ecc1/automation-7352466/online-cards/index.html',{waitUntil:'networkidle',timeout:60000});
 const initial={status:res.status(),url:page.url(),title:await page.title(),term:await page.locator('#term').innerText(),counter:await page.locator('#counter').innerText()};
 await page.screenshot({path:'automation-7352466/cards-qa/front.png',fullPage:true});
 await page.locator('#flip').click();
 await page.waitForTimeout(800);
 const answer=await page.locator('#definition').innerText();
 const flipped=await page.locator('#card').evaluate(e=>e.classList.contains('flipped'));
 await page.screenshot({path:'automation-7352466/cards-qa/back.png',fullPage:true});
 await page.locator('#next').click();
 const next={term:await page.locator('#term').innerText(),counter:await page.locator('#counter').innerText()};
 const count=await page.evaluate(()=>original.length);
 const result={initial,answer,flipped,next,count};
 fs.writeFileSync('automation-7352466/cards-qa/result.json',JSON.stringify(result,null,2));
 console.log('RESULT_JSON',JSON.stringify(result));
 await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});