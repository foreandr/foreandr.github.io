/* Puts the news desk on the ordinary pages: Provenance and Groundswell. */
{
 const app=document.currentScript.dataset.app,side=document.getElementById('newsdesk'),box=document.getElementById('desk-app'),$=id=>document.getElementById(id);
 const set=(id,v,type)=>{const x=$(id);if(!x)return;x.value=v;x.dispatchEvent(new Event(type,{bubbles:true}));scrollTo({top:0,behavior:'smooth'})};
 const wide=matchMedia('(min-width:1080px)');let desk;
 const make=()=>{desk=Desk.mount(box,{app,theme:'light',scroll:wide.matches?side:null,src:'https://raw.githubusercontent.com/foreandr/foreandr.github.io/desk-data/'+app+'.json',can:f=>f.go,
  goText:f=>f.go.url?'Open the post':f.go.video||f.go.story?'Watch':'Show me',
  go(f){const g=f.go;if(g.url)open(g.url,'_blank','noopener');else if(g.video||g.story)open('https://www.youtube.com/watch?v='+(g.video||g.story),'_blank','noopener');else if(g.q)set('query',g.q,'input');else if(g.theme)set('theme',g.theme,'change')}});
  desk.load();const b=document.createElement('button');b.className='desk-open';b.textContent='Read the findings';b.onclick=()=>{side.classList.add('open');desk.refresh()};box.after(b)};
 document.readyState==='loading'?addEventListener('DOMContentLoaded',make):make();
}
