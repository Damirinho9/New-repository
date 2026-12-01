const chunks=[
'6169-7b136420d3090602.js',
'8165-0aa07dc6ef26676c.js',
'3019-9da94935b812c283.js',
'7648-180c19ec7c30ff3c.js',
'2568-7298e070073bbb83.js',
'3286-f995163207610b83.js',
'3750-67e711209fca9e2f.js',
'9964-130145c0c8a0c4e0.js',
'5421-716d055418f6f8a9.js',
'7649-90894e866d8cd358.js',
'4944-06e6281c124c2fab.js',
'6593-unknown.js'
];
async function main(){
 for(const c of chunks){
   if(c.includes('unknown')) continue;
   const url='https://app.unislide.ru/_next/static/chunks/'+c;
   const r=await fetch(url); const s=await r.text();
   const pos=s.indexOf('48563:');
   const cd=s.indexOf('createDeck');
   const ol=s.indexOf('outline');
   console.log('CHUNK',c,'status',r.status,'len',s.length,'48563',pos,'createDeck',cd,'outline',ol);
   if(pos>=0) console.log('MODULE_CTX\n'+s.slice(Math.max(0,pos-3000),Math.min(s.length,pos+20000)));
   if(cd>=0 && pos<0) console.log('CREATE_CTX\n'+s.slice(Math.max(0,cd-4000),Math.min(s.length,cd+10000)));
 }
}
main().catch(e=>{console.error(e);process.exit(1)});