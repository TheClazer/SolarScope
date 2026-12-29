import asyncio,sys,math,io
from playwright.async_api import async_playwright
from PIL import Image
ts=[float(x) for x in sys.argv[2:]]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--force_high_performance_gpu'])
        pg=await b.new_page(viewport={'width':1920,'height':1080}); pg.on('pageerror',lambda e:print('ERR',e)); pg.on('console',lambda m:print('C',m.text[:600]) if m.type in('error','warning') else None)
        await pg.goto('http://127.0.0.1:8792/film.html'); await pg.wait_for_function('window.ready',timeout=60000); print(await pg.evaluate('gpu'))
        import time; c=time.time(); im=[]
        for t in ts: await pg.evaluate(f'seek({t})'); im.append(Image.open(io.BytesIO(await pg.screenshot(type='jpeg',quality=95))).convert('RGB').resize((960,540)))
        print('ms/frame',(time.time()-c)/len(ts)*1000); n=2 if len(im)<9 else 3; g=Image.new('RGB',(960*n,540*math.ceil(len(im)/n)))
        for i,x in enumerate(im): g.paste(x,(960*(i%n),540*(i//n)))
        g.save(sys.argv[1]); await b.close()
asyncio.run(main())
