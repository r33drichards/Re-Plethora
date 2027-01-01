"""Create a self-contained reading view. Requires pandoc on the build host."""
from html import escape
from pathlib import Path
from subprocess import check_output
import re

from .citations_map import SCRIPT, STYLE, render_map

HERE = Path(__file__).resolve().parent


def render():
    text = (HERE/"CITATIONS.md").read_text()
    first,*parts = re.split(r"(?m)^## ",text)
    title,lead = first.removeprefix("# ").split("\n",1)
    def markup(s):
        body = check_output(["pandoc","--wrap=none","-f","gfm","-t","html5"],input=s,text=True)
        body = re.sub(r"<colgroup>.*?</colgroup>","",body,flags=re.S)
        return body.replace("<table>",'<div class="wide"><table>').replace("</table>","</table></div>")
    names = ["Field tests","Ruler-SI","Variance reduction","SWE-Xplorer"]
    nav = "".join(f'<a href="#p{i}"><b>0{i+1}</b>{name}</a>' for i,name in enumerate(names))
    head = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TurtleBench • Research notebook</title>
<style>
:root{--ink:#172b2d;--deep:#125748;--bg:#f7f6ef;--rule:#cbd4c9;--teal:#09624d;--mint:#c6f7d0}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 system-ui,sans-serif}
header{background:#133a37;color:white}header div,main,nav{max-width:1000px;margin:auto;padding:42px 34px}
h1,h2{line-height:1.12;font-weight:660;letter-spacing:-.04em}h1{max-width:790px;font-size:clamp(37px,5vw,62px);margin:18px 0}
h2{font-size:clamp(27px,4vw,39px);margin:16px 0 24px}h3{font-size:21px;margin:26px 0 0}
header span,b,small{color:var(--mint);text-transform:uppercase;font:600 13px/1.4 ui-monospace,monospace;letter-spacing:.08em}
nav{padding-block:10px;display:flex;justify-content:space-between;gap:12px;overflow:auto;border-bottom:1px solid var(--rule)}
nav a{white-space:nowrap;font-size:14px;font-weight:650;padding:10px 0;text-decoration:none}a{color:var(--teal);text-underline-offset:3px}
nav b{margin-right:8px;color:#537961}small{color:var(--teal)}a:hover{color:#983d17;text-decoration:underline}
main{padding-top:10px}section{padding:48px 0 38px;border-bottom:1px solid var(--rule)}
p{max-width:80ch}section:first-child p:first-of-type{font-size:21px;line-height:1.52}
ol{padding:0;list-style:none;counter-reset:item}li{background:white;border:1px solid var(--rule);padding:23px 25px 23px 69px;position:relative;border-radius:9px;margin:16px 0}
li:before{counter-increment:item;content:counter(item,decimal-leading-zero);position:absolute;left:20px;top:26px;background:#e0f3e2;color:var(--deep);padding:7px;font:600 14px monospace}
li p{margin:0}li a:first-child{font-weight:650}table{border-collapse:collapse;font:15px/1.5 system-ui,sans-serif;text-align:left;min-width:655px}th{color:white;background:var(--deep)}
th,td{vertical-align:top;padding:15px;border-bottom:1px solid var(--rule)}td:first-child{font-weight:600}.wide{overflow:auto}
footer{padding:20px 0;color:#46605c;font-size:14px}
@media(max-width:580px){header div,main,nav{padding-inline:18px}section{padding-block:25px}li{padding:57px 18px 18px}li:before{top:17px;left:18px}}
@media print{nav{display:none}li{break-inside:avoid}.wide{overflow:visible}table{min-width:0}}
</style></head><body><header id="top"><div><span>TurtleBench &nbsp;/&nbsp; Reading notes &nbsp; · &nbsp; 31 Dec 2026</span>'''
    body = f'<h1>{escape(title)}</h1></div></header><nav>{nav}</nav><main><section id="p0">{markup(lead)}</section>'
    for i,part in enumerate(parts,1):
        h,s = part.split("\n",1)
        body+=f'<section id="p{i}"><small>0{i+1} / {names[i]}</small><h2>{escape(h)}</h2>{markup(s)}<a href="#top">Back to top ↑</a></section>'
    body=body.replace('<nav>','<nav><a href="#links">Citation map</a>').replace('<main>', '<main>'+render_map())
    return head.replace('</style>',STYLE+'</style>')+body+SCRIPT+'<footer>Research notes · No checkpoint was selected using these papers’ results.</footer></main></body></html>\n'


if __name__=="__main__":
    (HERE/"citations.html").write_text(render())
