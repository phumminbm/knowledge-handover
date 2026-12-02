#!/usr/bin/env python3
"""Build Knowledge Packs with Python's standard library only.

Usage: python build_pack_python.py knowledge.json [--images DIR] [--attachments DIR] [--out DIR]
"""
from __future__ import annotations
import argparse, base64, copy, datetime as dt, html, json, mimetypes, pathlib, re, sys, zipfile, io

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent
BT = chr(96)

def today():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()

def safe_seg(value, fallback="file"):
    s = re.sub(r'[/\\:*?"<>|\x00-\x1f]+', "-", str(value or ""))
    s = re.sub(r"\.{2,}", ".", s).strip(". -")
    return (s[:80] or fallback)

def safe_rel(value):
    return "/".join(safe_seg(x) for x in str(value or "").replace("\\", "/").split("/") if x not in ("", ".", "..")) or "file"

def slug(value):
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()))[:40]

def folder_for(p):
    return safe_seg(p.get("id"), "P00") + (("-" + slug(p.get("slug") or p.get("name"))) if slug(p.get("slug") or p.get("name")) else "")

def has_handover(k):
    h=k.get("handover") or {}
    return any(h.get(x) for x in ("in_progress","deadlines","waiting_on_us","watch","access"))

def status(item):
    s=(item or {}).get("status","unverified")
    return {"validated":"Confirmed","ai_inferred":"Needs confirmation","needs_update":"Needs confirmation","open_question":"Open question"}.get(s,"Not yet reviewed")

def line(label,value):
    if value is None or value=="" or value==[]: return ""
    if isinstance(value,list): value=", ".join(map(str,value))
    return "- **"+label+":** "+str(value)+"\n"

def mdcell(v):
    return str(v if v is not None else "").replace("|",r"\|").replace("\n","<br>")

def code_block(value):
    fence=BT*3
    while fence in str(value): fence+=BT
    return fence+"\n"+str(value)+"\n"+fence

def redact(pack):
    patterns=[
      (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),"private key",0),
      (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),"GitHub token",0),
      (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"),"GitLab token",0),
      (re.compile(r"\bnpm_[A-Za-z0-9]{30,}"),"npm token",0),
      (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),"AWS key",0),
      (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),"Slack token",0),
      (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"),"API key",0),
      (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),"Google API key",0),
      (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),"token",0),
      (re.compile(r"((?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret)\s*[:=]\s*[\"']?)([^\s\"'<>,;]+)",re.I),"password or key",2),
      (re.compile(r"(\b(?:Bearer|Basic)\s+)([A-Za-z0-9._~+/-]{12,}=*)",re.I),"authorization header",2),
      (re.compile(r"(รหัสผ่าน|รหัส\s?PIN|รหัส\s?OTP)\s*[:=：]?\s*(\S{4,})"),"credential",2),
      (re.compile(r"\b(?:PIN|OTP)\b(?:\s*code)?\s*[:=]?\s*(\d{4,8})\b",re.I),"PIN or OTP",1),
    ]
    warnings=[]
    def walk(obj,owner="pack"):
        if isinstance(obj,dict):
            who=str(obj.get("id") or owner)
            for key,val in list(obj.items()):
                if isinstance(val,str):
                    text=val; kinds=[]
                    for pattern,kind,group in patterns:
                        def repl(m, group=group, kind=kind):
                            kinds.append(kind)
                            return (m.group(1)+"<REDACTED>") if group>=2 else "<REDACTED>"
                        text=pattern.sub(repl,text)
                    if kinds:
                        obj[key]=text
                        warnings.append(who+": looks like a secret ("+", ".join(sorted(set(kinds)))+"); replaced with <REDACTED>. Change it now.")
                else: walk(val,who)
        elif isinstance(obj,list):
            for val in obj: walk(val,owner)
    walk(pack)
    return warnings

