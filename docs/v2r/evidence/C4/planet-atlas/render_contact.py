"""Optional static concept-sheet visual audit, not a live product render."""
import argparse
from io import BytesIO
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from build_atlas import FAMILIES,ROOT

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--chrome',type=Path,help='Installed Chrome path; otherwise use Playwright Chromium')
    args=parser.parse_args()
    sheet=Image.new('RGB',(1440,1350),'#101b2a')
    launch={'headless':True,'args':['--disable-gpu','--disable-software-rasterizer','--disable-background-networking','--no-first-run']}
    if args.chrome:launch['executable_path']=str(args.chrome)
    with sync_playwright() as p:
        browser=p.chromium.launch(**launch)
        page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
        page.route('**/*',lambda route:route.continue_() if route.request.url.startswith('file:') else route.abort())
        for i,f in enumerate(FAMILIES):
            page.goto((ROOT/(f['key']+'.svg')).as_uri())
            with Image.open(BytesIO(page.screenshot())) as image:
                sheet.paste(image.convert('RGB').resize((720,450),Image.Resampling.LANCZOS),(i%2*720,i//2*450))
        browser.close()
    sheet.save(ROOT/'review-contact.png')
if __name__=='__main__':main()
