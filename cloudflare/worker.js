const GH = "https://api.github.com";
const OWNER = "ps2list";
const REPO = "AddFinder";
const BRANCH = "main";
const COOKIE = "addfinder_session";

function b64(bytes){return btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")}
async function sign(value,secret){const key=await crypto.subtle.importKey("raw",new TextEncoder().encode(secret),{name:"HMAC",hash:"SHA-256"},false,["sign"]);return b64(await crypto.subtle.sign("HMAC",key,new TextEncoder().encode(value)))}
async function validSession(request,env){const c=request.headers.get("Cookie")||"";const token=c.split(";").map(x=>x.trim()).find(x=>x.startsWith(COOKIE+"="))?.slice(COOKIE.length+1);if(!token)return false;const [exp,sig]=token.split(".");if(!exp||!sig||Number(exp)<Date.now()/1000)return false;return (await sign(exp,env.SESSION_SECRET))===sig}
function cookie(value,maxAge){return `${COOKIE}=${value}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=${maxAge}`}
function cors(request,env){const origin=request.headers.get("Origin");const allowed=env.ALLOWED_ORIGIN;if(!origin||origin!==allowed)return {};return {"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Credentials":"true","Access-Control-Allow-Headers":"Content-Type","Access-Control-Allow-Methods":"GET,POST,PUT,OPTIONS","Vary":"Origin"}}
function json(data,status=200,headers={}){return new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json; charset=utf-8",...headers}})}
async function gh(path,env,options={}){const r=await fetch(GH+path,{...options,headers:{"Authorization":`Bearer ${env.GITHUB_TOKEN}`,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"AddFinder-Worker",...(options.headers||{})}});const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data.message||`GitHub API ${r.status}`);return data}
async function readFile(path,env){const d=await gh(`/repos/${OWNER}/${REPO}/contents/${path}?ref=${BRANCH}`,env);return {sha:d.sha,content:JSON.parse(atob(d.content.replace(/\n/g,"")))}}
async function writeFile(path,content,sha,env,message){return gh(`/repos/${OWNER}/${REPO}/contents/${path}`,env,{method:"PUT",body:JSON.stringify({message,content:btoa(unescape(encodeURIComponent(JSON.stringify(content,null,2)+"\n"))),sha,branch:BRANCH})})}
export default {
 async fetch(request,env){
  const headers=cors(request,env);
  if(request.method==="OPTIONS")return new Response(null,{status:204,headers});
  const url=new URL(request.url),path=url.pathname;
  if(request.headers.get("Origin")!==env.ALLOWED_ORIGIN)return json({error:"Origin niet toegestaan"},403,headers);
  try{
   if(path==="/api/login"&&request.method==="POST"){
    const body=await request.json();if(!body.password||body.password!==env.DASHBOARD_PASSWORD)return json({error:"Ongeldig wachtwoord"},401,headers);
    const exp=Math.floor(Date.now()/1000)+60*60*12;const token=exp+"."+await sign(String(exp),env.SESSION_SECRET);
    return json({ok:true},200,{...headers,"Set-Cookie":cookie(token,60*60*12)});
   }
   if(path==="/api/logout"&&request.method==="POST")return json({ok:true},200,{...headers,"Set-Cookie":cookie("",0)});
   if(!await validSession(request,env))return json({error:"Niet aangemeld"},401,headers);
   if(path==="/api/session")return json({ok:true},200,headers);
   if(path==="/api/searches"&&request.method==="GET"){const f=await readFile("searches.json",env);return json(f.content,200,headers)}
   if(path==="/api/searches"&&request.method==="PUT"){
    const incoming=await request.json();if(!Array.isArray(incoming.searches))return json({error:"Ongeldige zoekconfiguratie"},400,headers);
    const current=await readFile("searches.json",env);
    await writeFile("searches.json",incoming,current.sha,env,"Update AddFinder searches via dashboard");
    return json({ok:true},200,headers)
   }
   if(path==="/api/results"&&request.method==="GET"){const f=await readFile("results.json",env);return json(f.content,200,headers)}
   if(path==="/api/run"&&request.method==="POST"){
    await gh(`/repos/${OWNER}/${REPO}/actions/workflows/search.yml/dispatches`,env,{method:"POST",body:JSON.stringify({ref:BRANCH})});
    return json({ok:true},200,headers)
   }
   return json({error:"Niet gevonden"},404,headers)
  }catch(e){return json({error:e.message||"Interne fout"},500,headers)}
 }
};