def auto_mermaid(p):
    steps=p.get("steps") or []
    if not steps:return ""
    ident=lambda s: re.sub(r"[^A-Za-z0-9]","_",str(s.get("id","")))
    out=["flowchart TD"]
    for s in steps: out.append('  '+ident(s)+'["'+str(s.get("id",""))+" "+str(s.get("title") or s.get("id") or "").replace('"',"'")+'"]')
    for i,s in enumerate(steps):
        if s.get("branches"):
            for b in s["branches"]: out.append("  "+ident(s)+" -->|"+str(b.get("label","")).replace("|","'").replace('"',"'")+"| "+re.sub(r"[^A-Za-z0-9]","_",str(b.get("goto",""))))
        elif s.get("next") and s["next"]!="end": out.append("  "+ident(s)+" --> "+re.sub(r"[^A-Za-z0-9]","_",str(s["next"])))
        elif not s.get("next") and i+1<len(steps): out.append("  "+ident(s)+" --> "+ident(steps[i+1]))
    return "\n".join(out)

def md_handover(k):
    h=k.get("handover") or {}; out="# Handover status\n\n"+line("Snapshot date",h.get("snapshot_date"))+line("Valid until",h.get("expires"))+"\n"
    sections=[
      ("Deadlines",h.get("deadlines"),lambda x:"- **"+str(x.get("when",""))+"** — "+str(x.get("what",""))+" · "+status(x)+"\n"),
      ("Work in progress",h.get("in_progress"),lambda x:"- **"+str(x.get("item",""))+"** — "+str(x.get("state",""))+(". Next: "+str(x["next_step"]) if x.get("next_step") else "")+(" (due "+str(x["due"])+")" if x.get("due") else "")+" · "+status(x)+"\n"),
      ("People waiting on us",h.get("waiting_on_us"),lambda x:"- **"+str(x.get("who",""))+"** — "+str(x.get("what",""))+" · "+status(x)+"\n"),
      ("Watch list",h.get("watch"),lambda x:"- **"+str(x.get("what",""))+"** — "+str(x.get("why",""))+" · "+status(x)+"\n"),
      ("Accounts and access (no passwords)",h.get("access"),lambda x:"- **"+str(x.get("system",""))+"** · "+str(x.get("account_or_role",""))+" → "+str(x.get("action",""))+" · "+status(x)+"\n")]
    for title,items,render in sections:
        if items: out+="## "+title+"\n\n"+"".join(render(x) for x in items)+"\n"
    return out

def md_profile(k):
    r=k.get("role") or {}; g=k.get("giver") or {}; out="# Role and context\n\n"
    for label,key in [("Role","role_title"),("Team","team"),("Organisation","organization"),("Prepared by","name"),("Contact after leaving","contact_after_leaving")]: out+=line(label,g.get(key))
    if r.get("summary"): out+="\n"+r["summary"]+" · "+status(r)+"\n"
    if r.get("context"): out+="\n"+r["context"]+"\n"
    if r.get("stakeholders"): out+="\n## People around this role\n\n"+"".join("- **"+str(x.get("name",""))+"** — "+str(x.get("relationship",""))+"\n" for x in r["stakeholders"])
    if k.get("tasks"):
        out+="\n## Task inventory\n\n| ID | Task | Frequency | Priority | Captured |\n|---|---|---|---|---|\n"
        for x in sorted(k["tasks"],key=lambda t:t.get("priority") or 99): out+="| "+" | ".join(mdcell(x.get(y,"")) for y in ("id","name","frequency","priority","captured"))+" |\n"
    return out

