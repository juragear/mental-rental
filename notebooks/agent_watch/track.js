// The physical counters are a second copy of the two public totals only.
// Seeking restores the recorded position. Forward play and repeat require moves.
const tracked=data.track===true
const pieces={manual:tracked&&!watching,held:'',points:{},strikes:0}
const pendingSeats=()=>seats.filter(p=>pieces.points[p]!==current().state.points[p])
const strikeDue=()=>pieces.strikes!==current().state.strikes
const needsHandling=()=>tracked&&pieces.manual&&(strikeDue()||pendingSeats().length>0)
const trackGuide='<h3>Move the pieces</h3>'+
  '<p>In manual mode, playback waits for you. Drag each highlighted coin to its new numbered space or select the coin and then the space. Ties share a space. A short bill means you must click the next number on the strike dial.</p>'+
  '<p>Use Tab and Enter to select pieces. With a coin selected, use the arrow keys and Enter to place it, or Escape to put it back. Click Manual to switch to automatic movement. Jumping or going back restores that moment’s totals. Press R to practise the move.</p>'

function trackLayout(){
  // Expand in whole rows and columns when the lease lasts beyond 23 VP.
  const peak=Math.max(...steps.flatMap(f=>Object.values(f.state.points)))
  const extra=Math.max(0,Math.ceil((peak-23)/2))
  const cols=8+Math.ceil(extra/2),rows=6+Math.floor(extra/2)
  const slots=[]
  for(let x=1;x<=cols;x++)slots.push([x,1,'north'])
  for(let y=2;y<rows;y++)slots.push([cols,y,'east'])
  for(let x=cols;x>0;x--)slots.push([x,rows,'south'])
  for(let y=rows-1;y>1;y--)slots.push([1,y,'west'])
  $('rim').style.setProperty('--across',cols)
  $('rim').style.setProperty('--down',rows-2)
  const timing=weekly?'at the end of every turn, including guests':'after paid rent'
  $('vpTrack').innerHTML=slots.map(([x,y,edge],n)=>{
    const flag=n===victoryPoints?'goal':n===0?'start':''
    const hint=n+' VP'+(n===victoryPoints?' · Check for victory '+timing:'')
    return '<div class="space '+edge+' '+flag+'" style="grid-area:'+y+'/'+x+'">'+
      '<button class="destination" data-vp="'+n+'" aria-label="'+hint+'" title="'+hint+'" tabindex="-1">'+
      '<span>'+n+'</span></button><div class="well" id="well-'+n+'"></div></div>'
  }).join('')
  for(const p of seats){
    $('well-0').insertAdjacentHTML('beforeend','<button id="coin-'+p+'" data-seat="'+p+'" class="scoreCoin '+p+'">'+p+'</button>')
  }
}
function scoreReadout(p){
  return '<span class="pocket points" id="vp-'+p+'"><b>'+pieces.points[p]+'</b><small>VP</small></span>'
}
function prepareTrack(animate){
  cancelLift()
  const source=animate?previous(pos):current().state
  pieces.held=''
  pieces.strikes=source.strikes
  pieces.points={...source.points}
}
function placeCoins(){
  for(const p of seats){
    const coin=$('coin-'+p),n=pieces.points[p]
    const well=$('well-'+n)
    if(coin.parentElement!==well){
      const next=Array.from(well.children).find(other=>other.dataset.seat>p)
      well.insertBefore(coin,next||null)
    }
    coin.setAttribute('aria-label',p+' coin at '+n+' VP')
    $('vp-'+p).firstChild.textContent=n
  }
}
function coinPath(p,from,to){
  const coin=$('coin-'+p),a=measure(coin)
  const points=[a]
  for(let i=from+Math.sign(to-from);i!==to;i+=Math.sign(to-from)){
    points.push(measure($('well-'+i)))
  }
  return points
}
function slideCoin(p,path){
  const coin=$('coin-'+p),end=measure(coin)
  const keys=path.concat(end).map((box,i)=>{
    const x=box.left-end.left+(box.width-end.width)/2
    const y=box.top-end.top+(box.height-end.height)/2
    return {translate:x+'px '+y+'px',scale:i===0||i===path.length?'1':'1.16',zIndex:4}
  })
  runMotion(coin,keys,0,220+125*path.length)
  tap($('vp-'+p),150+125*path.length)
}
function setDial(animate){
  const n=pieces.strikes
  const needle=$('needle')
  const angle='rotate('+(n*76-114)+'deg)'
  if(animate&&!reduced.matches&&needle.style.transform!==angle){
    runMotion(needle,[{transform:needle.style.transform},{transform:angle}],0,340)
  }
  needle.style.transform=angle
  $('dial').setAttribute('aria-label','House strikes, '+n+' of 3')
  $('dial').classList.toggle('danger',n===3)
  for(const b of $$('#dial button')){
    b.setAttribute('aria-pressed',Number(b.dataset.strikes)===n)
    b.disabled=!strikeDue()||!pieces.manual
  }
}
function resolvePieces(players,turnDial){
  const state=current().state,paths={}
  for(const p of players){
    if(!reduced.matches)paths[p]=coinPath(p,pieces.points[p],state.points[p])
    pieces.points[p]=state.points[p]
  }
  if(turnDial)pieces.strikes=state.strikes
  pieces.held=''
  placeCoins()
  setDial(turnDial)
  for(const [p,path] of Object.entries(paths))slideCoin(p,path)
  if(!needsHandling()&&playing)cutoff=Math.max(cutoff,Date.now()+750)
  controls()
}
function instructions(){
  if(!pieces.manual)return 'Coins and dial move automatically.'
  if(pieces.held)return 'Place '+pieces.held+' on '+current().state.points[pieces.held]+' VP.'
  const waiting=pendingSeats()
  if(waiting.length){
    const p=waiting[0]
    return waiting.length===1?'Select '+p+'’s coin, then '+current().state.points[p]+' VP.':'Move each coin. Select '+waiting.join(' or ')+'.'
  }
  if(strikeDue())return 'Rent short. Turn the dial to '+current().state.strikes+'.'
  return pos===0?'Play stops when a coin or the dial needs moving.':'All pieces in place.'
}
function promptMove(message=''){
  const waiting=pendingSeats(),held=pieces.held
  $('keeper').classList.toggle('waiting',needsHandling())
  $('cue').textContent=message||instructions()
  $('cue').classList.toggle('correction',!!message)
  $('vpTrack').classList.toggle('placing',!!held)
  $('dial').classList.toggle('due',strikeDue())
  for(const p of seats){
    const coin=$('coin-'+p)
    coin.classList.toggle('waiting',waiting.includes(p))
    coin.setAttribute('aria-pressed',p===held)
    coin.disabled=!waiting.includes(p)
  }
  for(const b of $$('.destination')){
    b.disabled=!held
    b.classList.toggle('target',!!held&&+b.dataset.vp===current().state.points[held])
  }
}
function showTrack(animate){
  placeCoins()
  setDial(false)
  if(animate&&!pieces.manual)resolvePieces(pendingSeats(),strikeDue())
  promptMove()
}
function selectCoin(p,keyboard){
  pieces.held=pieces.held===p?'':p
  promptMove()
  if(keyboard&&pieces.held)$('well-'+pieces.points[p]).previousElementSibling.focus()
}
function settlePiece(players,dial,keyboard){
  resolvePieces(players,dial)
  promptMove()
  if(keyboard){
    const next=pendingSeats()[0]
    if(next)$('coin-'+next).focus()
    else if(strikeDue())$('dial').querySelector('button[aria-pressed=true]').focus()
    else $(playing||pos===steps.length-1?'play':'next').focus()
  }
}
function dropCoin(n,keyboard){
  const p=pieces.held
  if(!p)return
  if(n!==current().state.points[p]){
    promptMove('Try again. '+instructions())
    return
  }
  settlePiece([p],false,keyboard)
}
function trackKey(e){
  if(e.key===' '&&e.target.closest('#keeper button,#vpTrack button,#voice'))return true
  if(!pieces.held)return false
  const shift={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1}[e.key]
  if(!shift&&e.key!=='Escape')return false
  e.preventDefault()
  if(e.key==='Escape'){
    const p=pieces.held
    selectCoin(p,false)
    $('coin-'+p).focus()
  }else{
    const n=Number(e.target.dataset.vp??pieces.points[pieces.held])
    const targets=$$('.destination')
    targets[Math.max(0,Math.min(n+shift,targets.length-1))].focus()
  }
  return true
}
function modeLabel(){
  $('trackMode').setAttribute('aria-pressed',pieces.manual)
  $('trackMode').textContent=pieces.manual?'Manual':'Automatic'
  $('trackMode').title=pieces.manual?'Switch to automatic scoring':'Switch to manual scoring'
}
function bindTrack(){
  document.body.classList.add('tracked')
  for(const id of ['vpTrack','keeper','voice'])$(id).hidden=false
  trackLayout()
  bindLift()
  modeLabel()
  $('trackMode').onclick=()=>{
    pieces.manual=!pieces.manual
    modeLabel()
    if(!pieces.manual)resolvePieces(pendingSeats(),strikeDue())
    promptMove()
  }
  for(const n of [0,1,2,3]){
    const slot=document.createElement('button')
    slot.dataset.strikes=n
    slot.textContent=n
    slot.setAttribute('aria-label','Set dial to '+n+(n===1?' strike':' strikes'))
    slot.onclick=e=>{
      if(n!==current().state.strikes)promptMove('Try again. '+instructions())
      else settlePiece([],true,!e.detail)
    }
    $('dial').append(slot)
  }
  $('vpTrack').onclick=e=>{
    const target=e.target.closest('button')
    if(!target||target.disabled)return
    if(target.dataset.seat)selectCoin(target.dataset.seat,!e.detail)
    if(target.dataset.vp!==undefined)dropCoin(+target.dataset.vp,!e.detail)
  }
}

