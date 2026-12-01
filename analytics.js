(() => {
  const endpoint = window.SLEPAMAPA_ANALYTICS_URL || "";
  if (!endpoint) return;
  const $ = id => document.getElementById(id);
  let session = null, queue = Promise.resolve(), last = "", completed = false;
  const n = id => Number($(id)?.textContent || 0);
  function send(status="in_progress") {
    if (!session) return;
    if (status === "completed") completed = true;
    if (completed) status = "completed";
    const updated = new Date().toISOString();
    const data = {session_id:session.id,exercise_id:session.exerciseId,exercise_title:session.title,mode:session.mode,started_at:session.startedAt,updated_at:updated,status,answered:n("attempts"),attempts:n("attempts"),correct:n("score"),errors:n("errors"),duration_seconds:Math.max(0,Math.round((Date.now()-Date.parse(session.startedAt))/1000))};
    const sig=JSON.stringify(data); if(sig===last)return; last=sig;
    queue=queue.then(()=>fetch(endpoint.replace(/\/$/,"")+"/session",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),keepalive:true})).catch(()=>{});
  }
  function begin() {
    const s=$("exerciseSelect"); if(!s?.value)return;
    session={id:crypto.randomUUID(),exerciseId:s.value,title:s.options[s.selectedIndex]?.textContent||s.value,mode:$("modeSelect")?.value||"find",startedAt:new Date().toISOString()};
    last=""; completed=false; send();
  }
  $("startButton")?.addEventListener("click",()=>setTimeout(begin,700));
  ["score","attempts","errors"].forEach(id=>{const el=$(id);if(el)new MutationObserver(()=>send()).observe(el,{childList:true,characterData:true,subtree:true});});
  const feedback=$("feedback");
  if(feedback)new MutationObserver(()=>{if(/Výborně! Všechny položky/.test(feedback.textContent||""))send("completed");else send();}).observe(feedback,{childList:true,characterData:true,subtree:true});
  const completedCount=$("completedCount");
  if(completedCount)new MutationObserver(()=>{const m=(completedCount.textContent||"").match(/(\d+)\s*\/\s*(\d+)/);if(m&&Number(m[1])>0&&m[1]===m[2])send("completed");}).observe(completedCount,{childList:true,characterData:true,subtree:true});
  $("backToSetup")?.addEventListener("click",()=>send());
  $("reset")?.addEventListener("click",()=>{completed=false;last="";setTimeout(()=>send(),0);});
  $("adminLink")?.addEventListener("click",()=>setTimeout(loadSummary,0));
  async function loadSummary(){
    const panel=$("adminPanel"); if(!panel||panel.hidden)return;
    let box=$("analyticsSummary");
    if(!box){box=document.createElement("div");box.id="analyticsSummary";box.style.cssText="border-top:1px solid #dce5ec;margin-top:12px;padding-top:10px";panel.appendChild(box);}
    box.textContent="Načítám anonymní statistiky…";
    try{
      const r=await fetch(endpoint.replace(/\/$/,"")+"/summary",{cache:"no-store"});if(!r.ok)throw Error("HTTP "+r.status);
      const d=await r.json();box.replaceChildren();
      const h=document.createElement("strong");h.textContent="Anonymní statistiky";box.appendChild(h);
      const p=document.createElement("p");p.textContent="Relace: "+d.sessions+" · Dokončeno: "+d.completed+" · Probíhá: "+d.in_progress+" · Unikátní návštěvníci / měsíc: "+d.unique_visitors_monthly;box.appendChild(p);
      d.exercises.forEach(e=>{const row=document.createElement("p");row.textContent=e.title+": "+e.sessions+" spuštění, "+e.completed+" dokončeno, "+e.attempts+" pokusů, "+e.errors+" chyb";box.appendChild(row);});
    }catch(e){box.textContent="Statistiky nejsou dostupné. Zkontroluj Worker a jeho URL.";}
  }
})();