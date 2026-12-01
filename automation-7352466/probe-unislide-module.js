async function main(){
 const url='https://app.unislide.ru/_next/static/chunks/7649-90894e866d8cd358.js';
 const r=await fetch(url); const s=await r.text();
 console.log('FETCH',r.status,'len',s.length);
 for(const needle of ['48563:','createDeck','outline','/api/','presentations','ai/']){
   let pos=0,count=0;
   while((pos=s.indexOf(needle,pos))>=0 && count<30){
     console.log('\n--- '+needle+' @ '+pos+' ---\n'+s.slice(Math.max(0,pos-2200),Math.min(s.length,pos+7000)));
     pos+=needle.length; count++;
   }
 }
}
main().catch(e=>{console.error(e);process.exit(1)});