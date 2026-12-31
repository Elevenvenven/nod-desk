/* Print the five A4 pages from local files. Chromium and Noto Sans CJK SC. */
const {chromium}=require("playwright"),fs=require("node:fs"),path=require("node:path");
const {pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,"..");
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const p=await browser.newPage();
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  await p.route(/^https?:/,r=>r.abort());
  await p.emulateMedia({media:"print"});
  await p.goto(pathToFileURL(path.join(root,"docs/assembly.html")).href);
  const m=JSON.parse(fs.readFileSync(path.join(root,"mechanical/M2.json")));
  const proof=await p.evaluate(async m=>{
   await document.fonts.ready;
   const all=s=>[...document.querySelectorAll(s)];
   const numbers=s=>all(s).map(el=>{
    const r=el.getBoundingClientRect(),parent=el.closest("article").getBoundingClientRect(),mm=25.4/96;
    return [el.className||el.nodeName,(r.top-parent.y)*mm,(r.bottom-parent.y)*mm,r.width*mm,r.height*mm];
   });
   const cuts=all(".card").map(c=>c.getBoundingClientRect());
   if(cuts.length!==4||cuts.some(c=>Math.abs(c.width*25.4/96-74)>.02||Math.abs(c.height*25.4/96-106)>.02))throw Error("card size");
   if(all("article").length!==5||all("mark").length!==10||all("img").some(img=>!img.complete||!img.naturalWidth))throw Error("missing contents");
   for(const [k,points] of [["#discs",m.disc_centres_front_xy_mm],["#holes",m.bolt_centres_front_xy_mm]]){
    const groups=all(k+">g");
    if(groups.length!==4||groups.some(g=>!points.some(([x,y])=>g.getAttribute("transform")==="translate("+x+" "+y+")"))) throw Error(k+" mismatch");
   }
   const probes=all("#probes>g");
   if(probes.length!==25)throw Error("probe count");
   for(const g of probes){
     const [x,y]=m.access_front_xy_mm["TP"+g.textContent.trim()];
     if(g.getAttribute("transform")!=="translate("+Number((100-x).toFixed(2))+" "+y+")")throw Error("rear probe position");
   }
   const clashes=[];
   for(const [i,a] of all("article").entries()){
     const rows=[...a.children].filter(t=>getComputedStyle(t).position==="absolute").map(t=>t.getBoundingClientRect()).sort((x,y)=>x.top-y.top);
     for(let j=0;j+1<rows.length;j++)if(rows[j].bottom>rows[j+1].top+.1 && rows[j].left<rows[j+1].right&&rows[j+1].left<rows[j].right)clashes.push([i+1,j,rows[j].bottom-rows[j+1].top]);
     for(const t of a.querySelectorAll(".face,.lower,.warn,.summary,.layers,.card,.legend,.block")){
       if(t.scrollHeight>t.clientHeight+1||t.scrollWidth>t.clientWidth+1)clashes.push([i+1,t.className,t.scrollHeight-t.clientHeight]);
     }
   }
   return {clashes,rows:numbers("article>div,article>footer,article>svg").map(r=>r.slice(0,3).map(x=>typeof x==="number"?x.toFixed(1):x))};
  },m);
  if(errors.length)throw new Error(errors.join('\n'));
  await p.pdf({path:path.join(root,"docs/Nod-assembly.pdf"),format:"A4",printBackground:true,preferCSSPageSize:true,tagged:true});
  console.log(proof);
  if(proof.clashes.length)process.exitCode=1;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
