/* Puts the news desk on the ordinary pages: Provenance and Groundswell. */
{
 const app=document.currentScript.dataset.app,side=document.getElementById('newsdesk'),box=document.getElementById('desk-app'),$=id=>document.getElementById(id);
 const set=(id,v,type)=>{const x=$(id);if(!x)return;x.value=v;x.dispatchEvent(new Event(type,{bubbles:true}));show(false);scrollTo({top:0,behavior:'smooth'})};
 const wide=matchMedia('(min-width:1080px)');let desk;
 const show=on=>{side.classList.toggle('open',on);document.body.classList.toggle('desk-shown',on);if(on){side.scrollTop=0;desk.refresh()}};
 const make=()=>{desk=Desk.mount(box,{app,theme:'light',scroll:side,close:wide.matches?null:()=>show(false),src:'https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/'+app+'.json',can:f=>f.go,
  goText:f=>f.go.url?'Open the post':f.go.video||f.go.story?'Watch':'Show me',
  go(f){const g=f.go;if(g.url)open(g.url,'_blank','noopener');else if(g.video||g.story)open('https://www.youtube.com/watch?v='+(g.video||g.story),'_blank','noopener');else if(g.q)set('query',g.q,'input');else if(g.theme)set('theme',g.theme,'change')}});
  desk.load();const b=document.createElement('button');b.className='page-desk';b.textContent='News desk';b.onclick=()=>show(true);document.body.append(b)};
 document.readyState==='loading'?addEventListener('DOMContentLoaded',make):make();
}
