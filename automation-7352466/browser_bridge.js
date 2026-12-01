const {Builder, By, until} = require('selenium-webdriver');
const fs = require('fs');

const repo = process.env.GITHUB_REPOSITORY;
const branch = process.env.GITHUB_REF_NAME;
const token = process.env.GITHUB_TOKEN;
const apiBase = 'https://api.github.com/repos/' + repo + '/contents/';
const commandPath = 'automation-7352466/browser-commands.json';
const resultPath = 'automation-7352466/browser-results.json';

async function ghGet(path){
  const r = await fetch(apiBase + path + '?ref=' + encodeURIComponent(branch), {
    headers:{Authorization:'Bearer '+token,Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
  });
  if(!r.ok) throw new Error('GitHub GET '+path+' '+r.status+' '+await r.text());
  return r.json();
}
async function ghPut(path,obj,message){
  let sha;
  try{ sha=(await ghGet(path)).sha; }catch(e){}
  const body={message,content:Buffer.from(JSON.stringify(obj,null,2)).toString('base64'),branch};
  if(sha) body.sha=sha;
  const r=await fetch(apiBase+path,{method:'PUT',headers:{
    Authorization:'Bearer '+token,Accept:'application/vnd.github+json','Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28'
  },body:JSON.stringify(body)});
  if(!r.ok) throw new Error('GitHub PUT '+path+' '+r.status+' '+await r.text());
  return r.json();
}
function clip(v,n=18000){
  const s=typeof v==='string'?v:JSON.stringify(v);
  return s.length>n?s.slice(0,n)+'...[truncated]':s;
}
async function execute(driver, cmd){
  switch(cmd.op){
    case 'goto':
      await driver.get(cmd.url); return {url:await driver.getCurrentUrl(),title:await driver.getTitle()};
    case 'sleep':
      await driver.sleep(cmd.ms||1000); return {slept:cmd.ms||1000};
    case 'url': return {url:await driver.getCurrentUrl(),title:await driver.getTitle()};
    case 'bodyText': {
      const t=await driver.findElement(By.css('body')).getText(); return {text:clip(t,cmd.max||18000)};
    }
    case 'domSummary': {
      return await driver.executeScript(`
        return {
          url: location.href,
          title: document.title,
          buttons:[...document.querySelectorAll('button,a,[role=button]')].slice(0,250).map((e,i)=>({i,tag:e.tagName,text:(e.innerText||e.textContent||'').trim().slice(0,250),aria:e.getAttribute('aria-label')||'',href:e.href||'',testid:e.getAttribute('data-testid')||''})).filter(x=>x.text||x.aria),
          inputs:[...document.querySelectorAll('input,textarea,[contenteditable=true]')].slice(0,200).map((e,i)=>({i,tag:e.tagName,type:e.type||'',name:e.name||'',id:e.id||'',placeholder:e.placeholder||'',aria:e.getAttribute('aria-label')||'',value:(e.value||e.innerText||'').slice(0,200),testid:e.getAttribute('data-testid')||''}))
        };
      `);
    }
    case 'exec':
      return {value:await driver.executeScript(cmd.script,...(cmd.args||[]))};
    case 'clickText': {
      const text=cmd.text.replace(/'/g,"&apos;");
      const xp=cmd.exact
        ? `//*[self::button or self::a or @role='button'][normalize-space(.)='${text}']`
        : `//*[self::button or self::a or @role='button'][contains(normalize-space(.),'${text}')]`;
      const els=await driver.findElements(By.xpath(xp));
      if(!els.length) throw new Error('clickText not found: '+cmd.text);
      await driver.executeScript("arguments[0].scrollIntoView({block:'center'});",els[0]);
      await els[0].click();
      return {clicked:cmd.text};
    }
    case 'clickCss': {
      const e=await driver.wait(until.elementLocated(By.css(cmd.selector)),10000);
      await driver.executeScript("arguments[0].scrollIntoView({block:'center'});",e);
      await e.click(); return {clicked:cmd.selector};
    }
    case 'fillCss': {
      const e=await driver.wait(until.elementLocated(By.css(cmd.selector)),10000);
      await e.clear(); await e.sendKeys(cmd.value); return {filled:cmd.selector};
    }
    case 'screenshot': {
      const b64=await driver.takeScreenshot();
      fs.mkdirSync('automation-7352466/browser-output',{recursive:true});
      const name=(cmd.name||('shot-'+Date.now()))+'.png';
      fs.writeFileSync('automation-7352466/browser-output/'+name,b64,'base64');
      return {screenshot:name};
    }
    default: throw new Error('Unknown op '+cmd.op);
  }
}

async function main(){
  fs.mkdirSync('automation-7352466/browser-output',{recursive:true});
  const driver = await new Builder().usingServer('http://localhost:4444/wd/hub').forBrowser('chrome').build();
  await driver.manage().setTimeouts({implicit:3000,pageLoad:60000,script:30000});
  await driver.get(process.env.START_URL || 'https://quizlet.com/login');
  console.log('BROWSER_READY',await driver.getCurrentUrl());
  let last=0, stop=false;
  await ghPut(resultPath,{version:0,status:'ready',url:await driver.getCurrentUrl(),title:await driver.getTitle()},'Browser bridge ready');

  while(!stop){
    try{
      const meta=await ghGet(commandPath);
      const data=JSON.parse(Buffer.from(meta.content.replace(/\n/g,''),'base64').toString('utf8'));
      const v=Number(data.version||0);
      if(v>last){
        console.log('COMMAND_BATCH',v,JSON.stringify(data.commands||[]));
        const results=[];
        for(const cmd of (data.commands||[])){
          if(cmd.op==='stop'){ stop=true; results.push({ok:true,op:'stop'}); break; }
          try{
            const value=await execute(driver,cmd);
            results.push({ok:true,op:cmd.op,value});
          }catch(e){
            results.push({ok:false,op:cmd.op,error:String(e && e.stack || e)});
          }
        }
        last=v;
        const out={version:v,status:stop?'stopping':'done',url:await driver.getCurrentUrl(),title:await driver.getTitle(),results};
        console.log('RESULT_BATCH',v,JSON.stringify(out));
        await ghPut(resultPath,out,'Browser bridge result v'+v);
      }
    }catch(e){ console.log('POLL_ERROR',String(e)); }
    if(!stop) await new Promise(r=>setTimeout(r,3000));
  }
  try{
    const b64=await driver.takeScreenshot();
    fs.writeFileSync('automation-7352466/browser-output/final.png',b64,'base64');
  }catch(e){}
  await driver.quit();
  console.log('BRIDGE_STOPPED');
}
main().catch(e=>{console.error(e);process.exit(1)});