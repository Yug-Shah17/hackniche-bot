const $ = id => document.getElementById(id)
const tabs = [...$('tabs').children]
let state, active = 0, generation = 0, timer
const drafts = new Map()
function el(tag, text, css) {
  const node = document.createElement(tag)
  if (text != null) node.textContent = text
  if (css) node.className = css
  return node
}
function toast(text) {
  clearTimeout(timer)
  $('toast').textContent = text
  timer = setTimeout(() => $('toast').textContent = '', 4200)
}
function clock(row) {
  return el('time',new Date(row.stamp*1000).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'}))
}
function appendSourcedText(p,body) {
  for (const part of body.split(/(https:\/\/[^\s]+)/)) {
    if (!part.startsWith('https://')) p.append(part)
    else {
      const target = new URL(part)
      const text = target.hostname.endsWith('linkedin.com') ? 'LinkedIn' :
        target.hostname==='www.djsce.ac.in' ? 'GDG report · p. '+target.hash.slice(6) :
        target.hostname==='hackniche4-0.devfolio.co' ? (target.pathname==='/schedule'?'Devfolio schedule':'Devfolio') :
        target.pathname==='/team/cocom' ? 'GDG co-committee' : 'Event website'
      p.append(externalLink(text,part))
    }
  }
}
function renderChat() {
  const chat = $('chat')
  chat.replaceChildren()
  for (const m of state.messages) {
    const mine = m.sender === 'You'
    const item = el('div',null,mine?'msg you':'msg')
    if (!mine) item.append(el('b',m.sender === 'HackNiche'?'Hackline':m.sender+' · Organizer'))
    const p = el('p')
    if (m.url) appendSourcedText(p,m.body)
    else p.textContent = m.body
    p.append(clock(m))
    item.append(p)
    if (m.url) {
      const link = el('a',m.label+' ↗')
      link.href = m.url
      link.target = '_blank'
      link.rel = 'noopener'
      item.append(link)
    }
    if (m.label && !m.url) item.append(el('small',m.label,'attribution'))
    if (m.decision) {
      const why = el('details',null,'explanation')
      why.append(el('summary',m.label?'Why this answer?':m.decision.route==='Organizer'?'Why a handoff?':'Why this action?'),explain(m.decision))
      item.append(why)
      if (m.label && m.decision.questionId && m.id === state.messages.at(-1).id) {
        const help=el('button','Ask an organizer','challenge')
        help.onclick=async()=>{
          help.disabled=true
          if(!await request('/escalate',{id:m.id})) help.disabled=false
        }
        item.append(help)
      }
    }
    chat.append(item)
  }
  chat.scrollTop = chat.scrollHeight
}
// Fetch held text only on a deliberate review. Never render links from senders.
async function reviewPage(list, parent=null, before) {
  const load = el('button','Loading…','more')
  load.disabled = true
  list.append(load)
  try {
    const res = await fetch('/review',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({parent,before})})
    if (!res.ok) throw Error()
    const page = await res.json()
    load.remove()
    for (const row of page.items) {
      const card = el(parent?'section':'article',null,'held')
      const head = el('div',null,'line')
      head.append(el('span',(row.reason||'Report update')+(row.copies>1?' · ×'+row.copies:'')),clock(row))
      card.append(head)
      if (parent) card.append(el('p',row.body,'reply'))
      else {
        const text = el('details')
        text.append(el('summary','Show message · '+row.channel+' #'+row.id),el('p',row.body))
        const restore = el('button','Restore to Open','claim')
        restore.onclick = async()=>{
          restore.disabled=true
          if (await request('/restore',{id:row.id,owner:$('person').value})) {
            active=0
            renderInbox()
            toast('Question restored to Open')
          } else restore.disabled=false
        }
        card.append(text,restore)
      }
      list.append(card)
    }
    if (page.more) {
      const more = el('button','Show older messages','more')
      more.onclick=()=>{
        more.remove()
        reviewPage(list,parent,page.items.at(-1).id)
      }
      list.append(more)
    }
  } catch {
    load.disabled=false
    load.textContent='Couldn’t load messages. Retry'
    load.onclick=()=>{load.remove();reviewPage(list,parent,before)}
  }
}

