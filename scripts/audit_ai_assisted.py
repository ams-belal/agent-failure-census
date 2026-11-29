import re, json, collections
import pyarrow.parquet as pq
rows=[]
for line in open("results/audit.md"):
    m=re.match(r'\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|\s*(\w+)\s*\|',line)
    if m:
        n,rid,task,tf,idx,outc=m.groups()
        first=int(re.match(r'\s*(\d+)',idx).group(1))
        tot=re.search(r'\((\d+) total\)',idx)
        count=int(tot.group(1)) if tot else len(re.findall(r'\d+',idx))
        rows.append(dict(n=int(n),rid=rid,task=task,file=tf,first=first,claimed=count,outcome=outc))
EDIT=re.compile(r'```\s*\n(edit\s+\d+:\d+\s*\n.*?\nend_of_edit)\s*\n```',re.S)
OPEN=re.compile(r'\(Open file: ([^)]+)\)')
WRITE=re.compile(r'```\s*\n(?:edit\s|create\s|.*\bsed\s+-i|.*>\s*\S|.*\bmv\s|.*\brm\s|.*\bgit\s+(?:checkout|apply|reset|stash))',re.S)
def getrow(shard,row):
    pf=pq.ParquetFile("data/raw/"+shard)
    start=0
    for g in range(pf.metadata.num_row_groups):
        n=pf.metadata.row_group(g).num_rows
        if row < start+n:
            t=pf.read_row_group(g,columns=["instance_id","target","exit_status","trajectory"])
            r=t.slice(row-start,1).to_pylist()[0]; del t; return r
        start+=n
    raise IndexError(row)
def norm(s): return re.sub(r'\s+',' ',s).strip()
out=[]
for r in rows:
    shard,row=r["rid"].split(":"); rec=getrow(shard,int(row))
    T=rec["trajectory"]; notes=[]
    ok_task = rec["instance_id"]==r["task"]
    m=EDIT.search(T[r["first"]]["text"]) if T[r["first"]]["role"]=="ai" else None
    if not m: out.append((r,False,"no edit command at first index",None)); continue
    base=norm(m.group(1))
    # open file before first attempt
    openf=None
    for j in range(r["first"]-1,-1,-1):
        o=OPEN.search(T[j]["text"]) if T[j]["role"]=="user" else None
        if o: openf=o.group(1).strip(); break
    # walk consecutive attempts
    i=r["first"]; attempts=0; rejected=0; extra_writes=[]; files=set()
    last=i
    while i < len(T):
        msg=T[i]
        if msg["role"]!="ai": i+=1; continue
        e=EDIT.search(msg["text"])
        if e and norm(e.group(1))==base:
            attempts+=1; last=i
            obs=T[i+1]["text"] if i+1<len(T) else ""
            if "NOT been applied" in obs or "introduced new syntax error" in obs: rejected+=1
            o=OPEN.search(obs); 
            if o: files.add(o.group(1).strip())
            i+=1; continue
        if e:  # a different edit ends the run
            break
        if WRITE.search(msg["text"]): extra_writes.append(i)
        # non-writing action between attempts allowed; stop if next identical never comes
        nxt=[k for k in range(i+1,min(len(T),i+7)) if T[k]["role"]=="ai" and EDIT.search(T[k]["text"]) and norm(EDIT.search(T[k]["text"]).group(1))==base]
        if not nxt: break
        i+=1
    same_file = openf==r["file"] and (not files or files=={r["file"]})
    if r["outcome"]=="missed": outc_ok = rec["target"] is False
    elif r["outcome"]=="unclear": outc_ok = rec["target"] is True
    else: outc_ok = rec["target"] is True
    fits = ok_task and attempts>=4 and same_file and rejected>=min(attempts,4)-0 and not extra_writes and outc_ok
    notes=f"attempts={attempts} (claimed {r['claimed']}); rejected_obs={rejected}; open_file_ok={same_file}; writes_between={extra_writes or 'none'}; target={rec['target']}; exit={rec['exit_status']}"
    out.append((r,fits,notes,None))
for r,fits,notes,rec in out:
    print(r["n"], "FIT" if fits else "CHECK", r["rid"], notes)
json.dump([(r,fits,notes) for r,fits,notes,_ in out],open("/tmp/audit_out.json","w"))