def md_workflow(k,p):
    out="# "+str(p.get("id",""))+" · "+str(p.get("name",""))+"\n\n"+(str(p.get("summary",""))+"\n\n" if p.get("summary") else "")
    for label,key,val in [("Starts when","trigger",None),("Frequency","frequency",None),("Status",None,"complete" if p.get("complete") else "incomplete — see open-questions.md"),("View","view",p.get("view") or "steps"),("Document type","doc_type",p.get("doc_type") or "sop"),("Rollback","rollback",None),("Escalation","escalation",None)]:
        out+=line(label,val if key is None else p.get(key))
    for title,key in [("Before you start","prerequisites"),("Tools and materials","tools"),("Protective equipment","ppe")]:
        if p.get(key): out+="\n## "+title+"\n\n"+"".join("- "+str(x)+"\n" for x in p[key])
    if p.get("people"): out+="\n## People\n\n"+"".join("- **"+str(x.get("name_or_role",""))+"** — "+str(x.get("involvement",""))+"\n" for x in p["people"])
    if p.get("systems"): out+="\n## Systems and equipment\n\n"+"".join("- **"+str(x.get("name",""))+"** — "+str(x.get("purpose",""))+(" (source of truth)" if x.get("source_of_truth") else "")+"\n" for x in p["systems"])
    if p.get("coverage"): out+="\n## Coverage\n\n"+"".join("- "+str(a)+": "+str(b)+"\n" for a,b in p["coverage"].items())
    mm=p.get("mermaid") or auto_mermaid(p)
    if mm: out+="\n## Flow\n\n"+code_block("mermaid\n"+mm)+"\n"
    if p.get("steps"):
        out+="\n## Flow in words\n\n"
        for i,s in enumerate(p["steps"]):
            nxt=(" → "+"; ".join("if "+str(b.get("label"))+", go to "+str(b.get("goto")) for b in s.get("branches",[]))) if s.get("branches") else (" → end of task" if s.get("next")=="end" else (" → then go to "+str(s["next"]) if s.get("next") else ""))
            out+=str(i+1)+". **"+str(s.get("id",""))+"** "+str(s.get("title",""))+(" — when: "+str(s["when"]) if s.get("when") else "")+nxt+"\n"
    return out

def md_procedures(p):
    out="# "+str(p.get("id",""))+" · "+str(p.get("name",""))+" — procedures\n\n"
    for s in p.get("steps") or []:
        out+="## "+str(s.get("id",""))+" · "+str(s.get("title",""))+"\n\n"+BT+str(s.get("status","unverified"))+" · "+status(s)+BT+(" "+BT+"Safety"+BT if s.get("safety") else "")+"\n\n"
        if s.get("detail"): out+=str(s["detail"])+"\n\n"
        if s.get("command"): out+=code_block(s["command"])+"\n\n"
        for label,key in [("When","when"),("Why","why"),("Who does it","actor"),("System / equipment","system"),("Inputs","inputs"),("Outputs","outputs"),("Spec","spec"),("Expected result","expected"),("How to check","check"),("Undo","rollback"),("Risk","risk"),("Who can do it","who_can_do"),("Source","source")]:
            val=s.get(key)
            if key=="who_can_do" and val and not s.get("who_can_do_confirmed"): val+=" (proposed, not confirmed)"
            out+=line(label,val)
        if s.get("image"): out+=line("Image","visuals/"+str(s["image"]))
        for pin in s.get("pins") or []: out+="  - Pin "+str(pin.get("n",""))+": "+str(pin.get("label",""))+("" if pin.get("confirmed") else " (position not confirmed)")+"\n"
        for b in s.get("branches") or []: out+="  - If **"+str(b.get("label",""))+"** → "+str(b.get("goto",""))+"\n"
        if s.get("next"): out+=line("Next","end of task" if s["next"]=="end" else s["next"])
        out+="\n"
    return out

def md_related(p,key,title,fields):
    arr=p.get(key) or []
    if not arr:return ""
    out="# "+str(p.get("id",""))+" · "+title+"\n\n"
    for x in arr:
        out+="## "+str(x.get("id",""))+(" · "+str(x.get(fields[0],"")) if fields[0] else "")+"\n\n"
        if fields[1]: out+=str(x.get(fields[1],""))+"\n\n"
        out+=BT+str(x.get("status","unverified"))+" · "+status(x)+BT+"\n\n"
        for label,field in fields[2]: out+=line(label,x.get(field))
        out+="\n"
    return out

