// 选中文字 → 右键「翻译并复制为项目名」→ kebab-case 英文进剪贴板。

import { normalize } from "./naming.mjs";

const MENU_ID = "translate-it-name";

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
  if (!text) return;
  try {
    const english = await translate(text);
    if (!english) throw new Error("empty translation");
    const name = normalize(english);
    await copyInTab(tab.id, name);
    await saveHistory(text, name);
    flash("ok");
  } catch (err) {
    console.error("TranslateIt failed:", err);
    flash("err");
  }
});

async function copyInTab(tabId, text) {
  await chrome.scripting.executeScript({
    target: { tabId },
    func: async (value) => {
      try {
        await navigator.clipboard.writeText(value);
        return true;
      } catch (e) {
        const area = document.createElement("textarea");
        area.value = value;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        const ok = document.execCommand("copy");
        area.remove();
        return ok;
      }
    },
    args: [text]
  });
}

function flash(kind) {
  chrome.action.setBadgeBackgroundColor({ color: kind === "ok" ? "#4ade80" : "#f87171" });
  chrome.action.setBadgeText({ text: kind === "ok" ? "OK" : "!" });
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 1500);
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
