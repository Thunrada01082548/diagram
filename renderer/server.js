import express from 'express';
import puppeteer from 'puppeteer';

const PORT = Number(process.env.PORT || 3000);
const MAX_CONCURRENT = Math.max(1, Number(process.env.RENDER_MAX_CONCURRENT || 4));
const app = express();
app.use(express.json({ limit: '2mb' }));

class Semaphore {
  constructor(limit) { this.limit = limit; this.active = 0; this.waiters = []; }
  async acquire() {
    if (this.active < this.limit) { this.active += 1; return; }
    await new Promise(resolve => this.waiters.push(resolve));
    this.active += 1;
  }
  release() {
    this.active -= 1;
    const next = this.waiters.shift();
    if (next) next();
  }
}

const semaphore = new Semaphore(MAX_CONCURRENT);
const browser = await puppeteer.launch({
  headless: 'new',
  args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
});

app.get('/health', (_req, res) => res.json({ status: 'ok', max_concurrent: MAX_CONCURRENT }));

app.post('/render', async (req, res) => {
  const mermaidCode = req.body?.mermaid;
  if (typeof mermaidCode !== 'string' || !mermaidCode.trim()) {
    return res.status(400).json({ error: 'mermaid must be a non-empty string' });
  }
  await semaphore.acquire();
  let page;
  try {
    page = await browser.newPage();
    await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 2 });
    await page.setContent(`<!doctype html><html><head><meta charset="utf-8"></head><body><div id="diagram"></div></body></html>`);
    await page.addScriptTag({ path: new URL('./node_modules/mermaid/dist/mermaid.min.js', import.meta.url).pathname });
    const svg = await page.evaluate(async code => {
      mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'default' });
      const graphId = `graph-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      const { svg } = await mermaid.render(graphId, code);
      return svg;
    }, mermaidCode);
    await page.$eval('#diagram', (el, markup) => { el.innerHTML = markup; }, svg);
    const element = await page.$('#diagram svg');
    if (!element) throw new Error('Mermaid did not produce an SVG element');
    const png = await element.screenshot({ type: 'png', omitBackground: false });
    res.type('png').send(png);
  } catch (error) {
    res.status(422).json({ error: String(error?.message || error) });
  } finally {
    if (page) await page.close();
    semaphore.release();
  }
});

const server = app.listen(PORT, '0.0.0.0', () => console.log(`renderer listening on ${PORT}`));
const shutdown = async () => { server.close(); await browser.close(); process.exit(0); };
process.on('SIGTERM', shutdown);
process.on('SIGINT', shutdown);
