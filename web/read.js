importScripts('xlsx.js')
let book
onmessage = async ({data}) => {
  try {
    if (data.file || data.url) {
      const source = data.file || await fetch(data.url)
      if (source.ok === false) throw Error()
      const csv = data.file && /\.csv$/i.test(data.file.name)
      book = XLSX.read(await source.arrayBuffer(), {
        dense:true, cellDates:true, cellHTML:false, raw:!!csv, codepage:65001
      })
      postMessage({names:book.SheetNames})
    }
    const sheet = book.Sheets[book.SheetNames[data.index || 0]]
    if (!sheet || !sheet['!ref']) throw Error()
    const {s,e} = XLSX.utils.decode_range(sheet['!ref'])
    if (e.r-s.r > 100000 || (e.r-s.r)*(e.c-s.c+1)>3000000) {
      postMessage({error:'Choose a smaller sheet (100,000 rows and 3 million cells maximum).'})
      return
    }
    const rows = XLSX.utils.sheet_to_json(sheet,{header:1,blankrows:false})
    const header = rows.shift()
    if (!header || !rows.length) throw Error()
    const cols = Array.from({length:e.c-s.c+1},(_,i)=>String(header[i] || 'Column '+(i+1)))
    if (new Set(cols).size !== cols.length) {
      postMessage({error:'Use distinct column names in the first row.'})
      return
    }
    for (const row of rows) row.forEach((v,i)=>{
      if(v instanceof Date) row[i]=[v.getFullYear(),String(v.getMonth()+1).padStart(2,'0'),String(v.getDate()).padStart(2,'0')].join('-')
    })
    postMessage({rows,cols})
  } catch {postMessage({error:'Could not read data. Check the file or choose another worksheet.'})}
}