$('cancelApproval').onclick=()=>$('approval').close()
function renderInbox() {
  const owner = $('person').value
  const open = state.tickets.filter(t=>!t.reply)
  const groups = [open,open.filter(t=>t.owner===owner),state.tickets.filter(t=>t.reply)]
  tabs.forEach((tab,i)=>{
    tab.setAttribute('aria-pressed',i===active)
    tab.querySelector('b').textContent = i===3?state.filtered:groups[i].length
  })
  $('jump').textContent = 'Inbox ('+open.length+') ↓'
  document.title = (open.length?'('+open.length+') ':'')+document.querySelector('h1').textContent+' · Hackline'
  const list = $('tickets')
  const focused = document.activeElement.id
  list.replaceChildren()
  if (active===3) {
    list.append(el('p',state.filtered
      ? 'Held without alerts. Messages may contain abuse or suspicious links. Restore genuine questions to Open.'
      : 'No filtered messages. Suspected spam and excess requests will appear here.','notice'))
    if (state.filtered) {
      const review = el('div')
      list.append(review)
      reviewPage(review)
    }
    return
  }
  for (const t of groups[active]) {
    const card = el('article')
    const head = el('div',null,'line')
    head.append(el('span',t.channel+' · #'+t.id),clock(t))
    const line = el('div',null,'line')
    line.append(el('span',t.owner?(t.reply?'Answered by ':'Claimed by ')+t.owner:'Unclaimed',t.owner?'badge assigned':'badge'))
    card.append(head)
    if (t.priority) {
      card.classList.add('priority')
      card.append(el('span','Safety report','flag'))
    }
    if (t.copies>1) card.append(el('small','Received '+t.copies+' times','copies'))
    card.append(el('p',t.body))
    if (t.updates) {
      const extra = el('details',null,'updates')
      extra.append(el('summary','Report updates ('+t.updates+')'))
      extra.ontoggle=()=>{
        if (extra.open && extra.childElementCount===1) reviewPage(extra,t.id)
      }
      card.append(extra)
    }
    card.append(line)
    if (!t.owner) {
      const claim = el('button','Claim question','claim')
      claim.onclick = async()=>{
        if(await request('/claim',{id:t.id,owner})) $('draft'+t.id)?.focus()
      }
      const filter = el('button','Filter','filter')
      filter.title='Move this question to Filtered'
      filter.onclick=async()=>{
        if (await request('/filter',{id:t.id,owner})) toast('Moved to Filtered · You can restore it there')
      }
      line.append(filter,claim)
    } else if (t.reply) {
      card.append(el('p',t.reply,'reply'))
      if (t.approved) card.append(el('p','Active FAQ · '+t.candidate+'\n'+t.approved,'publicCopy'))
      if (t.candidate && t.owner===owner) {
        const action=el('button',t.approved?'Withdraw FAQ':'Create sample FAQ','faqAction')
        action.onclick=async()=>{
          if(t.approved) {
            if(await request('/withdraw',{id:t.id,owner})) toast('FAQ withdrawn for future questions')
            return
          }
          $('approvalTopic').textContent=t.candidate+' · Ticket #'+t.id
          $('publicAnswer').value=''
          $('approvalError').textContent=''
          $('approvalForm').onsubmit=async event=>{
            event.preventDefault()
            const submit=event.submitter
            submit.disabled=true
            const ok=await request('/approve',{id:t.id,owner,body:$('publicAnswer').value})
            submit.disabled=false
            if(ok) {
              $('approval').close()
              toast('FAQ approved for future questions')
            } else $('approvalError').textContent='Check for personal details, links or an existing active answer for this topic.'
          }
          $('approval').showModal()
          $('publicAnswer').focus()
        }
        card.append(action)
      }
    } else if (t.owner === owner) {
      const key = 'draft'+t.id
      const form = el('form'), input = el('input')
      input.placeholder = 'Reply as '+owner+'…'
      input.setAttribute('aria-label','Reply to question '+t.id)
      input.id = key
      input.required = true
      input.maxLength = 1000
      input.value = drafts.get(key)||''
      input.oninput = ()=>drafts.set(key,input.value)
      form.onsubmit = async e=>{
        e.preventDefault()
        if(await request('/reply',{id:t.id,owner,body:input.value})) {
          drafts.delete(key)
          toast(t.channel==='WhatsApp'?'Reply queued locally':'Reply delivered to participant chat')
        }
      }
      form.append(input,el('button',t.channel==='WhatsApp'?'Queue':'Reply'))
      card.append(form)
    }
    list.append(card)
  }
  if (focused.startsWith('draft')) $(focused)?.focus()
  if (!groups[active].length) list.append(el('p',[
    'All caught up. Questions the bot can’t verify will appear here.',
    'Claim an open question to reply as '+owner+'.',
    'Answered questions will appear here.'
  ][active],'hint'))
  else if(active===0) list.append(el('p','Claim a question here to try an organizer reply. In Telegram, the first valid reply wins.','hint'))
}
async function request(path='/state',data) {
  const seq = ++generation
  try {
    const res = await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
    const next = await res.json()
    if (!res.ok) throw Error(next.error||'Request failed')
    if (seq < generation) return true
    const old = state
    state = next
    $('engine').textContent = (state.semantic?'MiniLM running on device':'Rules only · Model offline')+' · No live messages'
    if (!old) {
      $('question').disabled = false
      if (state.publicDemo) document.querySelector('a[href="/ops"]')?.remove()
      const edition = state.preview ? 'HackNiche 5.0' : 'HackNiche 4.0'
      document.querySelector('h1').textContent = edition
      $('question').placeholder = 'Ask about '+edition+'…'
      $('editionNote').textContent = state.preview
        ? 'Sources: HackNiche 4.0 · 5.0 details unconfirmed'
        : '25–26 March 2026 · Historical archive'
      if (state.preview) {
        $('sourceTitle').textContent = 'Sources for the 5.0 preview'
        $('evidenceNote').textContent = 'All dates, teams, rules, prizes, sponsors and contacts are examples from HackNiche 4.0 or the GDG directory. No 5.0 details or registration link have been verified here.'
        $('comparisonNote').textContent = 'Compare the 4.0 rules with the 5.0 preview. Both use archived examples. Nothing enters the inbox.'
      }
      $('person').replaceChildren(...state.people.map(name=>new Option(name,name)))
      for (const topic of [...state.topics,'Sponsors','Rounds','Winners','Rewards','Organizers']) {
        const chip = el('button',topic)
        chip.onclick = ()=>request('/ask',{body:topic})
        $('topics').append(chip)
      }
    } else {
      const seen = new Set(old.tickets.map(t=>t.id))
      const fresh = next.tickets.find(t=>!t.reply && !seen.has(t.id))
      if (fresh && path!=='/restore') {
        toast(fresh.priority?'Safety report · Shared with 5 organizers':'New question · Shared with 5 organizers')
        if (active!==3 && !document.activeElement.id.startsWith('draft')) active=0
      }
    }
    if(old?.messages.at(-1)?.id!==state.messages.at(-1)?.id) renderChat()
    if(JSON.stringify(old?.tickets)!==JSON.stringify(state.tickets) || path==='/restore') renderInbox()
    else if(old.filtered!==state.filtered) {
      tabs[3].querySelector('b').textContent = state.filtered
      if (active===3 && !$('tickets').querySelector('details[open]')) renderInbox()
    }
    return true
  } catch (err) {
    toast(err.message==='Failed to fetch'?'Connection lost. Try again shortly.':err.message)
    return false
  }
}
$('ask').onsubmit = async e=>{
  e.preventDefault()
  const input = $('question'), body = input.value
  if (!body.trim()||input.readOnly) return
  input.readOnly = true
  if (await request('/ask',{body})) input.value = ''
  input.readOnly = false
  input.focus()
}
tabs.forEach((tab,i)=>tab.onclick=()=>{active=i;if(state)renderInbox()})
$('person').onchange = renderInbox
$('sources').onclick = ()=>$('archive').showModal()
$('close').onclick = ()=>$('archive').close()
let refreshTimer
async function poll() {
  clearTimeout(refreshTimer)
  if (document.hidden && state?.publicDemo) return
  const ok = await request()
  if (!ok || !state?.publicDemo) refreshTimer = setTimeout(poll,ok ? 1500 : 5000)
}
document.addEventListener('visibilitychange',()=>{
  if (state?.publicDemo && !document.hidden) poll()
})
poll()

