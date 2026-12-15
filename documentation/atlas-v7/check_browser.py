"""Playwright checks for the public, offline simulation demo."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'outputs'/'atlas-browser'
OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    with browser.new_context(accept_downloads=True,offline=True) as ctx:
        page=ctx.new_page()
        exceptions=[]
        page.on('pageerror', lambda e:exceptions.append(str(e)))
        page.goto((Path(__file__).parent/'atlas.html').resolve().as_uri())
        def body(selector):
            return page.locator(selector).inner_text()
        assert '7 sensing' in body('#hmEnd') and '0 sharing' in body('#hmEnd')
        assert '+336.5' in body('#hmDelta') and '-40.7' in body('#hmDelta')
        for w,h in [(1440,960),(768,980),(375,810),(320,680)]:
            page.set_viewport_size(dict(width=w,height=h))
            page.locator('#hmRoad').scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector('#hmRoad').width > 120")
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'), w
            assert page.locator('#hmRoad').evaluate("c=>c.toDataURL().length>2500")
            page.screenshot(path=OUT/f'atlas-{w}.png',full_page=True)
        page.set_viewport_size(dict(width=1370,height=920))
        page.locator('#hmPlay').click()
        page.wait_for_function("Number(document.getElementById('hmSlider').value)>0.1")
        page.locator('#hmPlay').click()
        page.locator('#hmReset').click()
        page.locator('#hmDelay').select_option('0.5')
        assert '0 sensing' in body('#hmEnd') and '0 sharing' in body('#hmEnd')
        page.locator('#hmCap').select_option('6')
        assert '1 sharing' in body('#hmEnd') and '0.70' in body('#hmEnd')
        page.locator('#hmParams').click()
        page.locator('#hmHz').select_option('10')
        assert '4.88' in body('#hmEnd')
        page.locator('#hmWins').click()
        assert page.locator('#hmCases').input_value()=='13' and '+15.1' in body('#hmDelta')
        page.locator('#hmAverage').click()
        for selector in ('#hmCSV','#hmUSD','#hmSave','#hmResults','#hmCode'):
            with page.expect_download() as pending:
                page.locator(selector).click()
            download=pending.value
            data=Path(download.path()).read_bytes()
            assert len(data)>500
            if selector=='#hmResults':
                result=json.loads(data)
                assert len(result['grid'])==192 and len(result['radio'])==90
            if selector=='#hmUSD':
                assert data.startswith(b'#usda') and data.count(b'translate.timeSamples')==16
            if selector=='#hmSave':
                assert len(data.splitlines())==51
            print('Verified',download.suggested_filename,len(data))
        assert not exceptions,exceptions
    browser.close()
print('OFFLINE_DEMO_OK')
