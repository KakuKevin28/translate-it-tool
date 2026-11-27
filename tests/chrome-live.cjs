// 在真实浏览器里加载扩展，连上它的 service worker 验证：扩展真的启动、菜单 API 可用、
// 菜单真的建出来了。
// 用法：node tests/chrome-live.cjs
//   可用 CHROME_PATH 指定内核；默认优先用 Playwright 自带的开源 Chromium，因为品牌版
//   Google Chrome 137+ 会直接忽略 --load-extension（日志：--load-extension is not allowed
//   in Google Chrome, ignoring.），那种情况下本脚本只能测到「浏览器起来了」。
const { spawn } = require("node:child_process");
const http = require("node:http");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const BROWSER_CANDIDATES = [
  process.env.CHROME_PATH,
  path.join(os.homedir(), "AppData", "Local", "ms-playwright", "chromium-1217", "chrome-win64", "chrome.exe"),
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
].filter(Boolean);
const CHROME = BROWSER_CANDIDATES.find((p) => fs.existsSync(p)) || BROWSER_CANDIDATES[0];
const EXT = path.join(__dirname, "..", "extension");
const MANIFEST_NAME = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json"), "utf8")).name;
const PORT = 9300 + Math.floor(Math.random() * 200);
const PROFILE = path.join(os.tmpdir(), `ti-live-${Date.now()}`);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function getJson(url) {
  return new Promise((resolve, reject) => {
    http
      .get(url, (res) => {
        let body = "";
        res.on("data", (c) => (body += c));
        res.on("end", () => {
          try {
            resolve(JSON.parse(body));
          } catch (e) {
            reject(new Error("bad json: " + body.slice(0, 120)));
          }
        });
      })
      .on("error", reject);
  });
}

async function waitForDebugger(timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      return await getJson(`http://127.0.0.1:${PORT}/json/version`);
    } catch {
      await sleep(300);
    }
  }
  throw new Error("debugger port never opened");
}

function cdp(wsUrl) {
  const ws = new WebSocket(wsUrl);
  const pending = new Map();
  let nextId = 1;
  const ready = new Promise((res, rej) => {
    ws.addEventListener("open", res);
    ws.addEventListener("error", rej);
  });
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
    }
  });
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = nextId++;
      pending.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  return { ready, send, close: () => ws.close() };
}