function externalLink(label, url) {
  const link = el('a',label+' ↗')
  link.href = url
  link.target = '_blank'
  link.rel = 'noopener'
  return link
}
let roster
function showResults() {
  const result = $('results')
  result.replaceChildren()
  const q = $('search').value.toLowerCase().trim()
  for (const [key,name,path] of [['leads','Leadership','/team'],['committee','Co-committee','/team/cocom']]) {
    const rows = roster[key].filter(([person,role])=>(person+' '+role).toLowerCase().includes(q))
    if (!rows.length) continue
    result.append(externalLink(name+' · '+rows.length,'https://gdg-djsce.vercel.app'+path))
    for (const [person,role,url] of rows) {
      const row = el('div',null,'line')
      const info = el('div',person)
      info.append(el('small',role))
      row.append(info)
      if (url) row.append(externalLink('LinkedIn',url))
      result.append(row)
    }
  }
  if (!result.childElementCount) result.append(el('p','No public entry found. Try a surname or department.'))
}
$('team').onclick = async()=>{
  try {
    roster ??= await (await fetch('/directory.json')).json()
    $('search').value=''
    showResults()
    $('directory').showModal()
  } catch { toast('Could not load the local directory. Try again.') }
}
$('search').oninput=showResults
$('dismiss').onclick=()=>$('directory').close()


