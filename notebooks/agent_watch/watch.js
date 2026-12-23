const editionLabel=weeklyEdition?.label||{'company-1':'Company','links-1':'Links','links-2':'Links 2','visit-1':'Visit','tradein-1':'Trade-in','variety-1':'Variety','adaptive-1':'Adaptive','pairs-1':'Pairs 1','bonus-1':'Bonus 1','icon-1':'Icon 1','social7-1':'Social 7'}[data.edition]||'Company'
const victoryRule=weekly
  ?'Check everyone’s score after each completed turn. At '+victoryPoints+' VP or more, the highest scorer wins immediately, before rent. A guest can win on another player’s turn. Otherwise, the highest score wins after the house pays rent in week 10.'
  :'After paid rent, reach '+victoryPoints+' VP or finish month 12.'
const supportRule='Resolve the full effect of the first pair. Each later pair pays only the highlighted support value on its bedroom card. Draw 1 gives no card when the deck is empty.'
const firstRule=data.edition==='initiative-1'
  ?'<p>The largest payment collected starts both circuits next week, even after a strike. Break ties clockwise starting just after the current starter. An all-zero tie passes the lead one seat.</p>':''
const handRule=ownTurnLimit
  ?'At the end of your own turn, after all effects, discard down to seven. You may go over seven between turns and when buying. Events and furnishings both count.'
  :'After each turn or trade, anyone holding more than five cards chooses which to discard until five remain. Events and furnishings both count.'
const pairRule='On a visit, make up to three pairs after installing any furniture. Match a symbol in the room you visit to a bedroom effect. Each card can serve only once, as a source or an effect. '+
  (iconEdition?supportRule:data.edition==='bonus-1'?'Resolve the first printed effect. Each extra pair earns 1 VP in place of its printed effect.':'Resolve each printed effect in the order you choose.')+
  ' An event requires company and takes the whole visit.'
