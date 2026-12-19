// check/login-toggle.js <debug-url> <on|off>
//
// Drives the app's own login toggle through the same IPC the window uses, so the check
// exercises the real path: renderer -> preload -> ipcMain 'login:set' -> setLoginItemSettings.
// It prints one line and exits; the caller reads the Windows Run key itself.

const puppeteer = require('puppeteer-core');

(async () => {
  const url = process.argv[2];
  const want = process.argv[3] === 'on';
  if (!url) { throw new Error('no debug url given'); }
  const browser = await puppeteer.connect({ browserURL: url, defaultViewport: null });
  const pages = await browser.pages();
  const page = pages.find(function (p) { return !p.url().startsWith('devtools://'); }) || pages[0];
  if (!page) { throw new Error('no page to attach to'); }
  await page.waitForFunction('window.rook && window.rook.worker && window.rook.worker.loginSet', { timeout: 30000 });
  const before = await page.evaluate(function () { return window.rook.worker.loginGet(); });
  const set = await page.evaluate(function (on) { return window.rook.worker.loginSet(on); }, want);
  const after = await page.evaluate(function () { return window.rook.worker.loginGet(); });
  console.log('LOGIN before=' + JSON.stringify(before) + ' set=' + JSON.stringify(set) + ' after=' + JSON.stringify(after));
  browser.disconnect();
  process.exit(0);
})().catch(function (e) {
  console.log('LOGIN FAILED ' + ((e && e.message) || e));
  process.exit(1);
});
