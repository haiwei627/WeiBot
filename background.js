chrome.action.onClicked.addListener(async tab => {
  try {
    const u = new URL(tab.url);
    if (!['https:', 'http:'].includes(u.protocol)) return;
    const origin = `${u.protocol}//${u.hostname}/*`;
    if (!(await chrome.permissions.request({origins:[origin]}))) return;
    await chrome.scripting.unregisterContentScripts({ids:['webwork']}).catch(()=>{});
    await chrome.scripting.registerContentScripts([{id:'webwork', matches:[origin], js:['content.js'],runAt:'document_idle'}]);
    await chrome.scripting.executeScript({target:{tabId:tab.id},files:['content.js']});
    await chrome.action.setBadgeText({text:'ON'});
  } catch(e) { console.error(e); await chrome.action.setBadgeText({text:'ERR'}); }
});
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  if (!sender.tab || !['correct','incorrect','unanswered'].includes(msg.status)) return;
  fetch('http://127.0.0.1:8765/result',{method:'POST',headers:{'Content-Type':'application/json','X-DeskGhost':'deskghost-local-demo-7f3a9c'},body:JSON.stringify({status:msg.status})})
    .then(r=>{if(!r.ok) throw Error('HTTP '+r.status); reply({ok:true});})
    .catch(e=>reply({ok:false,error:String(e)}));
  return true;
});
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  if (!sender.tab || msg.type !== 'deskghost-face-poll') return;
  const query = new URLSearchParams({session:String(msg.session||''),after:String(Number(msg.cursor)||0)});
  fetch('http://127.0.0.1:8765/face-events?'+query,{headers:{'X-DeskGhost':'deskghost-local-demo-7f3a9c'},cache:'no-store'})
    .then(r=>{if(!r.ok) throw Error('HTTP '+r.status); return r.json();})
    .then(data=>reply({ok:true,...data})).catch(e=>reply({ok:false,error:String(e)}));
  return true;
});