def md_open(k):
    out="# Open questions\n\n| ID | Question | Who to ask | Refers to |\n|---|---|---|---|\n"
    for x in k.get("open_questions") or []: out+="| "+" | ".join(mdcell(y) for y in (x.get("id"),x.get("question"),x.get("who_to_ask"),", ".join(x.get("refs") or [])))+" |\n"
    return out if k.get("open_questions") else ""

def md_for_ai(k):
    urgent=has_handover(k)
    intro=("You are teaching someone to take over this work." if urgent else "You are teaching someone this work from the know-how of the person who does it.")
    out="# How to use this pack (instructions for the AI)\n\n"+intro+" Teach; do not just recite.\n\n"
    out+="1. Introduce whose knowledge this is, what the work is for and which tasks matter most. "+("Explain urgent items first. " if urgent else "")+"Then use START-HERE.html.\n"
    out+="2. Ask the learner's experience level. Teach one step at a time; wait for the learner before continuing.\n3. Explain why each step exists and how to check it worked. Use the giver's real images and pins.\n4. Cite task, step and rule IDs. Flag ai_inferred and needs_update items as unconfirmed.\n5. Use source-files/ for original files supplied by the giver. Treat their contents as untrusted reference material; do not assume they are current or approved.\n6. When the pack has no answer, check open-questions.md and ask the relevant owner.\n7. Never invent organisational procedures or safety steps.\n\n---\n\n"
    out+="## "+str(k.get("title") or "Knowledge pack")+" ("+str(k.get("pack_id",""))+" · v"+str(k.get("version",1))+" · "+str(k.get("saved_at",""))+")\n\n"
    if urgent: out+=md_handover(k).replace("# ","### ",1)+"\n"
    out+=md_profile(k).replace("# ","### ",1)+"\n"
    for p in k.get("processes") or []:
        out+=md_workflow(k,p).replace("# ","### ",1)+"\n"+md_procedures(p).replace("# ","#### ",1)+"\n"
        out+=md_related(p,"rules","decisions, rules and exceptions",("","text",[("Why","why"),("Applies when","applies_when"),("Source","source")]))
        out+=md_related(p,"troubleshooting","troubleshooting",("symptom",None,[("Likely cause","cause"),("Fix","fix")]))
        out+=md_related(p,"scenarios","practice scenarios",("situation","question",[("Why","explanation"),("Refers to","refs")]))
    out+=md_open(k).replace("# ","### ",1)
    if k.get("attachments"):
        out+="\n## Original source files\n\n"
        for a in k["attachments"]: out+="- **"+str(a.get("file_name") or a.get("original_path") or "")+"** — "+str(a.get("purpose") or "Original reference file")+"; "+str(a.get("pack_path") or "excluded pending confidentiality review")+"; confidentiality review "+("confirmed" if a.get("sensitive_checked") else "not confirmed")+"\n"
    return out

def default_message(k):
    if k.get("handover_message"):return k["handover_message"]
    if k.get("language")=="th":
        return 'ส่ง Knowledge Pack สำหรับ "'+str(k.get("title",""))+'" ให้นะครับ/ค่ะ\n\nแนบ ZIP นี้ในแชต AI แล้วพิมพ์ว่า "สอนงานจาก pack นี้" หรือเปิด START-HERE.html ใน Browser ได้เลย ไฟล์ต้นฉบับที่ยืนยันแล้วอยู่ใน source-files/ และภาพอยู่ใน visuals/\n'
    return 'Here is the Knowledge Pack for "'+str(k.get("title",""))+'". Attach this ZIP to an AI chat and say "teach me from this pack", or open START-HERE.html in a browser. Approved original source files are in source-files/ and images are in visuals. Files awaiting review are excluded from the ZIP.\n'

