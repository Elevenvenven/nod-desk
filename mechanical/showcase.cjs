/* CAD preview only. Rendering is offline. From this directory run in a local
   Node environment containing three@0.181.2 and playwright@1.56.1 + Chromium. */
const {chromium}=require("playwright");
const fs=require("node:fs"), path=require("node:path");
const dir=__dirname;
const artwork=path.join(dir,"../media");
const board="../hardware/board.json";
const three=path.resolve(require.resolve("three"),"../..");
const files={
  "three.module.js": "build/three.module.js","three.core.js":"build/three.core.js",
  "loader.js":"examples/jsm/loaders/STLLoader.js","lights.js":"examples/jsm/environments/RoomEnvironment.js",
  "round.js":"examples/jsm/geometries/RoundedBoxGeometry.js"
};
(async()=>{
 const b=await chromium.launch({headless:true,args:["--enable-unsafe-swiftshader"]});
 try {
 const page=await b.newPage({viewport:{width:1880,height:1520},deviceScaleFactor:1});
 page.on("pageerror",err=>console.error(err));
 await page.route("**/*",route=>{
   const file=new URL(route.request().url()).pathname.slice(1);
   if(!file)return route.fulfill({contentType:"text/html",body:'<style>body{margin:0}</style><script type="importmap">{"imports":{"three":"/three.module.js"}}</script>'});
   if(files[file])return route.fulfill({contentType:"application/javascript",path:path.join(three,files[file])});
   if(file==="PCB-front.png"||file==="PCB-back.png")return route.fulfill({path:path.join(artwork,file)});
   if(["Nod-stand.stl","Nod-fascia.stl","Nod-bar.stl","Nod-lens.stl","Nod-M3-keeper.stl","Nod-M3-shell.stl","Xiaoxing.svg"].includes(file))return route.fulfill({path:path.join(dir,file)});
   return route.abort();
 });
 await page.goto("http://render.invalid/");
 await page.evaluate(async ({parts,mount,screen})=>{
   const T=await import("three"),{STLLoader}=await import("/loader.js"),{RoomEnvironment}=await import("/lights.js"),{RoundedBoxGeometry}=await import("/round.js");
   const scene=new T.Scene(),renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:true});
   renderer.setPixelRatio(1);renderer.setSize(innerWidth,innerHeight);
   renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
   renderer.outputColorSpace=T.SRGBColorSpace;
   document.body.appendChild(renderer.domElement);
   const pm=new T.PMREMGenerator(renderer);
   scene.environment=pm.fromScene(new RoomEnvironment(),.1).texture;
   scene.environmentIntensity=.49;
   const camera=new T.PerspectiveCamera(25.5,innerWidth/innerHeight,1,1800);
   camera.up.set(0,0,1);
   function mat(color,roughness=.65,metalness=.02,emissive=0){
     return new T.MeshStandardMaterial({color,roughness,metalness,emissive});
   }
   const cream=mat(0xe3e5de,.69),dark=mat(0x172129,.63),slate=mat(0x224748),white=mat(0xeeeadd,.55),
   ink=mat(0x435456), steel=mat(0x8a9695,.27,.6), solder=mat(0x9b9f98,.48,.65),
   copper=mat(0xb98f53,.3,.5),black=mat(0x10151a),amber=mat(0xff9e18,.39,.02,0xff7803),
   lime=mat(0x33e4a2,.31,.02,0x15d575),coral=mat(0xe77046,.45,.01), pcb=mat(0x112f2d,.75);
   function add(parent,geo,m,x=0,y=0,z=0) {
     const o=new T.Mesh(geo,m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;
   }
   const base=await new STLLoader().loadAsync("Nod-stand.stl");
   const plinth=add(scene,base,slate);
   const stand=new T.Group();scene.add(stand);
   stand.rotation.x=78*Math.PI/180;stand.position.set(0,-5,4.6);
   const panel=new T.Group();stand.add(panel);panel.position.set(-50,138,.8);
   const box=(x,y,z,w,h,d,m,r=.05)=>add(panel,new RoundedBoxGeometry(w,h,d,2,r),m,x,-y,z);
   function disk(x,y,z,r,h,m) {
     let obj=add(panel,new T.CylinderGeometry(r,r,h,48),m,x,-y,z);
     obj.rotation.x=Math.PI/2;return obj;
   }
   const face=await new STLLoader().loadAsync("Nod-fascia.stl");
   // Paint-filled reliefs are optional. Plain resin is shown separately.
   const colors=[[.36,ink.color],[.43,new T.Color(0x282127)],[.27,new T.Color(0xfa8179)],
                 [.20,new T.Color(0xffc329)],[.13,new T.Color(0x168cde)]];
   // Colour-fill engraved labels and the grid lands in the optional trim.
   const pos=face.attributes.position, colours=[];
   for(let i=0;i<pos.count;i+=3){
      let x=0,y=0,z=0;
      for(let j=0;j<3;j++){x+=pos.getX(i+j)/3;y+=pos.getY(i+j)/3;z+=pos.getZ(i+j)/3;}
      const grid=[0,1,2].every(k=>pos.getX(i+k)>37.42&&pos.getX(i+k)<87.1&&pos.getY(i+k)>10.4&&pos.getY(i+k)<47.7);
      const fill=colors.find(([d])=>Math.abs(d-z)<.001);
      const col=grid ? dark.color : (fill ? fill[1] : cream.color);
      for(let j=0;j<3;j++)colours.push(col.r,col.g,col.b);
   }
   face.setAttribute("color",new T.Float32BufferAttribute(colours,3));
   const cover=add(panel,face,new T.MeshStandardMaterial({vertexColors:true,roughness:.72}),0,0,7.25);
   cover.rotation.x=Math.PI;
   // Model the laminated exit plane itself. The texture illustrates the
   // pattern on the diffuser and is not an optical simulation.
   const {width_mm:fw,height_mm:fh,top_left_mm:[fx,fy],
          film_including_adhesive_mm:ft,window_mm:[ww,wh]}=screen;
   function sheet(){
     const canvas=document.createElement("canvas");
     canvas.width=fw*20;canvas.height=fh*20;
     const ctx=canvas.getContext("2d");ctx.scale(20,20);
     const tex=new T.CanvasTexture(canvas);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8;
     return {ctx,tex};
   }
   const opal=mat(0xcfdbd3,.72),pigment=sheet(),lit=sheet();
   const diffuser=new T.MeshStandardMaterial({map:pigment.tex,emissiveMap:lit.tex,emissive:0xffffff,roughness:.73});
   const film=add(panel,new T.BoxGeometry(fw,fh,ft),[opal,opal,opal,opal,diffuser,opal],fx+fw/2,-fy-fh/2,7.25+ft/2);
   film.castShadow=false;
   const outline=new T.Shape();
   outline.moveTo(4,0);outline.lineTo(96,0);outline.quadraticCurveTo(100,0,100,-4);
   outline.lineTo(100,-134);outline.quadraticCurveTo(100,-138,96,-138);outline.lineTo(4,-138);
   outline.quadraticCurveTo(0,-138,0,-134);outline.lineTo(0,-4);outline.quadraticCurveTo(0,0,4,0);
   const plate=add(panel,new T.ExtrudeGeometry(outline,{depth:1.6,bevelEnabled:false}),pcb,0,0,-1.6);
   async function surface(file,z,back) {
     const tex=await new T.TextureLoader().loadAsync(file);
     tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8;
     const m=new T.MeshStandardMaterial({map:tex,transparent:true,alphaTest:.5,roughness:.64});
     const o=add(panel,new T.PlaneGeometry(100,138),m,50,-69,z);
     if(back)o.rotation.y=Math.PI;
   }
   await surface("PCB-front.png",.01,false);
   await surface("PCB-back.png",-1.61,true);
   const trim=new T.Group();panel.add(trim);
   const pipe=await new STLLoader().loadAsync("Nod-bar.stl");
   const lens=await new STLLoader().loadAsync("Nod-lens.stl");
   const frost=mat(0x9aa9a2,.31,.07);
   add(trim,pipe,frost,0,0,2.68);
   const lamps=[],guides=[];
   for(const x of [64,72,80,88])guides.push(add(trim,lens,frost,x,-4,1.62));
   for(let i=0;i<12;i++){
     const {x,y}=parts["D"+(301+i)];
     box(x,y,.97,2.78,3.48,1.91,white,.11);
     disk(x,y,1.92,1.07,.065,cream);
     lamps.push(box(x,y,7.124,3.44,2.60,.012,frost,.005));
   }
   // Reverse slot takes a real 74 x 164 mm paper note. Printed face is illustrative.
   const ticket=document.createElement("canvas");ticket.width=888;ticket.height=1968;
   const dc=ticket.getContext("2d");
   dc.fillStyle="#fff4cd";dc.fillRect(0,0,888,1968);
   dc.fillStyle="#ffc54d";dc.fillRect(0,0,888,208);
   dc.fillStyle="#183a39";dc.font='bold 56px "Noto Sans CJK SC",sans-serif';
   dc.fillText("去实验室了",40,107);
   dc.font='bold 70px "DejaVu Sans",sans-serif';dc.fillText("14:30",436,112);
   dc.font='bold 43px "Noto Sans CJK SC",sans-serif';dc.fillText("回",674,164);
   dc.font='bold 20px "DejaVu Sans",sans-serif';dc.fillText("IN THE LAB     /     BACK AT",41,162);
   dc.beginPath();dc.moveTo(752,42);dc.quadraticCurveTo(812,-3,838,59);dc.lineTo(808,107);dc.fill();
   dc.fillStyle="#178cde";dc.beginPath();dc.ellipse(828,94,17,31,.8,0,Math.PI*2);dc.fill();
   const map=new T.CanvasTexture(ticket); map.colorSpace=T.SRGBColorSpace;map.anisotropy=8;
   const memo=new T.Group();scene.add(memo);memo.position.set(0,20,2);memo.rotation.x=-Math.PI/15;
   add(memo,new RoundedBoxGeometry(74,.52,164,2,.24),mat(0xfff4cd),0,0,82);
   const label=add(memo,new T.PlaneGeometry(74,164),new T.MeshStandardMaterial({map,roughness:.89}),0,-.28,82);label.rotation.x=Math.PI/2;
   const fasteners=new T.Group();panel.add(fasteners);
   for(const x of [4.5,95.5])for(const y of [4.5,75.5,133.5]){
      const cap=disk(x,y,8.15,2.95,1.82,steel);
      const shank=disk(x,y,1.25,1.47,12,steel);shank.name="bolt";
      const slot1=box(x,y,9.065,3.3,.52,.12,dark),slot2=box(x,y,9.065,.52,3.3,.12,dark);
      for(const o of [cap,slot1,slot2,shank])fasteners.add(o);
   }
   // The two printed clamp parts use opposite print orientations.
   const mountGroup=new T.Group();panel.add(mountGroup);
   const cold=mat(0x467172,.55,.10), polymer=mat(0x254344,.64), nickel=mat(0xb1bec5,.27,.78);
   const keeper=add(mountGroup,await new STLLoader().loadAsync("Nod-M3-keeper.stl"),cold,0,0,-1.6-mount.keeper_height_mm);
   const shell=add(mountGroup,await new STLLoader().loadAsync("Nod-M3-shell.stl"),polymer,0,0,-1.6-mount.split_mm);
   shell.rotation.x=Math.PI;
   const cores=new T.Group(),pads=new T.Group(),nuts=new T.Group();
   mountGroup.add(cores,pads,nuts);
   const steelZ=-1.6-mount.pcb_back_to_steel_mm;
   const padZ=-1.6-mount.nominal_rear_depth_mm;
   const magZ=padZ+mount.roof_mm;
   for(const [x,y] of mount.disc_centres_front_xy_mm){
     const part=disk(x,y,magZ+1.50,7.5,3,nickel);cores.add(part);
     cores.add(disk(x,y,magZ+3.275,6.75,.55,white));
     const pad=disk(x,y,steelZ+.15,9,.30,mat(0x182526,.85));pads.add(pad);
   }
   for(const [x,y] of mount.bolt_centres_front_xy_mm){
     const h=add(nuts,new T.CylinderGeometry(3.167,3.167,2.4,6),steel,x,-y,-1.6-mount.nut_seat_mm-1.2);
     h.rotation.x=Math.PI/2;h.rotation.y=Math.PI/6;
     nuts.add(disk(x,y,-1.6-mount.nut_seat_mm-2.42,1.48,.04,polymer));
   }
   // An example steel instrument enclosure and strain-relieved cable.
   const wall=new T.Group();panel.add(wall);
   const wallcoat=mat(0x51666a,.64,.2),edging=mat(0x34494d,.52,.27);
   const wallBox=(x,y,z,w,h,d,m,r)=>add(wall,new RoundedBoxGeometry(w,h,d,3,r),m,x,-y,z);
   wallBox(0,0,steelZ-12,1100,680,18,edging,.4);
   wallBox(-52,52,steelZ-2,380,382,4,wallcoat,1.45);
   wallBox(326,52,steelZ-2,370,382,4,wallcoat,1.45);
   for(let i=0;i<6;i++){
     wallBox(112,18+7*i,steelZ+.24,32,2.4,.6,edging,.29);
     wallBox(112,17.1+7*i,steelZ+.67,32,2.25,1.9,wallcoat,.86);
   }
   const boot=mat(0x19282a,.65);
   wallBox(-7.34,23.36,1.55,13.1,11.65,6.28,boot,.88);
   wallBox(-15.4,23.36,1.55,4.6,6.0,4.52,boot,.92);
   const cord=new T.CatmullRomCurve3([[-16,-23.36,1.55],[-26,-23.36,1.55],[-35,-27,1.55],[-41,-40,1.55],[-43,-78,-1],[-48,-145,-6]].map(p=>new T.Vector3(...p)));
   add(wall,new T.TubeGeometry(cord,58,1.58,18,false),boot);
   // Meter-accessible through pads, nominal component envelopes, no invented ports.
   for(const [ref,p] of Object.entries(parts)){
     const {x,y}=p;

     if(["C","R"].includes(ref[0])){
       const c=ref[0]=="C";
       const f=p.fp.includes("1206")?2:p.fp.includes("0805")?1.3:1;
       const m=box(x,y,.36*f,1.60*f,.8*f,.72*f,solder);
       const v=box(x,y,.45*f,1*f,.81*f,.62*f,c?mat(0x9d8270):dark);
       m.rotation.z=v.rotation.z=p.rot*Math.PI/180;
     }
   }
   box(27.25,12.75,.41,18,25.5,.82,dark,.1);
   box(27.25,15.7,1.88,17.6,18.9,2.16,steel,.35);
   for(const i of [0,1,2,3,4,5,6,7,8,9,10,11,12,13]){
     for(const x of [18.46,36.04])box(x,7.49+i*1.27,.34,.74,.78,.75,copper);
     box(20.265+1.27*i,25.25,.34,.78,.74,.75,copper);
   }
   for(const k of ["U1","U2","U4","U5","U6","U7","D1","L1"]){
     const {x,y}=parts[k], w=k=="U4"?6:k=="L1"?4:k=="U5"?3:1.75;
     box(x,y,.54,w,Math.max(3,w),1.03,black,.12);disk(x-.32*w,y-.32*w,1.07,.12,.04,slate);
   }
   box(3.5,23.36,1.52,7.5,9,3.05,steel,.35);
   box(-.28,23.36,1.5,.1,7.9,2.2,black,.04);
   box(-.34,23.36,1.5,.12,6.5,.54,slate,.05);
   box(14.5,51,2,15,15,4,dark,.6);
   disk(14.5,51,4.03,2.5,.09,black);
   box(93.5,13,.62,4,3,1.22,steel,.15);disk(93.5,13,1.26,.47,.1,black);
   for(const [x,y,col] of [[72,4,cream],[80,4,cream],[88,4,cream],[64,4,cream]]){
     box(x,y,.35,1.6,.8,.7,col,.12);
   }
   box(52,59.65,.46,5,5,.9,black,.09);disk(50.18,57.92,.925,.19,.02,steel);
   box(52,5,.56,2,4,1.10,black,.13);disk(52,3.95,1.14,.59,.11,slate);disk(52,6.24,1.14,.57,.11,slate);
   box(4.2,65.6,.45,1.5,1.5,.87,dark,.07);disk(4.2,65.6,.88,.23,.06,black);
   box(3.6,37.25,.87,4.89,3.84,1.64,black,.15);disk(1.88,38.5,1.7,.2,.04,slate);
   for(let j=0;j<4;j++)for(let side of [-1,1])box(1.695+1.27*j,37.25+2.4*side,.25,.38,1.26,.45,solder);
   // Physical inserts. The sample face represents an example monochrome
   // framebuffer, not shipped firmware or a display contrast measurement.
   const sheetPart=new T.Group();panel.add(sheetPart);
   box(11.6,107.4,1,4.9,15.6,2,cream,.15);
   box(10.4,107.4,1.85,1.54,14.8,.6,dark);
   box(18.9,85.5,2.2,6,6,4.4,ink,.3);
   for(const r of ["U12","U13","U14","U15","Q1","D6","D7","D8"]){
     const {x,y}=parts[r];box(x,y,.52,r[0]==="D"?3.55:2.95,r[0]==="D"?1.68:2.55,1.04,dark);
   }
   sheetPart.add(box(19.6,107.4,.92,13.9,12.5,.19,mat(0xd89324)));
   sheetPart.add(box(55.1,107.6,1.14,59.2,29.2,1,black,.18));
   sheetPart.add(box(57.78,107.5,1.65,51.3,26.6,.04,mat(0xb5bab1)));
   const mono=document.createElement("canvas");mono.width=250;mono.height=122;
   const a=mono.getContext("2d");a.fillStyle="#e1e4db";a.fillRect(0,0,250,122);
   a.fillStyle="#14191a";a.font="bold 29px 'Noto Sans CJK SC',sans-serif";a.fillText("专注中",13,40);
   a.font="bold 20px 'DejaVu Sans',sans-serif";a.fillText("YI SHI",170,37);
   a.fillRect(14,51,222,2);a.font="bold 41px 'DejaVu Sans',sans-serif";a.fillText("14:30",11,99);
   a.font="bold 20px 'Noto Sans CJK SC',sans-serif";a.fillText("可以来找我",138,95);
   const eink=new T.CanvasTexture(mono);eink.colorSpace=T.SRGBColorSpace;eink.magFilter=T.NearestFilter;
   const status=add(sheetPart,new T.PlaneGeometry(48.55,23.7),new T.MeshStandardMaterial({map:eink,roughness:.98}),57.775,-107.5,1.69);
   status.receiveShadow=false;
   const tap=new T.Group();panel.add(tap);
   tap.add(disk(13.3,107.4,6.92,11,.67,slate));
   const mark=document.createElement("canvas");mark.width=mark.height=320;
   const ct=mark.getContext("2d");ct.strokeStyle="#ffe79b";ct.lineWidth=14;ct.lineCap="round";
   for(let r of [42,80,118]){ct.beginPath();ct.arc(93,160,r,-.82,.82);ct.stroke();}
   ct.fillStyle="#ffe79b";ct.beginPath();ct.arc(93,160,10,0,Math.PI*2);ct.fill();
   const nx=new T.CanvasTexture(mark);nx.colorSpace=T.SRGBColorSpace;
   add(tap,new T.PlaneGeometry(22,22),new T.MeshStandardMaterial({map:nx,transparent:true,alphaTest:.3}),13.3,-107.4,7.285);
   const halo=[];
   for(let i=0;i<4;i++){
     const {x,y}=parts["D"+(313+i)];
     box(x,y,.14,5.9,2.8,.29,solder);
     const material=mat([0x1486e7,0x0fbccc,0x56dac1,0xffb629][i],.47,0,[0x1486e7,0x0fbccc,0x56dac1,0xffb629][i]);
     halo.push(box(x,y,-1.64,3.2,2.8,.18,material,.07));
   }
   const led=[];
   for(let i=0;i<192;i++){
     const {x,y}=parts["D"+(101+i)];
     led.push(box(x,y,.38,.8,1.6,.76,white,.1));
   }
   const ground=add(scene,new T.PlaneGeometry(2000,2000),new T.ShadowMaterial({opacity:.058}),0,0,-.06);
   ground.castShadow=false;
   const key=new T.DirectionalLight(0xfff6eb,1.64);key.position.set(-90,-160,235);scene.add(key);
   key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.00048;key.shadow.normalBias=.045;
   Object.assign(key.shadow.camera,{left:-200,right:200,bottom:-184,top:184,near:10,far:480});
   const fill=new T.DirectionalLight(0xf1f6ff,.76);fill.position.set(140,-55,65);scene.add(fill);
   const ambient=new T.HemisphereLight(0xf6fbff,0xdde9e2,.96);scene.add(ambient);
   window.shot=(view)=>{
     const withFace=view!==2, front=view===0||view===4, split=view===3;
     const magnetic=view>=7, back=view===7||view===8||view===10, dismount=view===8, installed=view===9;
     const live=withFace&&!split&&view!==5&&view!==6&&!back;
     mountGroup.visible=magnetic;
     wall.visible=installed;
     plinth.visible=ground.visible=!installed&&!dismount;
     stand.rotation.x=(installed||dismount?90:78)*Math.PI/180;
     stand.position.set(0,installed||dismount?0:-5,installed||dismount?0:4.6);
     keeper.position.z=-1.6-mount.keeper_height_mm-(dismount?22:0);
     cores.position.z=dismount?-54:0;
     shell.position.z=-1.6-mount.split_mm-(dismount?92:0);
     pads.position.z=dismount?-114:0;
     nuts.position.z=dismount?-123:0;
     for(const obj of fasteners.children)if(obj.name==="bolt"){
       obj.scale.y=magnetic?25/12:1;
       obj.position.z=magnetic?-5.25:1.25;
     }
     memo.visible=view===5||view===10;
     sheetPart.visible=withFace;sheetPart.position.z=split?12:0;
     tap.visible=withFace;tap.position.z=split?61:0;
     for(const light of halo)light.material.emissiveIntensity=view===7?1.3:0;
     trim.visible=withFace; trim.position.z=split?28:0;
     const shades=[0x178aed,0x159eed,0x1baee8,0x13bcdc,0x19d3c6,0x27d7b6,0x65dca6,0xe5da66,0xffb437];
     for(let i=0;i<12;i++){
       const on=live&&i<shades.length;
       lamps[i].visible=withFace && !split && on;
       if(on) lamps[i].material=new T.MeshBasicMaterial({color:shades[i]});
     }
     for(let i=0;i<4;i++)guides[i].material=live&&i===2?amber:frost;
     cover.visible=fasteners.visible=film.visible=withFace;
     cover.position.z=7.25+(split?49:0);
     fasteners.position.z=split?64:0;
     film.position.z=7.25+ft/2+(split?54:0);
     cover.material.vertexColors=view!==4;cover.material.needsUpdate=true;
     cover.material.color.setHex(view===4?0xe3e5de:0xffffff);
     film.visible=withFace && view!==4;
     if(dismount)camera.position.set(-541,385,271);
     else if(installed)camera.position.set(-228,-356,167);
     else if(back)camera.position.set(-155,410,165);
     else if(split)camera.position.set(-452,-294,233);
     else if(view===5)camera.position.set(-110,-475,177);
     else if(view===6)camera.position.set(228,-351,187);
     else camera.position.set(front?-32:-164,front?-385:-370,front?155:218);
     camera.fov=split?22:dismount?19:(view===10?27.8:installed?24:24.5); camera.updateProjectionMatrix();
     camera.lookAt(installed?-7:0,dismount?60:back?12:split?-25:6,split?79:view===5||view===10?81:70);
     if(back){fill.position.set(43,140,183);fill.intensity=1.55;}
     else {fill.position.set(140,-55,65);fill.intensity=.82;}
     const rows=[0,0,0,0x1800,0x183c,0x1800,0,0,0x420,0x3e0,0x40,0];
     pigment.ctx.fillStyle=split?"#d2dcd8":"#879997";
     pigment.ctx.fillRect(0,0,fw,fh);
     lit.ctx.fillStyle="#000";lit.ctx.fillRect(0,0,fw,fh);
     for(let i=0;i<192;i++){
        const active=live&&!!(rows[Math.floor(i/16)]&(1<<(15-i%16)));
        led[i].material=active?amber:white;
        if(split)continue;
        const {x,y}=parts["D"+(101+i)];
        for(const {ctx} of (active?[pigment,lit]:[pigment])){
          ctx.fillStyle=ctx===lit.ctx?"#ffab11":active?"#cc7820":"#4b5a5b";
          ctx.beginPath();ctx.roundRect(x-fx-ww/2,y-fy-wh/2,ww,wh,.25);ctx.fill();
        }
     }
     lit.tex.needsUpdate=pigment.tex.needsUpdate=true;
     renderer.render(scene,camera);
     return renderer.domElement.toDataURL('image/png').split(',')[1];
   };
 },{parts:JSON.parse(fs.readFileSync(path.join(dir,board))).parts,mount:JSON.parse(fs.readFileSync(path.join(dir,"M3.json"))),screen:JSON.parse(fs.readFileSync(path.join(dir,"dimensions.json"))).screen});
 for (let i of (process.argv.length>2?process.argv.slice(2).map(Number):[0,1,2,3,4,5,6,7,8,9,10])) {
   let data=await page.evaluate((i)=>window.shot(i),i);
   const names=["Nod-front","Nod-angle","Nod-bare","Nod-exploded","Nod-plain","Nod-note","Nod-off","Nod-M3-back","Nod-M3-parts","Nod-M3-wall","Nod-M3-note"];
   fs.writeFileSync(path.join(artwork,names[i]+".png"),Buffer.from(data,'base64'));
 }
 } finally {await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
