export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const allowed = env.ALLOWED_ORIGIN || "";
    const headers = { "Access-Control-Allow-Origin": origin === allowed ? origin : "null", "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Allow-Headers": "Content-Type", "Vary": "Origin" };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers });
    if (origin !== allowed) return json({ error: "Origin not allowed" }, 403, headers);
    const url = new URL(request.url);
    if (url.pathname === "/session" && request.method === "POST") {
      let b; try { b = await request.json(); } catch { return json({ error: "Invalid JSON" }, 400, headers); }
      const valid = b && /^[a-f0-9-]{36}$/i.test(b.session_id || "") && typeof b.exercise_id === "string" && b.exercise_id.length <= 160 && typeof b.exercise_title === "string" && b.exercise_title.length <= 160 && ["find","identify"].includes(b.mode) && ["in_progress","completed"].includes(b.status) && ["started_at","updated_at"].every(k => typeof b[k] === "string") && ["answered","correct","errors","attempts","duration_seconds"].every(k => Number.isInteger(b[k]) && b[k] >= 0 && b[k] <= 100000);
      if (!valid || b.correct > b.attempts || b.errors > b.attempts) return json({ error: "Invalid session" }, 400, headers);
      const ip = request.headers.get("CF-Connecting-IP") || "";
      const month = new Date().toISOString().slice(0,7);
      let ip_hash = null;
      if (ip && env.IP_HASH_SECRET) {
        const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.IP_HASH_SECRET), {name:"HMAC",hash:"SHA-256"}, false, ["sign"]);
        const digest = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(month + ":" + ip));
        ip_hash = Array.from(new Uint8Array(digest)).map(x=>x.toString(16).padStart(2,"0")).join("");
      }
      const record = { session_id:b.session_id, exercise_id:b.exercise_id, exercise_title:b.exercise_title, mode:b.mode, started_at:b.started_at, updated_at:b.updated_at, finished_at:b.status==="completed"?b.updated_at:null, status:b.status, answered:b.answered, correct:b.correct, errors:b.errors, attempts:b.attempts, duration_seconds:b.duration_seconds, ip_hash, ip_hash_month:month };
      await env.SESSIONS.put("session:"+b.session_id, JSON.stringify(record), {expirationTtl:15552000});
      return json({ok:true},200,headers);
    }
    if (url.pathname === "/summary" && request.method === "GET") {
      const by = new Map(), unique = new Set(); const currentMonth = new Date().toISOString().slice(0,7); let sessions=0, completed=0, inProgress=0, cursor;
      do {
        const page=await env.SESSIONS.list({prefix:"session:",cursor,limit:1000});
        for (const k of page.keys) {
          const v=await env.SESSIONS.get(k.name,"json"); if(!v) continue;
          sessions++; if(v.status==="completed") completed++; else inProgress++;
          if(v.ip_hash && v.ip_hash_month === currentMonth) unique.add(v.ip_hash);
          const a=by.get(v.exercise_id)||{exercise_id:v.exercise_id,title:v.exercise_title,sessions:0,completed:0,in_progress:0,attempts:0,correct:0,errors:0};
          a.sessions++; a[v.status==="completed"?"completed":"in_progress"]++; a.attempts+=v.attempts; a.correct+=v.correct; a.errors+=v.errors; by.set(v.exercise_id,a);
        }
        cursor=page.cursor;
      } while(cursor);
      return json({sessions,completed,in_progress:inProgress,unique_visitors_monthly:unique.size,exercises:[...by.values()]},200,headers);
    }
    return json({error:"Not found"},404,headers);
  }
};
function json(data,status,headers){return new Response(JSON.stringify(data),{status,headers:{...headers,"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store"}});}
