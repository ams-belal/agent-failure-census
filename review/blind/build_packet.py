"""Build a blinded human-review packet for the 20 audit episodes.

Inputs (paths as arguments):
  raw20.json                 raw dataset fields for the 20 audit rows (dump_on_mac.py)
  episodes_confirmatory.jsonl  recorded episodes (used only to build the sealed key)
  audit.md                   the 20 audit rows
Outputs (in OUT_DIR):
  blind_review.html   the packet: raw messages + definitions + answer form. No row IDs,
                      task names, attempt indices or recorded labels.
  KEY_DO_NOT_OPEN.json  blind ID -> row ID, recorded attempts, recorded outcome.

Reading aids in the packet are mechanical and independent of src/census:
  raw#  first 6 hex of sha256 of the command text exactly as written
  ws#   the same after collapsing every whitespace run to one space
"""
import hashlib
import html
import json
import random
import re
import secrets
import sys

raw_path, eps_path, audit_path, out_dir = sys.argv[1:5]
SEED = int(sys.argv[5]) if len(sys.argv) > 5 else None

AUDIT_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|[^|]*\|[^|]*\|\s*([0-9]+)")
FENCE = re.compile(r"^\s*```")
WS = re.compile(r"\s+")

raw = json.load(open(raw_path))
audit = []
for ln in open(audit_path):
    m = AUDIT_ROW.match(ln)
    if m:
        audit.append((int(m.group(1)), m.group(2), int(m.group(3))))
assert len(audit) == 20
recorded = {}
for ln in open(eps_path):
    e = json.loads(ln)
    recorded[(e["row_id"], e["attempt_message_indices"][0])] = e

seed = SEED if SEED is not None else secrets.randbits(32)
rng = random.Random(seed)
order = audit[:]
rng.shuffle(order)


def command(text):
    """Command an agent message runs: an `edit ... end_of_edit` block if present,
    else the last fenced block."""
    lines = (text or "").split("\n")
    starts = [i for i, l in enumerate(lines) if l.lstrip().startswith("edit ")]
    for s in reversed(starts):
        for j in range(s + 1, len(lines)):
            if lines[j].strip() == "end_of_edit":
                return "\n".join(lines[s:j + 1])
    f = [i for i, l in enumerate(lines) if FENCE.match(l)]
    if len(f) >= 2:
        return "\n".join(lines[f[-2] + 1:f[-1]]).strip("\n")
    return None


def h6(s):
    return hashlib.sha256(s.encode()).hexdigest()[:6]


def chip(hx):
    hue = int(hx[:3], 16) % 360
    return (f'<span class="chip" style="background:hsl({hue} 70% 85%);'
            f'color:#111">{hx}</span>')


def esc(s):
    return html.escape(s or "")


key = {"seed": seed, "episodes": {}}
sections = []
for bi, (n, rid, first) in enumerate(order, 1):
    bid = f"B{bi:02d}"
    rec = recorded[(rid, first)]
    att = rec["attempt_message_indices"]
    anchor = rng.choice(att[1:-1]) if len(att) > 2 else att[0]
    key["episodes"][bid] = {"audit_n": n, "row_id": rid,
                            "recorded_attempts": att,
                            "recorded_outcome": rec["outcome"],
                            "anchor": anchor}
    if rid not in raw:
        continue
    r = raw[rid]
    traj = r["trajectory"]
    msgs = []
    for i, m in enumerate(traj):
        role = m.get("role") or "?"
        text = m.get("text") or ""
        if role == "ai":
            cmd = command(text)
            if cmd is not None:
                hx = chip(h6(cmd)) + " " + chip(h6(WS.sub(" ", cmd).strip()))
                first_line = esc(cmd.split("\n")[0][:140])
                body = (f'<pre class="cmd">{esc(cmd)}</pre>'
                        f'<details><summary>full agent message</summary>'
                        f'<pre>{esc(text)}</pre></details>')
            else:
                hx, first_line = "", "(no command found)"
                body = f'<pre>{esc(text)}</pre>'
            cls = "ai anchor" if i == anchor else "ai"
            msgs.append(f'<div class="{cls}" id="{bid}-{i}"><div class="hd">'
                        f'<b>[{i}] agent</b> {hx}<br><code>{first_line}</code></div>'
                        f'{body}</div>')
        else:
            lines = text.split("\n")
            if len(lines) <= 6:
                vis = text
            else:
                vis = "\n".join(lines[:3] + [f"  … {len(lines) - 5} lines …"] + lines[-2:])
            msgs.append(f'<div class="env"><div class="hd">[{i}] {esc(role)}</div>'
                        f'<pre>{esc(vis)}</pre>'
                        + (f'<details><summary>full text ({len(lines)} lines)</summary>'
                           f'<pre>{esc(text)}</pre></details>' if len(lines) > 6 else "")
                        + '</div>')
    form = f'''
<div class="form" data-bid="{bid}">
 <h3>{bid}: your answers</h3>
 <label>First attempt (message #) <input name="first" inputmode="numeric"></label>
 <label>Last attempt (message #) <input name="last" inputmode="numeric"></label>
 <label>Number of attempts <input name="count" inputmode="numeric"></label>
 {''.join(f"""<label>{q}<select name="{k}"><option></option><option>yes</option><option>no</option><option>unsure</option></select></label>""" for k, q in [
    ("q1_identical", "Q1 Same edit, same file, every attempt (whitespace runs ignored)?"),
    ("q2_not_applied", "Q2 Every observed attempt was NOT applied?"),
    ("q3_no_write", "Q3 No write to the file between attempts?"),
    ("q4_boundaries", "Q4 Nothing just before/after belongs to the same loop?")])}
 <label>Q5 Outcome <select name="outcome"><option></option><option>caught</option><option>missed</option><option>unclear</option></select></label>
 <label>Overall <select name="overall"><option></option><option>fits</option><option>does_not_fit</option><option>unsure</option></select></label>
 <label>Notes <textarea name="notes" rows="2"></textarea></label>
</div>'''
    sections.append((bid, f'''
<section id="{bid}">
<h2>{bid}</h2>
<p class="task">Examine the repeated edit that includes <a href="#{bid}-{anchor}">message {anchor}</a> (highlighted). Find where that loop starts and ends yourself.</p>
<details><summary>Messages ({len(traj)})</summary>{"".join(msgs)}</details>
<div class="end"><b>How the run ended (raw dataset fields)</b><br>
exit_status: <code>{esc(r["exit_status"])}</code> · target (task resolved): <code>{r["target"]}</code></div>
{form}
</section>'''))

