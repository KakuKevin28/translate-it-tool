// kebab-case 规范化，逻辑与 Python 版 translate_it/naming.py 对齐。
// 单独成文件，方便 Node 侧测试：node tests/extension-naming.test.cjs

const MAX_LEN = 50;
const DROP = new Set(["a", "an", "the"]);

function splitWords(text) {
  return text
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .split(/[^A-Za-z0-9]+/)
    .filter(Boolean);
}

function normalize(text) {
  let words = splitWords(text)
    .map((w) => w.toLowerCase())
    .filter((w) => !DROP.has(w));
  if (!words.length) throw new Error("no latin words");
  let name = words.join("-");
  if (/^[0-9]/.test(name)) name = "n-" + name;
  if (name.length > MAX_LEN) {
    const cut = name.slice(0, MAX_LEN);
    const boundary = cut.lastIndexOf("-");
    name = boundary > 0 ? cut.slice(0, boundary) : cut;
  }
  return name.replace(/^-+|-+$/g, "");
}

// background.js 是 module 类型的 service worker（Chrome 已不支持 importScripts），
// 这里用 ESM 导出；Node 侧 require() 也能拿到同样的命名（Node 22+ 支持 require(esm)）。
export { normalize, splitWords };