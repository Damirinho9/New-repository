const fs=require('fs');
const urls=[
 'https://app.unislide.ru/_next/static/chunks/pages/my/presentations-8d2e705c140ae1d9.js',
 'https://app.unislide.ru/_next/static/chunks/pages/my/presentations/new/ai-b8941826656e9198.js',
 'https://app.unislide.ru/_next/static/chunks/pages/my/presentations/%5BpresentationId%5D-c4785517c3a54e5a.js',
 'https://app.unislide.ru/_next/static/chunks/pages/my/presentations/%5BpresentationId%5D/edit-3f64dc020cccfa16.js'
];
async function main(){
 for(let i=0;i<urls.length;i++){
  const r=await fetch(urls[i]);
  const s=await r.text();
  console.log('FETCH',i,r.status,urls[i],'len',s.length);
  const keys=['presentations','templates','create','duplicate','clone','FH.post','FH.get','FH.patch','/api/'];
  for(const k of keys){
   let p=0,c=0;
   while((p=s.indexOf(k,p))>=0 && c<20){
    const ctx=s.slice(Math.max(0,p-1200),Math.min(s.length,p+3000));
    if(/post|create|duplicate|clone|presentation|template/i.test(ctx)){
      console.log('\n--- FILE '+i+' KEY '+k+' AT '+p+' ---\n'+ctx);
      c++;
    }
    p+=k.length;
   }
  }
 }
}
main().catch(e=>{console.error(e);process.exit(1)});