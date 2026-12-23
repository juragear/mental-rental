// These read-outs are reconstructed from the ledger, separate from the players' chat.
function scoreSpeech(i){
  const tally=steps[i].upkeep
  if(!tally)return ''
  const selected=i===pos?' selected':''
  const lines=tally.scores.map(s=>'<button data-go="'+i+'" class="entry scoreRead '+s.player+selected+
    '" title="Read aloud from the recorded card rewards">'+pawn(s.player)+
    '<span><span class="row"><b>'+playerName(s.player)+'</b><small>Score readout</small></span>'+
    esc(s.spoken)+'<strong>'+esc(s.equation)+'</strong></span></button>')
  if(tally.moves.dial)lines.push('<button data-go="'+i+'" class="dialRead">'+
    'Strike dial &nbsp; '+previous(i).strikes+' → '+steps[i].state.strikes+'</button>')
  return lines.join('')
}
const handleNames={cards:'card moves',money:'cash payments',arrivals:'visits',returns:'meeple returns',
  markers:'score moves',dial:'dial turns',bids:'written bids'}
function workList(moves){
  return Object.entries(moves).filter(([,v])=>v)
    .map(([k,v])=>'<span>'+handleNames[k]+' <b>'+v+'</b></span>').join('')
}
function scoreMath(i){
  const tally=steps[i].upkeep
  if(!tally)return ''
  const actions=workList(tally.moves)
  if(!actions)return ''
  const lines=tally.scores.map(s=>{
    const terms=s.awards.map(a=>esc(a.source)+' → '+esc(a.name)+' ('+a.role+') &nbsp; <b>+'+a.vp+'</b>').join('<br>')
    return '<p><b>'+seatLabel(s.player)+' &nbsp; '+esc(s.equation)+'</b><br>'+terms+'</p>'
  })
  const work=tally.math.length?'<p>'+tally.math.map(esc).join('<br>')+'</p>':''
  const cash=tally.cash.length?'<p>'+tally.cash.map(esc).join('<br>')+'</p>':''
  return '<section class="mathSlip"><div class="tiny">At the table · this step</div>'+lines.join('')+work+cash+
    '<div class="handling">'+actions+'</div></section>'
}
function tableSummary(i){
  if(!tracked||!steps[i].upkeep)return ''
  const counts=Object.fromEntries(Object.keys(handleNames).map(k=>[k,0]))
  for(const f of steps.slice(0,i+1))for(const [k,n] of Object.entries(f.upkeep.moves))counts[k]+=n
  return '<section class="mathSlip"><div class="tiny">Physical upkeep to this step</div>'+
    '<div class="handling">'+workList(counts)+'</div><p>One payment counts once, however many notes change hands. '+
    'Each visitor moves out and back. A shared payout moves both players’ score markers.</p></section>'
}
const localSpeech='speechSynthesis' in window && 'SpeechSynthesisUtterance' in window
let readingUntil=0
function localVoices(){
  return localSpeech?speechSynthesis.getVoices().filter(v=>v.localService&&/^en[-_]/i.test(v.lang)):[]
}
function haltReading(){
  if(localSpeech&&readingUntil)speechSynthesis.cancel()
  readingUntil=0
}
function speakScore(i){
  haltReading()
  if($('voice').getAttribute('aria-pressed')!=='true')return
  const voices=localVoices(),lines=steps[i].upkeep?.scores||[]
  if(!voices.length||!lines.length)return
  readingUntil=Date.now()+18000
  for(const s of lines){
    const u=new SpeechSynthesisUtterance((data.names[s.player]||s.player)+'. '+s.spoken)
    u.voice=voices[seats.indexOf(s.player)%voices.length]
    u.rate=1.07
    if(s===lines.at(-1))u.onend=()=>{if(pos===i)readingUntil=0}
    u.onerror=()=>{if(pos===i)readingUntil=0}
    speechSynthesis.speak(u)
  }
}
function voiceState(){
  const btn=$('voice'),available=localVoices().length>0
  btn.disabled=!available
  btn.title=available?'Read the score arithmetic aloud with an on-device voice':'No local English voice found. Read the sums in House chat.'
  btn.setAttribute('aria-label',btn.title)
}
if(tracked){
  voiceState()
  if(localSpeech)speechSynthesis.addEventListener('voiceschanged',voiceState)
  $('voice').onclick=()=>{
    const btn=$('voice'),on=btn.getAttribute('aria-pressed')!=='true'
    btn.setAttribute('aria-pressed',String(on))
    if(on)speakScore(pos)
    else haltReading()
  }
}
