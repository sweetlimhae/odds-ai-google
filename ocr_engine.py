from __future__ import annotations
import gc, re
from typing import Any
import pandas as pd
import pytesseract
from PIL import Image, ImageFilter, ImageOps
from analyzer import empty_ah, empty_history, empty_one_x_two, empty_ou

ODDS_RE = re.compile(r"(?<!\d)(1\.\d{2}|[2-9]\.\d{2}|1\d\.\d{2})(?!\d)")
LINE_RE = re.compile(r"(?:^|\s)([+-]?\d+(?:\.\d+)?)(?:\s|$)")
TIME_RE = re.compile(r"(?:Jul\.?\s*\d+\s*)?\d{2}:\d{2}", re.I)

def open_small(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((900, 1800), Image.Resampling.LANCZOS)
    return im

def crop_ratio(im,x,y,w,h):
    W,H=im.size
    return im.crop((int(W*x),int(H*y),int(W*(x+w)),int(H*(y+h))))

def ocr(im, psm=6):
    gray=ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1).filter(ImageFilter.SHARPEN)
    bw=gray.point(lambda p:255 if p>150 else 0)
    try:
        return pytesseract.image_to_string(bw, lang="eng", config=f"--oem 3 --psm {psm}", timeout=45)
    finally:
        bw.close(); gray.close()

def odds(t): return [float(x) for x in ODDS_RE.findall(t)]
def classify(t):
    s=t.lower()
    if "handicap" in s: return "AH"
    if "total" in s and ("over" in s or "under" in s): return "O/U"
    if TIME_RE.search(t): return "History"
    return "1X2"

def parse_one(t):
    out={}
    for line in t.splitlines():
        vals=odds(line); low=line.lower()
        if len(vals)>=3:
            if "pinnacle" in low: out["Pinnacle"]=vals[-3:]
            elif "average" in low: out["Average"]=vals[-3:]
    return out

def parse_rows(t):
    out=[]
    for raw in t.splitlines():
        vals=odds(raw); m=LINE_RE.search(raw.strip())
        if m and len(vals)>=2:
            line=float(m.group(1))
            if abs(line)<=20: out.append({"line":line,"a":vals[-2],"b":vals[-1]})
    return list({f"{r['line']}|{r['a']}|{r['b']}":r for r in out}.values())

def parse_history(t):
    out=[]
    for raw in t.splitlines():
        tm=TIME_RE.search(raw); vals=odds(raw)
        if tm and vals: out.append([tm.group(0),"홈",vals[0],vals[1] if len(vals)>1 else None])
    return out

def extract_session(paths, progress=None):
    one=empty_one_x_two(); one_data={}; ah_rows=[]; ou_rows=[]; hist=[]
    total=min(len(paths),10)
    for i,path in enumerate(paths[:10]):
        if progress: progress(i/max(total,1), desc=f"{i+1}/{total} 처리")
        im=main=center=None
        try:
            im=open_small(path)
            main=crop_ratio(im,.02,.10,.96,.82)
            text=ocr(main); kind=classify(text)
            if kind=="1X2": one_data.update(parse_one(text))
            elif kind=="AH":
                for r in parse_rows(text): ah_rows.append([r["line"],r["a"],r["b"],None,None,r["a"],r["b"],None])
            elif kind=="O/U":
                for r in parse_rows(text): ou_rows.append([r["line"],r["a"],r["b"],None,None,r["a"],r["b"]])
            else:
                center=crop_ratio(im,.18,.35,.68,.40); hist.extend(parse_history(ocr(center)))
        finally:
            for x in (center,main,im):
                if x is not None: x.close()
            gc.collect()
    for idx,label in enumerate(one["구분"].tolist()):
        vals=one_data.get(label)
        if vals and len(vals)>=3: one.iloc[idx,1:4]=vals[:3]
    return {
        "one_x_two":one,
        "ah":pd.DataFrame(ah_rows,columns=empty_ah().columns) if ah_rows else empty_ah(),
        "ou":pd.DataFrame(ou_rows,columns=empty_ou().columns) if ou_rows else empty_ou(),
        "history":pd.DataFrame(hist,columns=empty_history().columns) if hist else empty_history(),
        "counts":{"one_x_two":len(one_data),"ah":len(ah_rows),"ou":len(ou_rows),"history":len(hist)}
    }