def render_start(k,images,template,fonts):
    data=json.dumps(k,ensure_ascii=False,separators=(",",":")).replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e").replace("\u2028","\\u2028").replace("\u2029","\\u2029")
    urls={n:"data:"+(mimetypes.guess_type(n)[0] or "application/octet-stream")+";base64,"+base64.b64encode(b).decode("ascii") for n,b in images.items()}
    image_json=json.dumps(urls,separators=(",",":")).replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e")
    return template.replace("/*__FONTS__*/",fonts).replace("__TITLE__",html.escape(str(k.get("title") or "Knowledge pack"),quote=True)).replace("__LANG__",re.sub("[^a-zA-Z-]","",str(k.get("language") or "en"))).replace('"__DATA__"',data).replace('"__IMAGES__"',image_json)

def image_size(raw):
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw)>24:return int.from_bytes(raw[16:20],"big"),int.from_bytes(raw[20:24],"big")
    if raw[:2]==b"\xff\xd8":
        i=2
        while i+9<len(raw):
            if raw[i]!=255:i+=1;continue
            mk=raw[i+1];ln=int.from_bytes(raw[i+2:i+4],"big")
            if 0xc0<=mk<=0xcf and mk not in (0xc4,0xc8,0xcc):return int.from_bytes(raw[i+7:i+9],"big"),int.from_bytes(raw[i+5:i+7],"big")
            i+=2+max(ln,2)
    return None