let lift
function cancelLift(){
  lift?.copy?.remove()
  lift=null
}
function bindLift(){
  const rim=$('vpTrack')
  let dragged=false
  rim.onpointerdown=e=>{
    dragged=false
    const coin=e.target.closest('.scoreCoin.waiting')
    if(!coin||!e.isPrimary||e.button!==0||pieces.held)return
    coin.setPointerCapture(e.pointerId)
    lift={coin,x:e.clientX,y:e.clientY,id:e.pointerId}
  }
  rim.onpointermove=e=>{
    if(lift?.id!==e.pointerId)return
    const {coin,x,y}=lift
    if(!lift.copy){
      if(Math.hypot(x-e.clientX,y-e.clientY)<5)return
      selectCoin(coin.dataset.seat,false)
      const copy=coin.cloneNode(true)
      copy.removeAttribute('id')
      copy.removeAttribute('data-seat')
      copy.setAttribute('aria-hidden','true')
      copy.classList.remove('waiting')
      copy.classList.add('lifted')
      copy.disabled=true
      copy.style.setProperty('--coin',measure(coin).width+'px')
      document.body.append(copy)
      lift.copy=copy
    }
    lift.copy.style.left=e.clientX+'px'
    lift.copy.style.top=e.clientY+'px'
  }
  rim.onpointerup=e=>{
    if(lift?.id!==e.pointerId)return
    if(lift.copy){
      const hit=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-vp]')
      if(hit)dropCoin(+hit.dataset.vp,false)
      dragged=true
    }
    cancelLift()
  }
  rim.onpointercancel=cancelLift
  rim.addEventListener('click',e=>{
    if(dragged&&e.detail)e.stopImmediatePropagation()
  },true)
}
