async function hit(method,path,body){
  const r=await fetch('https://app.unislide.ru'+path,{
    method,
    headers:{'accept':'application/json','content-type':'application/json'},
    body:body===undefined?undefined:JSON.stringify(body),
    redirect:'manual'
  });
  const text=await r.text();
  console.log('RESULT',JSON.stringify({method,path,status:r.status,location:r.headers.get('location'),body:text.slice(0,8000)}));
}
async function main(){
  await hit('GET','/api/ai/status');
  const brief={
    source:{kind:'topic',topic:'Внутренняя политика царя Алексея Михайловича'},
    format:'lesson',slides:3,language:'ru',audience:'7 класс',
    difficulty:'medium',pictures:false,notes:true,extend:false
  };
  const outline={title:'Внутренняя политика царя Алексея Михайловича',rows:[
    {kind:'content-text',title:'Алексей Михайлович и задачи внутренней политики'},
    {kind:'question-options',title:'Соляной бунт 1648 года'},
    {kind:'poll-options',title:'Какое событие темы запомнилось лучше всего?'}
  ]};
  await hit('POST','/api/ai/decks',{brief,outline,themeId:null,folderId:null});
}
main().catch(e=>{console.error(e);process.exit(1)});