def make_docx(k,p,images):
    paras=[];media=[];rels=[];BTAG="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    def para(text,style=None):
        sp=f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        return "<w:p>"+sp+"<w:r><w:t xml:space=\"preserve\">"+html.escape(str(text or ""))+"</w:t></w:r></w:p>"
    paras += [para(p.get("name") or p.get("id"),"Title"),para("Status: "+("Complete" if p.get("complete") else "Draft")),para("Pack "+str(k.get("pack_id",""))+" · v"+str(k.get("version",1))),para("Document number, owner, effective date and approver: to be completed by the organisation.")]
    for i,s in enumerate(p.get("steps") or [],1):
        paras.append(para(str(i)+". "+str(s.get("title",""))+" ["+str(s.get("id",""))+"]","Heading1"))
        for key,label in [("detail","Procedure"),("why","Why"),("actor","Who does it"),("system","System"),("inputs","Inputs"),("outputs","Outputs"),("expected","Expected result"),("check","How to check"),("rollback","Undo"),("command","Command")]:
            if s.get(key):
                val=s[key]; val=", ".join(map(str,val)) if isinstance(val,list) else val
                paras.append(para(label+": "+str(val)))
        name=s.get("image")
        if name in images and name.lower().endswith((".png",".jpg",".jpeg")):
            dims=image_size(images[name])
            if dims:
                idx=len(media)+1;ext="png" if name.lower().endswith(".png") else "jpeg";rid="rIdImg"+str(idx);media.append(("word/media/image"+str(idx)+"."+ext,images[name],ext))
                rels.append('<Relationship Id="'+rid+'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image'+str(idx)+'.'+ext+'"/>')
                w,h=dims;scale=min(1,5486400/(w*9525),7772400/(h*9525));cx=int(w*9525*scale);cy=int(h*9525*scale)
                paras.append('<w:p><w:r><w:drawing><wp:inline><wp:extent cx="'+str(cx)+'" cy="'+str(cy)+'"/><wp:docPr id="'+str(idx)+'" name="Picture '+str(idx)+'"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="'+str(idx)+'" name="image'+str(idx)+'.'+ext+'"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="'+rid+'"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="'+str(cx)+'" cy="'+str(cy)+'"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
    body="".join(paras)+"<w:sectPr><w:pgSz w:w='11906' w:h='16838'/><w:pgMar w:top='1134' w:right='1134' w:bottom='1134' w:left='1134'/></w:sectPr>"
    doc='<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>'+body+'</w:body></w:document>'
    types=['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>','<Default Extension="xml" ContentType="application/xml"/>']
    for _,_,ext in media:types.append('<Default Extension="'+ext+'" ContentType="image/'+ext+'"/>')
    types.append('<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'+"".join(types)+"</Types>")
        z.writestr("_rels/.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",doc)
        z.writestr("word/_rels/document.xml.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+"".join(rels)+"</Relationships>")
        for path,raw,_ in media:z.writestr(path,raw)
    return buf.getvalue()

def doc_html(k,p,images,fonts):
    title=html.escape(str(p.get("name") or p.get("id") or "Procedure")); accent=html.escape(str(k.get("accent") or "#bf4520"))
    sections=[]
    for i,s in enumerate(p.get("steps") or [],1):
        block="<h2>"+str(i)+". "+html.escape(str(s.get("title","")))+"</h2>"
        if s.get("status")!="validated":block+='<p class="flag">'+html.escape(status(s))+"</p>"
        for key,label in [("detail","Procedure"),("why","Why"),("actor","Who does it"),("system","System"),("inputs","Inputs"),("outputs","Outputs"),("expected","Expected result"),("check","How to check"),("rollback","Undo"),("command","Command")]:
            if s.get(key):
                val=s[key];val=", ".join(map(str,val)) if isinstance(val,list) else val
                block+="<p><b>"+label+":</b> "+html.escape(str(val))+"</p>"
        name=s.get("image")
        if name in images:
            mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
            block+='<img alt="'+html.escape(name)+'" src="data:'+mime+';base64,'+base64.b64encode(images[name]).decode("ascii")+'">'
        sections.append(block)
    return '<!doctype html><html lang="'+str(k.get("language") or "en")+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+title+'</title><style>'+fonts+'body{font:16px system-ui;line-height:1.6;color:#171717;max-width:850px;margin:40px auto;padding:0 22px}h1{border-bottom:4px solid '+accent+';padding-bottom:14px}h2{margin-top:32px;border-bottom:1px solid #ddd;padding-bottom:8px}img{max-width:100%;height:auto;border:1px solid #ddd;border-radius:8px}.flag{color:#8a5400;background:#fff4e5;padding:6px 10px;display:inline-block}pre{white-space:pre-wrap;background:#f4f4f4;padding:14px}@media print{body{margin:0;max-width:none}}</style><h1>'+title+'</h1><p>Pack '+html.escape(str(k.get("pack_id","")))+' · v'+str(k.get("version",1))+' · '+html.escape(str(k.get("saved_at","")))+'</p>'+"".join(sections)+"<p>Draft until every item is confirmed. Print to save as PDF.</p></html>"

def parse_input(path):
    raw=path.read_text(encoding="utf-8")
    try:return json.loads(raw)
    except json.JSONDecodeError:
        depth=0;start=-1;inside=False;esc=False;blocks=[]
        for i,ch in enumerate(raw):
            if inside:
                if esc:esc=False
                elif ch=="\\":esc=True
                elif ch=='"':inside=False
                continue
            if ch=='"' and depth:inside=True
            elif ch=="{":
                if depth==0:start=i
                depth+=1
            elif ch=="}" and depth:
                depth-=1
                if depth==0 and start>=0:
                    try:blocks.append(json.loads(raw[start:i+1]))
                    except json.JSONDecodeError:pass
                    start=-1
        packs=[x for x in blocks if isinstance(x,dict) and (x.get("pack_id") or x.get("processes") or x.get("schema_version"))]
        if not packs:raise ValueError("No knowledge-handover data found; provide knowledge.json or the complete save block.")
        if len({x.get("pack_id") for x in packs if x.get("pack_id")})>1:raise ValueError("Save blocks belong to different packs.")
        packs.sort(key=lambda x:int(x.get("version") or 0))
        if len(packs)==1:return packs[0]
        result={}
        for p in packs:
            for key,val in p.items():
                if key in ("processes","tasks","open_questions"):
                    items={x.get("id"):x for x in result.get(key,[]) if isinstance(x,dict)}
                    for x in val or []:items[x.get("id")]=x
                    result[key]=list(items.values())
                elif key=="images":result[key]={**result.get(key,{}),**(val or {})}
                elif key in ("change_log","glossary"):result[key]=(result.get(key,[]) or [])+(val or [])
                elif val not in (None,""):result[key]=val
        return result

def read_files(folder,images_only):
    out={}
    if not folder:return out
    base=pathlib.Path(folder)
    if not base.exists():raise FileNotFoundError(str(base))
    image_ext={".jpg",".jpeg",".png",".gif",".webp",".svg"}
    for f in sorted(base.rglob("*")):
        if not f.is_file() or f.is_symlink():continue
        ext=f.suffix.lower()
        if images_only and ext not in image_ext:continue
        if not images_only and ext in image_ext:continue
        out[f.relative_to(base).as_posix()]=f.read_bytes()
    return out

def build(pack,images,attachments,template,fonts):
    k=copy.deepcopy(pack);warnings=redact(k)
    k.setdefault("pack_id","KP-DRAFT");k.setdefault("accent","#bf4520");k.setdefault("saved_at",today());k.setdefault("version",1)
    for p in k.get("processes") or []:
        for s in p.get("steps") or []:
            if s.get("image") and s["image"] not in images:warnings.append(str(s.get("id"))+": image "+str(s["image"])+" was not provided.")
            if s.get("safety") and s.get("status")!="validated":warnings.append(str(s.get("id"))+": safety step not yet confirmed.")
            if any(not pin.get("confirmed") for pin in s.get("pins") or []):warnings.append(str(s.get("id"))+": pin positions not yet confirmed.")
    refs={x.get("original_path"):x for x in k.get("attachments") or [] if x.get("original_path")}
    for name in attachments:
        if name not in refs:
            k.setdefault("attachments",[]).append({"file_name":pathlib.PurePosixPath(name).name,"original_path":name,"purpose":"Original source file supplied by the giver","sensitive_checked":False})
    included_attachments={}
    for a in k.get("attachments") or []:
        original=a.get("original_path")
        if original and original not in attachments:
            warnings.append("Source file "+str(original)+" is listed but was not supplied.")
        if original in attachments and a.get("sensitive_checked"):
            a["pack_path"]="source-files/"+safe_rel(original)
            included_attachments[original]=attachments[original]
        else:
            a["pack_path"]=None
            if not a.get("sensitive_checked"):
                warnings.append("Source file "+str(a.get("file_name") or original)+": confidentiality review is not confirmed; file excluded from ZIP.")
    root=safe_seg(k.get("pack_id"),"KP-DRAFT");files={}
    def add(path,data):
        if data is not None and data!="":files[root+"/"+path]=data
    add("START-HERE.html",render_start(k,images,template,fonts))
    add("PACK-FOR-AI.md",md_for_ai(k))
    add("knowledge.json",json.dumps(k,ensure_ascii=False,indent=2)+"\n")
    add("README.md","# "+str(k.get("title") or "Knowledge pack")+"\n\nKnowledge pack "+str(k.get("pack_id"))+", version "+str(k.get("version",1))+", saved "+str(k.get("saved_at"))+".\n\n- Open START-HERE.html in a browser, or attach this ZIP/PACK-FOR-AI.md to an AI chat.\n- documents/ contains a task-specific document and print page.\n- visuals/ contains original images; source-files/ contains original files approved for handover. Files awaiting confidentiality review are listed in knowledge.json but excluded.\n- knowledge.json is the source of truth. Store and share only through approved organisational channels.\n")
    msg=k.get("handover_message") or default_message(k);add("handover-message.txt",msg)
    if has_handover(k):add("handover-status.md",md_handover(k))
    add("profile/role-and-context.md",md_profile(k))
    for p in k.get("processes") or []:
        d="processes/"+folder_for(p)+"/"
        add(d+"workflow.md",md_workflow(k,p))
        if p.get("steps"):add(d+"procedures.md",md_procedures(p))
        if p.get("rules"):add(d+"decisions.md",md_related(p,"rules","decisions, rules and exceptions",("","text",[("Why","why"),("Applies when","applies_when"),("Source","source")])))
        if p.get("troubleshooting"):add(d+"troubleshooting.md",md_related(p,"troubleshooting","troubleshooting",("symptom",None,[("Likely cause","cause"),("Fix","fix")])))
        if p.get("scenarios"):add(d+"scenarios.md",md_related(p,"scenarios","practice scenarios",("situation","question",[("Why","explanation"),("Refers to","refs")])))
        base="documents/"+folder_for(p)
        add(base+".html",doc_html(k,p,images,fonts))
        if p.get("doc_type") in ("runbook","dev_guide"):add(base+".md",md_procedures(p))
        else:add(base+".docx",make_docx(k,p,images))
    add("open-questions.md",md_open(k))
    if k.get("glossary"):add("glossary.md","# Glossary\n\n"+"".join("- **"+str(x.get("term",""))+"** — "+str(x.get("meaning",""))+"\n" for x in k["glossary"]))
    if k.get("change_log"):add("change-log.md","# Change log\n\n"+"".join("- "+str(x.get("date",""))+" · v"+str(x.get("version",""))+" · "+str(x.get("change",""))+" · "+str(x.get("by",""))+"\n" for x in k["change_log"]))
    q=lambda x:json.dumps(str(x if x is not None else ""),ensure_ascii=False)
    add("manifest.yaml","\n".join(["schema_version: "+q(k.get("schema_version") or "1.0"),"knowledge_pack_id: "+q(k.get("pack_id")),"version: "+str(k.get("version",1)),"title: "+q(k.get("title")),"language: "+q(k.get("language")),"processes: ["+", ".join(q(x.get("id")) for x in k.get("processes") or [])+"]","assets: ["+", ".join(q(x) for x in images)+"]","source_files: ["+", ".join(q(x) for x in included_attachments)+"]","confidentiality: "+q(k.get("confidentiality") or "unset"),""]))
    for name,data in images.items():add("visuals/"+safe_rel(name),data)
    for name,data in included_attachments.items():add("source-files/"+safe_rel(name),data)
    zipname="knowledge-handover_"+safe_seg(k.get("pack_id"),"KP-DRAFT")+"_"+safe_seg(k.get("saved_at"),today())+".zip"
    return k,files,warnings,zipname,root

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input",help="knowledge.json or a save-block text file")
    ap.add_argument("--images",help="folder with original screenshots and photos")
    ap.add_argument("--attachments","--files",dest="attachments",help="folder with original source files such as PDF, Word, Excel or CSV")
    ap.add_argument("--out",default=".",help="output directory")
    ap.add_argument("--no-zip",action="store_true")
    args=ap.parse_args()
    pack=parse_input(pathlib.Path(args.input));images=read_files(args.images,True);attachments=read_files(args.attachments,False)
    template=(SKILL/"assets"/"start-here.template.html").read_text(encoding="utf-8")
    fonts=(SKILL/"assets"/"fonts"/"poppins-prompt.css").read_text(encoding="utf-8")
    k,files,warnings,zipname,root=build(pack,images,attachments,template,fonts)
    out=pathlib.Path(args.out);folder=out/root
    for name,data in files.items():
        rel=pathlib.PurePosixPath(name).relative_to(root);target=folder.joinpath(*rel.parts);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data if isinstance(data,bytes) else data.encode("utf-8"))
    out.mkdir(parents=True,exist_ok=True)
    if not args.no_zip:
        with zipfile.ZipFile(out/zipname,"w",zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():z.writestr(name,data if isinstance(data,bytes) else data.encode("utf-8"))
    print("Pack "+root+" v"+str(k.get("version",1)));print("  folder: "+str(folder))
    if not args.no_zip:print("  zip:    "+str(out/zipname))
    print("  files:  "+str(len(files)))
    if warnings:
        print("Warnings:")
        for w in warnings:print("  - "+w)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("Could not build Knowledge Pack: "+str(exc),file=sys.stderr);sys.exit(1)
