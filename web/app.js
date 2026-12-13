"use strict";
const $=id=>document.getElementById(id);
const session=localStorage.getItem("movieml-session")||crypto.randomUUID();
localStorage.setItem("movieml-session",session);
const make=(tag,txt,cls)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e};
async function api(path,opts){const r=await fetch(path,opts);if(!r.ok)throw Error("Request failed ("+r.status+")");return r.json()}
let seed=null, requestId=0;
function card(m){
 const el=make("article",undefined,"movie"), poster=make("div",m.title,"poster");
 if(/^\/[a-zA-Z0-9._-]+$/.test(m.poster_path||"")){const image=make("img");image.src="https://image.tmdb.org/t/p/w342"+m.poster_path;image.alt=m.title;image.loading="lazy";image.onerror=()=>{poster.classList.remove("has-image");poster.replaceChildren(document.createTextNode(m.title))};poster.classList.add("has-image");poster.replaceChildren(image)}
 const details=make("div",undefined,"details");
 details.append(make("h3",m.title),make("div",[m.release_date?.slice(0,4),m.runtime?m.runtime+" min":"",(m.genres||[]).slice(0,2).join(" · ")].filter(Boolean).join(" · "),"meta"),make("p","Ranking score "+m.score.toFixed(3),"score"),make("p",m.overview,"overview"));
 const actions=make("div",undefined,"actions");
 [["Like",1],["Dislike",-1]].forEach(([label,value])=>{const b=make("button",label);b.onclick=async()=>{b.disabled=true;try{await api("/api/v1/feedback",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:session,movie_id:m.id,value})});el.remove();$("status").textContent="Preference saved. Discover again for updated recommendations."}catch(e){$("status").textContent=e.message;b.disabled=false}};actions.append(b)});
 const similar=make("button","Similar");similar.onclick=()=>{seed=m.id;$("query").value="";search()};actions.append(similar);details.append(actions);
 const why=make("details");why.append(make("summary","Why recommended?"));Object.entries(m.signals).forEach(([name,s])=>{const line=make("div",undefined,"signal");line.append(make("span",name),make("span",s.contribution.toFixed(3)));why.append(line)});why.append(make("p","Contributions add up to the ranking score; this is not a probability."));details.append(why);el.append(poster,details);return el
}
async function search(){
 const id=++requestId;$("status").textContent="Finding movies…";
 const p=new URLSearchParams({q:$("query").value,session_id:session,genre:$("genre").value,method:$("method").value,limit:"24"});
 if(seed!==null)p.set("seed",seed);if($("runtime").value)p.set("max_runtime",$("runtime").value);
 try{const rows=await api("/api/v1/recommend?"+p);if(id!==requestId)return;$("results").replaceChildren(...rows.map(card));$("heading").textContent=seed!==null?"Similar movies":$("query").value?"Search results":"Recommended for you";$("status").textContent=rows.length?rows.length+" results":"No matching movies. Try another query or filter."}catch(e){if(id===requestId)$("status").textContent=e.message}
}
$("search").onsubmit=e=>{e.preventDefault();seed=null;search()};
document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>{$("query").value=b.dataset.example;seed=null;search()});
async function profile(){const root=$("profile-body");root.textContent="Loading…";try{const p=await api("/api/v1/profile/"+session);root.replaceChildren(make("h2",p.rated+" rated movies"));if(!p.genres.length)root.append(make("p","Like a few movies to discover your genre affinities."));const max=Math.max(1,...p.genres.map(x=>x.affinity));p.genres.forEach(x=>{const row=make("div",undefined,"profile-row"),bar=make("div",undefined,"bar"),fill=make("span");fill.style.width=(100*x.affinity/max)+"%";bar.append(fill);row.append(make("p",x.genre+" · "+x.affinity),bar);root.append(row)})}catch(e){root.textContent=e.message}}
async function lab(){const root=$("lab-body");root.textContent="Loading…";try{const p=await api("/api/v1/lab");root.replaceChildren();if(p.status!=="complete"){root.append(make("p",p.reason));return}root.append(make("p",p.protocol+" · "+p.users+" users · K="+p.k+" · training "+p.training_ms+" ms"));const wrap=make("div",undefined,"table-wrap"),t=make("table"),head=make("tr");["Method","Precision","Recall","NDCG","Coverage","Diversity","RMSE","P95 ms"].forEach(x=>head.append(make("th",x)));t.append(head);p.results.forEach(x=>{const tr=make("tr");[x.method,x.precision_at_k.toFixed(4),x.recall_at_k.toFixed(4),x.ndcg_at_k.toFixed(4),x.coverage.toFixed(4),x.diversity?.toFixed(4)??"—",x.rmse?.toFixed(4)??"—",x.p95_ms.toFixed(2)].forEach(v=>tr.append(make("td",v)));t.append(tr)});wrap.append(t);root.append(wrap)}catch(e){root.textContent=e.message}}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{document.querySelectorAll("[data-tab]").forEach(x=>x.classList.toggle("selected",x===b));["discover","profile","lab"].forEach(id=>$(id).hidden=id!==b.dataset.tab);if(b.dataset.tab==="profile")profile();if(b.dataset.tab==="lab")lab()});
(async()=>{try{const info=await api("/api/v1/info");$("catalog").textContent=info.movies.toLocaleString()+" movies · "+info.model;info.genres.forEach(g=>{const option=make("option",g);option.value=g;$("genre").append(option)});if(!info.collaborative){$("method").querySelector('[value="collaborative"]').disabled=true;$("catalog").textContent+=" · collaborative model not trained"}await search()}catch(e){$("status").textContent=e.message}})();
