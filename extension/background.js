// 选中文字 → 右键「翻译并复制为项目名」→ kebab-case 英文进剪贴板。
//
// 复制是这里最容易出错的一步：翻译是异步的，等结果回来时「用户手势」已经过期，
// 页面里的 navigator.clipboard.writeText / execCommand('copy') 都会被拒。
// 所以主力走 offscreen 文档（reasons:["CLIPBOARD"] 允许无手势写剪贴板），
// 页面内注入只当兜底；两条都失败时把原因写进 lastResult，由工具栏弹层显示。

import { normalize } from "./naming.mjs";

const MENU_ID = "translate-it-name";
const OFFSCREEN_PATH = "offscreen.html";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ID,
      title: "翻译并复制为项目名",
      contexts: ["selection"]
    });
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== MENU_ID) return;
  const text = (info.selectionText || "").trim();
  if (!text) {
    await saveResult({ ok: false, source: "", error: "没有选中文字" });
    flash("err");
    return;
  }
  try {
    const english = await translate(text);
    if (!english) throw new Error("翻译结果为空");
    const name = normalize(english);
    const copied = await copyText(tab?.id, name);
    if (!copied.ok) throw new Error("写剪贴板失败（" + copied.detail + "）");
    await saveHistory(text, name);
    await saveResult({ ok: true, source: text, name });
    flash("ok");
  } catch (err) {
    const message = String(err?.message || err);
    console.error("TranslateIt failed:", err);
    await saveResult({ ok: false, source: text, error: message });
    flash("err");
  }
});

async function copyText(tabId, text) {
  const offscreen = await copyViaOffscreen(text);
  if (offscreen.ok) return { ok: true, detail: "offscreen" };
  if (await copyInTab(tabId, text)) return { ok: true, detail: "页面注入" };
  return { ok: false, detail: "offscreen " + offscreen.detail + "；页面注入也被拒" };
}

async function copyViaOffscreen(text) {
  try {
    const opened = typeof chrome.offscreen?.hasDocument === "function" && (await chrome.offscreen.hasDocument());
    if (!opened) {
      await chrome.offscreen.createDocument({
        url: OFFSCREEN_PATH,
        reasons: ["CLIPBOARD"],
        justification: "把翻译好的项目名写进系统剪贴板"
      });
    }
    const res = await chrome.runtime.sendMessage({ type: "copy", text });
    if (res?.ok === true) return { ok: true };
    // offscreen.js 会把失败现场一起回传，原样带到弹层里，用户不用开开发者工具
    const errors = Array.isArray(res?.errors) ? res.errors.join("；") : "没有收到 offscreen 的回应";
    const env = res?.env ? "（focus=" + res.env.focus + ", visibility=" + res.env.visibility + "）" : "";
    return { ok: false, detail: errors + env };
  } catch (err) {
    console.warn("offscreen copy failed:", err);
    return { ok: false, detail: String(err?.message || err) };
  }
}

async function copyInTab(tabId, text) {
  if (typeof tabId !== "number") return false;
  try {
    const [res] = await chrome.scripting.executeScript({
      target: { tabId },
      func: (value) => {
        const area = document.createElement("textarea");
        area.value = value;
        area.setAttribute("readonly", "");
        area.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
        (document.body || document.documentElement).appendChild(area);
        let ok = false;
        try {
          area.focus();
          area.select();
          area.setSelectionRange(0, value.length);
          ok = document.execCommand("copy");
        } catch (e) {
          ok = false;
        }
        area.remove();
        return ok;
      },
      args: [text]
    });
    return res?.result === true;
  } catch (err) {
    console.warn("in-tab copy failed:", err);
    return false;
  }
}

function flash(kind) {
  chrome.action.setBadgeBackgroundColor({ color: kind === "ok" ? "#4ade80" : "#f87171" });
  chrome.action.setBadgeText({ text: kind === "ok" ? "OK" : "!" });
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 1500);
}

async function saveResult(result) {
  await chrome.storage.local.set({ lastResult: { ...result, at: Date.now() } });
}

async function saveHistory(source, name) {
  const { history = [] } = await chrome.storage.local.get("history");
  history.unshift({ source, name, at: Date.now() });
  await chrome.storage.local.set({ history: history.slice(0, 20) });
}

async function translate(text) {
  if (!/[\u4e00-\u9fa5]/.test(text) && /^[\x20-\x7e]+$/.test(text)) return text;
  try {
    return await google(text);
  } catch (e) {
    return await mymemory(text);
  }
}

async function google(text) {
  const url =
    "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q=" +
    encodeURIComponent(text);
  const res = await fetch(url);
  if (!res.ok) throw new Error("google " + res.status);
  const data = await res.json();
  if (!Array.isArray(data?.[0])) throw new Error("google shape");
  return data[0].map((seg) => seg?.[0] || "").join("").trim();
}

async function mymemory(text) {
  const url =
    "https://api.mymemory.translated.net/get?q=" +
    encodeURIComponent(text) +
    "&langpair=zh-CN|en";
  const res = await fetch(url);
  if (!res.ok) throw new Error("mymemory " + res.status);
  const data = await res.json();
  const out = data?.responseData?.translatedText;
  if (!out) throw new Error("mymemory shape");
  return out.trim();
}