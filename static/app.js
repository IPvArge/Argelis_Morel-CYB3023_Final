const eventsEl=document.querySelector('#events');
const statusEl=document.querySelector('#status');
async function loadEvents(){
  eventsEl.innerHTML='<p>Loading events…</p>';
  try{
    const response=await fetch('/api/events'); if(!response.ok) throw new Error('Could not load events');
    const events=await response.json();
    eventsEl.innerHTML=events.map(e=>{
      const pct=Math.min(100,Math.round((e.confirmed/e.capacity)*100));
      return `<article class="event"><p class="eyebrow">${e.campus}</p><h3>${escapeHtml(e.event_name)}</h3><p class="campus">${escapeHtml(e.venue)}</p><div class="capacity"><span>${e.available} seats available</span><span>${e.confirmed}/${e.capacity}</span></div><div class="bar"><span style="width:${pct}%"></span></div><label for="att-${e.event_id}">Fictional attendee</label><select id="att-${e.event_id}">${Array.from({length:24},(_,i)=>`<option value="ATT-${String(1001+i)}">Attendee ${1001+i}</option>`).join('')}</select><button ${e.available<=0?'disabled':''} onclick="reserve('${e.event_id}')">Request one seat</button></article>`;
    }).join('');
  }catch(err){eventsEl.innerHTML=`<p class="error">${escapeHtml(err.message)}</p>`;}
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function reserve(eventId){
  const attendeeId=document.querySelector(`#att-${eventId}`).value;
  const key=crypto.randomUUID();
  statusEl.textContent='Submitting request…';
  try{
    const r=await fetch('/api/reservations',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify({event_id:eventId,attendee_id:attendeeId})});
    const data=await r.json(); if(!r.ok) throw new Error(data.detail||'Request failed');
    statusEl.textContent=`Request submitted. Status: ${data.status}\nRequest ID: ${data.request_id}\nThis is not a confirmation yet.`;
    document.querySelector('#requestId').value=data.request_id;
    pollStatus(data.request_id);
  }catch(err){statusEl.textContent=`Error: ${err.message}`;statusEl.className='status error';}
}
async function pollStatus(id){
  for(let i=0;i<12;i++){
    await new Promise(r=>setTimeout(r,1000));
    try{const r=await fetch(`/api/reservations/${id}`);if(!r.ok)continue;const d=await r.json();statusEl.textContent=`Request ID: ${d.request_id}\nStatus: ${d.status}\n${d.result_message||'Waiting for processor…'}`;statusEl.className='status '+(d.status==='confirmed'?'success':d.status==='rejected'?'error':'');if(d.status!=='pending'){loadEvents();return;}}
    catch(_){/* next poll */}
  }
  statusEl.textContent+=`\nStill pending. Use Check status to query again.`;
}
async function lookup(){const id=document.querySelector('#requestId').value.trim();if(!id){statusEl.textContent='Enter a request ID.';return;}try{const r=await fetch(`/api/reservations/${encodeURIComponent(id)}`);const d=await r.json();if(!r.ok)throw new Error(d.detail);statusEl.textContent=`Request ID: ${d.request_id}\nEvent: ${d.event_id}\nAttendee: ${d.attendee_id}\nStatus: ${d.status}\n${d.result_message||'Waiting for processor…'}`;statusEl.className='status '+(d.status==='confirmed'?'success':d.status==='rejected'?'error':'');}catch(e){statusEl.textContent=`Error: ${e.message}`;}}
document.querySelector('#refresh').addEventListener('click',loadEvents);document.querySelector('#lookup').addEventListener('click',lookup);loadEvents();
const cancelButton=document.createElement('button');cancelButton.textContent='Cancel confirmed reservation';document.querySelector('#lookup').after(cancelButton);cancelButton.onclick=async()=>{try{const id=document.querySelector('#requestId').value;const d=await (await fetch('/api/reservations/'+encodeURIComponent(id))).json();if(!d.reservation_id)throw Error('No reservation found');const r=await fetch('/api/cancellations/'+d.reservation_id,{method:'POST'});const c=await r.json();if(!r.ok)throw Error(c.detail);for(let i=0;i<15;i++){statusEl.textContent='Cancellation pending: '+c.id;await new Promise(r=>setTimeout(r,1000));const result=await (await fetch('/api/cancellations/'+c.id)).json();if(result.status!=='pending'){statusEl.textContent='Cancellation '+result.status;loadEvents();return;}}}catch(e){statusEl.textContent=e.message;}};
