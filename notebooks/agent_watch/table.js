const $=id=>document.getElementById(id)
const $$=sel=>Array.from(document.querySelectorAll(sel))
const names={R05:'Kitchen',R06:'Lounge',R07:'Bathroom',R08:'Laundry',R09:'Garage',home:'Bedroom'}
const place=t=>names[t]||(t?t+' bedroom':'Work')
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const sprite=(id,cls='ico',size='48 48')=>'<svg class="'+cls+'" aria-hidden="true" viewBox="0 0 '+size+'"><use href="#'+id+'"/></svg>'
const paths={
  play:'M6 3L21 12L6 21Z',pause:'M6 4h4v16H6zM14 4h4v16h-4z',start:'M5 5v14M20 5L8 12l12 7z',
  next:'M7 5l8 7-8 7M19 5v14',back:'M17 5l-8 7 8 7M5 5v14',right:'M9 5l7 7-7 7',
  skip:'M4 6h12m-12 6h10M4 18h6M17 10l5 4-5 4',
  chat:'M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-9l-6 4v-4h-1V6a2 2 0 0 1 2-2ZM7 9h10M7 13h6',
  moves:'M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1',
  activity:'M2 12h5l3-9 4 18 3-9h5',
  repeat:'M3 11a9 9 0 1 1 2 7M3 4v7h7',
  card:'M8 4h12v16H8zM4 6l-2 1 2 13 2 1M12 9h4M12 13h3',
  calendar:'M5 5h14a2 2 0 0 1 2 2v13H3V7a2 2 0 0 1 2-2M7 2v6M17 2v6M3 11h18M7 15h2M13 15h2',
  Coffee:'M3 8h14v5a7 7 0 0 1-14 0z M17 9h2a3 3 0 0 1 0 6h-2M4 22h14M7 2v2M12 2v2',
  Gear:'M5 2l4 4-3 3-4-4a6 6 0 0 0 7 8l8 8a3 3 0 1 0 4-4l-8-8A6 6 0 0 0 5 2z',
  Fresh:'M3 18Q0 6 21 3Q20 22 6 20M3 22L15 10',
  Fun:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
  Focus:'M9 18v-2a7 7 0 1 1 6 0v2z M10 22h4'
}
const icon=id=>'<svg class="line" aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2" fill="'+(['play','pause'].includes(id)?'currentColor':'none')+'" stroke-linejoin="round" stroke-linecap="round"><path d="'+paths[id]+'"/></svg>'
function pawn(p,physical=false){
  const shape='M15 16C9 -2 39 -2 33 16L44 21Q49 24 43 31L34 28L41 44H28L24 35L20 44H7L14 28L5 31Q0 24 4 21Z'
  return '<span class="pawn '+p+'" '+(physical?'id="meeple-'+p+'" ':'')+'aria-label="'+p+'">'+
    '<svg viewBox="0 0 50 52"><g stroke="#25332d" stroke-linejoin="round" stroke-width="2.2">'+
    '<path d="'+shape+'" fill="var(--shadow)" transform="translate(1,5)"/>'+
    '<path d="'+shape+'" fill="var(--p)"/></g>'+
    '<path stroke="#ffffffab" d="M17 12q0-6 7-6M6 24l9-5M36 20l6 3" stroke-width="2.3" stroke-linecap="round" fill="none"/>'+
    '<text x="24" y="29" fill="#192d29" text-anchor="middle" font-size="13" font-weight="900">'+p+'</text></svg></span>'
}
function token(kind,level=0){
  const money=kind==='cash'
  const stamp=money?
    '<path d="M30 15H22Q15 15 16 21Q16 24 23 24H26Q33 24 32 29Q32 34 24 34H17M24 10V38" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round"/>':
    '<use href="#vp" x="6" y="5.5" width="36" height="36"/>'
  return '<span class="token '+(money?'coin':'chip')+'" aria-hidden="true" style="--level:'+level+'">'+
    '<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="22" fill="var(--rim)" stroke="#302f20" stroke-width="2"/>'+
    '<circle cx="24" cy="24" r="19.4" fill="none" stroke="#fff6c5" stroke-width="2" stroke-dasharray="4 3"/>'+
    '<circle cx="24" cy="24" r="16.8" fill="var(--face)" stroke="#493720b0" stroke-width="1.5"/>'+stamp+'</svg></span>'
}
function chips(kind,n,id){
  const tower=Array.from({length:n},(_,i)=>token(kind,i)).join('')
  const anchor=id?' id="'+id+'"':''
  return '<span class="tower '+(n?'':'bare')+'"'+anchor+' style="--rise:'+Math.min(.115,.46/Math.max(1,n-1))+';--half:'+(n-1)/2+'">'+tower+'</span>'
}
function pocket(p,kind,n){
  const amount=kind==='cash'?'$'+n:n+'<small>VP</small>'
  return '<span class="pocket" id="'+kind+'-'+p+'">'+chips(kind,n,kind+'stack-'+p)+amount+'</span>'
}
const signal=(name,small=false)=>name?'<i class="sig '+name+'" title="'+name+'">'+icon(name)+(small?'':name)+'</i>':''
const data=JSON.parse($('episode').textContent)
const seats=Object.keys(data.frames[0].state.hands).sort()
const playerCount=['','','Two','Three','Four'][seats.length]
const cards=data.cards
const weeklyEdition=new Map([
  ['weeks-1',{label:'Weeks 1',target:15}],
  ['weeks20-1',{label:'Weeks 20',target:20}],
  ['initiative-1',{label:'Initiative',target:20}]
]).get(data.edition)
const weekly=!!weeklyEdition
const periodName=weekly?'Week':'Month'
const periodTag=f=>periodName[0]+f.month
const victoryPoints=weeklyEdition?.target??16
const turnWin=f=>weekly&&f.kind==='turn'&&!!f.state.winner
const iconEdition=weekly||['icon-1','social7-1'].includes(data.edition)
const ownTurnLimit=data.experiment==='hand7-own-turn-v1'
const handLimit=ownTurnLimit?7:data.experiment==='hand5-v1'?5:0
const handDrops=r=>handLimit?r.drops||[]:[]
const dropLabel=r=>handDrops(r).map(([p,k])=>p+' discarded '+esc(title(k))).join(' · ')
const pairEdition=iconEdition||['pairs-1','bonus-1'].includes(data.edition)
const variety=pairEdition||['variety-1','adaptive-1'].includes(data.edition)
const playerName=p=>variety&&data.names?.[p]?esc(data.names[p]):''
const seatLabel=p=>playerName(p)?p+' · '+playerName(p):p
const condition={alone:'when alone',company:'with company',full:'when all three slots are filled'}
const installRoom=r=>r.install??r.room
const separateVisit=r=>!!r.card&&installRoom(r)!==r.room
function installCost(r){
  const discount=cards[r.card].price-r.cost
  return '$'+r.cost+(discount>0?' ($'+discount+' off)':'')
}
let steps=data.frames, pos=0, playing=false, follow=false, tab='chat', timer
const current=()=>steps[pos]
const previous=i=>steps[Math.max(0,i-1)].state
const title=k=>cards[k].name
const art=k=>sprite(variety&&k.endsWith('#2')?'second-'+k.slice(0,3):cards[k].id,'art')
const cycle=f=>f.turn===2*seats.length?'Rent':'Circuit '+(1+Math.floor(f.turn/seats.length))
const tag=f=>periodTag(f)+' · '+(f.turn===2*seats.length?'Rent':'C'+(1+Math.floor(f.turn/seats.length)))
const gain=v=>[v?.vp?v.vp+' VP':'',v?.cash?(v.cash<0?'−':'')+'$'+Math.abs(v.cash):'',v?.draws?v.draws+(v.draws===1?' draw':' draws'):''].filter(Boolean).join(variety?' · ':' + ')
const activations=v=>v?.pairs?.length?v.pairs:v?.item?[v]:[]
const supportOf=v=>iconEdition&&v?.printed===false?(v.support||cards[v.effect]?.support):''
const supportPaid=v=>v.draws?'Draw '+v.draws:gain(v)
function supportBadge(value,compact=false){
  if(!iconEdition||!value)return ''
  const label=esc(value)
  return '<mark class="supportValue" title="Support · '+label+'">'+(compact?'':'Support ')+label+'</mark>'
}
function matchPath(v){
  const via=variety&&v.symbol&&cards[v.item].supplies!==v.symbol?' ('+v.symbol+')':''
  return title(v.item)+via+' → '+title(v.effect)
}
function pairOutcome(v){
  const support=supportOf(v)
  if(support)return 'Support '+(supportPaid(v)||esc(support)+' · No payout')
  const reward=(gain(v)||'No payout')+(v.printed===false?' bonus':'')
  return reward+(v.partner?' · '+v.partner.player+' '+(gain(v.partner)||'no payout'):'')
}
function pairLine(a,i){
  const note=supportOf(a)&&!gain(a)&&a.note?' · '+esc(a.note):''
  return (i+1)+'. '+matchPath(a)+' · '+pairOutcome(a)+note
}
function supply(v,t){
  if(v?.pairs?.length)return v.pairs.map(pairLine).join(' / ')
  if(!v?.item)return t
  const path=matchPath(v)
  if(pairEdition)return path+' · '+pairOutcome(v)+(v.note?' · '+esc(v.note):'')
  if(variety&&v.note)return path+' · '+esc(v.note)
  return path+' · '+gain(v)+(v.partner?' · '+v.partner.player+' gets '+(gain(v.partner)||'no bonus'):'')
}
const money=n=>(n<0?'−':'+')+'$'+Math.abs(n)
const transfers=r=>r.visit?.flows||[]
const effectCards=r=>transfers(r).filter(m=>m.kind==='card')
const isDirect=m=>seats.includes(m.src)&&seats.includes(m.dst)
const endpoint=id=>seats.includes(id)?id:names[id]||({bank:'Bank',deck:'Deck',discard:'Discard'})[id]
function draws(i,p){
  const f=steps[i],r=f.receipt
  if(!variety)return difference(i,p).added.filter(k=>!r.returns.includes(k))
  const result=f.actor===p&&r.drawn?[r.drawn]:[]
  for(const m of effectCards(r)){
    if(m.src==='deck'&&m.dst===p)result.push(m.card)
  }
  return result
}
function nextSupply(c,room){
  const s=current().state
  const n=s.doors[room]?.length||0
  if(!c.alt||!s.rooms[room]||n>=2)return ''
  if(c.when==='alone'&&n===0||c.when==='company'&&n===1)return c.alt
  return c.when==='full'&&s.rooms[room].reduce((x,k)=>x+cards[k].slots,0)===3?c.alt:''
}
const altText=c=>c.alt?c.alt+' '+condition[c.when]:''
function altBadge(k,room){
  const c=cards[k]
  if(!variety||!c.alt)return ''
  const active=activations(current().receipt.visit).some(v=>v.item===k&&v.symbol===c.alt)
  const state=active?'used':nextSupply(c,room)?'available':'waiting'
  return '<i class="alternate '+state+'" title="'+altText(c)+'">'+signal(c.alt,true)+'</i>'
}
function difference(i,p){
  const state=steps[i].state,prior=previous(i)
  return {cash:state.cash[p]-prior.cash[p],vp:state.points[p]-prior.points[p],
    added:state.hands[p].filter(k=>!prior.hands[p].includes(k)),
    removed:prior.hands[p].filter(k=>!state.hands[p].includes(k))}
}
function piece(k,room){
  const c=cards[k],r=current().receipt
  const pairs=activations(r.visit)
  const index=pairs.findIndex(v=>v.item===k||v.effect===k)
  const lit=r.card===k||index>=0
  const number=pairs.length>1&&index>=0?index+1:0
  const marker=number?'<b class="pairNumber" aria-hidden="true">'+number+'</b>':''
  const recipe=seats.includes(room)&&c.needs
  const support=iconEdition&&recipe&&c.support
  const hint=esc(title(k)+' · Supplies '+c.supplies+(recipe?' · Needs '+recipe:'')+
    (variety&&c.alt?' or '+altText(c):'')+(variety&&recipe?' · '+c.text:'')+
    (support?' · Support '+support:'')+
    (number?' · Pair '+number+' · '+matchPath(pairs[index]):''))
  const label=esc(title(k)).replace(/(Notice|Book|Wash|Work|Surf|Bath)(board|shelf|stand|bench|room)/,'$1<wbr>$2')
  return '<button class="piece '+(lit?'fired ':'')+c.supplies+'" id="item-'+k+'" data-card="'+k+'" style="grid-column:span '+c.slots+'" title="'+hint+'" aria-label="'+hint+'">'+
    art(k)+signal(c.supplies,true)+altBadge(k,room)+(recipe?'<i class="input">'+signal(recipe,true)+'</i>':'')+
    marker+'<span>'+label+'</span>'+supportBadge(support,true)+'</button>'
}
function shelf(list,room){
  const left=3-list.reduce((n,k)=>n+cards[k].slots,0)
  return '<div class="shelf">'+list.map(k=>piece(k,room)).join('')+'<div class="empty">+</div>'.repeat(left)+'</div>'
}
function matches(e){
  $$('#board .match').forEach(el=>el.classList.remove('match'))
  const tile=e.target.closest('.mat .piece')
  if(!tile)return
  const need=cards[tile.dataset.card].needs
  $$('#board .room .piece,.mat#'+tile.closest('.mat').id+' .piece').forEach(el=>{
    const c=cards[el.dataset.card],room=el.closest('.room,.mat').id
    if(variety&&current().state.doors[room]?.length===2)return
    if(el!==tile&&(c.supplies===need||need&&nextSupply(c,room)===need))el.classList.add('match')
  })
}
$('board').addEventListener('pointerover',matches)
$('board').addEventListener('focusin',matches)
for(const event of ['pointerleave','focusout']){
  $('board').addEventListener(event,()=>$$('#board .match').forEach(el=>el.classList.remove('match')))
}
function fan(p,list){
  const added=difference(pos,p).added,offers=current().offers
  const leaves=list.map((k,i)=>{
    const c=cards[k],x=(i-(list.length-1)/2)/Math.max(4,list.length-1)
    const cls=[c.slots?c.supplies:'event',added.includes(k)?'new':'',offers[k]?'offered':''].join(' ')
    const style='left:calc(50% - 11.5cqw + '+(x*68)+'%);--tilt:'+x*25+'deg;--lift:'+36*x*x+'%'
    const tag=offers[k]?'<b class="price">$'+offers[k].amount+'</b>':''
    const hint=iconEdition&&c.support?' title="'+esc(title(k)+' · Support '+c.support)+'"':''
    return '<span class="little '+cls+'" id="held-'+k+'"'+hint+' style="'+style+'">'+art(k)+tag+'</span>'
  }).join('')
  return '<button class="fan" id="hand-'+p+'" data-hand="'+p+'" aria-label="Inspect '+p+' hand">'+(leaves||'Empty hand')+'</button>'
}
function mat(p){
  const {state:s,actor}=current(),hand=s.hands[p]
  const at=Object.keys(s.doors).find(t=>s.doors[t].includes(p))
  const label=(playerName(p)?playerName(p)+' · ':'')+(s.winner===p?'Winner':at===p?'At home':'Bedroom')
  return '<section id="'+p+'" class="mat '+p+(actor===p?' current':'')+'">'+
    '<div class="row"><span class="who" id="seat-'+p+'"><span class="hook" id="hook-'+p+'">'+(at?'':pawn(p,true))+'</span>'+p+'</span>'+
    (tracked?scoreReadout(p):pocket(p,'vp',s.points[p]))+pocket(p,'cash',s.cash[p])+'</div>'+
    '<div class="matBody"><div class="meta"><span>'+label+'</span>'+
    '<span id="chairs-'+p+'">'+(at===p?pawn(p,true):s.winner===p?sprite('crown'):sprite('bedroom'))+'</span></div>'+shelf(s.rooms[p],p)+
    '<button class="handbtn" data-hand="'+p+'"><span>Hand <span class="count">'+hand.length+(handLimit?' / '+handLimit:'')+'</span></span>'+icon('right')+'</button>'+
    fan(p,hand)+'</div></section>'
}
function room(t){
  const {state:s,receipt:r}=current(),people=s.doors[t]||[]
  const sockets=people.map(p=>pawn(p,true)).join('')+'<i></i>'.repeat(2-people.length)
  return '<section class="room'+(r.room===t?' current':'')+'" id="'+t+'"><div class="row">'+
    sprite('scene-'+t,'scene','100 74')+'<h3>'+place(t)+'</h3><span class="sockets" id="chairs-'+t+'" title="'+(2-people.length)+' open">'+sockets+'</span></div>'+shelf(s.rooms[t],t)+'</section>'
}
function pile(id,name,count,face){
  const height=count?Math.min(11,1+Math.ceil((count-1)*.24)):0
  return '<button id="'+id+'" class="pile" data-info="'+id+'">'+
    '<span class="stack '+(count?'':'blank')+'" style="--depth:'+height+'px">'+(count?face:'')+'</span>'+
    '<span>'+name+' · '+count+'</span></button>'
}
function bank(){
  const f=current(),s=f.state,k=s.discard.at(-1),bill=f.kind==='rent'
  const amount=bill?f.receipt.rent-f.receipt.short:s.rent
  const label=turnWin(f)?'No bill':(bill?'Paid ':'Rent ')+'$'+amount
  const box='<span class="box">'+sprite('rent')+'</span><b>'+label+'</b>'
  return '<section class="bank" id="bank">'+
    pile('deck','Deck',s.left,sprite('scene-house','scene','100 74'))+
    pile('discard','Discard',s.discard.length,k?art(k):'')+
    '<div class="cashier"><div id="banktray" aria-label="Bank"><div class="reserves">'+
    chips('cash',5,'coins')+(tracked?'':chips('vp',7,'trophyPile'))+'</div>Bank</div>'+
    (bill?'<button id="rentbox" data-info="bill" title="See payments">'+box+'</button>':'<div id="rentbox">'+box+'</div>')+
    '</div></section>'
}
function paintTable(){
  const f=current(),s=f.state
  const crosses=[1,2,3].map(i=>'<span class="strike '+(i<=s.strikes?'spent':'')+'">×</span>').join('')
  const period=periodName+' '+f.month+(weekly?' / 10':'')
  const rent=turnWin(f)?'No rent due':'$'+s.rent+' rent'
  const nextWeek=f.kind==='rent' && s.status==='running'
  const starter=s.starter?'<div class="stat" id="firstTurn">'+(nextWeek?'Next starter':'First')+' · '+seatLabel(s.starter)+'</div>':''
  $('status').innerHTML='<div class="stat">'+icon('calendar')+period+' · '+cycle(f)+'</div>'+starter+
    '<div class="stat" id="pot">'+sprite('rent')+rent+'</div>'+
    (tracked?'':'<div class="stat" title="'+s.strikes+' of 3 strikes">Strikes <div class="cross">'+crosses+'</div></div>')
  $('board').innerHTML='<div class="wing">'+seats.filter((_,i)=>i%2===0).map(p=>mat(p)).join('')+'</div>'+
    '<div class="shared">'+Object.keys(names).slice(0,5).map(room).join('')+bank()+'</div>'+
    '<div class="wing">'+seats.filter((_,i)=>i%2===1).map(p=>mat(p)).join('')+'</div>'
}
function heading(f){
  const r=f.receipt,p=f.actor
  if(f.kind==='setup')return 'Moving day'
  if(f.kind==='rent')return r.short?'Rent fell $'+r.short+' short':'Rent paid · $'+r.rent
  if(f.kind==='deal')return r.swap?p+' traded '+title(r.swap)+' for '+title(r.item):p+' bought '+title(r.item)+' from '+r.seller
  if(f.kind==='chat')return p?p+' spoke to the house':'Table update'
  if(f.kind==='offer'||f.kind==='cancel')return p+(f.kind==='offer'?' offered a card':' withdrew an offer')
  if(r.action==='Work')return p+' worked a shift'
  if(r.action==='Play')return p+' installed '+title(r.card)+' in '+place(installRoom(r))
  return p+' visited '+place(r.room)
}
function detail(i){
  const note=dropLabel(steps[i].receipt)
  return (note?'Hand limit · '+note+' · ':'')+actionDetail(i)
}
function actionDetail(i){
  const f=steps[i],r=f.receipt,p=f.actor
  if(f.kind==='setup')return 'Each housemate starts with $8, three furnishings and two events.'+(ownTurnLimit?' Keep up to seven at the end of your own turn.':handLimit?' Keep up to five cards in total.':'')
  if(f.kind==='rent')return 'Paid   '+seats.map(q=>q+' $'+r.paid[q]).join(' · ')
  if(f.kind==='deal'){
    const [payer,payee]=r.amount<0?[r.seller,r.buyer]:[r.buyer,r.seller]
    return r.amount?payer+' paid '+payee+' $'+Math.abs(r.amount)+'.':r.buyer+' and '+r.seller+' swapped cards.'
  }
  if(f.kind!=='turn')return f.kind==='chat'?'See House chat for the message.':esc(f.text)
  if(r.action==='Work')return 'Earned $8. No room visited.'
  const out=r.returns.map(title).join(', ')
  const where=separateVisit(r)?'Visited '+place(r.room):''
  const paid=r.card?'Paid '+installCost(r):''
  const extra=out?(installRoom(r)===p?'Returned ':'Removed ')+out:''
  const drawn=draws(i,p).map(title)
  return [where,paid,extra,supply(r.visit,''),drawn.length?'Drew '+drawn.join(', '):''].filter(Boolean).join(' · ')||'No effect activated.'
}
function totals(){
  return seats.map(p=>{
    const d=difference(pos,p)
    const marks=(d.cash?token('cash')+money(d.cash):'')+(d.vp?token('vp')+'+'+d.vp:'')
    return marks?'<div class="change '+p+'"><b>'+p+'</b>'+marks+'</div>':''
  }).join('')
}
function currentAction(){
  const f=current(),s=f.state
  const end=s.status!=='running'
  const outcome=s.winner?s.winner+' wins with '+s.points[s.winner]+' VP'+(turnWin(f)?' before rent':''):'The house lost the lease'
  const title=end?outcome+' · '+heading(f):heading(f)
  const iconLeft=end&&s.winner?sprite('crown'):f.actor?pawn(f.actor):sprite(f.receipt.short?'strike':'rent')
  $('now').innerHTML=iconLeft+'<button class="story" data-info="step" title="Inspect card and money movements"><strong>'+title+' '+icon('right')+'</strong><span>'+detail(pos)+'</span></button>'+
    (f.kind==='rent'?'<button class="tool" data-info="bill">See bill</button>':'<div class="totals">'+totals()+'</div>')+
    '<button id="repeat" aria-label="Replay this step" title="Replay this step" data-repeat>'+icon('repeat')+'</button>'
}
function item(f,i){
  const mine=i===pos?' selected':''
  if(f.kind==='rent'){
    return '<button class="bill'+mine+(f.receipt.short?' fail':'')+'" data-go="'+i+'"><div class="row"><strong>'+heading(f)+'</strong><small>'+periodTag(f)+'</small></div><div class="paid">'+detail(i)+'</div></button>'
  }
  const isTalk=tab==='chat'
  const head=isTalk?seatLabel(f.actor)||'House':heading(f)
  const msg=isTalk?esc(f.text):detail(i)
  return '<button class="entry '+f.actor+mine+'" data-go="'+i+'">'+(f.actor?pawn(f.actor):sprite('rent'))+
    '<span><span class="row"><b>'+head+'</b><small>'+tag(f)+'</small></span>'+msg+'</span></button>'
}
function feed(){
  let month=0,html=''
  $('chatTab').classList.toggle('on',tab==='chat')
  $('movesTab').classList.toggle('on',tab==='moves')
  for(let i=0;i<=pos;i++){
    const f=steps[i]
    const speech=tracked?scoreSpeech(i):''
    const visible=tab!=='chat'||f.text||f.kind==='rent'
    if(!visible&&!speech)continue
    if(f.month!==month){
      month=f.month
      html+='<div class="marker">'+periodName+' '+month+'</div>'
    }
    html+=(visible?item(f,i):'')+speech
  }
  const start=data.bots?'Four bots are at the table. Press play to see the simulated conversation.':
    playerCount+' agents are at the table. Press play to read their conversation as it happened.'
  $('feed').innerHTML=html||'<div class="note">'+start+'</div>'
  $('feed').scrollTop=$('feed').scrollHeight
  $('bottom').hidden=true
}
