const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const base = 'http://127.0.0.1:8000';
  fs.mkdirSync('e2e-screenshots', { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const errors = [];
  const failedRequests = [];
  const unique = Date.now();
  const bookingEmail = `e2e-booking-${unique}@example.test`;
  const reviewEmail = `e2e-review-${unique}@example.test`;
  const tomorrow = new Date(Date.now() + 86400000);
  const date = [tomorrow.getFullYear(), String(tomorrow.getMonth()+1).padStart(2,'0'), String(tomorrow.getDate()).padStart(2,'0')].join('-');

  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  page.on('console', msg => { if (msg.type() === 'error') errors.push('console: ' + msg.text()); });
  page.on('pageerror', err => errors.push('pageerror: ' + err.message));
  page.on('requestfailed', req => failedRequests.push(req.url() + ' :: ' + (req.failure()?.errorText || 'failed')));

  await page.goto(base + '/', { waitUntil: 'networkidle' });
  await page.locator('h1').waitFor();
  if (!(await page.locator('text=Чистый автомобиль без лишнего ожидания').count())) throw new Error('Homepage hero is missing');
  await page.screenshot({ path: 'e2e-screenshots/01_Главная_страница.png', fullPage: true });

  await page.goto(base + '/booking', { waitUntil: 'networkidle' });
  await page.locator('form#booking').waitFor();
  await page.locator('input[name="services"][value="1"]').check();
  await page.locator('input[name="services"][value="2"]').check();
  await page.locator('input[name="date"]').fill(date);
  await page.locator('select[name="time"]').selectOption('10:30');
  await page.locator('input[name="name"]').fill('Тестовый клиент');
  await page.locator('input[name="email"]').fill(bookingEmail);
  await page.locator('input[name="phone"]').fill('+7 900 123-45-67');
  await page.locator('select[name="payment"]').selectOption('demo');
  const total = (await page.locator('#total').innerText()).replace(/\s+/g,' ').trim();
  if (!total.includes('1 900') && !total.includes('1900')) throw new Error('Booking total is not 1900: ' + total);
  await page.screenshot({ path: 'e2e-screenshots/02_Онлайн_запись.png', fullPage: true });
  const appointmentResponse = page.waitForResponse(r => r.url().endsWith('/api/appointments') && r.request().method() === 'POST');
  await page.locator('form#booking button[type="submit"]').click();
  const apResp = await appointmentResponse;
  if (apResp.status() !== 201) throw new Error('Appointment API status ' + apResp.status());
  await page.locator('#result:not([hidden])').waitFor();
  const confirmation = await page.locator('#result').innerText();
  const confirmationNormalized = confirmation.replace(/\s+/g,' ').trim();
  if (!confirmationNormalized.includes('Запись №') || (!confirmationNormalized.includes('1 900') && !confirmationNormalized.includes('1900'))) throw new Error('Unexpected booking confirmation: ' + confirmation);
  await page.screenshot({ path: 'e2e-screenshots/03_Подтверждение_записи.png', fullPage: true });

  await page.goto(base + '/services', { waitUntil: 'networkidle' });
  await page.locator('#catalog .card').first().waitFor();
  const initialCards = await page.locator('#catalog .card').count();
  if (initialCards < 6) throw new Error('Expected 6 service cards, got ' + initialCards);
  await page.screenshot({ path: 'e2e-screenshots/04_Каталог_услуг.png', fullPage: true });
  await page.locator('#search').fill('химчистка');
  await page.locator('#category').selectOption({ label: 'Химчистка' });
  await page.waitForTimeout(250);
  const filteredCards = await page.locator('#catalog .card').count();
  if (filteredCards !== 2) throw new Error('Expected 2 filtered service cards, got ' + filteredCards);
  const filteredText = await page.locator('#catalog').innerText();
  if (!filteredText.toLowerCase().includes('химчист')) throw new Error('Filtered catalog does not contain dry cleaning services');
  await page.screenshot({ path: 'e2e-screenshots/05_Фильтрация_услуг.png', fullPage: true });

  await page.goto(base + '/reviews', { waitUntil: 'networkidle' });
  await page.locator('#reviews .review').first().waitFor();
  const avgBefore = await page.locator('#avg').innerText();
  await page.screenshot({ path: 'e2e-screenshots/06_Отзывы_клиентов.png', fullPage: true });
  await page.locator('form#review input[name="name"]').fill('Елена Тестова');
  await page.locator('form#review input[name="email"]').fill(reviewEmail);
  await page.locator('form#review select[name="service"]').selectOption('1');
  await page.locator('form#review select[name="rating"]').selectOption('5');
  const reviewText = 'Быстро и аккуратно, результат понравился.';
  await page.locator('form#review textarea[name="content"]').fill(reviewText);
  const reviewResponse = page.waitForResponse(r => r.url().endsWith('/api/reviews') && r.request().method() === 'POST');
  await page.locator('form#review button').click();
  const rvResp = await reviewResponse;
  if (rvResp.status() !== 201) throw new Error('Review API status ' + rvResp.status());
  await page.locator('#result:not([hidden])').waitFor();
  await page.getByText(reviewText, { exact: true }).waitFor();
  const avgAfter = await page.locator('#avg').innerText();
  await page.screenshot({ path: 'e2e-screenshots/07_Добавление_отзыва.png', fullPage: true });

  await context.close();

  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
  const mp = await mobile.newPage();
  mp.on('console', msg => { if (msg.type() === 'error') errors.push('mobile console: ' + msg.text()); });
  mp.on('pageerror', err => errors.push('mobile pageerror: ' + err.message));
  await mp.goto(base + '/', { waitUntil: 'networkidle' });
  const scrollWidth = await mp.evaluate(() => document.documentElement.scrollWidth);
  const clientWidth = await mp.evaluate(() => document.documentElement.clientWidth);
  if (scrollWidth > clientWidth + 2) throw new Error(`Mobile horizontal overflow: ${scrollWidth} > ${clientWidth}`);
  await mp.screenshot({ path: 'e2e-screenshots/08_Мобильная_версия.png', fullPage: true });
  await mobile.close();
  await browser.close();

  const result = {
    browser: 'Chromium via Playwright in GitHub Actions',
    booking_email: bookingEmail,
    review_email: reviewEmail,
    booking_date: date,
    booking_total: total,
    booking_confirmation: confirmation,
    initial_service_cards: initialCards,
    filtered_service_cards: filteredCards,
    average_before: avgBefore,
    average_after: avgAfter,
    console_errors: errors,
    failed_requests: failedRequests,
    screenshots: fs.readdirSync('e2e-screenshots').sort()
  };
  fs.writeFileSync('e2e-result.json', JSON.stringify(result, null, 2));
  if (errors.length) throw new Error('Browser console/page errors: ' + errors.join(' | '));
  if (failedRequests.length) throw new Error('Failed network requests: ' + failedRequests.join(' | '));
  console.log('BROWSER_E2E=PASS');
  console.log(JSON.stringify(result));
})().catch(err => { console.error(err); process.exit(1); });