const canVisit=variety||['visit-1','tradein-1'].includes(data.edition)
const tradeIn=variety||data.edition==='tradein-1'
const kindLabel=data.version==='rival-bots-1'?'Rivals':'Bots'
if(data.bots||canVisit)document.title='Mental Rental · '+editionLabel+' · '+(data.bots?kindLabel:'Agents')
const finished=()=>steps.at(-1).state.status!=='running'
const pct=i=>100*i/Math.max(1,steps.length-1)+'%'
const urlFor=i=>'#step='+i
let cutoff=0
function controls(){
  $('play').innerHTML=icon(playing?'pause':'play')
  $('play').setAttribute('aria-label',playing?'Pause':'Play')
  $('play').title=playing?'Pause (Space)':'Play (Space)'
  $('back').disabled=!pos
  $('next').disabled=pos>=steps.length-1||needsHandling()
  $('seek').value=pos
  $('seek').style.setProperty('--pct',pct(pos))
  $('seek').setAttribute('aria-valuetext',tag(current())+' '+heading(current()))
  $('step').innerHTML='<b>'+pos+'</b> / '+(steps.length-1)
  const source=data.bots?kindLabel:finished()?'Agent replay':watching?'Live agents':'Recording'
  $('source').textContent=data.bots||canVisit?editionLabel+' · '+source:source
  if(data.briefs)$('source').innerHTML='<button data-info="people">'+(pairEdition?editionLabel+' · ':'')+'Meet the housemates ↗</button>'
  $('source').classList.toggle('online',!finished()&&watching)
  $('follow').hidden=!watching||finished()
  $('follow').textContent=follow?'Following':'Go live'
  $$('#months button').forEach(b=>b.classList.toggle('active',Number(b.dataset.month)===current().month))
}
function timeline(){
  $('seek').max=steps.length-1
  const months=[],marks=[]
  steps.forEach((f,i)=>{
    if(i===0||steps[i-1].month!==f.month){
      const hint='Go to '+periodName.toLowerCase()+' '+f.month
      months.push('<button data-go="'+i+'" data-month="'+f.month+'" style="left:'+pct(i)+'" title="'+hint+'">'+periodTag(f)+'</button>')
    }
    if(f.kind==='rent')marks.push('<i style="left:'+pct(i)+'" class="'+(f.receipt.short?'miss':'')+'"></i>')
  })
  $('months').innerHTML=months.join('')
  $('markers').innerHTML=marks.join('')
}
function renderAt(i,animate=false){
  clearMotion()
  const src=animate&&i>0?capture():{}
  pos=Math.max(0,Math.min(i,steps.length-1))
  if(tracked)prepareTrack(animate)
  paintTable()
  if(tracked)showTrack(animate)
  currentAction()
  feed()
  controls()
  if(animate)animateStep(src)
  if(tracked&&animate&&pos)speakScore(pos)
  else if(tracked)haltReading()
  if(location.hash!==urlFor(pos))history.replaceState(null,'',urlFor(pos))
}
function stop(){
  playing=false
  follow=false
  clearInterval(timer)
  controls()
}
function seek(i,animate=false){
  if(needsHandling()&&(i===pos||animate&&i===pos+1))return
  stop()
  if($('sheet').open)$('sheet').close()
  renderAt(i,animate&&i===pos+1)
}
function tick(){
  if(!playing||needsHandling()||Date.now()<Math.max(cutoff,motionEnd,readingUntil))return
  if(pos===steps.length-1){
    if(!follow||finished())stop()
    return
  }
  renderAt(pos+1,true)
  cutoff=Date.now()+((current().kind==='rent'?5000:3700)/Number($('speed').value))
}
function play(){
  if(playing){stop();return}
  if(pos===steps.length-1&&!needsHandling()){
    if(watching&&!finished())follow=true
    else renderAt(0,true)
  }
  playing=true
  cutoff=motionEnd
  timer=setInterval(tick,70)
  controls()
}
function repeat(){
  stop()
  const back=pos
  if(!back){renderAt(0,true);return}
  renderAt(back-1)
  renderAt(back,true)
}
function pop(html){
  stop()
  clearMotion()
  $('details').innerHTML=html
  const sheet=$('sheet')
  if(!sheet.open)sheet.showModal()
  sheet.scrollTop=0
}
function list(keys){
  if(variety)return '<div class="grid powers">'+keys.map(powerCard).join('')+'</div>'
  return '<div class="grid">'+keys.map(k=>'<button class="pick" data-card="'+k+'">'+art(k)+title(k)+
    signal(cards[k].supplies||cards[k].needs)+'<small>'+(cards[k].slots?'$'+cards[k].price+' · '+cards[k].slots+' slot'+(cards[k].slots>1?'s':''):'Event')+'</small></button>').join('')+'</div>'
}
function powerCard(k){
  const c=cards[k],slots=c.slots+' slot'+(c.slots>1?'s':'')
  const cost=c.slots?'$'+c.price+' · '+slots:'Event · With company'
  const badge=c.slots?signal(c.supplies):''
  const use=c.alt?signal(c.alt)+' '+condition[c.when]:'Needs '+signal(c.needs)
  const places=c.slots?'<small>'+c.places.map(place).join(' · ')+'</small>':''
  return '<button class="pick '+(c.slots?c.supplies:'event')+'" data-card="'+k+'">'+
    '<span class="row">'+art(k)+'<span class="name">'+title(k)+'<small>'+cost+'</small></span></span>'+
    '<span class="symbols">'+badge+use+'</span>'+places+supportBadge(c.support)+(!c.alt?'<span>'+esc(c.text)+'</span>':'')+'</button>'
}
let returnHand=''
function hand(p){
  const s=current().state,offers=Object.keys(current().offers).filter(k=>current().offers[k].seller===p)
  returnHand=p
  pop('<h2>'+seatLabel(p)+' · '+s.hands[p].length+' cards in hand</h2>'+(handLimit?'<p>'+handRule+'</p>':'')+'<p>'+tag(current())+' · $'+s.cash[p]+' · '+s.points[p]+' VP</p>'+
    (offers.length?'<p>For sale · '+offers.map(k=>title(k)+' $'+current().offers[k].amount).join(', ')+'</p>':'')+
    list(s.hands[p])+'<h3>Bedroom</h3>'+list(s.rooms[p]))
}
function comboFace(k){
  return '<button class="miniCard" data-card="'+k+'">'+art(k)+'<span>'+title(k)+'</span></button>'
}
function chain(a,b,owner,source,pay,number=0){
  const need=cards[b].needs
  const support=supportOf(pay)
  const rule=support?'':pay?.printed===false?'Skip the printed effect.':variety?esc(cards[b].text):cards[b].recipe||'Activate '+title(b)
  const alt=variety&&need!==cards[a].supplies?' · '+condition[cards[a].when]:''
  const label=(number?'Pair '+number+' · ':'')+(owner===source?place(owner):place(source)+' · '+owner)+alt
  const result=pairEdition&&pay?pairOutcome(pay):gain(pay)
  const payout=support?supportBadge(supportPaid(pay)||support)+(gain(pay)?'':'<b>No payout</b>'):'<b>'+result+'</b><span>'+rule+'</span>'
  const note=number&&pay.note?'<small>'+esc(pay.note)+'</small>':''
  return '<div class="chain">'+comboFace(a)+signal(need,true)+comboFace(b)+
    '<div><small>'+label+'</small>'+payout+(!pay?supportBadge(cards[b].support):'')+note+'</div></div>'
}
function visitDetails(v,p,room){
  const pairs=activations(v)
  const summary=v?.pairs?.length?'<h3>'+pairs.length+' pairs · '+p+' '+pairOutcome(v)+'</h3>'+
    (v.bonus?'<p>Includes '+v.bonus+' bonus VP.</p>':''):''
  return summary+pairs.map((a,i)=>chain(a.item,a.effect,p,a.room||room,a,v.pairs?.length?i+1:0)).join('')
}
function boardLinks(k){
  const rooms=current().state.rooms,ways=[]
  for(const p of seats){
    for(const b of rooms[p]){
      for(const room of [p,...Object.keys(rooms).filter(r=>!seats.includes(r))]){
        for(const a of rooms[room]){
          if(a===b||(k!==a&&k!==b))continue
          if(variety&&current().state.doors[room]?.length===2)continue
          if(cards[a].supplies!==cards[b].needs&&nextSupply(cards[a],room)!==cards[b].needs)continue
          const pay=room===p?cards[b].private:cards[b]
          if(variety||gain(pay))ways.push(chain(a,b,p,room,variety?null:pay))
        }
      }
    }
  }
  if(!ways.length)return ''
  if(variety)return '<h3>Matching symbols</h3><p>Sources for the next visitor, before any room changes. '+(pairEdition?pairRule:'Only one effect can fire per visit.')+'</p>'+ways.join('')
  return '<h3>Connections on the table</h3><p>Choose one effect per visit. These are printed payouts before company bonuses, available seats and deck limits.</p>'+ways.join('')
}
function inspect(k){
  const c=cards[k],back=$('sheet').open&&returnHand
  const price=tradeIn&&c.places.includes('home')?' base price':' to install'
  const supply=c.slots?'<p>Supplies '+signal(c.supplies)+'</p><p>$'+c.price+price+' · '+c.slots+' slot'+(c.slots===1?'':'s')+'</p><p>'+c.places.map(t=>place(t)).join(' / ')+'</p>':'<p>Play from hand with another visitor, then discard.</p>'
  let html='<div class="detailTop">'+art(k)+'<div><span class="tiny">'+c.kind+' · '+k+'</span><h2>'+title(k)+'</h2>'+supply+'</div></div>'
  if(variety&&c.alt){
    html+='<h3>Alternative supply</h3><p>Use '+signal(c.alt)+' instead '+condition[c.when]+'.</p>'
  }else if(variety){
    html+='<h3>'+(iconEdition&&c.support?'First pair':c.slots?'Bedroom effect':'Event')+'</h3><p>Needs '+signal(c.needs)+' from another piece in the room you visit.</p>'+
      '<p class="powerText">'+esc(c.text)+'</p>'
    if(iconEdition&&c.support)html+='<p>'+supportBadge(c.support)+' · Only this reward applies on later pairs.'+
      (c.support==='Draw 1'?' An empty deck gives no card.':'')+'</p>'
    if(c.places.includes('home')&&c.places.length>1)html+='<p>In a shared room, this piece supplies '+c.supplies+' only.</p>'
  }else if(c.needs){
    html+='<h3>'+(c.recipe||(c.slots?'Bedroom effect':'Event'))+'</h3><p>Needs '+signal(c.needs)+' from a different card in the room you visit.</p>'
    if(c.slots)html+='<p>Private source · <b>'+(gain(c.private)||'No payout')+'</b></p>'
    html+='<p>Shared source · <b>'+gain(c)+'</b></p>'
    if(gain(c.bonus))html+='<p>Extra with company · <b>'+gain(c.bonus)+'</b></p>'
    if(gain(c.partner))html+='<p>Other visitor gets · <b>'+gain(c.partner)+'</b></p>'
  }
  html+=boardLinks(k)
  if(back)html+='<button class="soft" data-hand="'+back+'">← Back to '+back+'’s hand</button>'
  pop(html)
}
function extraBid(r){
  if(!r.cover)return ''
  const title='<h3>Who could have covered the gap?</h3>'
  if(!r.cover.length)return title+'<p>Nobody could cover the full shortfall alone.</p>'
  return title+'<p>Change just one bid by $'+r.short+'. The engine replayed each possibility with everyone else’s bid fixed.</p>'+
    r.cover.map(t=>'<details><summary>'+seatLabel(t.payer)+' bids $'+t.bid+' · '+
      (t.winner?seatLabel(t.winner)+' wins':'Lease continues')+'</summary><p>Cash left · '+
      seats.map(p=>playerName(p)+' $'+t.cash[p]).join(' · ')+'</p></details>').join('')+
    '<p>Ties go to cash left, then occupied bedroom slots, then the earlier seat.</p>'
}
function bill(){
  const r=current().receipt,s=current().state
  const pledged=variety&&r.pledges
  const rows=Object.keys(r.paid).map(p=>{
    const promise=pledged?r.pledges[p]:r.promises[p]
    const broken=pledged&&promise>r.bids[p]
    return '<tr><th>'+p+'</th><td>$'+previous(pos).cash[p]+'</td><td>'+(promise==null?'—':'$'+promise)+'</td>'+
      '<td'+(broken?' class="shortBid"':'')+'>$'+r.bids[p]+'</td><td>$'+r.paid[p]+'</td><td>$'+s.cash[p]+'</td></tr>'
  }).join('')
  pop('<div class="tiny">'+periodName+' '+current().month+' · Rent</div><h2>'+heading(current())+'</h2>'+
    (tracked?scoreMath(pos):'')+
    '<table><tr><th>Order</th><th>Before</th><th>'+(pledged?'Pledge':'Plan')+'</th><th>Bid</th><th>Paid</th><th>Left</th></tr>'+rows+'</table>'+
    '<p>Everyone reveals at once. The landlord collects clockwise from the starter until the $'+r.rent+' bill is covered. Uncollected money stays with its owner.</p>'+
    (s.starter && s.status==='running'?'<p><strong>'+seatLabel(s.starter)+' opens week '+(current().month+1)+'.</strong></p>'+firstRule:'')+
    (pledged?'<p>Pledges are voluntary promises. A dash means no pledge was recorded. Highlighted bids fell below a pledge.</p>':
      data.bots?'<p>The plan includes agreed rent coverage up to what each player could afford.</p>':'<p>The plan is an even split adjusted for cash. Check chat for informal promises.</p>')+
    (current().notes||[]).map(note=>'<p>'+esc(note)+'</p>').join('')+
    extraBid(r)+
    (s.winner?'<h3>'+s.winner+' wins</h3><p>Highest VP, then cash left, occupied bedroom slots and original seat order.</p>':''))
}
function go(i,label=''){
  return '<button class="go" data-go="'+i+'"><i>'+periodTag(steps[i])+' · '+i+'</i>'+(label||heading(steps[i]))+icon('right')+'</button>'
}
const filters={
 'Rent':f=>f.kind==='rent',
 'Combos':f=>activations(f.receipt.visit).some(v=>v.effect.startsWith('F')),
 'Trades':f=>f.kind==='deal',
 'Conflict':f=>f.cut||f.betrayal,
 'Replacements':f=>f.receipt.returns?.length,
 'Events':f=>f.receipt.visit?.effect?.startsWith('O'),
 'Offers':f=>['offer','deal','cancel'].includes(f.kind),
 'With company':f=>f.receipt.visit?.partner,
 'Work':f=>f.receipt.action==='Work'
}
if(!data.bots)delete filters.Conflict
if(data.bots)delete filters.Offers
if(canVisit)filters['Install + visit']=f=>separateVisit(f.receipt)
if(pairEdition)filters['Multiple pairs']=f=>f.receipt.visit?.pairs?.length>1
if(handLimit)filters['Hand limit']=f=>handDrops(f.receipt).length>0
if(variety){
  filters['Three cards']=f=>activations(f.receipt.visit).some(v=>['F32#2','F33#1','F43#1'].includes(v.effect))
  filters['With company']=f=>activations(f.receipt.visit).some(v=>v.guest)
  filters['Between players']=f=>f.kind==='deal'||transfers(f.receipt).some(isDirect)
  filters['Alt. supply']=f=>activations(f.receipt.visit).some(v=>v.symbol&&cards[v.item].supplies!==v.symbol)
  filters['Room removals']=f=>effectCards(f.receipt).some(m=>names[m.src]&&m.dst==='discard')
  filters['Broken pledges']=f=>f.kind==='rent'&&seats.some(p=>f.receipt.bids[p]<f.receipt.pledges?.[p])
}
function iconHighlights(){
  if(data.seed===23130094086296&&steps.length===128)return [
    [16,'A bathroom makeover in the Lounge'],
    [35,'Mina earns $2 from the tools'],
    [44,'Mina puts the tools first and Kit pays to borrow them'],
    [73,'Jules installs the concert tickets'],
    [80,'“You sold me those tickets fifteen seconds ago.”'],
    [82,'Jules bids $2 less than promised'],
    [91,'Frankie chooses $3 from the Workbench'],
    [98,'The Storage rack earns Kit rent money'],
    [106,'Same Neon sign, a point from the Record wall'],
    [117,'Jules sells a bike and takes $4 from the safe'],
    [122,'Jules opens the safe for 3 VP with the table'],
    [125,'Frankie meets a last-minute deadline'],
    [127,'Rent reaches $26']
  ]
  if(data.seed===23130094086297&&steps.length===119)return [
    [21,'Mina trades a hamper for a cabinet'],
    [47,'Kit finishes the bathroom for $6 and a point'],
    [50,'A spare draw from the Propagation jars'],
    [56,'An $8 offer for a $2 Recipe file'],
    [59,'The bike and the tickets earn $6'],
    [67,'Mina trades $3 of income for a point'],
    [78,'Kit earns three points from the DJ decks and file'],
    [84,'Frankie shuts down the decks and takes $3 from the lights'],
    [89,'Same furniture, now the lights lead'],
    [90,'Kit evicts the Barber chair'],
    [105,'The housemates pressure Kit to work'],
    [117,'Frankie gives back the lights'],
    [118,'Kit pays half the rent']
  ]
  return []
}
function pairHighlights(){
  if(weekly)return []
  if(iconEdition)return iconHighlights()
  if(data.seed!==23130094086296)return []
  if(data.edition==='pairs-1'&&steps.length===119)return [
    [32,'Two powers earn Frankie $7'],
    [59,'Kit buys the Neon sign'],
    [64,'Tied for Fun, Kit misses a point'],
    [75,'Frankie hands Jules the Wall tapestry'],
    [82,'The Neon sign now scores'],
    [95,'The fourth consecutive Orchid and Neon visit'],
    [97,'Mina takes the sofa out for 3 VP'],
    [102,'Kit comes up $2 short'],
    [109,'Kit rebuilds the same combo in the Kitchen'],
    [112,'The gift pays off for Jules'],
    [114,'Can the third pair buy a tie?'],
    [117,'Three pairs and a refusal'],
    [118,'Frankie covers the bill']
  ]
  if(data.edition==='bonus-1'&&steps.length===102)return [
    [15,'The stereo adds a point to the dresser'],
    [20,'Frankie takes the stereo out'],
    [36,'Mina jumps the queue for a plant'],
    [53,'Frankie gives away a Pantry for a three-point visit'],
    [65,'Workbench first, timer for the point'],
    [70,'Same two cards, a different lead'],
    [81,'Jules offers Kit a way to break the combo'],
    [83,'Frankie buys the jars first'],
    [85,'Kit pays $4 to take out the sofa anyway'],
    [88,'One strike from eviction'],
    [96,'Kit buys back the plant at twice the price'],
    [98,'Mina takes the last Lounge seat'],
    [100,'An Orchid still works at home'],
    [101,'Frankie pays half the rent']
  ]
  return []
}
function highlights(){
  if(pairEdition)return pairHighlights()
  if(data.edition==='adaptive-1'&&data.seed===23130094086296&&steps.length===148)return [
    [5,'A stereo with a very short warranty'],
    [20,'The Workbench pays cash'],
    [43,'Mina tries the Mirror alone'],
    [46,'How much is a seat in the Laundry worth?'],
    [53,'The Mirror matches Focus and Gear'],
    [75,'Same pair, different bedrooms'],
    [80,'Kit pulls the shelf and the police get called'],
    [85,'Jules finds a new way to power the Orchid'],
    [89,'Frankie swaps the Workbench for a timer'],
    [91,'Mina replaces the Mirror with DJ decks'],
    [104,'Kit buys the Workbench for $1'],
    [129,'The house refuses to work for the leader'],
    [140,'Frankie turns down a second DJ set'],
    [147,'Final bids · see the bill to test the alternatives']
  ]
  if(data.edition==='variety-1'&&data.seed===23130094086296&&steps.length===132)return [
    [7,'Mina finds a buyer for the bathroom cabinet'],
    [20,'Jules and Kit negotiate movie snacks'],
    [31,'The noise complaint · save the stereo for $2?'],
    [37,'Mina stops extending credit'],
    [43,'Kit pulls the plug on the party'],
    [49,'Two housemates skip work for a clean-out'],
    [58,'A coffee maker for cash and rent relief'],
    [69,'How long will the orchid last?'],
    [80,'A $5 promise meets an empty rent envelope'],
    [84,'The price of brunch and a Kitchen seat'],
    [104,'Two leaders, two broken pledges'],
    [123,'One last sale before inspection'],
    [131,'Final bids · see the bill to test the alternatives']
  ]
  if(data.edition==='links-2'&&data.seed===1610761&&steps.length===189)return [
    [47,'P2 haggles for the Monstera'], [51,'Reading lamp → Monstera · $4'],
    [55,'A desk for an oak table'], [59,'Same lamp → Writing desk · 1 VP'],
    [135,'P3 offers P2 a share of House party'], [139,'Movie marathon instead'],
    [160,'P2 makes P3 a promise'], [168,'P2 scores at home instead']
  ]
  if(data.edition==='links-2'&&data.version==='rival-bots-1'&&data.seed===1610597&&steps.length===213)return [
    [31,'A writing desk opens up a garage sale'], [61,'The party that never happened'],
    [101,'P4 scores in the kitchen'], [102,'P4 puts a coffee maker up for sale'],
    [107,'P1 pulls out the meal prep station'], [147,'P2 cuts off Fresh again'],
    [167,'P4 gets rid of the coffee maker']
  ]
  if(data.edition!=='company-1'||data.seed!==13449894671486||steps.length!==104)return []
  return [
 [4,'The kitchen seat goes to P3'],
 [32,'House Party pays two players'],
 [40,'Monstera goes on sale for $2'],
 [48,'The kitchen partnership'],
 [69,'The first shortfall'],
 [74,'P4 takes out the mirror'],
 [77,'One lamp changes the rent'],
 [91,'The house agrees to skip rent'],
 [100,'The last dollar · watch the bids']
]
}
const moments=highlights(),featured=moments.length>0
function jump(filter=featured?'Highlights':'Rent'){
  const keys=Object.keys(filters)
  if(featured)keys.unshift('Highlights')
  const choices=keys.map(label=>'<button class="'+(label===filter?'active':'')+'" data-filter="'+label+'">'+label+'</button>').join('')
  const lines=filter==='Highlights'?moments.map(([i,label])=>go(i,label)).join(''):steps.map((f,i)=>{
    if(!filters[filter](f))return ''
    const r=f.receipt
    if(filter==='Hand limit')return go(i,dropLabel(r))
    if(['Combos','Three cards','Multiple pairs'].includes(filter))return go(i,f.actor+' · '+supply(r.visit,''))
    if(variety&&['Alt. supply','Between players','Room removals','With company'].includes(filter)&&activations(r.visit).length)return go(i,f.actor+' · '+supply(r.visit,''))
    if(filter==='Broken pledges')return go(i,seats.filter(p=>r.bids[p]<r.pledges[p]).map(p=>seatLabel(p)+' pledged $'+r.pledges[p]+', bid $'+r.bids[p]).join(' · '))
    if(filter==='Conflict'&&f.cut)return go(i,f.actor+' removes the last shared '+f.cut.needs+' · '+f.cut.target)
    if(filter==='Conflict'&&f.betrayal)return go(i,f.actor+' breaks a promise to '+f.betrayal.guest)
    if(f.kind==='offer')return go(i,esc(f.text))
    if(filter==='Events')return go(i,f.actor+' played '+title(r.visit.effect)+' in '+place(r.room))
    if(filter==='Replacements')return go(i,place(installRoom(r))+' · '+r.returns.map(title).join(' + ')+' → '+title(r.card)+' · '+installCost(r))
    if(filter==='Install + visit')return go(i,heading(f)+' · '+installCost(r)+' · Visited '+place(r.room))
    return go(i)
  }).join('')
  pop('<h2>Jump to a moment</h2><div class="pills">'+choices+'</div><p>'+ (lines||'No matching steps yet.')+'</p>')
}
function drawHistory(history,installs){
  const drawn=[]
  const used=new Set(installs.map(f=>f.receipt.card))
  history.forEach((f,i)=>{
    if(f.kind!=='turn')return
    for(const p of seats){
      const added=draws(i,p)
      if(added.length)drawn.push({i,p,added})
    }
  })
  const names=drawn.flatMap(d=>d.added)
  const placed=names.filter(k=>used.has(k)).length
  const links=drawn.map(({i,p,added})=>go(i,p+' · '+added.map(k=>title(k)+(used.has(k)?' ✓':'')).join(' + '))).join('')
  return '<details><summary>'+placed+' of '+names.length+' drawn cards installed</summary><p>Each row jumps to a draw. A check means the card reached the board by step '+pos+'. Opening hands are excluded. Recent draws have had fewer chances.</p>'+links+'</details>'
}
function comboRuns(history){
  if(!pairEdition)return ''
  const latest={},runs=[]
  history.forEach((f,i)=>{
    const keys=activations(f.receipt.visit).map(a=>a.effect).filter(k=>k.startsWith('F')).sort()
    if(!keys.length)return
    const p=f.actor,key=keys.join(' ')
    if(latest[p]?.key!==key){
      latest[p]={p,key,keys,steps:[]}
      runs.push(latest[p])
    }
    latest[p].steps.push(i)
  })
  const combos=runs.filter(r=>r.keys.length>1)
  if(!combos.length)return ''
  const again=combos.filter(r=>r.steps.length>1)
  const count=combos.reduce((n,r)=>n+r.steps.length,0)
  const resuming=combos.filter(r=>r===latest[r.p]).length
  const repeats=count-combos.length
  const rows=again.map(r=>{
    const label=playerName(r.p)+' · '+r.keys.map(title).join(' + ')
    return '<details><summary>'+label+' × '+r.steps.length+'</summary>'+
      r.steps.map(i=>go(i,place(steps[i].receipt.room)+' · '+supply(steps[i].receipt.visit,''))).join('')+'</details>'
  }).join('')
  return '<h3>Repeated combos</h3><p>'+repeats+' repeats in '+(count-resuming)+
    ' follow-up activations after a multi-pair visit. Compare the same player’s next bedroom cards, in any order. Skip events and turns without a match.</p>'+rows
}
function activity(){
  const history=steps.slice(0,pos+1),pick=fn=>history.filter(fn)
  const installs=pick(f=>f.receipt.action==='Play'),removals=installs.flatMap(f=>f.receipt.returns)
  const trades=pick(f=>f.kind==='deal'),events=pick(filters.Events)
  const drawn=history[0].state.left-current().state.left
  const extras=history.flatMap(f=>effectCards(f.receipt)).filter(m=>m.src!=='deck').length
  const stats=seats.map(p=>{
    const uses=pick(f=>f.actor===p).flatMap(f=>activations(f.receipt.visit).map(a=>a.effect))
    const most=[...new Set(uses)].map(k=>[title(k),uses.filter(x=>x===k).length]).sort((a,b)=>b[1]-a[1])[0]
    const work=pick(f=>f.actor===p&&filters.Work(f)).length
    return '<tr><th>'+p+'</th><td>'+current().state.hands[p].length+'</td><td>'+work+'</td><td>'+(most?most[0]+' × '+most[1]:'—')+'</td></tr>'
  }).join('')
  const trimmed=history.flatMap(f=>handDrops(f.receipt))
  const all=drawn+installs.length+removals.length+trades.reduce((n,f)=>n+1+Number(!!f.receipt.swap),0)+events.length+extras+trimmed.length
  const links=history.map((f,i)=>{
    const r=f.receipt,t=r.returns||[]
    const arrivals=f.kind==='turn'?effectCards(r).filter(m=>m.src!=='deck').length+previous(i).left-f.state.left:
      f.kind==='deal'?1+Number(!!r.swap):0
    const moves=arrivals+t.length+Number(!!r.card)+Number(!!filters.Events(f))+handDrops(r).length
    return moves>=2?go(i,heading(f)+' · '+moves+' cards'):''
  }).join('')
  pop('<div class="tiny">Setup through step '+pos+'</div><h2>Table movement</h2>'+tableSummary(pos)+
    (handLimit?'<p><b>'+trimmed.length+' hand-limit discards</b> across '+pick(filters['Hand limit']).length+' steps, including '+trimmed.filter(([,k])=>!cards[k].slots).length+' Events. Included in card moves.</p>':'')+
    '<p><b>'+all+' card moves</b> since the deal. '+drawn+' draws, '+installs.length+' installs, '+removals.length+' replacements removed, '+events.length+' events discarded and '+trades.length+' trades.'+(extras?' Effects moved another '+extras+' cards.':'')+'</p>'+
    '<p>'+pick(filters.Work).length+' work shifts · '+(data.bots?'':pick(f=>f.kind==='offer').length+' listed offers · ')+pick(f=>f.kind==='rent').length+' rent reveals</p>'+
    '<table><tr><th>Seat</th><th>Hand</th><th>Work</th><th>Most used card</th></tr>'+stats+'</table>'+
    comboRuns(history)+drawHistory(history,installs)+
    '<h3>Steps moving multiple cards</h3><p>Choose a step, then press the circular arrow to replay it. Each card changing location counts once. Activating a card in place costs no movement.</p>'+(links||'None yet.'))
}
function housemates(){
  const bills=steps.slice(0,pos+1).filter(f=>f.kind==='rent').map(f=>f.receipt)
  const who=seats.map(p=>{
    const made=bills.filter(r=>r.pledges?.[p]!=null)
    const kept=made.filter(r=>r.bids[p]>=r.pledges[p]).length
    const paid=bills.reduce((sum,b)=>sum+b.paid[p],0)
    const note=made.length?' · '+kept+' of '+made.length+' bids met their pledge':''
    return '<h3>'+seatLabel(p)+'</h3><p>'+esc(data.briefs[p].split('. ').slice(1).join('. '))+'</p>'+
      '<b>$'+paid+' paid'+note+'</b>'
  }).join('')
  pop('<div class="tiny">Agent briefs · through step '+pos+'</div><h2>Meet the housemates</h2>'+
    '<p>'+playerCount+' agents played for the same prize. Each got a private brief, their own hand and the public history. Scrub ahead to see how their bids line up with their promises.</p>'+who)
}
function info(key){
  returnHand=''
  if(key==='people'&&data.briefs)housemates()
  if(key==='bill')bill()
  if(key==='step')stepDetails()
  if(key==='discard')pop('<h2>Discard pile</h2>'+list([...current().state.discard].reverse()))
  if(key==='deck')pop('<h2>Furnishing deck</h2><p>'+current().state.left+' remaining · Draw order stays hidden.</p><h3>Listed cards</h3>'+(Object.keys(current().offers).length?list(Object.keys(current().offers)):'<p>No open offers.</p>')+
    (variety?'<h3>All 75 designs</h3><p>Includes hands, installed pieces, discarded cards and undealt events.</p>'+list(Object.keys(cards).sort()):''))
}
function help(){
  const source=data.bots?'Four simulation bots played this game. Chat is generated from their logged decisions.':playerCount+' agents negotiated in table chat.'
  pop('<h2>Watch the housemates</h2><p>'+source+' You can inspect every hand. Each player saw only their own hand and the public table.</p>'+
    (data.briefs?'<button class="soft" data-info="people">Meet the housemates</button>':'')+
    (tracked?trackGuide:'')+
    (tracked?'<h3>Score readouts</h3><p>Readouts reconstruct each scoring player’s arithmetic from the recorded card rewards. House chat preserves the agents’ own messages. Use the speaker for local English audio if available. Open a move for its payments and piece counts.</p>':'')+
    '<h3>Follow a move</h3><p>Press Space to play or pause. Use ← and → to step. Choose a '+periodName.toLowerCase()+', drag the timeline or select any chat message. Press R to repeat a move, Home to restart and End to see the latest step. Orange diamonds mark missed rent.</p>'+
    '<p>Click the current move for a list of transfers. Click a furnishing to see what it supplies and what it needs. Highlighted pieces took part in this move. A second visitor can activate a company bonus or an event. Meeples return after everyone takes one turn.</p>'+
    (canVisit?'<p>When you install in your bedroom, you can visit a shared room on the same turn. The furnishing stays in your bedroom. Your meeple goes to the room you visit.</p>':'')+
    (handLimit?'<h3>Hand limit · '+handLimit+'</h3><p>'+handRule+' Use Jump to → Hand limit to see each discard.</p>':'')+
    (pairEdition?'<h3>'+editionLabel+'</h3><p>'+pairRule+'</p><p>Cards with the same number form one pair. Find these turns under Jump to → Multiple pairs.</p>':'')+
    (iconEdition?'<p>'+supportBadge('$3')+' means this bedroom card earns $3 when used second or third. The first pair uses its full text. At home you can make only one pair.</p>':'')+
    (tradeIn?'<p>Bedroom replacements cost the difference in price, down to $0. Replaced bedroom cards return to your hand. Shared replacements cost full price and old shared cards go to the discard pile.</p>':'')+
    (variety?'<p>A shared appliance can supply an alternative symbol shown at its left. A faded badge is unavailable to the next visitor. A gold ring marks the symbol just used. Select the deck for the full catalogue.</p>':'')+
    firstRule+'<h3>Read the outcome</h3><p>Work earns $8. Rent is $20 plus $3 per full shared room. Three strikes or a short final bill ends the lease. '+victoryRule+' Cash breaks tied scores, followed by occupied bedroom slots and original order.</p>'+
    '<p>Bedroom tiles show the required symbol on the left with a dotted edge and the supply on the right. Hover or focus a bedroom tile to highlight matching sources. Click it to see the connections.</p>'+
    '<p>'+editionLabel+' · '+data.version+(data.seed!=null?' · Seed '+data.seed:'')+'</p>')
}
function bind(){
  if(tracked)bindTrack()
  for(const id of ['start','back','next'])$(id).innerHTML=icon(id)
  $('chatTab').innerHTML=icon('chat')+' House chat'
  $('movesTab').innerHTML=icon('moves')+' Moves'
  $('analysis').innerHTML=icon('activity')+'Movement'
  $('jump').innerHTML=icon('skip')+'Jump to'
  $('start').onclick=()=>{stop();renderAt(0,true)}
  $('back').onclick=()=>seek(pos-1)
  $('next').onclick=()=>seek(pos+1,true)
  $('play').onclick=play
  $('follow').onclick=()=>{stop();follow=true;renderAt(steps.length-1)}
  $('seek').oninput=e=>seek(+e.target.value)
  $('speed').onchange=()=>{cutoff=Date.now()+1400/Number($('speed').value)}
  $('jump').onclick=()=>jump()
  $('analysis').onclick=activity
  $('help').onclick=help
  $('close').onclick=()=>$('sheet').close()
  $('sheet').onclose=()=>{returnHand=''}
  $('chatTab').onclick=()=>{tab='chat';feed()}
  $('movesTab').onclick=()=>{tab='moves';feed()}
  $('bottom').onclick=()=>{$('feed').scrollTop=$('feed').scrollHeight}
  $('feed').onscroll=()=>{const e=$('feed');$('bottom').hidden=e.scrollHeight-e.scrollTop-e.clientHeight<75}
  document.addEventListener('click',e=>{
    const d=e.target.closest('button')?.dataset
    if(!d)return
    if(d.go!==undefined)seek(+d.go)
    if(d.hand)hand(d.hand)
    if(d.card)inspect(d.card)
    if(d.filter)jump(d.filter)
    if(d.info)info(d.info)
    if(d.repeat!==undefined)repeat()
  })
  document.addEventListener('keydown',e=>{
    if($('sheet').open||e.target.tagName==='SELECT'||e.metaKey||e.ctrlKey||e.altKey)return
    if(tracked&&trackKey(e))return
    const actions={' ':play,ArrowLeft:()=>seek(pos-1),ArrowRight:()=>seek(pos+1,true),Home:()=>seek(0),End:()=>seek(steps.length-1),r:repeat}
    if(Object.hasOwn(actions,e.key)){e.preventDefault();actions[e.key]()}
  })
}
let checking=false
async function poll(){
  if(checking||finished())return
  checking=true
  try{
    const result=await fetch('/frames',{headers:{'If-None-Match':'"'+steps.length+'"'}})
    if(result.status===304){controls();return}
    if(!result.ok)throw Error()
    const changed=await result.json()
    if(changed.frames.length<steps.length)throw Error()
    steps=changed.frames
    data.seed=changed.seed
    timeline()
    if(follow&&!playing)renderAt(steps.length-1,steps.length===pos+2)
    else controls()
  }catch{$('source').textContent='Reconnecting…'}
  finally{checking=false}
}
bind()
timeline()
const wanted=location.hash.match(/^#(?:step|move)=(\d+)$/)
const walkThrough=tracked&&location.hash.startsWith('#move=')&&wanted
follow=watching&&!finished()&&!wanted
renderAt(wanted?Number(wanted[1]):follow?steps.length-1:0,!wanted&&!follow)
if(walkThrough)repeat()
if(watching&&!finished())setInterval(poll,1150)
window.addEventListener('hashchange',()=>{
  const match=location.hash.match(/^#(step|move)=(\d+)$/)
  if(match)seek(Number(match[2]))
  if(tracked&&match?.[1]==='move')repeat()
})
function stepDetails(){
  const f=current(),r=f.receipt,p=f.actor
  const rows=[]
  if(f.kind==='setup')rows.push('Bank → each player · $8','Each player takes three furnishings and two events. Undealt events stay in the box.')
  if(f.kind==='rent')return bill()
  if(f.kind==='turn'){
    if(r.room)rows.push(p+' meeple → '+place(r.room))
    else rows.push('Work · Bank → '+p+' · $8')
    const target=installRoom(r)
    if(r.card)rows.push(title(r.card)+' · '+p+' hand → '+place(target)+' · '+installCost(r)+' to bank')
    for(const k of r.returns)rows.push(title(k)+' · '+place(target)+' → '+(p===target?p+' hand':'discard'))
    if(variety){
      if(r.drawn)rows.push(title(r.drawn)+' · Deck → '+p+' hand')
      for(const m of transfers(r)){
        const label=m.kind==='card'?title(m.card):'$'+m.amount
        rows.push(label+' · '+endpoint(m.src)+' → '+endpoint(m.dst))
      }
      if(r.visit?.reveals?.length)rows.push('Revealed · '+r.visit.reveals.map(title).join(', '))
    }else for(const q of seats){
      for(const k of draws(pos,q))rows.push(title(k)+' · Deck → '+q+' hand')
    }
    if(filters.Events(f))rows.push(title(r.visit.effect)+' · '+p+' hand → discard')
    if(r.visit?.item&&!r.visit.pairs?.length)rows.push('Activation · '+supply(r.visit,''))
    if((f.turn+1)%seats.length===0)rows.push('Circuit ended · All visiting meeples returned')
  }
  if(f.kind==='deal'){
    rows.push(title(r.item)+' · '+r.seller+' → '+r.buyer)
    if(r.swap)rows.push(title(r.swap)+' · '+r.buyer+' → '+r.seller)
    if(r.amount)rows.push(actionDetail(pos))
  }
  for(const [q,k] of handDrops(r))rows.push('Hand limit · '+esc(title(k))+' · '+q+' hand → discard')
  if(f.cut)rows.push(f.cut.target+' lost the last shared '+f.cut.needs+' for '+f.cut.effect+'.')
  if(f.betrayal)rows.push(f.actor+' could still play '+title(f.betrayal.promised+'#1')+' for '+f.betrayal.guest+' but chose a different move.')
  const changes=seats.map(q=>{
    const a=previous(pos),b=f.state
    const pairs=['hands','cash','points'].map(k=>k==='hands'?[a[k][q].length,b[k][q].length]:[a[k][q],b[k][q]])
    return '<tr><th>'+q+'</th>'+pairs.map(([v,w])=>'<td>'+(v===w?w:'<b>'+v+' → '+w+'</b>')+'</td>').join('')+'</tr>'
  }).join('')
  pop('<div class="tiny">'+tag(f)+' · Step '+pos+'</div><h2>'+heading(f)+'</h2>'+
    (turnWin(f)?'<h3>'+seatLabel(f.state.winner)+' wins with '+f.state.points[f.state.winner]+' VP before rent</h3><p>'+victoryRule+'</p>':'')+
    (tracked?scoreMath(pos):'')+
    visitDetails(r.visit,p,r.room)+
    rows.map(x=>'<p>'+x+'</p>').join('')+
    '<h3>Before and after</h3><table><tr><th>Seat</th><th>Hand</th><th>Cash</th><th>VP</th></tr>'+changes+
    '</table>'+(f.text?'<p><b>'+p+'</b> “'+esc(f.text)+'”</p>':''))
}
