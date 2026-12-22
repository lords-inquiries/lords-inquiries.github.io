// Writes a page's lists into the page itself. The main pages keep their data in one script, which draws the
// lists in the browser; anyone without JavaScript, and most of the programs that read pages for search engines,
// assistants and link previews, would see none of them. This runs that same script against stand-ins for the
// page's elements and puts what it draws where the browser would. In a browser the script then draws it all again,
// so nothing changes for readers there.
//
//   node prerender.js <the page's address> < page.html > page-with-lists.html
'use strict';
const vm = require('vm');
const url = process.argv[2];
let page = require('fs').readFileSync(0, 'utf8');

const start = page.lastIndexOf('<script>'), end = page.lastIndexOf('</script>');
if (start < 0 || end < start) throw new Error('no script at the end of the page');
const code = page.slice(start + 8, end);

const made = new Map(); // elements the script looked up by id, with what it put in them
function stand(id) {
  const el = {
    id, value: '', shown: false, checked: false, dataset: {}, style: {}, html: null,
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, appendChild() {}, append() {}, setAttribute() {}, removeAttribute() {}, getAttribute: () => null,
    querySelector: () => stand(null), querySelectorAll: () => [], closest: () => null, focus() {}, scrollIntoView() {},
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }),
  };
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  Object.defineProperty(el, 'hidden', { get: () => false, set: v => { el.shown = v === false; } });
  Object.defineProperty(el, 'innerHTML', { get: () => el.html || '', set: v => { el.html = String(v); } });
  Object.defineProperty(el, 'textContent', { get: () => '', set: v => { el.html = esc(v); } });
  return el;
}
const byId = id => { if (!made.has(id)) made.set(id, stand(id)); return made.get(id); };
const watcher = class { observe() {} unobserve() {} disconnect() {} };
const never = () => new Promise(() => {});
const box = {
  document: {
    querySelector: s => (/^#[\w-]+$/.test(s) ? byId(s.slice(1)) : stand(null)),
    getElementById: byId, querySelectorAll: () => [], createElement: () => stand(null), addEventListener() {},
    documentElement: stand(null), body: stand(null), fonts: { ready: never() },
  },
  location: new URL(url), navigator: {}, fetch: never, URL, URLSearchParams, Intl, Date, encodeURIComponent, console,
  setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {}, requestAnimationFrame: () => 0,
  addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }), scrollY: 0, innerWidth: 1280, innerHeight: 800,
  MutationObserver: watcher, IntersectionObserver: watcher, ResizeObserver: watcher, DOMParser: class {},
};
box.window = box.self = box.globalThis = box;
vm.runInNewContext(code, box, { filename: url, timeout: 30000 });

let filled = 0, before = page.slice(0, start);
const after = page.slice(start);
for (const [id, el] of made) {
  // a part of the page that the script brings out of hiding
  if (el.shown) before = before.replace(new RegExp('(<[a-z][a-z0-9]*\\b[^>]*\\sid="' + id + '"[^>]*?)\\shidden(?=[\\s>])', 'i'), '$1');
  if (!el.html) continue;
  // the element as the template has it: empty, or holding only a few words
  const at = new RegExp('(<([a-z][a-z0-9]*)\\b[^>]*\\sid="' + id + '"[^>]*>)[^<]*(</\\2>)', 'i');
  if (!at.test(before)) continue;
  before = before.replace(at, (_, open, tag, close) => open + el.html + close);
  filled++;
}
if (!filled) throw new Error('the script drew nothing');
process.stdout.write(before + after);
process.stderr.write(`${filled} lists and lines written into the page`);
