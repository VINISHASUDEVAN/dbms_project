// Basic script for tab switching and small helpers
function toggle(id){
  const el=document.getElementById(id); if(!el) return; el.style.display = (el.style.display==='none')?'block':'none';
}