function explain(info) {
  const block = el('div',null,'reason')
  block.append(el('b',info.route),el('p',info.reason))
  if (info.matches) {
    for (const candidate of info.matches) {
      const row = el('div',null,'line')
      const meter = el('meter')
      meter.min = 0
      meter.max = 1
      meter.value = Math.max(0,candidate.score)
      meter.setAttribute('aria-label',candidate.topic+' similarity')
      row.append(el('span',candidate.topic),meter,el('span',candidate.score.toFixed(2)))
      block.append(row)
    }
    block.append(el('small','Cosine similarity measures meaning. It is not a probability.'))
  }
  if (info.contextScore) block.append(el('small','Follow-up similarity '+info.contextScore.toFixed(2)))
  return block
}

let turns = []
const testForm = $('trial')
const probe = $('probe')
function resetLab() {
  turns=[]
  $('comparison').replaceChildren()
  $('history').replaceChildren()
  $('turns').textContent='Up to 6 turns per test'
  $('samples').hidden=false
  probe.placeholder='Try your own wording…'
  probe.value=''
  probe.focus()
}
$('labOpen').onclick=()=>{
  $('lab').showModal()
  probe.focus()
}
$('labClose').onclick=()=>$('lab').close()
$('restart').onclick=resetLab
for (const sample of $('samples').children) {
  sample.onclick=()=>{
    probe.value=sample.textContent
    testForm.requestSubmit()
  }
}
testForm.onsubmit=async event=>{
  event.preventDefault()
  if (testForm.dataset.busy || !probe.value.trim()) return
  if (turns.length===6) {
    $('turns').textContent='Start over to ask another question.'
    return
  }
  const next=[...turns,probe.value.trim()]
  testForm.dataset.busy='true'
  for(const b of $('lab').querySelectorAll('button:not(#labClose), input')) b.disabled=true
  try {
    const response=await fetch('/compare',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({turns:next})
    })
    if (!response.ok) throw Error()
    const result=await response.json()
    turns=next
    $('samples').hidden=true
    $('history').append(el('p',turns.length+'. '+turns.at(-1)))
    const pair=el('div',null,'pair')
    for(const [title,fact] of [[state?.preview?'4.0 rules':'Original rules',result.old],[state?.preview?'Hackline · 5.0 preview':'Hackline',result.current]]) {
      const part=el('section')
      const action = fact===result.current && result.decision.flag
        ? (result.decision.route==='Priority'?'Priority report':'Filter without alert') : 'Send to organizers'
      part.append(el('small',title),el('h3',fact.topic||action))
      if(fact.body) {
        const answer = el('p')
        appendSourcedText(answer,fact.body)
        part.append(answer)
        part.append(fact.url?externalLink(fact.label,fact.url):el('small',fact.label))
      } else part.append(el('p',fact===result.current && result.decision.flag || 'No verified answer selected.'))
      pair.append(part)
    }
    $('comparison').replaceChildren(pair,explain(result.decision))
    $('turns').textContent=turns.length+' of 6 turns · No messages sent'
    probe.value=''
    probe.placeholder='Ask a follow-up…'
  } catch {
    $('turns').textContent='Comparison unavailable. Check the server and retry.'
  } finally {
    delete testForm.dataset.busy
    for(const b of $('lab').querySelectorAll('button:not(#labClose), input')) b.disabled=false
    probe.focus()
  }
}
resetLab()
