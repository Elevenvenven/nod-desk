/* Offline print proof. Chromium and Noto Sans CJK SC. */
const {chromium}=require("playwright"), fs=require("node:fs"), path=require("node:path");
const {pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,"..");
(async()=>{
 const b=await chromium.launch({headless:true});
 try {
  const p=await b.newPage(),errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  await p.route(/^https?:/,r=>r.abort());
  await p.emulateMedia({media:"print"});
  await p.goto(pathToFileURL(path.join(root,"docs/assembly.html")).href);
  const cad=JSON.parse(fs.readFileSync(path.join(root,"mechanical/M3.json")));
  await p.evaluate(async cad=>{
   await document.fonts.ready;
   const all=s=>[...document.querySelectorAll(s)];
   const check=(v,s)=>{if(!v)throw new Error(s)};
   for(const k of Object.keys(m)) check(JSON.stringify(m[k])===JSON.stringify(cad[k]),k);
   check(all('article').length===5 && all('.card').length===2,"layout");
   check(all("img").every(t=>t.complete && t.naturalWidth),"images");
   check(all('#probes>g').length===25 && all('#magnets>g').length===6,"point count");
   for(const g of all("#probes>g")){
    const [x,y]=cad.access_front_xy_mm["TP"+g.textContent.trim()];
    check(g.getAttribute("transform")==="translate("+Number((100-x).toFixed(2))+" "+y+")","probe");
   }
   for(const c of all(".card,#mount")){
    const r=c.getBoundingClientRect(),dims=c.id==="mount"?[100,138]:[74,164];
    check([r.width,r.height].every((n,i)=>Math.abs(n*25.4/96-dims[i])<.03),"scale");
   }
   for(const [i,a] of all("article").entries()){
    const y=a.querySelector("footer").getBoundingClientRect().top;
    const end=a.querySelector("footer").previousElementSibling.getBoundingClientRect().bottom;
    check(y-end>5,"Collision on page "+(i+1)+" gap "+(y-end));
   }
  },cad);
  if(errors.length)throw new Error(errors.join("\n"));
  await p.pdf({path:path.join(root,"docs/Nod-assembly.pdf"),format:"A4",printBackground:true,preferCSSPageSize:true,tagged:true});
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
