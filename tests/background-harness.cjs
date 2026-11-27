// 用假的 chrome API 把 background.js 跑起来，验证「右键菜单 → 翻译 → 规范化 → 复制到剪贴板」。
// 不依赖真实 Chrome；网络请求是真的（Google 主、MyMemory 兜底）。
// background.js 是 ESM（Chrome 的 MV3 service worker 不吃 importScripts），所以这里用动态 import。
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const ROOT = path.join(__dirname, "..");
const calls = { created: [], executeScript: [], badge: [], sendMessage: [], createDocument: [] };
const listeners = { onInstalled: [], onClicked: [] };
const store = {};

// 让用例可以控制两条复制路径各自的成败
let offscreenResult = { ok: true };
let inTabResult = true;

globalThis.chrome = {
  runtime: {
    onInstalled: { addListener: (fn) => listeners.onInstalled.push(fn) },
    sendMessage: async (msg) => {
      calls.sendMessage.push(msg);
      return offscreenResult;
    },
  },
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
      // 真实的 local 同时支持回调与 Promise，background.js 用的是 Promise 形式
      get: async (keys) => {
        if (typeof keys === "string") return { [keys]: store[keys] };
        const out = {};
        (Array.isArray(keys) ? keys : Object.keys(keys || {})).forEach((k) => (out[k] = store[k]));
        return out;
      },
      set: async (obj) => Object.assign(store, obj),
    },
  },
  scripting: {
    executeScript: async (opts) => {
      calls.executeScript.push(opts);
      return [{ result: inTabResult }];
    },
  },
  offscreen: {
    hasDocument: async () => false,
    createDocument: async (opts) => {
      calls.createDocument.push(opts);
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

  const onClicked = listeners.onClicked[0];

  // 2. 主路径：翻译 → 规范化 → offscreen 写剪贴板
  await onClicked({ menuItemId: "translate-it-name", selectionText: "用户登录页面" }, { id: 7 });
  const sent = calls.sendMessage.at(-1);
  check("交给 offscreen 复制的文本", !!sent && sent.type === "copy" && sent.text === "user-login-page", sent && sent.text);
  check(
    "结果落盘为成功",
    store.lastResult?.ok === true && store.lastResult?.name === "user-login-page",
    JSON.stringify(store.lastResult)
  );
  check("offscreen 建文档且理由是 CLIPBOARD", calls.createDocument.some((o) => (o.reasons || []).includes("CLIPBOARD")));
  check("主路径成功时不动页面", calls.executeScript.length === 0, `executeScript ${calls.executeScript.length}`);

  // 3. 历史记录落盘
  check("写入历史记录", (store.history || []).some((h) => h.name === "user-login-page"));

  // 4. 已经是英文（含驼峰）时不再走翻译
  await onClicked({ menuItemId: "translate-it-name", selectionText: "userLoginPage" }, { id: 7 });
  check("驼峰英文直接规范化", store.lastResult?.name === "user-login-page", store.lastResult?.name);

  // 5. offscreen 不可用时回落到页面注入
  offscreenResult = { ok: false };
  await onClicked({ menuItemId: "translate-it-name", selectionText: "数据备份脚本" }, { id: 8 });
  const injected = calls.executeScript.at(-1);
  check("offscreen 失败时注入页面兜底", !!injected && injected.target?.tabId === 8 && injected.args[0] === "data-backup-script", injected && injected.args[0]);
  check("兜底成功也记成成功", store.lastResult?.ok === true && store.lastResult?.name === "data-backup-script", JSON.stringify(store.lastResult));

  // 6. 两条路径都失败：必须留下能看懂的错误，而不是静默
  offscreenResult = { ok: false };
  inTabResult = false;
  await onClicked({ menuItemId: "translate-it-name", selectionText: "订单列表页" }, { id: 9 });
  check(
    "两条路径都失败时记录原因",
    store.lastResult?.ok === false && /写剪贴板失败/.test(store.lastResult?.error || ""),
    store.lastResult?.error
  );

  // 7. 空白选中：不翻译、不复制，但把原因写清楚
  inTabResult = true;
  const before = { script: calls.executeScript.length, message: calls.sendMessage.length, badge: calls.badge.length };
  await onClicked({ menuItemId: "translate-it-name", selectionText: "   " }, { id: 7 });
  check(
    "空白选中不复制",
    calls.executeScript.length === before.script && calls.sendMessage.length === before.message,
    `script ${calls.executeScript.length - before.script} / copy ${calls.sendMessage.length - before.message}`
  );
  check("空白选中给出原因", store.lastResult?.error === "没有选中文字", store.lastResult?.error);

  // 8. 注意：最后这两条都故意打了 error 徽标，所以第 7 条不再断言徽标数量

  const failed = results.filter((r) => !r.ok);
  console.log(`\n${failed.length === 0 ? "全部通过" : failed.length + " 条失败"}（${results.length} 条）`);
  // 让 flash() 的 setTimeout 自然结束再退出，避免 process.exit 打断 libuv 句柄
  process.exitCode = failed.length === 0 ? 0 : 1;
}

main().catch((err) => {
  console.error("harness error:", err);
  process.exitCode = 1;
});