(async () => {
  if (!fs.existsSync(CHROME)) throw new Error("chrome not found: " + CHROME);
  fs.rmSync(PROFILE, { recursive: true, force: true });

  const chrome = spawn(
    CHROME,
    [
      // TI_HEADED=1 时开有头窗口：offscreen 文档的剪贴板资格在 headless 下更严格，
      // 需要偶尔用真实窗口复核一次
      ...(process.env.TI_HEADED === "1" ? ["--window-position=0,0", "--window-size=1000,700"] : ["--headless=new"]),
      "--disable-gpu",
      "--no-first-run",
      "--no-default-browser-check",
      // Chrome 137 起默认关掉 --load-extension，这个 feature 开关是官方留的后门
      "--disable-features=DisableLoadExtensionCommandLineSwitch,Translate",
      `--user-data-dir=${PROFILE}`,
      `--load-extension=${EXT}`,
      `--remote-debugging-port=${PORT}`,
      "about:blank",
    ],
    { stdio: "ignore" }
  );

  let failed = 0;
  const check = (name, ok, detail) => {
    if (!ok) failed++;
    console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  → " + detail : ""}`);
  };
  const skip = (name, why) => console.log(`SKIP  ${name}  → ${why}`);

  try {
    const version = await waitForDebugger();
    check("Chrome 启动并开启调试端口", !!version.Browser, version.Browser);

    // 未打包扩展的 id 由路径哈希算出、脚本里没法预知，只能挨个连 service worker 问扩展名
    let conn = null;
    let sw = null;
    for (let i = 0; i < 30 && !conn; i++) {
      const targets = await getJson(`http://127.0.0.1:${PORT}/json/list`);
      for (const t of targets.filter((x) => x.type === "service_worker")) {
        let probe = null;
        try {
          probe = cdp(t.webSocketDebuggerUrl);
          await probe.ready;
          await probe.send("Runtime.enable");
          const r = await probe.send("Runtime.evaluate", {
            expression: "chrome.runtime.getManifest().name",
            returnByValue: true,
          });
          if (r.result?.value === MANIFEST_NAME) {
            conn = probe;
            sw = t;
            break;
          }
        } catch {
          // 不是我们的 worker，连不上就跳过
        }
        probe?.close();
      }
      if (!conn) await sleep(500);
    }
    check("扩展 service worker 已加载", !!conn, sw && sw.url);
    if (!conn) throw new Error("找不到「" + MANIFEST_NAME + "」的 service worker，扩展可能没加载");

    const evalExpr = (expression) =>
      conn.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });

    const apis = await evalExpr(
      `JSON.stringify({
         name: chrome.runtime.getManifest().name,
         menus: typeof chrome.contextMenus?.create,
         onClicked: typeof chrome.contextMenus?.onClicked?.hasListeners === "function"
           ? chrome.contextMenus.onClicked.hasListeners() : null,
         badge: typeof chrome.action?.setBadgeText
       })`
    );
    const apiState = JSON.parse(apis.result.value);
    check("就是我们的扩展", apiState.name === MANIFEST_NAME, apiState.name);
    check("contextMenus API 可用", apiState.menus === "function", apiState.menus);
    check("右键菜单监听已注册", apiState.onClicked === true, String(apiState.onClicked));
    check("action badge API 可用", apiState.badge === "function", apiState.badge);

    // 没有 contextMenus.getAll，只能靠「重复 create 同一 id 应报 duplicate」证明菜单已建
    const dup = await evalExpr(
      `new Promise((resolve) => {
         chrome.contextMenus.create(
           { id: "translate-it-name", title: "x", contexts: ["selection"] },
           () => resolve(String(chrome.runtime.lastError?.message || "no-error"))
         );
       })`
    );
    const dupMsg = dup.result?.value || "";
    check("菜单确实已创建（重复 id 被拒）", /duplicate/i.test(dupMsg), dupMsg);

    // 1.1.0 的剪贴板修复必须真机验证：剪贴板写入靠 offscreen 文档完成，
    // 所以这里真的建一个 offscreen 文档、让它复写一段唯一文本，再回头读系统剪贴板。
    const manifest = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json"), "utf8"));
    check("manifest 有 offscreen 权限", (manifest.permissions || []).includes("offscreen"), (manifest.permissions || []).join(","));
    // clipboardWrite 缺了这一步，offscreen 里的 execCommand('copy') 会静默返回 false
    check("manifest 有 clipboardWrite 权限", (manifest.permissions || []).includes("clipboardWrite"), (manifest.permissions || []).join(","));

    const marker = "ti-live-" + Date.now();
    const copied = await evalExpr(
      `(async () => {
         try {
           const has = await chrome.offscreen.hasDocument();
           if (!has) {
             await chrome.offscreen.createDocument({
               url: "offscreen.html",
               reasons: ["CLIPBOARD"],
               justification: "活体验证"
             });
           }
           const res = await chrome.runtime.sendMessage({ type: "copy", text: ${JSON.stringify(marker)} });
           return JSON.stringify({ ok: res && res.ok, res: res });
         } catch (err) {
           return JSON.stringify({ ok: false, error: String(err && err.message || err) });
         }
       })()`
    );
    const copyState = JSON.parse(copied.result?.value || "{}");
    check("offscreen 文档能写剪贴板", copyState.ok === true, JSON.stringify(copyState));

    if (copyState.ok === true) {
      const { execFileSync } = require("node:child_process");
      // headless Chrome 用的是假剪贴板，execCommand 会返回 true 但系统剪贴板不变，
      // 所以系统级闭环只在有头模式（TI_HEADED=1）里断言
      if (process.env.TI_HEADED === "1") {
        let got = "";
        try {
          got = execFileSync("powershell", ["-NoProfile", "-Command", "Get-Clipboard -Raw"], { encoding: "utf8" }).trim();
        } catch (err) {
          got = "读取失败: " + err.message;
        }
        check("系统剪贴板里就是那段文本", got === marker, got.slice(0, 60));
      } else {
        skip("系统剪贴板里就是那段文本", "headless 用假剪贴板，加 TI_HEADED=1 才能验系统剪贴板");
      }
    }

    conn.close();
  } catch (err) {
    console.error("live check error:", err.message);
    failed++;
  } finally {
    chrome.kill();
    await sleep(500);
    fs.rmSync(PROFILE, { recursive: true, force: true });
  }

  console.log(`\n${failed === 0 ? "全部通过" : failed + " 项失败"}`);
  process.exit(failed === 0 ? 0 : 1);
})();