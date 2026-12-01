const fs = require('fs');

async function main() {
  fs.mkdirSync('automation-7352466/output', { recursive: true });

  const urls = [
    'https://learningapps.org/api?gettemplates&lang=RU',
    'https://learningapps.org/api.php?gettemplates&lang=RU',
    'https://learningapps.org/createApp.php?lang=RU'
  ];

  for (let i = 0; i < urls.length; i++) {
    const url = urls[i];
    try {
      const res = await fetch(url, { redirect: 'follow' });
      const text = await res.text();
      fs.writeFileSync(`automation-7352466/output/fetch-${i+1}.txt`, text);
      console.log('FETCH', i+1, res.status, res.url, 'len=', text.length);
      console.log(text.slice(0, 6000));
    } catch (e) {
      console.error('FETCH ERROR', url, e);
    }
  }

  const candidates = [
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser'
  ];
  const executablePath = candidates.find(p => fs.existsSync(p));
  console.log('BROWSER_PATH=', executablePath || 'NONE');
  if (!executablePath) return;

  const { chromium } = require('playwright-core');
  const browser = await chromium.launch({
    headless: true,
    executablePath,
    args: ['--no-sandbox', '--disable-dev-shm-usage']
  });
  const page = await browser.newPage({ locale: 'ru-RU', viewport: { width: 1440, height: 1200 } });
  await page.goto('https://learningapps.org/createApp.php?lang=RU', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.screenshot({ path: 'automation-7352466/output/createApp.png', fullPage: true });
  fs.writeFileSync('automation-7352466/output/createApp.html', await page.content());

  const links = await page.locator('a').evaluateAll(as => as.map(a => ({
    text: (a.innerText || a.textContent || '').trim(),
    href: a.href
  })).filter(x => x.text || x.href));
  fs.writeFileSync('automation-7352466/output/links.json', JSON.stringify(links, null, 2));

  console.log('RELEVANT LINKS:');
  for (const x of links.filter(x => /послед|поряд|quiz|виктор|choice|reihenfolge|multiple|simple order/i.test(x.text + ' ' + x.href))) {
    console.log(JSON.stringify(x));
  }

  await browser.close();
}

main().catch(e => { console.error(e); process.exit(1); });
