// 用假的 chrome API 把 background.js 跑起来，验证「右键菜单 → 翻译 → 规范化 → 注入复制」这条链路。
// 不依赖真实 Chrome；网络请求是真的（Google 主、MyMemory 兜底）。
// background.js 是 ESM（Chrome 的 MV3 service worker 不吃 importScripts），所以这里用动态 import。
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const ROOT = path.join(__dirname, "..");
const calls = { created: [], executeScript: [], badge: [], storage: null };
const listeners = { onInstalled: [], onClicked: [] };

globalThis.chrome = {
  runtime: { onInstalled: { addListener: (fn) => listeners.onInstalled.push(fn) } },
  contextMenus: {
    removeAll: (cb) => cb && cb(),
    create: (opts, cb) => {
      calls.created.push(opts);
      cb && cb();
    },
    onClicked: { addListener: (fn) => listeners.onClicked.push(fn) },
  },
  storage: {
    local: {
      // 真实 API 同时支持回调和 Promise，background.js 用的是 Promise 形式
      get: async (key) => ({}),
      set: async (obj) => {
        calls.storage = obj;
      },
    },
  },
  scripting: {
    executeScript: async (opts) => {
      calls.executeScript.push(opts);
      // 模拟页面里执行复制函数；返回结果不参与断言
      return [{ result: true }];
    },
  },
  action: { setBadgeText: (opts) => calls.badge.push(opts), setBadgeBackgroundColor: () => {} },
};

const results = [];
function check(name, ok, detail) {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  → " + detail : ""}`);
}

async function main() {
  // chrome 桩必须先就位，background.js 一加载就会调用 chrome.runtime.onInstalled
  await import(pathToFileURL(path.join(ROOT, "extension", "background.js")).href);

  // 1. 安装时注册的菜单项
  listeners.onInstalled.forEach((fn) => fn());
  const menu = calls.created[0];
  check("注册选中文字右键菜单", !!menu && menu.contexts.join() === "selection", menu && menu.title);
  check("菜单 id 一致", !!menu && menu.id === "translate-it-name", menu && menu.id);

  // 2. 触发菜单：中文 → kebab-case
  const onClicked = listeners.onClicked[0];
  await onClicked({ menuItemId: "translate-it-name", selectionText: "用户登录页面" }, { id: 7 });
  const injected = calls.executeScript.at(-1);
  const copied = injected && injected.args && injected.args[0];
  check("翻译并规范化后注入复制", copied === "user-login-page", String(copied));
  check("注入到当前标签页", !!injected && injected.target && injected.target.tabId === 7);

  // 3. 历史记录落盘
  check("写入历史记录", !!calls.storage && JSON.stringify(calls.storage).includes("user-login-page"));

  // 4. 已经是英文（含驼峰）时不再走翻译
  await onClicked({ menuItemId: "translate-it-name", selectionText: "userLoginPage" }, { id: 7 });
  check("驼峰英文直接规范化", calls.executeScript.at(-1).args[0] === "user-login-page", calls.executeScript.at(-1).args[0]);

  // 5. 空白选中直接忽略：不翻译、不注入、不打徽标
  const before = { script: calls.executeScript.length, badge: calls.badge.length };
  await onClicked({ menuItemId: "translate-it-name", selectionText: "   " }, { id: 7 });
  check(
    "空白选中被忽略",
    calls.executeScript.length === before.script && calls.badge.length === before.badge,
    `script ${calls.executeScript.length - before.script} / badge ${calls.badge.length - before.badge}`
  );

  const failed = results.filter((r) => !r.ok);
  console.log(`\n${failed.length === 0 ? "全部通过" : failed.length + " 条失败"}（${results.length} 条）`);
  // 让 flash() 的 setTimeout 自然结束再退出，避免 process.exit 打断 libuv 句柄
  process.exitCode = failed.length === 0 ? 0 : 1;
}

main().catch((err) => {
  console.error("harness error:", err);
  process.exit(1);
});