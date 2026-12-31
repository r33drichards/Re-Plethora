"""Turn the three verified bibliography lists into a navigable, offline citation map."""
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Each key is a prefix in the corresponding source bibliography.
PAPERS = [
    ("ruler","Ruler-SI","2612.43788","Evaluation decisions",[
        ("Swe-trail","SWE-Trail","Collect trajectories at consequential choices","2611.02074"),
        ("Same signal","DIAL","Test when search helps","2605.06908"),
        ("Proplay","ProPlay","Check expected inventory changes","2606.12780"),
        ("Deep Reinforcement","Statistical Precipice","Separate training and layout variance","2108.13264"),
    ]),
    ("variance","Adaptive allocation","2612.43785","Measurement and data design",[
        ("Generalizing verifiable","IFBench","Hold out whole instruction rules","2507.02833"),
        ("ProEval","ProEval","Find new training failures","2604.23099"),
        ("Resolution diagnostics","Resolution Diagnostics","Size a paired comparison","2605.30315"),
        ("Trajectory-aware","Trajectory-Aware Selection","Pick diverse development sites","2609.24928"),
        ("On the performance of the neyman","Small Pilots","Avoid unstable repeat allocations","2206.04643"),
        ("Speculative evaluation","Speculative Evaluation","Pool related repeat estimates","2609.28560"),
        ("CELEUS","CELEUS","Use valid sequential intervals","2606.20820"),
    ]),
    ("search","SWE-Xplorer","2612.44936","Alternatives and verification",[
        ("Web-shepherd","Web-Shepherd","Keep alternate valid actions","2505.15277"),
        ("Weboperator","WebOperator","Protect irreversible actions","2512.12692"),
        ("Swe-smith","SWE-smith","Verify each generated change","2504.21798"),
        ("Dars","DARS","Revisit consequential decisions","https://aclanthology.org/2025.acl-long.973/"),
        ("Swe-replay","SWE-Replay","Branch at a checkpoint","2601.22129"),
        ("Tree search for language","Tree Search","Separate proposal and evaluation","2407.01476"),
    ]),
]


def render_map():
    cards,options,rows=[],[],[]
    for i,(source,parent,arxiv,theme,choices) in enumerate(PAPERS,2):
        entries=json.loads((HERE/(source+"-refs.json")).read_text())
        options.append(f'<option value="{source}">{parent} ({len(entries)})</option>')
        lines=[]
        for start,name,desc,identifier in choices:
            [record]=[r for r in entries if r["title"].lower().startswith(start.lower())]
            dest = identifier if identifier.startswith("https:") else "https://arxiv.org/abs/"+identifier
            record.update(direct=dest,selected=True)
            lines.append(f'<a class="branch" href="{dest}"><strong>{escape(name)} →</strong><span>{desc}</span></a>')
        cards.append(f'<article><small>{len(entries)} entries</small><h3><a href="https://arxiv.org/abs/{arxiv}">{parent} →</a></h3><p>{theme}</p><a href="#p{i-1}">Read the notes ↓</a><div class="tree">{"".join(lines)}</div></article>')
        for r in entries:
            direct = f'<a href="{escape(r["direct"])}">Open work →</a>' if r.get("direct") else ""
            label="* " if r.get("selected") else ""
            rows.append(f'<tr data-source="{source}"><td><strong>{label}{escape(r["title"])}</strong><br>{escape(r["authors"])} · {escape(r["year"])}</td><td>{parent}</td><td><a href="{escape(r["link"])}">Citation →</a><br>{direct}</td></tr>')
    assert len(rows)==114
    return f"""<section id="links"><small>Bibliography / 3 citing papers · 114 entries</small>
<h2>Which paper cites which work?</h2>
<p>Read down each column. The paper at the top cites every work beneath it. Open a title to read the source, or jump to the notes for the turtle experiment.</p>
<div class="map">{''.join(cards)}</div>
<details><summary>Browse all 114 reference entries</summary>
<p>The bibliography includes tools, datasets, books and papers. A shared reference counts once per citing paper. * marks one of the 17 works discussed below. “Citation” opens the parent bibliography at the entry or PDF page.</p>
<div class="entry"><input id="q" type="search" aria-label="Filter references by title or author" placeholder="Search titles or authors"><select id="which" aria-label="Citing paper"><option value="">All three papers</option>{''.join(options)}</select><output id="n">114 matches</output></div>
<div class="wide ref"><table><thead><tr><th>Referenced work</th><th>Cited by</th><th>Evidence</th></tr></thead><tbody id="entries">{''.join(rows)}</tbody></table></div></details></section>"""


STYLE = """
.map{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin-bottom:26px}
article{background:#fff;border:1px solid var(--rule);border-radius:10px;padding:22px 16px}
article h3{margin:7px 0 0}article p{line-height:1.4;font-size:14px;color:#44615c;margin:4px 0 10px}
article a{font-size:14px}article h3 a{font-size:21px;text-decoration:none}
.tree{margin:22px 0 0 4px;padding-left:16px;border-left:2px solid #99c5ae;display:grid;gap:15px}
.branch{position:relative;line-height:1.38;text-decoration:none}
.branch:before{content:'';position:absolute;top:9px;left:-16px;width:12px;border-top:2px solid #99c5ae}
.branch span{display:block;color:#2d4342;font-size:14px;margin-top:2px}
.entry{display:flex;gap:10px;flex-wrap:wrap;align-items:center;padding:10px 0}
.entry input,.entry select{font:inherit;background:white;color:var(--ink);border-radius:5px;border:1px solid #8ba698;padding:8px;max-width:100%}
summary{font-size:19px;color:var(--deep);font-weight:620;cursor:pointer}
.ref{max-height:580px;background:white}.ref th{position:sticky;top:0}.ref td:first-child{font-weight:400;width:62%}
@media(max-width:850px){.map{grid-template-columns:1fr}}
"""
SCRIPT = """
<script>
const query=document.getElementById('q'),paper=document.getElementById('which');
function filter(){
 let count=0;
 const words=query.value.trim().toLowerCase().split(/\\s+/);
 for (const r of document.querySelectorAll('#entries tr')){
  r.hidden=Boolean(paper.value && r.dataset.source!==paper.value) || words.some(w=>!r.textContent.toLowerCase().includes(w));
  if(!r.hidden) count++;
 }
 document.getElementById('n').value=count+' matches';
}
query.addEventListener('input',filter);paper.addEventListener('change',filter);
</script>
"""
