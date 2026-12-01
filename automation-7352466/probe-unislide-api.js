async function hit(method,path,body){
  const r=await fetch('https://app.unislide.ru'+path,{
    method,
    headers:{'accept':'application/json','content-type':'application/json'},
    body:body===undefined?undefined:JSON.stringify(body),
    redirect:'manual'
  });
  const text=await r.text();
  console.log(JSON.stringify({method,path,status:r.status,location:r.headers.get('location'),contentType:r.headers.get('content-type'),body:text.slice(0,5000)}));
}
async function main(){
  await hit('GET','/api/auth/me');
  await hit('GET','/presentations');
  await hit('GET','/presentations?uid=test');
  await hit('OPTIONS','/presentations');
  await hit('POST','/presentations',{title:'Внутренняя политика царя Алексея Михайловича'});
}
main().catch(e=>{console.error(e);process.exit(1)});