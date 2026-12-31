const $ = selector => document.querySelector(selector)
const fmt = n => n.toLocaleString('en-US',{maximumFractionDigits:2})
const num = x => x != null && String(x).trim() !== '' && Number.isFinite(Number(x))
const label = x => String(x ?? '').trim() || '(Missing)'
const month = x => /^\d{4}[-/.](0[1-9]|1[012])\b/.test(x) ? x.slice(0,7).replace(/[/.]/,'-') : ''
const unique = list => [...new Set(list)].sort()
const safe = x => String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
function add(parent,tag,text,cls){
  const el=document.createElement(tag)
  if(text!=null) el.textContent=text
  if(cls) el.className=cls
  parent.append(el)
  return el
}
function select(parent,title,values,initial){
  const el=add(add(parent,'label',title),'select')
  for(const v of values) el.add(new Option(v,v))
  if(initial!=null) el.value=initial
  return el
}
function cards(parent,items,sla=false){
  const panel=add(parent,'div',null,sla?'':'cases')
  if(sla) panel.id='metrics'
  for(const [key,v] of items) add(add(panel,'article',key),'strong',v)
}
function plot(parent,title,traces,layout={}){
  const box=add(parent,'section')
  add(box,'h2',title)
  const chart=add(box,'div',null,'plot')
  Plotly.newPlot(chart,traces,{margin:{l:55,r:15,t:20,b:80},font:{family:'Segoe UI',color:'#47516b'},
    colorway:['#7253d3','#168364','#dc7946','#2292be','#a54a93','#3c648d','#a57926','#814455','#242239'],
    legend:{orientation:'h'},xaxis:{type:'category',automargin:true},...layout},
    {responsive:true,displaylogo:false,displayModeBar:false})
}
function table(parent,cols,rows,title,indices=cols.map((_,i)=>i)){
  const box=add(parent,'section')
  add(box,'h2',title)
  const pager=add(box,'div',null,'pager')
  const prev=add(pager,'button','Previous'), info=add(pager,'span'), next=add(pager,'button','Next')
  const tbl=add(add(box,'div',null,'scroll'),'table')
  let page=0
  function draw(){
    tbl.replaceChildren()
    const head=add(tbl,'tr')
    indices.forEach(i=>add(head,'th',cols[i]))
    for(const row of rows.slice(page*10,page*10+10)){
      const tr=add(tbl,'tr')
      indices.forEach(i=>add(tr,'td',row[i]))
    }
    info.textContent=(page+1)+' / '+Math.ceil(rows.length/10)
    prev.disabled=!page
    next.disabled=(page+1)*10>=rows.length
  }
  prev.onclick=()=>{page--;draw()}
  next.onclick=()=>{page++;draw()}
  draw()
}
function exportRows(parent,cols,rows){
  const btn=add(parent,'button','Download CSV')
  btn.className='export'
  btn.onclick=()=>{
    const line=row=>cols.map((_,i)=>{
      let v=String(row[i]??'')
      if(typeof row[i]==='string' && /^\s*[=+@-]/.test(v)) v="'"+v
      return '"'+v.replaceAll('"','""')+'"'
    }).join(',')
    const url=URL.createObjectURL(new Blob(['\ufeff',line(cols),'\r\n',rows.map(line).join('\r\n')],{type:'text/csv'}))
    const a=document.createElement('a')
    a.href=url
    a.download='filtered-data.csv'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(url),30000)
  }
}
function group(rows,key){
  const map=new Map()
  for(const row of rows){
    const k=key(row)
    if(!map.has(k)) map.set(k,[])
    map.get(k).push(row)
  }
  return map
}
function average(values){
  const list=values.filter(num)
  return list.length?list.reduce((a,b)=>a+Number(b),0)/list.length:null
}
function procurement(root,cols,rows){
  const idx=c=>cols.indexOf(c)
  const mgr=idx('Procurement Manager'), tag=idx('Overall Tag'), usage=idx('SLA % Used')
  const m=cols.length, missing='Missing closure date'
  cols.push('Order Closure Month')
  rows.forEach(r=>r[m]=month(r[idx('Order Closure Actual Date')])||missing)
  const panel=add(root,'section',null,'filters')
  const filters=[mgr,idx('category'),m].map(i=>{
    const el=select(panel,cols[i],unique(rows.map(r=>label(r[i]))))
    el.multiple=true
    el.size=3
    el.selectedIndex=-1
    return [i,el]
  })
  const red=add(add(panel,'label','Red only '),'input')
  red.type='checkbox'
  const reset=add(panel,'button','Clear filters')
  const result=add(root,'div')
  reset.onclick=()=>{filters.forEach(([,el])=>el.selectedIndex=-1);red.checked=false;render()}
  function render(){
    result.replaceChildren()
    let data=red.checked?rows.filter(r=>r[tag]==='Red'):rows
    for(const [i,el] of filters){
      const selected=new Set(Array.from(el.selectedOptions,o=>o.value))
      if(selected.size) data=data.filter(r=>selected.has(label(r[i])))
    }
    const n=data.length, breaches=data.filter(r=>r[tag]==='Red').length
    cards(result,[['Indents',fmt(n)],['Within SLA',n?((1-breaches/n)*100).toFixed(1)+'%':'N/A'],
      ['Red breaches',fmt(breaches)],[missing,fmt(data.filter(r=>r[m]===missing).length)]],true)
    if(!n) return add(result,'p','No matching records.')
    const charts=add(result,'div',null,'charts')
    const tags=group(data,r=>r[tag])
    function bars(key){
      return Object.entries({Green:'#13845c',Yellow:'#eab308',Red:'#d73943'}).flatMap(([name,color])=>{
        if(!tags.has(name)) return []
        const counts=group(tags.get(name),key)
        return [{type:'bar',name,marker:{color},x:[...counts.keys()],y:[...counts.values()].map(v=>v.length)}]
      })
    }
    plot(charts,'Indents by procurement manager',bars(r=>label(r[mgr])),{barmode:'stack'})
    plot(charts,'SLA usage · 10-point bins',bars(r=>Math.floor(r[usage]*10+1e-8)*10),
      {barmode:'stack',xaxis:{type:'linear',ticksuffix:'%'}})
    const months=group(data.filter(r=>r[m]!==missing),r=>r[m])
    const x=[...months.keys()].sort()
    if(x.length) plot(result,'Average ageing by closure month · days',cols.flatMap((c,i)=>{
      if(!c.endsWith(' Ageing')) return []
      return [{type:'scatter',mode:'lines+markers',name:c.slice(0,-7),x,
        y:x.map(k=>average(months.get(k).map(r=>c==='Total Ageing' && r[i]===0 && !r[idx('Indent Approved Date')]?null:r[i])))}]
    }))
    else add(result,'p','No dated records for the monthly chart.')
    exportRows(result,cols,data)
    table(result,cols,data,'Filtered indents')
    table(result,cols,data,'Delay breakdown',cols.flatMap((c,i)=>/Indent No|Delay|Raise|Closure/.test(c)?[i]:[]))
  }
  panel.onchange=render
  render()
}
function explore(root,cols,rows){
  const numbers=[],dates=[],categories=[]
  cols.forEach((c,i)=>{
    const sample=rows.slice(0,500).map(r=>r[i]).filter(v=>v!=null && v!=='')
    if(sample.length && sample.every(num)) numbers.push(c)
    else if(sample.some(month)) dates.push(c)
    else categories.push(c)
  })
  const panel=add(root,'section',null,'builder-controls')
  const by=select(panel,'Group by',cols,categories.find(c=>/^(region|category|team|overall tag|status)$/i.test(c))||categories[0])
  const metric=select(panel,'Measure',['Count rows',...numbers])
  const calc=select(panel,'Calculation',['Sum','Average'])
  const date=select(panel,'Monthly trend',['None',...dates],dates[0])
  const include=select(root,'Include groups (none selected shows all)',[])
  include.multiple=true
  const result=add(root,'div')
  function update(){
    include.replaceChildren()
    for(const v of unique(rows.map(r=>label(r[by.selectedIndex])))) include.add(new Option(v,v))
    render()
  }
  function render(){
    result.replaceChildren()
    const i=by.selectedIndex, j=metric.selectedIndex?cols.indexOf(metric.value):-1
    calc.disabled=j<0
    const selected=new Set(Array.from(include.selectedOptions,o=>o.value))
    const data=selected.size?rows.filter(r=>selected.has(label(r[i]))):rows
    const aggregate=list=>j<0?list.length:calc.selectedIndex?average(list.map(r=>r[j])):list.reduce((s,r)=>s+(num(r[j])?Number(r[j]):0),0)
    const title=j<0?'Row count':calc.value+' of '+metric.value
    const groups=group(data,r=>label(r[i]))
    cards(result,[['Rows',fmt(data.length)],['Groups',fmt(groups.size)],j<0?['Columns',cols.length]:[title,fmt(aggregate(data)??0)]])
    const top=[...groups].map(([k,v])=>[k,aggregate(v)]).sort((a,b)=>b[1]-a[1]).slice(0,12).reverse()
    const d=date.selectedIndex?cols.indexOf(date.value):-1
    const charts=add(result,'div',null,d>=0||j>=0?'charts':'')
    plot(charts,title+' by '+cols[i]+' · Top 12',[{type:'bar',orientation:'h',x:top.map(v=>v[1]),y:top.map(v=>safe(v[0]))}],
      {xaxis:{type:'linear'},yaxis:{type:'category',automargin:true}})
    if(d>=0){
      const trend=group(data,r=>month(r[d]))
      trend.delete('')
      const x=[...trend.keys()].sort()
      plot(charts,title+' by month',[{type:'scatter',mode:'lines+markers',x,y:x.map(k=>aggregate(trend.get(k))),line:{color:'#168364'}}])
    }else if(j>=0){
      const vals=data.map(r=>r[j]).filter(num).map(Number)
      const low=vals.reduce((a,b)=>Math.min(a,b),Infinity),high=vals.reduce((a,b)=>Math.max(a,b),-Infinity)
      const step=(high-low)/20||1
      const bins=group(vals,v=>low+Math.min(19,Math.floor((v-low)/step))*step)
      plot(charts,'Distribution of '+metric.value,[{type:'bar',x:[...bins.keys()],y:[...bins.values()].map(v=>v.length),marker:{color:'#168364'}}],{xaxis:{type:'linear'}})
    }
    exportRows(result,cols,data)
    table(result,cols,data,'Matching rows')
  }
  by.onchange=update
  for(const el of [metric,calc,date,include]) el.onchange=render
  update()
}
function load(file){
  const root=$(file?'#custom':'#proc'), status=root.parentNode.querySelector('[role=status]')
  root.reader?.terminate()
  root.replaceChildren()
  if(file) $('#sheets').hidden=true
  if(file && (file.size>25*1024**2 || !/\.(xlsx|xlsm|csv)$/i.test(file.name))){
    status.textContent='Choose a supported file up to 25 MB.'
    return
  }
  const worker=root.reader=new Worker('web/read.js')
  status.textContent=file?'Reading '+file.name+'…':'Loading the sample workbook (11 MB)…'
  worker.onerror=()=>{status.textContent='Unable to open workbook. Reload to retry.'}
  worker.onmessage=({data})=>{
    if(data.error){status.textContent=data.error;return}
    if(data.names){
      if(file){
        const sheets=$('#sheets select')
        sheets.replaceChildren()
        data.names.forEach(n=>sheets.add(new Option(n)))
        $('#sheets').hidden=data.names.length<2
        sheets.onchange=()=>{
          root.replaceChildren()
          status.textContent='Reading worksheet…'
          worker.postMessage({index:sheets.selectedIndex})
        }
      }
      return
    }
    status.textContent=file?file.name:'Select one or more values in each list. Use Clear filters to show all records.'
    root.replaceChildren()
    if(!file) worker.terminate()
    ;(file?explore:procurement)(root,data.cols,data.rows)
  }
  worker.postMessage(file?{file}:{url:'../procurementtracker_tagged_full_indents_data.xlsx'})
}
$('#file').onchange=e=>{if(e.target.files.length)load(e.target.files[0]);e.target.value=''}
$('.drop').ondragover=e=>e.preventDefault()
$('.drop').ondrop=e=>{e.preventDefault();if(e.dataTransfer.files.length)load(e.dataTransfer.files[0])}
function route(){
  const page=['#upload','#dashboard'].includes(location.hash)?location.hash:'#home'
  document.querySelectorAll('main').forEach(el=>el.hidden='#'+el.id!==page)
  document.querySelectorAll('nav a').forEach(el=>el.classList.toggle('active',el.hash===page))
  if(page==='#dashboard' && !$('#proc').reader) load()
  window.scrollTo(0,0)
  window.dispatchEvent(new Event('resize'))
}
window.onhashchange=route
route()

