const $ = (id) => document.getElementById(id);
let session = null, timer = null, busy = false, lastSeq = 0;
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || '通信に失敗しました。');
  return result;
}
function fail(error) { $('error').textContent=error.message; $('error').hidden=false; }
function clearError() { $('error').hidden=true; }
function count() { $('count').textContent=`${$('conversation').value.length.toLocaleString()} / 8,000`; }
async function loadStyles(){
  const result=await api('/api/styles');
  const options=result.styles.map(style=>{
    const option=document.createElement('option');
    option.value=style.id;option.textContent=style.label;
    option.dataset.bpm=style.default_bpm??'';option.title=style.description;
    return option;
  });
  $('style').replaceChildren(...options);
  $('style').value='auto';$('bpm').value='';
  $('bpm').min=result.bpm_min;$('bpm').max=result.bpm_max;
}
$('style').addEventListener('change',()=>{$('bpm').value=$('style').selectedOptions[0].dataset.bpm;});
$('conversation').addEventListener('input',count);
$('sample').onclick=()=>{$('conversation').value='A：今日も仕事、長かったね。\nB：でも帰り道の夕焼けが最高だった。\nA：明日は少し早く帰ろう。\nB：駅前でラーメンでも食べようよ。';count();};
$('draft').onclick=async()=>{clearError();$('draft').disabled=true;try{$('lyrics').value=(await api('/api/lyrics',{conversation:$('conversation').value})).lyrics;}catch(e){fail(e);}finally{$('draft').disabled=false;}};
function setBusy(value){busy=value;$('generate').disabled=value;$('stop').hidden=!value||!session;}
async function poll(){
  try {
    const result=await api(`/api/sessions/${session}/events?since=${lastSeq}`);
    for(const event of result.events) lastSeq=Math.max(lastSeq,event.seq);
    const states={created:'生成の準備中',queued:'生成待ち',running:'ラップを生成中。省メモリ構成では数分以上かかる場合があります。',pausing:'一時停止中',paused:'生成が一時停止しました。',stopped:'生成を停止しました。',complete:'ラップが完成しました。',failed:'音源生成に失敗しました。'};
    $('status').textContent=states[result.status]||result.status;
    if(result.status==='failed'&&result.events.length===256){timer=setTimeout(poll,0);return;}
    if(['complete','failed','stopped','paused'].includes(result.status)){
      setBusy(false);
      if(result.status==='complete'){
        const url=`/api/sessions/${session}/flac`;
        $('audio').src=url;$('audio').hidden=false;$('download').href=url;$('download').hidden=false;
        $('track-title').textContent='会話が、ラップになった。';
      } else if(result.status==='failed'){
        const errors=result.events.filter(e=>e.event==='error');
        fail(new Error(errors.at(-1)?.message||'ACE Music のログを確認してください。'));
      }
      return;
    }
    timer=setTimeout(poll,2000);
  }catch(e){fail(e);$('status').textContent='接続を再確認中…';timer=setTimeout(poll,5000);}
}
$('generate').onclick=async()=>{
  clearError();if(busy)return;session=null;setBusy(true);$('audio').hidden=true;$('download').hidden=true;
  try{
    const health=await api('/api/health');
    if(!health.connected||health.info.readiness!=='ready')throw new Error('ACE Music の準備ができていません。起動スクリプトを実行し、モデルの読み込み完了後に再試行してください。');
    const payload={lyrics:$('lyrics').value,style:$('style').value,voice:$('voice').value,duration:Number($('duration').value)};
    if($('bpm').value.trim()!=='')payload.bpm=Number($('bpm').value);
    const result=await api('/api/generate',payload);
    session=result.id;lastSeq=0;if(!session)throw new Error('生成IDが返されませんでした。');
    $('stop').hidden=false;
    const chosen=[...$('style').options].find(option=>option.value===result.selected_style);
    $('selection').textContent=`${chosen?.textContent||result.selected_style} · ${result.selected_bpm} BPM`;
    $('track-title').textContent='言葉に、ビートを。';poll();
  }catch(e){setBusy(false);fail(e);}
};
$('stop').onclick=async()=>{if(!session)return;clearError();$('stop').disabled=true;try{await api(`/api/sessions/${session}/stop`,{});}catch(e){fail(e);}finally{$('stop').disabled=false;}};
async function health(){try{const r=await api('/api/health');$('connection').textContent=r.connected?`ACE Music · ${r.info.readiness==='ready'?'接続済み':r.info.readiness}`:'ACE Music · 未接続';}catch{$('connection').textContent='接続を確認できません';}}
health();setInterval(health,15000);
loadStyles().catch(fail);
