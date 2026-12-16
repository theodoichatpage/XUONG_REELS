// Nền của extension: làm trung gian gọi Xưởng trên máy (127.0.0.1) thay cho trang chatgpt.com
// (trang https không được gọi thẳng địa chỉ http trên máy).
// Tự cập nhật: Xưởng gửi số phiên bản extension đi kèm (X-Xuong-Ext). Khác số của mình → nạp lại từ thư mục
// (Xưởng đã chép bản mới vào đó). Sau khi nạp lại, tải lại các tab ChatGPT để chạy mã mới.
const XUONG = "http://127.0.0.1:47321";
const BAN = chrome.runtime.getManifest().version;

async function nap_lai(ban_moi) {
  // chống vòng lặp: mỗi phiên bản đích chỉ thử nạp lại 1 lần / 2 phút (thư mục chưa kịp chép xong…)
  const k = await chrome.storage.local.get("nap_lai");
  const cu = k.nap_lai || {};
  if (cu.ban === ban_moi && Date.now() - cu.luc < 120000) return;
  await chrome.storage.local.set({nap_lai: {ban: ban_moi, luc: Date.now()}});
  chrome.runtime.reload();
}

chrome.runtime.onInstalled.addListener(async (d) => {
  if (d.reason !== "update" && d.reason !== "install") return;
  const tabs = await chrome.tabs.query({url: "https://chatgpt.com/*"});
  for (const t of tabs) chrome.tabs.reload(t.id);
});

chrome.runtime.onMessage.addListener((m, _from, tra) => {
  (async () => {
    try {
      const url = XUONG + m.duong + (m.duong.includes("?") ? "&" : "?") + "ext=" + BAN;
      const r = await fetch(url, m.du_lieu ? {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(m.du_lieu)
      } : {});
      const ban_xuong = r.headers.get("X-Xuong-Ext");
      const d = await r.json();
      tra({ok: true, d});
      if (ban_xuong && ban_xuong !== BAN && !m.du_lieu && !(d && d.ma)) setTimeout(() => nap_lai(ban_xuong), 300);
    } catch (e) {
      tra({ok: false, loi: String(e)});
    }
  })();
  return true;
});
