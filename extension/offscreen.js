// offscreen 文档只干一件事：没有页面焦点、也没有用户手势的时候，把文本写进系统剪贴板。
// MV3 里唯一被允许这么做的地方就是 offscreen 文档（reasons 含 "CLIPBOARD"）。
// 优先级：Clipboard API（offscreen 文档有剪贴板写权限，不依赖焦点）→ execCommand 兜底。

function copyBySelection(text) {
  let area;
  let ok = false;
  try {
    area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    // 不能 display:none，否则 select() 选不中内容
    area.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0";
    (document.body || document.documentElement).appendChild(area);
    area.focus();
    area.select();
    area.setSelectionRange(0, text.length);
    ok = document.execCommand("copy");
  } catch (err) {
    console.warn("offscreen execCommand failed:", err);
  } finally {
    if (area) area.remove();
  }
  return ok;
}

async function copyText(text) {
  const errors = [];

  try {
    await navigator.clipboard.writeText(text);
    return { ok: true, via: "clipboard.writeText" };
  } catch (err) {
    errors.push("writeText: " + String((err && err.message) || err));
  }

  if (copyBySelection(text)) {
    return { ok: true, via: "execCommand" };
  }
  errors.push("execCommand 返回 false");

  // 把现场信息一起回传，弹层和活体测试才能说清为什么失败
  return {
    ok: false,
    errors,
    env: {
      focus: document.hasFocus(),
      visibility: document.visibilityState,
      secure: isSecureContext,
      clipboard: typeof navigator.clipboard,
    },
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.type !== "copy" || typeof msg.text !== "string") return;
  // 首帧时 body 可能还没建好，退一帧再试一次
  if (!document.body) {
    setTimeout(() => copyText(msg.text).then(sendResponse), 30);
    return true;
  }
  copyText(msg.text).then(sendResponse);
  return true;
});