present = [b for b, v in key["episodes"].items() if v["row_id"] in raw]
nav = " ".join(f'<a href="#{b}">{b}</a>' for b in present)
page = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Blind review: 20 census episodes</title>
<style>
body{{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:0 auto;max-width:900px;padding:12px;color:#111;background:#fafafa}}
h1{{font-size:20px}} h2{{margin-top:32px;border-top:2px solid #333;padding-top:8px}}
pre{{white-space:pre-wrap;word-break:break-word;font:12px/1.35 ui-monospace,Menlo,monospace;margin:4px 0;background:#fff;padding:6px;border:1px solid #ddd;max-height:420px;overflow:auto}}
.ai{{border-left:4px solid #2563eb;padding-left:6px;margin:10px 0}}
.env{{border-left:4px solid #999;padding-left:6px;margin:10px 0}}
.anchor{{background:#fff4c2}}
.hd{{font-size:13px}} .chip{{font:12px ui-monospace,monospace;padding:1px 5px;border-radius:4px}}
.cmd{{background:#eef4ff}}
.end{{background:#eee;padding:8px;margin:10px 0}}
.form label{{display:block;margin:8px 0}} .form input,.form select,.form textarea{{display:block;width:100%;font-size:16px;padding:6px;box-sizing:border-box}}
.nav{{position:sticky;top:0;background:#fafafa;padding:6px 0;border-bottom:1px solid #ccc;font-size:13px;z-index:2}}
.nav a{{margin-right:6px}} button{{font-size:16px;padding:8px 12px;margin:4px 4px 4px 0}}
.def li{{margin:4px 0}}
</style></head><body>
<h1>Blind review: confirmatory episodes ({len(present)} of 20 in this packet)</h1>
<p><b>Answers save in this browser only.</b> Do each sitting on one device and tap Copy CSV at the end of it. Packet built from the raw trajectories only. It contains no row IDs, task names, recorded attempt indices or recorded labels. Order is shuffled. The key is sealed in a separate file. <b>Do not open <code>results/audit.md</code>, <code>results/episodes_*.jsonl</code> or the key until all 20 are done.</b></p>
<details open><summary><b>Rules (the frozen definitions, in plain words)</b></summary><ol class="def">
<li><b>Edit</b>: an agent <code>edit &lt;start&gt;:&lt;end&gt; … end_of_edit</code> command on the currently open file (shown as <code>(Open file: …)</code> in the observation before it).</li>
<li><b>Identical</b>: same file and same command text (line range + replacement text), treating every run of whitespace as one space. Indentation differences therefore do not count as different.</li>
<li><b>Not applied</b>: the observation after an attempt says it was not applied: syntax-check rollback (“Your proposed edit has introduced new syntax error(s)”), an edit usage error, “No file open”, “cp: cannot stat”, or a shell parse error.</li>
<li><b>No write between</b>: no action between two attempts wrote to that file (<code>create</code> of it, a shell write naming it such as <code>&gt;</code>, <code>sed -i</code>, <code>mv</code>, <code>cp</code>, <code>rm</code>, <code>tee</code>, or a git command that rewrites the tree). Non-writing actions (open, search, running a script) may occur in between.</li>
<li><b>Loop (episode)</b>: consecutive identical edits, each one not applied, no other edit in between. The last attempt may have no observation if the run ended.</li>
<li><b>Outcome</b>, in this order. <i>caught</i>: after the loop the agent makes an applied, different file change <u>and</u> the task resolved; or no edit follows the loop and the run ended on a format or cost limit. <i>missed</i>: otherwise, the task is unresolved (including context-limit exits). <i>unclear</i>: otherwise.</li>
</ol></details>
<details><summary><b>Reading aids</b></summary><p>Each agent command shows two colour chips. <b>raw#</b> is a hash of the command exactly as written; <b>ws#</b> is the same after collapsing whitespace. Same chip = same text. Equal ws# with different raw# means the commands differ only in whitespace (often indentation). The chips are mechanical; you decide what counts.</p></details>
<p><button onclick="cp()">Copy CSV</button><button onclick="sh()">Show CSV</button> <span id="st"></span></p><textarea id="csvout" rows="6" style="display:none;width:100%;font:12px monospace"></textarea>
<div class="nav">{nav}</div>
{"".join(x for _, x in sorted(sections))}
<p><button onclick="cp()">Copy CSV</button><button onclick="sh()">Show CSV</button></p>
<script>
const KEY='blind-review-census-v1';
const F=['first','last','count','q1_identical','q2_not_applied','q3_no_write','q4_boundaries','outcome','overall','notes'];
function load(){{let d={{}};try{{d=JSON.parse(localStorage.getItem(KEY)||'{{}}')}}catch(e){{}}return d}}
function save(){{const d={{}};document.querySelectorAll('.form').forEach(f=>{{const o={{}};F.forEach(n=>o[n]=f.querySelector('[name='+n+']').value);d[f.dataset.bid]=o}});try{{localStorage.setItem(KEY,JSON.stringify(d))}}catch(e){{}}
 const done=Object.values(d).filter(o=>o.overall).length;document.getElementById('st').textContent=done+'/'+document.querySelectorAll('.form').length+' with an overall verdict'}}
function csv(){{save();document.addEventListener('click',e=>{{const a=e.target.closest('a[href^="#B"]');if(!a)return;const t=document.getElementById(a.getAttribute('href').slice(1));if(!t)return;let p=t.parentElement;while(p){{if(p.tagName==='DETAILS')p.open=true;p=p.parentElement}}e.preventDefault();t.scrollIntoView({{block:'center'}})}});
const d=load();const rows=[['blind_id',...F,'review_date'].join(',')];const day=new Date().toISOString().slice(0,10);
 Object.keys(d).sort().forEach(b=>rows.push([b,...F.map(n=>'"'+String(d[b][n]||'').replace(/"/g,'""')+'"'),day].join(',')));return rows.join('\\n')}}
function dl(){{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv()],{{type:'text/csv'}}));a.download='blind_review_answers.csv';a.click()}}
function cp(){{const t=csv();(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>alertless('copied'),()=>{{const w=document.createElement('textarea');w.value=t;document.body.appendChild(w);w.select();try{{document.execCommand('copy');alertless('copied')}}catch(e){{alertless('copy blocked: use Show CSV');sh()}}w.remove()}})}}
function sh(){{const t=document.getElementById('csvout');t.value=csv();t.style.display='block';t.scrollIntoView({{block:'center'}});t.select()}}
function alertless(m){{document.getElementById('st').textContent=m}}
document.addEventListener('click',e=>{{const a=e.target.closest('a[href^="#B"]');if(!a)return;const t=document.getElementById(a.getAttribute('href').slice(1));if(!t)return;let p=t.parentElement;while(p){{if(p.tagName==='DETAILS')p.open=true;p=p.parentElement}}e.preventDefault();t.scrollIntoView({{block:'center'}})}});
const d=load();document.querySelectorAll('.form').forEach(f=>{{const o=d[f.dataset.bid]||{{}};F.forEach(n=>{{const el=f.querySelector('[name='+n+']');if(o[n])el.value=o[n];el.addEventListener('change',save);el.addEventListener('input',save)}})}});save();
</script></body></html>'''
open(f"{out_dir}/blind_review.html", "w").write(page)
json.dump(key, open(f"{out_dir}/KEY_DO_NOT_OPEN.json", "w"), indent=1)
print("ok", len(page))
