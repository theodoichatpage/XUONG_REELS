// Chạy trên chatgpt.com: hỏi Xưởng có việc không → mở cuộc chat mới → đính ảnh + dán câu lệnh → gửi →
// chờ ChatGPT viết xong (có khối JSON) → gửi trả lời về Xưởng. Không bấm gì khác, không đọc cuộc chat cũ.
(() => {
  const KHOA = "xuong_reels_viec";
  const ngu = (ms) => new Promise((r) => setTimeout(r, ms));
  const goi = (duong, du_lieu) => new Promise((r) => {
    try { chrome.runtime.sendMessage({duong, du_lieu}, (x) => r(x || {ok: false})); } catch (e) { r({ok: false}); }
  });
  const bao = (ma, chu, loi = false) => goi("/bao", {ma, chu, loi});
  let ban = false;

  function o_nhap() {
    return document.querySelector("#prompt-textarea") || document.querySelector("div[contenteditable='true']");
  }

  async function cho(dk, toi_da_ms, buoc = 500) {
    const t0 = Date.now();
    while (Date.now() - t0 < toi_da_ms) {
      const x = dk();
      if (x) return x;
      await ngu(buoc);
    }
    return null;
  }

  function nut_gui() {
    return document.querySelector("button[data-testid='send-button']") ||
      document.querySelector("#composer-submit-button") ||
      document.querySelector("button[aria-label*='Send' i], button[aria-label*='Gửi' i]");
  }

  function dang_viet() {
    return !!document.querySelector("button[data-testid='stop-button'], button[aria-label*='Stop' i]");
  }

  function tra_loi_cuoi() {
    const ds = document.querySelectorAll("[data-message-author-role='assistant']");
    return ds.length ? ds[ds.length - 1] : null;
  }

  async function dinh_anh(anh) {
    const inp = [...document.querySelectorAll("input[type='file']")].find((i) => (i.accept || "").includes("image") || !i.accept);
    if (!inp) throw new Error("không thấy chỗ đính tệp");
    const dt = new DataTransfer();
    for (const a of anh) {
      const b = Uint8Array.from(atob(a.b64), (c) => c.charCodeAt(0));
      dt.items.add(new File([b], a.ten, {type: "image/jpeg"}));
    }
    inp.files = dt.files;
    inp.dispatchEvent(new Event("change", {bubbles: true}));
    // chờ ảnh tải lên xong (nút gửi bật lại)
    await ngu(1500);
    await cho(() => { const b = nut_gui(); return b && !b.disabled; }, 120000);
  }

  function dan_chu(o, chu) {
    o.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", chu);
    o.dispatchEvent(new ClipboardEvent("paste", {clipboardData: dt, bubbles: true, cancelable: true}));
    if (!(o.innerText || "").includes(chu.slice(0, 40))) document.execCommand("insertText", false, chu);
  }

  async function lam(viec) {
    const ma = viec.ma;
    await bao(ma, "đang dán câu lệnh vào ChatGPT");
    const o = await cho(o_nhap, 30000);
    if (!o) throw new Error("không thấy ô nhập của ChatGPT (chưa đăng nhập?)");
    if (viec.anh && viec.anh.length) await dinh_anh(viec.anh);
    dan_chu(o, viec.cau_lenh);
    await ngu(800);
    const b = await cho(() => { const x = nut_gui(); return x && !x.disabled ? x : null; }, 60000);
    if (!b) throw new Error("nút Gửi không bật");
    const truoc = document.querySelectorAll("[data-message-author-role='assistant']").length;
    b.click();
    await bao(ma, "đã gửi, chờ ChatGPT trả lời");
    const co = await cho(() => document.querySelectorAll("[data-message-author-role='assistant']").length > truoc, 180000, 1000);
    if (!co) throw new Error("ChatGPT không trả lời sau 3 phút");
    // chờ viết xong: không còn nút Dừng và chữ đứng yên 4 giây
    let cu = "", yen = 0;
    const t0 = Date.now();
    while (Date.now() - t0 < 15 * 60000) {
      await ngu(1000);
      const el = tra_loi_cuoi();
      const chu = el ? el.innerText : "";
      if (!dang_viet() && chu === cu && chu.length > 20) { if (++yen >= 4) break; } else yen = 0;
      cu = chu;
    }
    const el = tra_loi_cuoi();
    const khoi = el ? [...el.querySelectorAll("pre code, code")].map((c) => c.innerText).filter((s) => s.includes("{")) : [];
    const chu = khoi.length ? "```json\n" + khoi.sort((a, b) => b.length - a.length)[0] + "\n```" : (el ? el.innerText : "");
    const r = await goi("/tra_loi", {ma, chu, url: location.href});
    if (!r.ok) throw new Error("không gửi được trả lời về Xưởng (Xưởng đã tắt?)");
    await bao(ma, "đã gửi trả lời về Xưởng");
  }

  async function vong() {
    if (ban) return;
    if (!chrome.runtime || !chrome.runtime.id) {       // extension vừa tự cập nhật: mã cũ trên trang đã mồ côi
      if (!sessionStorage.getItem(KHOA)) location.reload();
      return;
    }
    ban = true;
    try {
      const dang = sessionStorage.getItem(KHOA);
      if (dang) {                                       // đã chuyển sang cuộc chat mới cho việc này
        sessionStorage.removeItem(KHOA);
        const r = await goi("/viec?ma=" + encodeURIComponent(dang));
        if (r.ok && r.d && r.d.ma) {
          try { await lam(r.d); } catch (e) { await bao(r.d.ma, "lỗi: " + e.message, true); }
        }
        return;
      }
      const r = await goi("/viec");
      if (!r.ok || !r.d || !r.d.ma) return;
      if (location.pathname !== "/" || tra_loi_cuoi()) {
        sessionStorage.setItem(KHOA, r.d.ma);
        await bao(r.d.ma, "mở cuộc chat mới");
        location.href = "https://chatgpt.com/";
        return;
      }
      try { await lam(r.d); } catch (e) { await bao(r.d.ma, "lỗi: " + e.message, true); }
    } finally {
      ban = false;
    }
  }

  setInterval(vong, 4000);
  setTimeout(vong, 1500);
})();
