import asyncio,base64,json,os,shutil,sys
from playwright.async_api import async_playwright
OUT='app'; shutil.rmtree(OUT,ignore_errors=True); os.makedirs(OUT)
url=open('url.txt').read(); frames=[]; marks={}
CUR="""(()=>{const c=document.createElement('div');c.id='cur';c.innerHTML='<svg width="26" height="26" viewBox="0 0 24 24"><path d="M5 2.5v17l4.6-4.3 2.9 6.5 3-1.3-2.9-6.4 6.4-.5z" fill="#0f2233" stroke="#fff" stroke-width="1.6"/></svg>';
c.style.cssText='position:fixed;z-index:9999;left:0;top:0;pointer-events:none;transform:translate(900px,620px);transition:transform .75s cubic-bezier(.5,0,.15,1);filter:drop-shadow(0 2px 3px #0f223344)';document.body.append(c)})()"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--force-device-scale-factor=1.3333'])
        c=await b.new_context(viewport={'width':1440,'height':810},device_scale_factor=1.3333,color_scheme='light')
        pg=await c.new_page(); pg.on('pageerror',lambda e:print('ERR',e))
        await pg.goto(url); await pg.wait_for_function("document.querySelectorAll('.places button').length>2")
        await pg.wait_for_timeout(2500); await pg.evaluate(CUR)
        s=await c.new_cdp_session(pg); last=[0]
        def on(e):
            t=e['metadata']['timestamp']; i=len(frames); open(f'{OUT}/{i:05d}.jpg','wb').write(base64.b64decode(e['data'])); frames.append(t); last[0]=t
            asyncio.ensure_future(s.send('Page.screencastFrameAck',{'sessionId':e['sessionId']}))
        s.on('Page.screencastFrame',on)
        await s.send('Page.startScreencast',{'format':'jpeg','quality':92,'maxWidth':1920,'maxHeight':1080,'everyNthFrame':1})
        def mark(n): marks[n]=last[0]; print(n,len(frames),flush=True)
        async def go(x,y,click=True):
            await pg.evaluate(f"document.getElementById('cur').style.transform='translate({x-5}px,{y-3}px)'"); await pg.wait_for_timeout(850)
            if click: await pg.mouse.click(x,y)
        async def btn(t):
            bx=await pg.locator('button',has_text=t).filter(visible=True).first.bounding_box(); await go(bx['x']+bx['width']/2,bx['y']+bx['height']/2)
        shot=lambda n:pg.screenshot(path=f'{OUT}_{n}.png')
        await pg.wait_for_timeout(500); mark('start')
        bx=await pg.locator('.places button').first.bounding_box(); await go(bx['x']+110,bx['y']+60); mark('scan')
        await pg.wait_for_function("!!document.querySelector('.steps')",timeout=60000); mark('found'); await pg.wait_for_timeout(5000); await shot('map'); mark('mapstill')
        print(await pg.evaluate("[...document.querySelectorAll('.maplibregl-marker')].map(e=>{const r=e.getBoundingClientRect();return [e.textContent,r.x+r.width/2,r.y+r.height/2,r.height]})"))
        m=json.loads(os.environ.get('PIX','null'))
        if m: await go(*m); mark('pixel'); await pg.wait_for_timeout(3500); await shot('pixel'); mark('pixelend')
        await btn('Lab'); mark('lab'); await pg.wait_for_timeout(3500); await shot('lab'); await btn('Random Forest'); mark('forest'); await pg.wait_for_timeout(3500); await shot('forest'); mark('forestend')
        await btn('Search'); mark('search'); await pg.wait_for_timeout(3500); await shot('hill'); await btn('Simulated annealing'); mark('anneal'); await pg.wait_for_timeout(6500); await shot('anneal'); mark('annealend')
        await s.send('Page.stopScreencast'); await b.close()
    json.dump({'frames':frames,'marks':marks},open('app.json','w')); print(len(frames),frames[-1]-frames[0])
asyncio.run(main())
