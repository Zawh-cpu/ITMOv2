"""Real browser + real C# API. Only latency is injected; responses stay real."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re

from playwright.async_api import async_playwright, expect

PRACTICE = Path(__file__).resolve().parents[1]
EVIDENCE = PRACTICE / 'evidence'
SHOTS = EVIDENCE / 'screenshots'
BASE = os.environ.get('ARGON_URL', 'http://localhost:3000').rstrip('/')


async def run():
    SHOTS.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        launch = {'headless': True, 'args': ['--no-sandbox']}
        if os.environ.get('CHROMIUM_EXECUTABLE'):
            launch['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
        browser = await p.chromium.launch(**launch)
        context = await browser.new_context(viewport={'width': 1440, 'height': 1000}, reduced_motion='reduce')
        await context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = await context.new_page()
        errors, posts = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda request: posts.append(request.post_data_json) if request.method == 'POST' and request.url == BASE + '/api/products' else None)

        async def screenshot(name):
            await page.screenshot(path=str(SHOTS / (name + '.png')), full_page=True, animations='disabled')

        async def latency(route):
            response = await route.fetch()
            # Test control: retain the real response to make loading inspectable.
            await asyncio.sleep(0.9)
            await route.fulfill(response=response)

        await page.route('**/api/products', latency)
        await page.goto(BASE, wait_until='domcontentloaded')
        await expect(page.get_by_role('status', name='Загрузка каталога')).to_be_visible()
        await screenshot('01-loading')
        await expect(page.get_by_role('button', name='Новый товар', exact=True)).to_be_visible()
        await page.wait_for_function("!document.querySelector('[aria-label=\"Загрузка каталога\"]')")
        original_products = await (await context.request.get(BASE + '/api/products')).json()
        if not original_products:
            await expect(page.get_by_text('Товаров пока нет', exact=True)).to_be_visible()
            await screenshot('02-empty')
        else:
            await screenshot('02-existing-catalog')

        await page.get_by_role('button', name='Новый товар', exact=True).click()
        sku = page.get_by_role('textbox', name=re.compile('^SKU'))
        name = page.get_by_role('textbox', name=re.compile('^Название'))
        description = page.get_by_role('textbox', name='Описание', exact=True)
        await expect(sku).to_be_focused()
        await page.get_by_role('button', name='Создать товар', exact=True).click()
        await expect(page.get_by_text('Укажите SKU', exact=True)).to_be_visible()
        await expect(page.get_by_text('Укажите название', exact=True)).to_be_visible()
        assert len(posts) == 0
        await screenshot('03-validation')

        marker = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        unique_sku = 'LAB08-' + marker[-6:]
        product_name = 'Керамическая кружка · ' + marker[-6:]
        retry_name = 'Кружка для офиса · ' + marker[-6:]
        keyboard_name = 'Клавиатурный товар · ' + marker[-6:]
        await sku.fill(unique_sku)
        await name.fill(product_name)
        await description.fill('Для утреннего кофе и спокойного старта дня.')
        await screenshot('04-form')
        await page.get_by_role('button', name='Создать товар', exact=True).click()
        await expect(page.get_by_role('button', name='Сохраняем…', exact=True)).to_be_disabled()
        await expect(sku).to_be_disabled()
        await screenshot('05-submitting')
        # A forced second event and Enter must not cause another mutation.
        await page.get_by_role('button', name='Сохраняем…', exact=True).dispatch_event('click')
        await page.keyboard.press('Enter')
        await expect(page.get_by_role('article', name=product_name, exact=True)).to_be_visible()
        await expect(page.get_by_text(f'Товар «{product_name}» создан', exact=True)).to_be_visible()
        assert len(posts) == 1, posts
        await screenshot('06-success')
        stored = await (await context.request.get(BASE + '/api/products')).json()
        created = next(product for product in stored if product['sku'] == unique_sku)
        assert created['name'] == product_name and created['description'] == 'Для утреннего кофе и спокойного старта дня.'

        # Actual C# duplicate-SKU error, not a mocked failure response.
        await page.get_by_role('button', name='Новый товар', exact=True).click()
        await sku.fill(unique_sku)
        await name.fill(retry_name)
        async with page.expect_response(lambda response: response.url == BASE + '/api/products' and response.request.method == 'POST') as rejected:
            await page.get_by_role('button', name='Создать товар', exact=True).click()
        rejected_response = await rejected.value
        assert rejected_response.status == 409
        problem = await rejected_response.json()
        assert problem['code'] == 'product_sku_duplicate'
        await expect(page.get_by_text('SKU уже занят. Укажите другой артикул.', exact=True)).to_be_visible()
        await expect(name).to_have_value(retry_name)
        await screenshot('07-api-error')
        await sku.fill(unique_sku + '-RETRY')
        await page.get_by_role('button', name='Создать товар', exact=True).click()
        await expect(page.get_by_role('article', name=retry_name, exact=True)).to_be_visible()
        # SWR may still be revalidating GET after a successful POST. Wait for
        # active handlers before reload; otherwise a delayed fulfill is aborted.
        await page.unroute_all(behavior='wait')
        await screenshot('08-retry-success')

        # Narrow screen, keyboard-only creation, focus trap and visible focus.
        await page.set_viewport_size({'width': 390, 'height': 844})
        await page.reload(wait_until='domcontentloaded')
        await expect(page.get_by_role('button', name='Новый товар', exact=True)).to_be_visible()
        for _ in range(12):
            await page.keyboard.press('Tab')
            if await page.get_by_role('button', name='Новый товар', exact=True).evaluate('(el) => el === document.activeElement'):
                break
        else:
            raise AssertionError('New product button is not keyboard reachable')
        focus_style = await page.get_by_role('button', name='Новый товар', exact=True).evaluate("el => { const s=getComputedStyle(el); return {outline:s.outlineStyle,width:s.outlineWidth,color:s.color,background:s.backgroundColor}; }")
        assert focus_style['outline'] != 'none' and float(focus_style['width'].replace('px', '')) >= 2
        def luminance(rgb):
            parts = [float(v) / 255 for v in re.findall(r'[\d.]+', rgb)[:3]]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in parts]
            return sum(a * b for a, b in zip(linear, [.2126, .7152, .0722]))
        text_light, background_light = luminance(focus_style['color']), luminance(focus_style['background'])
        contrast = (max(text_light, background_light) + .05) / (min(text_light, background_light) + .05)
        assert contrast >= 4.5, (contrast, focus_style)
        await screenshot('09-mobile-focus')
        await page.keyboard.press('Enter')
        await expect(sku).to_be_focused()
        await page.keyboard.type(unique_sku + '-KEY')
        await page.keyboard.press('Tab')
        await page.keyboard.type(keyboard_name)
        await screenshot('10-mobile-form')
        await page.keyboard.press('Enter')
        await expect(page.get_by_role('article', name=keyboard_name, exact=True)).to_be_visible()
        assert await page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        await page.set_viewport_size({'width': 320, 'height': 740})
        assert await page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        await screenshot('11-mobile-320')
        await page.get_by_role('button', name='Новый товар', exact=True).click()
        bounds = await page.get_by_role('button', name='Создать товар', exact=True).bounding_box()
        assert bounds and bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= 320
        await screenshot('11-mobile-320-form')
        await page.keyboard.press('Escape')

        await page.set_viewport_size({'width': 1440, 'height': 1000})
        await page.get_by_role('button', name='Карта', exact=True).click()
        await expect(page.get_by_role('application', name='Карта логистической сети')).to_be_visible()
        network = await (await context.request.get(BASE + '/api/network')).json()
        if not network['warehouses'] and not network['pickupPoints']:
            await page.get_by_role('button', name='Загрузить демо-сеть', exact=True).click()
            await expect(page.get_by_role('button', name='Загрузить демо-сеть', exact=True)).to_have_count(0, timeout=30000)
        await screenshot('12-logistics-map')
        await page.get_by_role('button', name='Открыть планшет заказа', exact=True).click()
        await expect(page.get_by_role('region', name='Планшет заказа')).to_be_visible()
        await page.locator('button[aria-label="В корзину"]:not([disabled])').first.click(timeout=30000)
        await page.get_by_role('tab', name=re.compile('Корзина')).click()
        await expect(page.get_by_role('button', name='Заказать', exact=True)).to_be_enabled(timeout=30000)
        async with page.expect_response(lambda response: '/api/me/orders' in response.url and response.request.method == 'POST') as order_result:
            await page.get_by_role('button', name='Заказать', exact=True).click()
        order_response = await order_result.value
        assert order_response.status == 201
        order = await order_response.json()
        await expect(page.locator('.tablet [data-order-id="' + str(order['id']) + '"]')).to_be_visible()
        await screenshot('13-real-order')
        assert not errors, errors

        await context.tracing.stop(path=str(EVIDENCE / 'browser-trace.zip'))
        proof = {'verified_at': datetime.now(timezone.utc).isoformat(), 'base_url': BASE,
                 'response_source': 'Real C# API via Next.js proxy; only response latency is injected',
                 'created_product': created, 'single_create_request_while_pending': True,
                 'duplicate_sku_status': rejected_response.status, 'duplicate_sku_code': problem['code'],
                 'corrected_retry_succeeded': True, 'keyboard_only_creation': True,
                 'keyboard_focus_style': focus_style, 'primary_button_contrast': round(contrast, 2),
                 'mobile_widths': [390, 320], 'horizontal_overflow': False,
                 'real_logistics_order_id': order['id'], 'runtime_errors': errors}
        (EVIDENCE / 'browser.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n')
        await context.close()
        await browser.close()
        print(json.dumps(proof, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    asyncio.run(run())
