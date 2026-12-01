const fs=require('fs');
const pres='https://rawcdn.githack.com/Damirinho9/New-repository/ce91d60f53183a5f56514d7c70674221478c218d/automation-7352466/interactive-presentation/index.html';
const ww='https://rawcdn.githack.com/Damirinho9/New-repository/aa40f3d53e023f3bee59c8282a1a48dc5998d670/automation-7352466/wordwall-alternative/';
async function main(){
 fs.mkdirSync('automation-7352466/report-shots',{recursive:true});
 const exe=['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
 const {chromium}=require('playwright-core');
 const browser=await chromium.launch({headless:true,executablePath:exe,args:['--no-sandbox','--disable-dev-shm-usage']});
 const ctx=await browser.newContext({locale:'ru-RU',viewport:{width:1440,height:1000}});
 await ctx.addCookies([{name:'__Http-phish',value:'1',url:'https://rawcdn.githack.com/',secure:true,httpOnly:true}]);

 const p=await ctx.newPage(); await p.goto(pres,{waitUntil:'domcontentloaded',timeout:60000}); await p.waitForTimeout(1000);
 for(const [idx,name] of [[1,'presentation-info-1'],[3,'presentation-info-2'],[7,'presentation-question-1'],[9,'presentation-question-2'],[12,'presentation-poll']]){
   await p.evaluate(i=>show(i),idx); await p.waitForTimeout(250); await p.screenshot({path:'automation-7352466/report-shots/'+name+'.png'});
 }
 await p.close();

 for(const name of ['match','quiz','sort']){
   const q=await ctx.newPage(); await q.goto(ww+name+'.html',{waitUntil:'domcontentloaded',timeout:60000}); await q.waitForTimeout(700);
   await q.screenshot({path:'automation-7352466/report-shots/wordwall-'+name+'.png',fullPage:true}); await q.close();
 }
 await browser.close();
 console.log('CAPTURED 8 REPORT SHOTS');
}
main().catch(e=>{console.error(e);process.exit(1)});