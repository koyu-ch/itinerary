import { apiOrigin } from './config.js';

const traditional=globalThis.OpenCC?.Converter({from:'cn',to:'twp'})|| (value=>value);
const $=id=>document.getElementById(id);
const form=$('trip'), edit=$('revise');
const slots=['上午','下午','晚上'];
const categories=['餐飲','門票','市內交通','住宿','往返交通'];
let state=null, pending=null, running=false;
const el=(tag,value,cls)=>{
  const node=document.createElement(tag);
  if(value!==undefined)node.textContent=traditional(String(value));
  if(cls)node.className=cls;
  return node;
};
function link(text,url){
  try {
    if(new URL(url).protocol!=='https:')return el('span',text);
  } catch{return el('span',text);}
  const a=el('a',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;
}
const money=(n,c)=>c+' '+new Intl.NumberFormat('zh-TW',{maximumFractionDigits:2}).format(n);
const keyData=()=>({key:$('groq').value,brave:$('brave').value,serp:$('serp').value});
const currentTrip=()=>Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,traditional(v)]));
async function post(path, payload){
  let response;
  const sampleOperation = payload.sample && ['plan','revise','recommendations','stay'].includes(path);
  if(sampleOperation){
    const {default: planner} = await import('./planner.js');
    const {key, brave, serp, ...sampleData} = payload;
    response = await planner.fetch(new Request(new URL('/api/'+path, location.origin), {
      method:'POST', body:JSON.stringify(sampleData)
    }));
  } else {
    if(!apiOrigin)throw new Error('即時查詢服務尚未連線，可先使用臺北範例。');
    try{
      response = await fetch(new URL('/api/'+path, apiOrigin), {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload),
        credentials:'omit'
      });
    } catch {
      throw new Error('目前無法連線到即時查詢服務，請稍後再試。');
    }
  }
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||'無法完成要求，請稍後再試。');
  return data;
}
function busy(value){
  running=value;
  for(const b of [form.querySelector('button[type=submit]'),edit.querySelector('button[type=submit]'),$('sample')])b.disabled=value;
}
function closeProposal(){
  pending=null;
  $('proposal').hidden=true;
  $('proposal').replaceChildren();
}
function render(){
  const {trip,days,notice,priceNotice,notes,meals,hotels,recommendationNotice,stay,links,manualCosts={}}=state;
  const costs=state.costs.filter(c=>!manualCosts[c.category]&&!(stay&&c.category==='住宿'));
  costs.push(...Object.values(manualCosts).filter(c=>!(stay&&c.category==='住宿')));
  if(stay?.quote)costs.push(stay.quote);
  const known=costs.reduce((sum,c)=>sum+c.amount,0);
  const missing=categories.filter(cat=>!costs.some(c=>c.category===cat&&!c.partial)&&!(cat==='住宿'&&trip.dates.length===1));
  const budget=trip.budget*(trip.mode==='person'?trip.people:1);
  const over=Math.round((known-budget)*100)/100;
  const summary=el('div',undefined,'totals'+(over>0?' over':''));
  summary.append(el('strong',costs.length?(missing.length?'已知費用小計 ':'費用合計 ')+money(known,trip.currency):'暫無可計入的費用'));
  summary.append(el('div','全團預算 '+money(budget,trip.currency)+(trip.mode==='person'?'（每人 '+money(trip.budget,trip.currency)+' × '+trip.people+'）':'')));
  if(over>0)summary.append(el('div','超出預算 '+money(over,trip.currency)));
  if(missing.length)summary.append(el('div','未完整計入：'+missing.join('、'),'muted'));
  const result=$('result');
  const costsOpen=$('cost-breakdown')?.open;
  result.replaceChildren(el('p',trip.origin+' → '+trip.destination,'route'),el('p',trip.start+' 至 '+trip.end+' · '+trip.people+' 人','muted'),summary);
  if(notice)result.append(el('p',notice,'muted'));
  const costList=el('details');
  costList.id='cost-breakdown';
  costList.open=costsOpen??true;
  costList.append(el('summary','費用與來源'));
  if(priceNotice)result.append(el('p',priceNotice,'muted'));
  for(const category of categories){
    const row=el('div',undefined,'cost');
    row.append(el('strong',category));
    const info=el('div');
    const quotes=costs.filter(c=>c.category===category);
    for(const quote of quotes){
      const detail=el('div',undefined,'quote-line');
      detail.append(el('div',money(quote.amount,trip.currency)+' · '+quote.kind),el('div',quote.basis,'muted'),el('div',quote.valid,'muted'));
      detail.append(link('查看報價來源 ↗',quote.url));
      if(quote.rateSource)detail.append(' · ',link('查看換算匯率 ↗',quote.rateSource));
      info.append(detail);
    }
    if(!quotes.length)info.append(el('div',category==='住宿'&&trip.dates.length===1?'當日往返，未安排住宿':category==='住宿'&&stay?.loading?'正在查詢所選住宿房價…':'未找到報價，尚未計入','muted'));
    if(category==='門票'&&quotes.length>1)info.prepend(el('strong','已查到的門票小計 '+money(quotes.reduce((sum,quote)=>sum+quote.amount,0),trip.currency)));
    if(category==='往返交通'&&links?.flights&&['飛機','不限',''].includes(trip.transport))info.append(link('查詢指定日期的來回機票 ↗',links.flights));
    if(category==='住宿'&&links?.lodging&&trip.dates.length>1)info.append(link('查詢指定日期的住宿 ↗',links.lodging));
    if((category!=='住宿'||(!stay&&trip.dates.length>1)))info.append(expenseEditor(category,trip,manualCosts[category]));
    row.append(info);costList.append(row);
  }
  const covered=new Set(costs.filter(item=>item.spot).map(item=>item.spot));
  const unpriced=days.flat().filter(slot=>slot.url&&!covered.has(slot.title));
  if(unpriced.length&&!manualCosts['門票'])costList.append(el('p','仍未確認門票的景點：'+unpriced.map(slot=>slot.title).join('、'),'muted'));
  costList.append(el('p','報價會隨查詢日與出發日的間隔、供應與可訂性變動。參考估算依照已查到的公開單價計算。','muted'));
  result.append(costList);
  days.forEach((row,i)=>{
    const article=el('article',undefined,'day');
    article.append(el('h3','第 '+(i+1)+' 天 · '+trip.dates[i]));
    if(notes?.[i])article.append(el('p',notes[i],'muted'));
    row.forEach((s,j)=>{
      const line=el('div',undefined,'slot');
      line.append(el('span',slots[j]),s.url?link(s.title+' ↗',s.url):el('span',s.title));
      if(s.url){
        const detail=el('div',undefined,'spot-detail');
        detail.append(el('p','可做活動｜'+(s.activity||'未找到可驗證資料')),el('p','觀光重點｜'+(s.highlight||'未找到可驗證資料')));
        line.append(detail);
      }
      article.append(line);
    });
    if(meals?.[i]){
      const food=el('aside',undefined,'meal-plan');
      food.append(el('h4','三餐安排'));
      for(const meal of meals[i]){
        const row=el('div',undefined,'meal');
        row.append(el('strong',meal.label));
        const info=el('div');
        info.append(el('div',meal.timing+(meal.anchor?' · '+meal.anchor+'一帶':''),'muted'));
        if(meal.place)info.append(link(meal.place.title+' ↗',meal.place.url),el('div',meal.place.note,'muted'));
        else info.append(el('div','未找到可驗證的附近餐食選項','muted'));
        row.append(info);food.append(row);
      }
      article.append(food);
    }
    if(stay){
      const stage=i===0?'入住':i===days.length-1?'退房':'續住';
      const row=el('div',undefined,'stay-day');
      row.append(el('strong',stage),link(stay.hotel.title+' ↗',stay.hotel.url));
      article.append(row);
    }
    result.append(article);
  });
  if(recommendationNotice)result.append(el('p',recommendationNotice,'muted'));
  if(trip.dates.length>1&&(hotels||stay)){
    const section=el('section',undefined,'lodging');
    section.append(el('h3','行程附近住宿'),el('p','入住日期的空房與房價請查看來源。','muted'));
    if(stay)section.append(stayEditor(stay,trip));
    for(const [label,choices] of [['商旅',hotels?.business||[]],['飯店',hotels?.hotel||[]]]){
      const group=el('div',undefined,'hotel-group');
      group.append(el('h4',label));
      choices.forEach(choice=>{
        const card=el('div',undefined,'hotel');
        card.append(link(choice.title+' ↗',choice.url),el('p',choice.note,'muted'));
        const selected=stay?.hotel.url===choice.url;
        const add=el('button',selected?'已加入行程':'加入行程','outline');
        add.type='button';
        add.disabled=selected;
        add.addEventListener('click',()=>void selectStay(choice,stay?.rooms||Math.ceil(trip.people/2)));
        card.append(add);
        group.append(card);
      });
      if(choices.length<2)group.append(el('p',choices.length?'未找到第二個可驗證選項':'未找到可驗證的附近選項','muted'));
      section.append(group);
    }
    result.append(section);
  }
  const selected=$('target-day').value;
  $('target-day').replaceChildren(...trip.dates.map((d,i)=>new Option(d,String(i))));
  if(trip.dates[selected])$('target-day').value=selected;
  edit.hidden=false;
}
function expenseEditor(category,trip,existing){
  const details=el('details',undefined,'manual-expense');
  details.append(el('summary',existing?'編輯已輸入的報價':'輸入已查到的'+category+'報價'));
  const editor=el('form');
  const amountLabel=el('label','全團整段總價（'+trip.currency+'）');
  const amount=el('input');
  amount.type='number';amount.min='0';amount.max='1000000000';amount.step='0.01';amount.required=true;
  if(existing)amount.value=existing.amount;
  const sourceLabel=el('label','報價來源連結');
  const source=el('input');source.type='url';source.required=true;source.placeholder='https://…';
  if(existing)source.value=existing.url;
  source.addEventListener('input',()=>source.setCustomValidity(''));
  amountLabel.append(amount);sourceLabel.append(source);
  const apply=el('button','計入估計花費','primary');apply.type='submit';
  editor.append(amountLabel,sourceLabel,apply);
  if(existing){
    const remove=el('button','移除自填報價','outline');remove.type='button';
    remove.addEventListener('click',()=>{delete state.manualCosts[category];render();});
    editor.append(remove);
  }
  editor.addEventListener('submit',event=>{
    event.preventDefault();
    const url=new URL(source.value);
    if(url.protocol!=='https:'){
      source.setCustomValidity('請輸入 HTTPS 報價來源連結。');source.reportValidity();return;
    }
    state.manualCosts??={};
    state.manualCosts[category]={category,amount:Number(amount.value),kind:'使用者提供的報價',url:url.href,valid:trip.start+' 至 '+trip.end,basis:'全團整段'+category+'總價。',partial:false};
    render();
  });
  details.append(editor);
  return details;
}
async function selectStay(hotel,rooms){
  const plan=state;
  const selection={hotel,rooms,loading:true,quote:null,notice:''};
  plan.stay=selection;
  render();
  try{
    const data=await post('stay',{trip:plan.trip,hotel,rooms,sample:plan.sample,...keyData()});
    // A newer selection or a user-entered quote takes precedence over a late response.
    if(state!==plan||plan.stay!==selection)return;
    selection.quote=data.quote||null;
    selection.notice=data.notice||'';
  }catch(error){
    if(state!==plan||plan.stay!==selection)return;
    selection.notice=error.message;
  }
  selection.loading=false;
  render();
}
function stayEditor(stay,trip){
  const box=el('div',undefined,'stay-editor');
  const nights=trip.dates.length-1;
  box.append(el('strong','已加入：'+stay.hotel.title),el('p',trip.start+' 入住 · '+trip.end+' 退房 · '+nights+' 晚','muted'));
  const status=el('p',stay.loading?'正在查詢房價…':stay.quote?money(stay.quote.amount,trip.currency)+' · '+stay.quote.kind:'住宿費用尚未計入','muted');
  status.setAttribute('role','status');
  box.append(status);
  if(stay.notice)box.append(el('p',stay.notice,'muted'));
  const roomForm=el('form',undefined,'stay-form');
  const roomLabel=el('label','房間數');
  const rooms=el('input');rooms.type='number';rooms.min='1';rooms.max='99';rooms.required=true;rooms.value=stay.rooms;
  roomLabel.append(rooms);
  const refresh=el('button','更新房數與房價','outline');refresh.type='submit';
  roomForm.append(roomLabel,refresh);
  roomForm.addEventListener('submit',event=>{event.preventDefault();void selectStay(stay.hotel,Number(rooms.value));});
  box.append(roomForm);
  const editCost=el('details');
  editCost.append(el('summary','輸入已查到的房價'));
  const costForm=el('form');
  const amountLabel=el('label','整段住宿總價（'+trip.currency+'，含所有房間及晚數）');
  const amount=el('input');
  amount.type='number';amount.min='0';amount.max='1000000000';amount.step='0.01';amount.required=true;
  if(stay.quote?.manual)amount.value=stay.quote.amount;
  amountLabel.append(amount);
  const sourceLabel=el('label','報價來源連結');
  const source=el('input');source.type='url';source.required=true;source.placeholder='https://…';
  if(stay.quote?.manual)source.value=stay.quote.url;
  source.addEventListener('input',()=>source.setCustomValidity(''));
  sourceLabel.append(source);
  const save=el('button','計入總預算','primary');save.type='submit';
  costForm.append(amountLabel,sourceLabel,save);
  costForm.addEventListener('submit',event=>{
    event.preventDefault();
    const url=new URL(source.value);
    if(url.protocol!=='https:'){
      source.setCustomValidity('請輸入 HTTPS 報價來源連結。');
      source.reportValidity();
      return;
    }
    state.stay={...stay,loading:false,notice:'',quote:{category:'住宿',amount:Number(amount.value),kind:'使用者提供的估算',url:url.href,valid:trip.start+' 至 '+trip.end,basis:stay.hotel.title+' · '+stay.rooms+' 房 · '+nights+' 晚，依使用者輸入的整段住宿總價。',partial:false,manual:true}};
    render();
  });
  editCost.append(costForm);
  box.append(editCost);
  const remove=el('button','從行程移除住宿','outline');
  remove.type='button';
  remove.addEventListener('click',()=>{state.stay=null;render();});
  box.append(remove);
  return box;
}
async function fetchPrices(plan,credentials){
  if(plan.sample)return;
  $('status').textContent='正在查詢指定日期的機票、住宿與行程費用…';
  try{
    const data=await post('prices',{trip:plan.trip,days:plan.days,...credentials});
    Object.assign(plan,data);
  } catch(error){
    plan.priceNotice=error.message;
  }
  render();
}
async function fetchRecommendations(plan,credentials){
  try{
    const data=await post('recommendations',{trip:plan.trip,days:plan.days,sample:plan.sample,...credentials});
    Object.assign(plan,data);
  }catch(error){
    plan.recommendationNotice='餐食與住宿查詢未完成。'+error.message;
  }
  render();
}
async function plan(trip,sample){
  if(running)return;
  closeProposal();busy(true);
  $('status').textContent=sample?'載入範例行程…':'搜尋景點來源並規劃行程…';
  const credentials=keyData();
  try{
    state=await post('plan',{trip,sample,...credentials});
    $('rev-status').textContent='';
    render();
    await Promise.all([fetchPrices(state,credentials),fetchRecommendations(state,credentials)]);
    $('status').textContent='';
  } catch(error){
    $('status').textContent=traditional(error.message);
    if(/金鑰/.test(error.message))$('settings').open=true;
  } finally{busy(false);}
}
form.addEventListener('submit',e=>{e.preventDefault();void plan(currentTrip(),false);});
$('sample').addEventListener('click',()=>{
  const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Taipei'});
  const date=Date.parse(today);
  const later=days=>new Date(date+days*86400000).toISOString().slice(0,10);
  const values={origin:'高雄，臺灣',destination:'臺北，臺灣',start:later(14),end:later(15),people:'2',transport:'高鐵或火車',mode:'group',currency:'TWD',budget:'500',pace:'適中',preferences:'歷史建築、街區散步'};
  for(const [k,v] of Object.entries(values))form.elements[k].value=v;
  void plan(values,true);
});
edit.addEventListener('submit',async e=>{
  e.preventDefault();
  if(running||!state)return;
  closeProposal();busy(true);
  $('rev-status').textContent='正在比對新舊行程…';
  try{
    const target=[Number($('target-day').value),Number($('target-slot').value)];
    const credentials=keyData();
    const data=await post('revise',{trip:state.trip,days:state.days,sample:state.sample,target,request:$('revision').value,...credentials});
    const changes=[];
    data.days.forEach((row,d)=>row.forEach((s,i)=>{
      const old=state.days[d][i];
      if(s.title!==old.title||s.url!==old.url)changes.push({d,i,old,next:s});
    }));
    if(!changes.length){$('rev-status').textContent=traditional('原行程保持原樣。'+data.reason);return;}
    const other=changes.some(c=>c.d!==target[0]||c.i!==target[1]);
    const box=$('proposal');
    box.className='proposal';
    const list=el('ul');
    changes.forEach(c=>list.append(el('li',state.trip.dates[c.d]+' '+slots[c.i]+'：'+c.old.title+' → '+c.next.title)));
    const apply=el('button','同意並套用','primary');
    const cancel=el('button','取消','outline');
    apply.type=cancel.type='button';
    box.append(el('strong',other?'此提案會調整其他時段':'確認調整'),el('p',data.reason),list,apply,cancel);
    pending=data;box.hidden=false;$('rev-status').textContent='';
    apply.addEventListener('click',async ()=>{
      if(!pending||running)return;
      state.days=pending.days;
      state.notes=[];
      state.meals=null;
      state.hotels=null;
      state.recommendationNotice='';
      if(!state.sample)state.costs=[];
      closeProposal();render();
      busy(true);
      try {await Promise.all([fetchPrices(state,credentials),fetchRecommendations(state,credentials)]);$('status').textContent='';}
      finally {busy(false);}
      $('rev-status').textContent='已套用調整。';
    });
    cancel.addEventListener('click',()=>{closeProposal();$('rev-status').textContent='已取消，保留原行程。';});
  }catch(error){$('rev-status').textContent=traditional(error.message);}
  finally{busy(false);}
});
