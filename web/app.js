"use strict";
const $=id=>document.getElementById(id);
const session=localStorage.getItem("movieml-session")||crypto.randomUUID();
localStorage.setItem("movieml-session",session);
const make=(tag,txt,cls)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e};
async function api(path,opts){const r=await fetch(path,opts);if(!r.ok)throw Error("Request failed ("+r.status+")");return r.json()}
let seed=null, seedTitle="", requestId=0;
const signalNames={semantic:"Semantic similarity",content:"Content similarity",collaborative:"Collaborative filtering",popularity:"Popularity"};
function card(m){
 const el=make("article",undefined,"movie"), poster=make("div",m.title,"poster");
 if(/^\/[a-zA-Z0-9._-]+$/.test(m.poster_path||"")){const image=make("img");image.src="https://image.tmdb.org/t/p/w342"+m.poster_path;image.alt=m.title;image.loading="lazy";image.onerror=()=>{poster.classList.remove("has-image");poster.replaceChildren(document.createTextNode(m.title))};poster.classList.add("has-image");poster.replaceChildren(image)}
 const details=make("div",undefined,"details");
 details.append(make("h3",m.title),make("div",[m.release_date?.slice(0,4),m.runtime?m.runtime+" min":"",(m.genres||[]).slice(0,2).join(" · ")].filter(Boolean).join(" · "),"meta"),make("p","Ranking score "+m.score.toFixed(3),"score"),make("p",m.overview,"overview"));
 const actions=make("div",undefined,"actions");
 [["Like",1],["Dislike",-1]].forEach(([label,value])=>{const b=make("button",label);b.onclick=async()=>{b.disabled=true;try{await api("/api/v1/feedback",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:session,movie_id:m.id,value})});el.remove();$("status").textContent="Preference saved. Discover again for updated recommendations."}catch(e){$("status").textContent=e.message;b.disabled=false}};actions.append(b)});
 const similar=make("button","Similar");similar.onclick=()=>{seed=m.id;seedTitle=m.title;$("query").value="";search()};actions.append(similar);details.append(actions);
 const why=make("details");why.append(make("summary","Why recommended?"));Object.entries(m.signals).forEach(([name,s])=>{const line=make("div",undefined,"signal");line.append(make("span",signalNames[name]||name),make("span",s.contribution.toFixed(3)));const bar=make("div",undefined,"signal-bar"),fill=make("span");fill.style.width=(100*Math.max(0,Math.min(1,s.value)))+"%";bar.append(fill);why.append(line,bar)});why.append(make("p","Bars show signal strength. Values show weighted contributions to the ranking score, not probabilities."));details.append(why);el.append(poster,details);return el
}
async function search(){
 const id=++requestId;$("status").textContent="Finding movies…";
 const p=new URLSearchParams({q:$("query").value,session_id:session,genre:$("genre").value,method:$("method").value,limit:"18"});
 if(seed!==null)p.set("seed",seed);if($("runtime").value)p.set("max_runtime",$("runtime").value);if($("year").value)p.set("min_year",$("year").value);
 try{const rows=await api("/api/v1/recommend?"+p);if(id!==requestId)return;$("results").replaceChildren(...rows.map(card));$("heading").textContent=seed!==null?"Similar to "+seedTitle:$("query").value?"Search results":"Recommended for you";$("status").textContent=rows.length?rows.length+" results":"No matching movies. Try another query or filter."}catch(e){if(id===requestId)$("status").textContent=e.message}
}
$("search").onsubmit=e=>{e.preventDefault();seed=null;search()};
document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>{$("query").value=b.dataset.example;seed=null;search()});
function radar(genres){
 const ns="http://www.w3.org/2000/svg";
 const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 420 340");svg.setAttribute("class","radar");svg.setAttribute("role","img");svg.setAttribute("aria-label","Relative genre affinity radar chart");
 const node=(tag,attrs,txt)=>{const e=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(txt!==undefined)e.textContent=txt;svg.append(e);return e};
 const n=genres.length,max=Math.max(1,...genres.map(x=>x.affinity)),cx=210,cy=170,R=105;
 const pos=(i,r)=>[cx+R*r*Math.sin(i*2*Math.PI/n),cy-R*r*Math.cos(i*2*Math.PI/n)];
 const points=vals=>vals.map((r,i)=>pos(i,r).join(",")).join(" ");
 for(const r of [.25,.5,.75,1])node("polygon",{points:points(genres.map(()=>r)),fill:"none",stroke:"#39404a"});
 genres.forEach((g,i)=>{const [x,y]=pos(i,1),[lx,ly]=pos(i,1.25);node("line",{x1:cx,y1:cy,x2:x,y2:y,stroke:"#39404a"});node("text",{x:lx,y:ly,"text-anchor":lx<cx-8?"end":lx>cx+8?"start":"middle","dominant-baseline":"middle",fill:"#a3aab6","font-size":"11"},g.genre.length>19?g.genre.slice(0,18)+"…":g.genre)});
 const vals=genres.map(x=>x.affinity/max);
 node("polygon",{points:points(vals),fill:"#8bd5b4","fill-opacity":".16",stroke:"#8bd5b4","stroke-width":"2"});
 vals.forEach((r,i)=>{const [x,y]=pos(i,r);node("circle",{cx:x,cy:y,r:3,fill:"#8bd5b4"})});
 return svg
}
async function profile(){
 const root=$("profile-body");root.textContent="Loading…";
 try{
  const p=await api("/api/v1/profile/"+session);
  root.replaceChildren(make("h2",p.rated+" rated movies"));
  if(!p.genres.length){root.append(make("p","Like a few movies to discover your genre affinities."));return}
  const genres=p.genres.slice(0,6),max=Math.max(1,...genres.map(x=>x.affinity));
  const layout=make("div",undefined,"profile-layout"),bars=make("div");
  genres.forEach(x=>{const row=make("div",undefined,"profile-row"),bar=make("div",undefined,"bar"),fill=make("span"),label=make("p");label.append(make("span",x.genre),make("span","+"+x.affinity));fill.style.width=(100*x.affinity/max)+"%";bar.append(fill);row.append(label,bar);bars.append(row)});
  if(genres.length>=3)layout.append(radar(genres));layout.append(bars);root.append(layout,make("p","Top six positive genre affinities, scaled relative to the strongest affinity."))
 }catch(e){root.textContent=e.message}
}
async function lab(){const root=$("lab-body");root.textContent="Loading…";try{const p=await api("/api/v1/lab");root.replaceChildren();if(p.status!=="complete"){root.append(make("h2","Evaluation not available"),make("p",p.reason),make("p","Results will appear after training and evaluation with matched MovieLens ratings."));return}root.append(make("p",p.protocol+" · "+p.users+" users · K="+p.k+" · training "+p.training_ms+" ms"));const wrap=make("div",undefined,"table-wrap"),t=make("table"),head=make("tr");["Method","Precision","Recall","NDCG","Coverage","Diversity","RMSE","P95 ms"].forEach(x=>head.append(make("th",x)));t.append(head);p.results.forEach(x=>{const tr=make("tr");[x.method,x.precision_at_k.toFixed(4),x.recall_at_k.toFixed(4),x.ndcg_at_k.toFixed(4),x.coverage.toFixed(4),x.diversity?.toFixed(4)??"—",x.rmse?.toFixed(4)??"—",x.p95_ms.toFixed(2)].forEach(v=>tr.append(make("td",v)));t.append(tr)});wrap.append(t);root.append(wrap)}catch(e){root.textContent=e.message}}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{document.querySelectorAll("[data-tab]").forEach(x=>{x.classList.toggle("selected",x===b);if(x===b)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")});["discover","profile","lab"].forEach(id=>$(id).hidden=id!==b.dataset.tab);if(b.dataset.tab==="profile")profile();if(b.dataset.tab==="lab")lab()});
(async()=>{try{const info=await api("/api/v1/info");$("catalog").textContent=info.movies.toLocaleString()+" movies · "+info.model;info.genres.forEach(g=>{const option=make("option",g);option.value=g;$("genre").append(option)});if(!info.collaborative){$("method").querySelector('[value="collaborative"]').disabled=true;$("catalog").textContent+=" · collaborative model not trained"}await search()}catch(e){$("status").textContent=e.message}})();
