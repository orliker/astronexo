from playwright.sync_api import sync_playwright

def test():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="es-ES")
        page.goto('https://www.google.com/maps/search/dentistas+en+madrid')
        # Check for consent banner
        try:
            btn = page.locator('button:has-text("Aceptar todo")')
            if btn.count() > 0:
                btn.first.click()
                page.wait_for_timeout(2000)
        except:
            pass
        
        print("Title:", page.title())
        try:
            page.wait_for_selector('a[href*="/maps/place/"]', timeout=5000)
            links = page.locator('a[href*="/maps/place/"]').all()
            print('Found links:', len(links))
        except Exception as e:
            print("No links found.")
        browser.close()

if __name__ == '__main__':
    test()
