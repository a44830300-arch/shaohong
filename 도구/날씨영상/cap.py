import json, os, sys, time
from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
TAB = sys.argv[2] if len(sys.argv) > 2 else '강수가능성'
LIMIT = int(sys.argv[3]) if len(sys.argv) > 3 else 99
os.makedirs(OUT, exist_ok=True)
URL = 'https://www.weather.go.kr/w/forecast/overall/mid-term.do?medm=0'

with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', headless=True)
    pg = b.new_page(viewport={'width': 1400, 'height': 1600}, device_scale_factor=2)
    pg.goto(URL, wait_until='networkidle', timeout=90000)
    time.sleep(3)
    if TAB != '강수가능성':
        pg.get_by_text(TAB, exact=True).first.click()
        time.sleep(3)
    pg.evaluate("""() => {
      window.__maps=new Set(); const P=(ol.Map||ol.PluggableMap).prototype; const o=P.render;
      P.render=function(){window.__maps.add(this); return o.apply(this,arguments)};
      window.dispatchEvent(new Event('resize'));
    }""")
    time.sleep(1)
    pg.add_style_tag(content='#kmap .ol-control, #kmap .ol-zoom, #kmap .ol-attribution, #kmap .ol-rotate {display:none!important}')
    pg.evaluate("""() => {
      const m=[...__maps].find(x=>{const t=x.getTarget(); return (t.id||t)==='kmap'});
      const v=m.getView(); v.setCenter(ol.proj.fromLonLat([126.55,33.38], v.getProjection())); v.setZoom(10.4);
    }""")
    time.sleep(8)
    # 범례 등 지도 위 덮개 숨기기
    pg.evaluate("""() => { const k=document.querySelector('#kmap');
      
      let p=k.parentElement; p.querySelectorAll('[class*=legend]').forEach(e=>e.style.display='none');
      const m=[...__maps].find(x=>{const t=x.getTarget(); return (t.id||t)==='kmap'});
      const all=[]; const walk=c=>c.forEach(l=>{ if(l.getLayers) walk(l.getLayers()); else all.push(l)}); walk(m.getLayers());
      const strip=s=>{ if(!s) return s; if(Array.isArray(s)) return s.map(strip); if(s.getText && s.getText()){ const c=s.clone(); c.setText(null); return c;} return s; };
      all.forEach(l=>{ if(l.getStyle && l.setStyle){ const st=l.getStyle(); if(typeof st==='function') l.setStyle((f,r)=>strip(st(f,r))); else if(st) l.setStyle(strip(st)); }});
      m.render(); }""")
    pts = pg.evaluate("""() => { const m=[...__maps].find(x=>{const t=x.getTarget(); return (t.id||t)==='kmap'}); const pr=m.getView().getProjection(); const P={jeju:[126.52,33.50],seogwipo:[126.56,33.25],halla:[126.53,33.36],seongsan:[126.94,33.46]}; const o={}; for(const k in P){ o[k]=m.getPixelFromCoordinate(ol.proj.fromLonLat(P[k],pr)).map(v=>v*2);} return o; }""")
    json.dump(pts, open(os.path.join(OUT,'pts.json'),'w'))
    # 발표시각 + 제주도 글 예보 저장 (summary.py·캡션용)
    import re as _re
    body = pg.inner_text('body')
    mm = _re.search(r'발표시각\s*(\d+)년\s*(\d+)월\s*(\d+)일.*?(\d+:\d+)', body)
    issued = f'{int(mm[2])}月{int(mm[3])}日 {mm[4]}' if mm else ''
    json.dump({'issued': issued, 'issued_ko': mm[0] if mm else ''}, open(os.path.join(OUT, 'issued.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    seen, meta = set(), []
    for i in range(LIMIT):
        t = pg.input_value('.medm-player-time-value')
        if t in seen:
            break
        seen.add(t)
        time.sleep(1.5)
        f = f'f{i:02d}.png'
        pg.locator('#kmap').screenshot(path=os.path.join(OUT, f))
        meta.append({'file': f, 'time': t})
        pg.click('.medm-player-btn--next')
        time.sleep(2)
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(meta), meta[0]['time'] if meta else '', meta[-1]['time'] if meta else '')
    b.close()


