const reduced=matchMedia('(prefers-reduced-motion: reduce)')
let motionEnd=0
const pace=()=>Number($('speed').value)
const measure=el=>el?.getBoundingClientRect()
function capture(){
  const boxes={}
  $$('#board [id],#pot').forEach(el=>{boxes[el.id]=measure(el)})
  for(const name of ['deck','discard'])boxes[name]=measure($(name).querySelector('.stack'))||boxes[name]
  boxes.rentbox=measure($('rentbox').querySelector('.box'))
  return boxes
}
function clearMotion(){
  motionEnd=0
  document.getAnimations().forEach(a=>{if(a.id==='travel')a.cancel()})
  $$('.fly').forEach(t=>t.remove())
}
function runMotion(el,keys,delay,duration,fill='none'){
  const rate=pace()
  motionEnd=Math.max(motionEnd,Date.now()+(duration+delay)/rate)
  return el.animate(keys,{id:'travel',duration:duration/rate,delay:delay/rate,fill})
}
function conceal(el,until){
  if(el&&until)runMotion(el,[{opacity:0},{opacity:0}],0,until)
}
function tap(el,delay){
  if(!el)return
  runMotion(el,[{scale:'1'},{scale:'1.09',filter:'brightness(1.2)',offset:.35},{scale:'1'}],delay,360)
}
function dragKeys(dx,dy,start,end,rest,land){
  // A meeple can wait in a room until the end of a circuit before returning.
  const arc=Math.min(66,Math.hypot(dx,dy)*.11+22)
  const tilt=dx>0?1:-1
  const pose=(x,y,angle,scale)=>'translate('+x+'px,'+y+'px) rotate('+angle+'deg) scale('+scale+')'
  const first=pose(0,0,0,start),last=pose(dx,dy,0,end)
  return [
    {transform:first,opacity:rest?1:0},
    {transform:pose(.05*dx,.05*dy-.32*arc,-6*tilt,.82),opacity:1,offset:.16},
    {transform:pose(.5*dx,.5*dy-arc,4*tilt,1.08),offset:.5},
    {transform:pose(.96*dx,.96*dy-.23*arc,-tilt,Math.max(end,.65)),opacity:1,offset:.84},
    {transform:last,opacity:land?1:0}
  ]
}
function travel(a,b,content,delay,options={}){
  if(!a||!b)return
  const {w=46,h=w,kind='',duration=670,rest=false,land=false}=options
  const el=document.createElement('div')
  el.className='fly '+kind
  el.setAttribute('aria-hidden','true')
  const x=a.x+a.width/2,y=a.y+a.height/2
  const dx=b.x+b.width/2-x,dy=b.y+b.height/2-y
  el.style.cssText='left:'+(x-w/2)+'px;top:'+(y-h/2)+'px;width:'+w+'px;height:'+h+'px'
  el.innerHTML=content
  document.body.append(el)
  const size=r=>Math.min(1,Math.max(.35,Math.min(r.width/w,r.height/h)))
  const keys=dragKeys(dx,dy,size(a),size(b),rest,land)
  const flight=runMotion(el,keys,delay,duration,'backwards')
  flight.onfinish=()=>el.remove()
  return el
}
function carryCard(k,a,b,id,delay,flip=false,opening=false){
  const c=cards[k],tone=c.slots?c.supplies:'event'
  const face='<div class="front '+tone+'">'+art(k)+'<b>'+esc(title(k))+'</b></div>'
  const back='<div class="reverse '+tone+'">'+sprite('scene-house','scene','100 74')+'</div>'
  const duration=opening?500:780,w=opening?55:76
  const el=travel(a,b,'<div class="turnover">'+face+back+'</div>',delay,
    {kind:'flitting'+(opening?' opening':''),w,h:w*1.27,duration,land:true,rest:!flip})
  if(!el)return
  el.dataset.flyingCard=k
  if(id)conceal($(id),delay+duration)
  if(flip)runMotion(el.firstChild,[{transform:'rotateY(180deg)'},{transform:'rotateY(0)'}],delay,duration*.64,'backwards')
  return el
}
function funds(a,b,n,delay,who,kind='cash',label='',recipient=''){
  if(n<=0)return
  const amount=kind==='cash'?'$'+n:'+'+n+' VP'
  const value=(label?'<b>'+label+'</b> ':'')+amount
  const stack=chips(kind,n)
  if(recipient){
    const tower=$(kind+'stack-'+recipient)
    Array.from(tower.children).slice(-n).forEach(chip=>conceal(chip,delay+650))
  }
  const el=travel(a,b,stack+'<span class="sum">'+value+'</span>',delay,{kind:'payout '+who,w:42})
  if(el)el.dataset[kind]=n
}
function eventDeck(){
  // Stage the events beside the furnishings. Undealt events stay in the box.
  const pack=document.createElement('div')
  pack.className='fly eventPack'
  pack.setAttribute('aria-hidden','true')
  pack.innerHTML='<span class="stack">'+sprite('scene-house','scene','100 74')+'</span><b>Events</b>'
  $('discard').append(pack)
  const flight=runMotion(pack,[{opacity:1},{opacity:0}],(seats.length*5)*110+10,260,'backwards')
  flight.onfinish=()=>pack.remove()
  return measure(pack.firstChild)
}
function openingDeal(dst){
  const events=eventDeck()
  for(const [i,p] of seats.entries()){
    const hand=current().state.hands[p]
    for(const [n,k] of hand.entries()){
      const id='held-'+k,delay=(n*seats.length+i)*110
      carryCard(k,cards[k].slots?dst.deck:events,dst[id],id,delay,true,true)
    }
    const delay=(5*seats.length+1+i)*110
    funds(dst.coins,dst['cashstack-'+p],current().state.cash[p],delay,p,'cash','',p)
    tap($('cash-'+p),delay+630)
  }
}
function exchangePieces(r,src,dst){
  for(const [i,k] of [r.item,r.swap].entries()){
    if(!k)continue
    const id='held-'+k
    const recipient=i?r.seller:r.buyer
    carryCard(k,src[id],dst[id]||dst['hand-'+recipient],id,i*550)
  }
  const [from,to]=r.amount<0?[r.seller,r.buyer]:[r.buyer,r.seller]
  if(r.amount){
    const delay=r.swap?1050:490
    funds(src['cashstack-'+from],dst['cashstack-'+to],Math.abs(r.amount),delay,from,'cash',from,to)
    tap($('cash-'+to),delay+620)
  }
  if(handDrops(r).length)showDiscard(current(),discardSurplus(current(),src,dst,r.swap?1780:1180))
}
function discardSurplus(f,src,dst,delay){
  // The post-action hand can exclude the very card that was just drawn or bought.
  for(const [p,k] of handDrops(f.receipt)){
    const held=previous(pos).hands[p].includes(k)
    const from=held?src['held-'+k]:dst['hand-'+p]
    const card=carryCard(k,from,dst.discard,null,delay)
    if(!held)conceal(card,delay)
    tap($('discard'),delay+745)
    delay+=350
  }
  return delay+430
}
function collectRent(r,src,dst){
  let delay=80
  for(const [p,n] of Object.entries(r.paid)){
    if(n>0){
      funds(src['cashstack-'+p],dst.rentbox,n,delay,p,'cash',p)
      tap($('rentbox'),delay+625)
      delay+=560
    }
  }
  if(r.short&&!tracked){
    const strike=$$('.strike.spent').at(-1)
    conceal(strike,delay+610)
    travel(dst.rentbox,measure(strike),sprite('strike'),delay,{w:39})
    tap(strike,delay+630)
  }
}
function moveVisitors(f,src,dst,end){
  const r=f.receipt,p=f.actor,last=(f.turn+1)%seats.length===0
  if(last){
    let offset=0
    for(const q of Object.values(previous(pos).doors).flat()){
      returnPawn(q,src['meeple-'+q],dst,end+offset)
      offset+=70
    }
  }
  if(!r.room)return
  const origin=src['meeple-'+p],id='meeple-'+p
  let spot=dst[id]
  if(last&&r.room!==p){
    const seat=previous(pos).doors[r.room]?.length||0
    spot=measure($('chairs-'+r.room)?.children[seat])||dst['chairs-'+r.room]
  }
  if(last&&r.room===p)spot=dst['chairs-'+p]
  if(last)returnPawn(p,spot,dst,end+210,570)
  else conceal($(id),570)
  travel(origin,spot,pawn(p),0,{w:45,duration:570,rest:true,land:true})
}
function returnPawn(p,spot,dst,delay,arrived=0){
  const id='meeple-'+p,el=$(id)
  if(!spot||!el)return
  if(Math.hypot(spot.x-dst[id].x,spot.y-dst[id].y)<2)return
  conceal(el,delay+480)
  const body=travel(spot,dst[id],pawn(p),delay,{w:45,duration:480,rest:true,land:true})
  if(arrived)conceal(body,arrived)
}
function install(r,p,src,dst){
  funds(src['cashstack-'+p],dst.coins,r.cost,210,p)
  r.returns.forEach((k,i)=>{
    const id='held-'+k
    const home=installRoom(r)===p
    carryCard(k,src['item-'+k],home?(dst[id]||dst['hand-'+p]):dst.discard,home?id:null,100+190*i)
  })
  const id='item-'+r.card
  const lift=r.returns.length?640:330
  carryCard(r.card,src['held-'+r.card],dst[id]||dst[installRoom(r)],id,lift)
  tap($(id),lift+750)
}
function payEffect(p,v,delay,dst){
  if(v.cash){
    funds(dst.coins,dst['cashstack-'+p],v.cash,delay,p,'cash','',p)
    tap($('cash-'+p),delay+615)
  }
  if(v.vp&&!tracked){
    const start=delay+(v.cash?260:0)
    funds(dst.trophyPile,dst['vpstack-'+p],v.vp,start,p,'vp','',p)
    tap($('vp-'+p),start+615)
  }
}
function revealCard(k,delay,dst){
  const a=dst['held-'+k],b=measure($('board'))
  if(!a)return
  const el=document.createElement('div')
  el.className='fly reveal'
  el.innerHTML=art(k)+'<b>'+esc(title(k))+'</b><small>Revealed</small>'
  el.setAttribute('aria-hidden','true')
  el.dataset.revealed=k
  const x=a.x+a.width/2,y=a.y+a.height/2
  el.style.cssText='left:'+(x-58)+'px;top:'+(y-72)+'px'
  document.body.append(el)
  const dx=b.x+b.width/2-x,dy=b.y+b.height/2-y
  const show={opacity:1,transform:'translate('+dx+'px,'+dy+'px)'}
  const hide={opacity:0,transform:'translate(0,0) scale(.3)'}
  const anim=runMotion(el,[hide,{...show,offset:.26},{...show,offset:.76},hide],delay,1450)
  anim.onfinish=()=>el.remove()
}
function effectMove(m,delay,src,dst,transit){
  const k=m.card
  if(m.kind==='cash'){
    const recipient=m.dst==='bank'?'':m.dst
    const a=m.src==='bank'?src.coins:src['cashstack-'+m.src]
    const b=recipient?dst['cashstack-'+m.dst]:dst.coins
    funds(a,b,m.amount,delay,recipient||m.src,'cash',isDirect(m)?m.src:'',recipient)
    if(recipient)tap($('cash-'+m.dst),delay+645)
    return
  }
  const id='held-'+k
  const a=transit[k]||src[seats.includes(m.src)?id:names[m.src]?'item-'+k:m.src]
  const held=seats.includes(m.dst)
  const final=held&&current().state.hands[m.dst].includes(k)
  const b=held?(final?dst[id]:dst['hand-'+m.dst]):dst[m.dst]
  carryCard(k,a,b,final?id:null,delay,m.src==='deck')
  transit[k]=b
}
function varietyMotion(f,src,dst,trigger){
  const r=f.receipt,p=f.actor,transit={},ready={}
  const pairs=activations(r.visit)
  let delay=trigger,topTime=880+190*(r.returns.length-1)
  if(r.drawn){
    const id='held-'+r.drawn
    transit[r.drawn]=f.state.hands[p].includes(r.drawn)?dst[id]:dst['hand-'+p]
    carryCard(r.drawn,src.deck,transit[r.drawn],id,180,true)
  }
  if(r.card)transit[r.card]=dst['item-'+r.card]||dst[installRoom(r)]
  for(const k of r.returns)transit[k]=installRoom(r)===p?dst['hand-'+p]:dst.discard
  for(const v of pairs){
    tap($('item-'+v.item),delay)
    if(cards[v.effect].slots)tap($('item-'+v.effect),delay+280)
    delay+=500
    for(const m of v.flows||[]){
      if(m.kind==='card'){
        delay=Math.max(delay,ready[m.card]||0)
        ready[m.card]=delay+790
        if(m.dst==='discard'||m.src==='discard')topTime=delay+780
      }
      effectMove(m,delay,src,dst,transit)
      delay+=300
    }
    for(const k of v.reveals||[]){
      delay=Math.max(delay,ready[k]||0)
      revealCard(k,delay,dst)
      delay+=1300
    }
    if(!cards[v.effect].slots){
      carryCard(v.effect,src['held-'+v.effect],dst.discard,null,delay)
      topTime=delay+780
    }
  }
  if(pairs.length){
    for(const q of seats){
      const vp=difference(pos,q).vp
      if(vp)payEffect(q,{vp},delay,dst)
      if(vp)delay+=220
    }
  }
  moveVisitors(f,src,dst,pairs.length?delay+650:r.card?trigger+140:1080)
  if(handDrops(r).length)topTime=discardSurplus(f,src,dst,Math.max(1010,delay+510,topTime+40))
  showDiscard(f,topTime)
}
function turnMotion(f,src,dst){
  const r=f.receipt,v=r.visit,p=f.actor
  if(r.action==='Work'){
    funds(src.coins,dst['cashstack-'+p],8,220,p,'cash','',p)
    tap($('cash-'+p),850)
  }
  if(r.card)install(r,p,src,dst)
  const trigger=r.card?(r.returns.length?1420:1130):740
  if(variety)return varietyMotion(f,src,dst,trigger)
  if(v?.item){
    tap($('item-'+v.item),trigger)
    if(cards[v.effect].slots)tap($('item-'+v.effect),trigger+310)
    else carryCard(v.effect,src['held-'+v.effect],dst.discard,null,trigger+40)
    payEffect(p,v,trigger+510,dst)
    if(v.partner)payEffect(v.partner.player,v.partner,trigger+830,dst)
  }
  let reward=trigger+545
  for(const q of [p,...seats.filter(q=>q!==p)]){
    const drawn=difference(pos,q).added.filter(k=>!r.returns.includes(k))
    for(const [i,k] of drawn.entries()){
      const normal=q===p&&i===0&&r.action==='Draw',id='held-'+k
      carryCard(k,src.deck,dst[id],id,normal?180:reward,true)
      if(!normal)reward+=185
    }
  }
  const end=v?.item?trigger+1340:r.card?trigger+140:1080
  moveVisitors(f,src,dst,end)
  showDiscard(f,trigger+820,880+190*(r.returns.length-1))
}
function showDiscard(f,until,other=until){
  const top=f.state.discard.at(-1)
  if(top!==previous(pos).discard.at(-1)){
    if(!top||cards[top].slots)until=other
    const stack=$('discard').querySelector('.stack')
    conceal(stack.querySelector('.art'),until)
    const prior=previous(pos).discard.at(-1)
    if(prior){
      stack.insertAdjacentHTML('beforeend',art(prior))
      const old=stack.lastChild
      old.classList.add('fly','priorTop')
      const hide=runMotion(old,[{opacity:1},{opacity:1}],0,until)
      hide.onfinish=()=>old.remove()
    }
  }
}
function settleCards(src,dst){
  // Keep visible cards on their shelf or in their fan as neighbours move.
  for(const [id,b] of Object.entries(dst)){
    if(!(id.startsWith('held-')||id.startsWith('item-'))||!src[id])continue
    if(current().kind==='deal'&&[current().receipt.item,current().receipt.swap].includes(id.slice(5)))continue
    if(variety&&effectCards(current().receipt).some(m=>m.card===id.slice(5)))continue
    const a=src[id],dx=a.x-b.x,dy=a.y-b.y
    if(Math.hypot(dx,dy)<2)continue
    const delay=id.startsWith('item-')?350:105
    runMotion($(id),[{translate:dx+'px '+dy+'px'},{translate:'0 0'}],delay,380,'backwards')
  }
}
function animateStep(src){
  if(reduced.matches)return
  const f=current(),dst=capture()
  if(f.kind==='setup')openingDeal(dst)
  else settleCards(src,dst)
  if(f.kind==='turn')turnMotion(f,src,dst)
  if(f.kind==='deal')exchangePieces(f.receipt,src,dst)
  if(f.kind==='rent')collectRent(f.receipt,src,dst)
  if(f.kind==='offer'||f.kind==='cancel'){
    const changes=f.kind==='offer'?f.offers:steps[pos-1].offers
    for(const k in changes)if(f.offers[k]?.amount!==steps[pos-1].offers[k]?.amount)tap($('held-'+k),0)
  }
}
window.addEventListener('resize',clearMotion)
reduced.addEventListener('change',clearMotion)
