import asyncio,sys,subprocess,time
from playwright.async_api import async_playwright
a,b,o=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
async def main():
    ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate','60','-c:v','mjpeg','-i','-','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-threads','3',o],stdin=subprocess.PIPE)
    async with async_playwright() as p:
        br=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--force_high_performance_gpu'])
        pg=await br.new_page(viewport={'width':1920,'height':1080}); pg.on('pageerror',lambda e:print('ERR',e,flush=True))
        await pg.goto('http://127.0.0.1:8792/film.html'); await pg.wait_for_function('window.ready',timeout=90000); t0=time.time()
        for f in range(a,b):
            await pg.evaluate(f'seek({f/60})'); ff.stdin.write(await pg.screenshot(type='jpeg',quality=96))
            if (f-a)%300==299: print(o,f-a+1,round((time.time()-t0)/(f-a+1)*1000),'ms',flush=True)
        await br.close()
    ff.stdin.close(); ff.wait(); print('done',o,ff.returncode,flush=True)
asyncio.run(main())
