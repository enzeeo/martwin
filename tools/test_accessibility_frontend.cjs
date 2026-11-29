const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const fs = require('fs'), path = require('path'), assert = require('assert');

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'app.test') return route.abort();
    const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
    const source = path.join(__dirname, '../src/frontend', file);
    if (!fs.existsSync(source)) return route.abort();
    return route.fulfill({ status: 200, contentType: file.endsWith('.js') ? 'text/javascript' : file.endsWith('.css') ? 'text/css' : file.endsWith('.woff2') ? 'font/woff2' : 'text/html', body: fs.readFileSync(source) });
  });
  await page.addInitScript(() => {
    window.fetch = async (url, options = {}) => {
      if (url.startsWith('/api/catalog')) return new Response(JSON.stringify({
        comparisons: [{ feature_id: 'terrain', options: [{ header: 'slope', label: 'Slope', score_available: true }] }], filters: [], dataset_fields: [], continent_filter: { available: true }, accessibility: { available: true, scope: 'utah' }
      }));
      if (url === '/api/select/stream') return new Response(new ReadableStream({ start(controller) { controller.enqueue(new TextEncoder().encode(JSON.stringify({ stage: 'done', result: { comparisons: [{ feature_id: 'terrain', header: 'slope', label: 'Slope', score_available: true, weight: 1 }], filters: [] } }) + '\n')); controller.close(); } }));
      if (url === '/api/score') {
        const plan = JSON.parse(options.body);
        window.accessibilityRequests.push(plan);
        const top = { region_id: 'E_TOP', rank: 1, score: .2, latitude: 1, longitude: 2 };
        if (!plan.accessibility) return new Response(JSON.stringify({ reference_id: 'fixture', ranked: [top] }));
        const ranked = [{ ...top, similarity_score: 90, accessibility_score: 60, final_score: 84,
          resource_distances_m: { road_m: 1200, grocery_m: 4000, power_m: 800 }, resource_edge_flags: { road_m: true } }];
        const tradeoffs = [{ region_id: 'E_ALT', score: .3, similarity_score: 82, accessibility_score: 90, final_score: 83,
          similarity_delta: -8, accessibility_delta: 30, latitude: -30, longitude: 120,
          resource_distances_m: { road_m: null, grocery_m: 2900, power_m: 700 }, accessibility_covered: true }];
        return new Response(JSON.stringify({ reference_id: 'fixture', ranked, tradeoffs }));
      }
      return new Response('', { status: 404 });
    };
    window.accessibilityRequests = [];
  });
  await page.goto('http://app.test/');
  await page.locator('#searchButton').click();
  await page.locator('#liveSelection').waitFor({ state: 'visible' });
  await page.locator('#accessibility').waitFor({ state: 'visible' });
  await page.locator('#runScore').click();
  await page.waitForFunction(() => window.accessibilityRequests.length === 1);
  assert.equal('accessibility' in await page.evaluate(() => window.accessibilityRequests[0]), false);
  assert.equal(await page.locator('#tradeoffs').isHidden(), true);
  await page.locator('#locations button').click();
  assert.match(await page.locator('#rsKEarth').innerText(), /match 01 · 0\.200/i);
  assert.equal(await page.locator('#rsDetailEarth').innerText(), '');
  await page.locator('#rsBackBtn').click();
  const slider = page.getByRole('slider', { name: 'Earth-side preference' });
  await slider.focus(); await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight');
  assert.equal(await slider.inputValue(), '2');
  await page.locator('#accessibilityResources input[value="fuel_m"]').uncheck();
  await page.locator('#runScore').click();
  await page.waitForFunction(() => window.accessibilityRequests.length === 2);
  await page.locator('#tradeoffs').waitFor({ state: 'visible' });
  assert.deepEqual(await page.evaluate(() => window.accessibilityRequests[1].accessibility), { weight: .02, resources: ['road_m', 'grocery_m', 'power_m'] });
  assert.match(await page.locator('#locations').innerText(), /84.0/);
  await page.locator('#locations button').click();
  assert.match(await page.locator('#rsDetailEarth').innerText(), /distribution substation 0.8 km.*extract edge/);
  await page.locator('#rsBackBtn').click();
  assert.equal(await page.locator('#tradeoffs').isHidden(), false);
  await page.locator('#tradeoffs summary').click();
  assert.match(await page.locator('#tradeoffLocations').innerText(), /\+30 accessibility.*−8 similarity/);
  await page.getByRole('button', { name: /Compare tradeoff/ }).click();
  assert.equal(await page.locator('#rsSplit').isHidden(), false);
  assert.match(await page.locator('#rsDetailEarth').innerText(), /road No mapped match/);
  await page.locator('#rsBackBtn').click();
  const map = page.locator('#rsMap');
  await map.scrollIntoViewIfNeeded();
  const bounds = await map.boundingBox();
  const pin = { x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 };
  await page.mouse.move(pin.x, pin.y);
  assert.match(await page.locator('#rsTip').innerText(), /84\.0/);
  await page.mouse.click(pin.x, pin.y);
  assert.equal(await page.locator('#rsSplit').isHidden(), false);
  assert.match(await page.locator('#rsDetailEarth').innerText(), /road 1\.2 km/);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#rsSplit').isHidden(), true);
  await map.focus(); await page.keyboard.press('ArrowRight');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth + 1, null, { timeout: 2000 });
  for (const resource of await page.locator('#accessibilityResources input').all()) await resource.uncheck();
  await page.locator('#runScore').click();
  assert.equal(await page.evaluate(() => window.accessibilityRequests.length), 2);
  assert.match(await page.locator('#scoreStatus').innerText(), /Select at least one mapped resource/);
  assert.deepEqual(errors, []);
  await browser.close();
  console.log('PASS: accessibility request gating, scores/resources, tradeoff 3D compare, map hover/click, keyboard and mobile layout');
})().catch(error => { console.error(error); process.exit(1); });
