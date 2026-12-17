"use strict";
// Xưởng Reels — giao diện web. Trạng thái lấy từ /api/trang_thai mỗi giây; mọi xử lý vẫn ở phía Python.
const $ = (s) => document.querySelector(s);
const KHUNG = [
  ["goc", "", "Bản gốc (video nguồn)"], ["en", "EN", "Tiếng Anh"], ["vi", "VI", "Tiếng Việt"],
  ["ko", "KO", "Tiếng Hàn"], ["th", "TH", "Tiếng Thái"], ["ja", "JA", "Tiếng Nhật"],
];
const CHU_TT = { trong: "", dang: "Đang xử lý", xong: "Hoàn thành", loi: "Lỗi" };
let tt = null;          // trạng thái gần nhất
let daNapCaiDat = false;
let soNk = 0;

async function api(duong, than) {
  const r = await fetch(duong, than === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(than),
  });
  return r.json();
}
function bao(s) { $("#bao").textContent = s || ""; }

// ------------------------------------------------------------------ dựng 6 khung
function dungLuoi() {
  const luoi = $("#luoi");
  for (const [k, ma, ten] of KHUNG) {
    const el = document.createElement("div");
    el.className = "khung trong";
    el.id = "k-" + k;
    el.innerHTML = `
      <div class="dau-khung">
        <span class="ma" title="${ten}">${ma || "Gốc"}</span>
        <span class="trang-thai"></span>
        ${k === "goc" ? "" : `<button class="icon-khung lam-lai" title="Sản xuất lại riêng bản ${ten}"><svg class="ic"><use href="#i-redo"/></svg></button>`}
        <button class="icon-khung tai" title="Tải xuống để đăng bài"><svg class="ic"><use href="#i-down"/></svg></button>
      </div>
      <div class="man">
        <video preload="metadata" controls controlslist="nodownload noplaybackrate noremoteplayback"
               disablepictureinpicture playsinline class="an"></video>
        <div class="phu"></div>
      </div>`;
    luoi.appendChild(el);
    const lamLai = el.querySelector(".lam-lai");
    if (lamLai) lamLai.onclick = async () => {
      const r = await api("/api/lam_lai", { ngon: k });
      bao(r.loi); capNhat();
    };
    el.querySelector(".tai").onclick = async () => { const r = await api("/api/tai", { khung: k }); bao(r.loi); };
  }
  coGian();
}

// Kích thước khung: 3 cột × 2 hàng, giữ 9:16, cao bằng cột nút bên trái (không thừa chỗ trống).
const DU_TIEN_DO = 34;   // chừa chỗ thanh tiến trình dưới các nút
function coGian() {
  const p = $("#phai");
  const cach = 12, dau = 36 + 2;
  const tren = p.getBoundingClientRect().top + 12;
  const cotTrai = $("#nut-nhat-ky").getBoundingClientRect().bottom + DU_TIEN_DO - tren;
  const W = p.clientWidth - 24, H = Math.min(p.clientHeight - 24, cotTrai);
  const theoRong = (W - 2 * cach) / 3 - 2;
  const theoCao = ((H - cach) / 2 - dau) * 9 / 16;
  const r = Math.max(120, Math.floor(Math.min(theoRong, theoCao)));
  document.documentElement.style.setProperty("--rong-khung", r + "px");
  return { r, cotTrai };
}
// Lần đầu: thu cửa sổ vừa khít cột trái + 6 khung (cửa sổ ứng dụng của Xưởng).
function vuaCuaSo() {
  const p = $("#phai");
  const tren = p.getBoundingClientRect().top + 12;
  const cotTrai = $("#nut-nhat-ky").getBoundingClientRect().bottom + DU_TIEN_DO - tren;
  const r = Math.floor((((cotTrai - 12) / 2) - 38) * 9 / 16);
  const can = { w: $(".trai").offsetWidth + 24 + 3 * (r + 2) + 2 * 12, h: tren + cotTrai + 12 };
  try { window.resizeTo(window.outerWidth - window.innerWidth + can.w, window.outerHeight - window.innerHeight + can.h); }
  catch (e) { /* trình duyệt thường không cho đổi cỡ — bỏ qua */ }
  coGian();
}
window.addEventListener("resize", coGian);

// ------------------------------------------------------------------ thiết lập bên trái
function napCaiDat(c) {
  $("#kenh").value = c.ten_kenh || "";
  document.querySelectorAll(".chon-mot").forEach((nh) => {
    const ten = nh.dataset.ten;
    let gt = String(c[ten]);
    if (ten === "toc_do") gt = String(parseFloat(c[ten] || 1));
    nh.querySelectorAll("button").forEach((b) => b.classList.toggle("bat", b.dataset.gt === gt));
  });
  document.querySelectorAll(".bat-tat button").forEach((b) => b.classList.toggle("bat", !!c[b.dataset.ten]));
  document.querySelectorAll("#ngon-ngu button").forEach((b) =>
    b.classList.toggle("bat", (c.ngon_ngu || []).includes(b.dataset.ngon)));
}
function docCaiDat() {
  const c = { ten_kenh: $("#kenh").value.trim() };
  document.querySelectorAll(".chon-mot").forEach((nh) => {
    const b = nh.querySelector("button.bat");
    if (b) c[nh.dataset.ten] = nh.dataset.ten === "toc_do" ? parseFloat(b.dataset.gt) : b.dataset.gt;
  });
  document.querySelectorAll(".bat-tat button").forEach((b) => { c[b.dataset.ten] = b.classList.contains("bat"); });
  c.ngon_ngu = [...document.querySelectorAll("#ngon-ngu button.bat")].map((b) => b.dataset.ngon);
  return c;
}
document.querySelectorAll(".chon-mot").forEach((nh) => nh.querySelectorAll("button").forEach((b) => {
  b.onclick = () => { nh.querySelectorAll("button").forEach((x) => x.classList.toggle("bat", x === b)); };
}));
document.querySelectorAll(".bat-tat button, #ngon-ngu button").forEach((b) => {
  b.onclick = () => b.classList.toggle("bat");
});

$("#xoa-nguon").onclick = () => { $("#nguon").value = ""; $("#nguon").focus(); };
$("#dan").onclick = async () => {
  let s = "";
  try { s = await navigator.clipboard.readText(); } catch (e) { /* dùng máy chủ */ }
  if (!s) s = (await api("/api/clipboard")).chu || "";
  s = s.trim().split(/\s+/)[0] || "";
  if (s) $("#nguon").value = s; else bao("Clipboard không có link.");
};
$("#chon-tep").onclick = async () => {
  const r = await api("/api/chon_tep", {});
  if (r.duong_dan) $("#nguon").value = r.duong_dan;
};
$("#san-xuat").onclick = async () => {
  bao("");
  const r = await api("/api/san_xuat", { nguon: $("#nguon").value, cai_dat: docCaiDat() });
  bao(r.loi); capNhat();
};
$("#huy").onclick = () => api("/api/huy", {});
$("#thu-muc").onclick = () => api("/api/thu_muc", {});
$("#ket-noi").onclick = () => api("/api/mo_extension", {});
$("#nut-nhat-ky").onclick = () => { $("#nhat-ky").classList.toggle("an"); docNhatKy(); };
$("#dong-nk").onclick = () => $("#nhat-ky").classList.add("an");
$("#chep-cau-lenh").onclick = async () => {
  const r = await api("/api/cau_lenh");
  if (r.loi) return bao(r.loi);
  try { await navigator.clipboard.writeText(r.chu); bao(""); } catch (e) { bao("Không chép được vào clipboard."); }
};
$("#dan-tra-loi").onclick = async () => {
  $("#o-tra-loi").value = (await api("/api/clipboard")).chu || "";
  $("#hop-tra-loi").classList.remove("an");
};
$("#dong-tra-loi").onclick = () => $("#hop-tra-loi").classList.add("an");
$("#gui-tra-loi").onclick = async () => {
  const r = await api("/api/tra_loi", { chu: $("#o-tra-loi").value });
  bao(r.loi);
  if (!r.loi) $("#hop-tra-loi").classList.add("an");
};

// ------------------------------------------------------------------ cập nhật từ máy chủ
function veKhung(k, x, s) {
  const el = $("#k-" + k);
  el.className = "khung " + x.tt;
  el.querySelector(".trang-thai").title = CHU_TT[x.tt] || "Chưa sản xuất";
  const v = el.querySelector("video"), phu = el.querySelector(".phu");
  const src = x.phien ? `/video/${k}?v=${x.phien}` : "";
  const coVideo = !!src && x.tt !== "dang";
  if (coVideo) {
    if (v.dataset.src !== src) { v.dataset.src = src; v.src = src; }
    v.classList.remove("an"); phu.classList.add("an");
  } else {
    if (v.dataset.src) { v.pause(); v.removeAttribute("src"); v.dataset.src = ""; v.load(); }
    v.classList.add("an");
    phu.className = "phu" + (x.tt === "loi" ? " loi" : "") + (x.tt === "trong" ? " an" : "");
    if (x.tt === "dang") {
      const pt = Math.round((s.td || 0) * 100);
      phu.innerHTML = `<div class="so">${pt}%</div><div class="thanh"><i style="width:${pt}%"></i></div>
        <div>${esc(s.chu_td || "Đang xử lý…")}</div>`;
    } else if (x.tt === "loi") {
      phu.innerHTML = `<div>${esc(x.loi || "Lỗi")}</div><div>Bấm biểu tượng xoay để sản xuất lại.</div>`;
    } else phu.innerHTML = "";
  }
  const lamLai = el.querySelector(".lam-lai");
  if (lamLai) lamLai.disabled = s.dang_chay || !s.nguon;
  el.querySelector(".tai").disabled = !x.phien || x.tt === "dang";
}
function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

// Máy chủ Xưởng không trả lời (đã tắt) → nói rõ thay vì để khung video im lặng.
let daMat = false;
function matKetNoi() {
  if (daMat) return;
  daMat = true;
  document.body.classList.add("mat-ket-noi");
  const kn = $("#ket-noi");
  kn.textContent = "○ Xưởng đã tắt — mở lại Xưởng Reels";
  kn.classList.remove("noi");
}
addEventListener("pagehide", () => { try { navigator.sendBeacon("/api/dong", "{}"); } catch (e) {} });

async function capNhat() {
  let s;
  try { s = await api("/api/trang_thai"); } catch (e) { matKetNoi(); return; }
  if (daMat) { daMat = false; document.body.classList.remove("mat-ket-noi"); }
  tt = s;
  $("#phien-ban").textContent = "v" + s.phien_ban;
  const kn = $("#ket-noi");
  kn.textContent = s.ket_noi === "codex" ? "● Codex" : s.ket_noi === "chatgpt" ? "● ChatGPT" : "○ ChatGPT";
  kn.classList.toggle("noi", !!s.ket_noi);
  if (!daNapCaiDat) {
    napCaiDat(s.cai_dat); daNapCaiDat = true;
    if (s.nguon && !$("#nguon").value) $("#nguon").value = s.nguon;
  }
  for (const [k] of KHUNG) veKhung(k, s.khung[k], s);
  $("#san-xuat").disabled = s.dang_chay;
  $("#huy").disabled = !s.dang_chay;
  $("#tay").classList.toggle("an", !s.cho_tay);
  $("#tien-do").classList.toggle("an", !s.dang_chay);
  if (s.dang_chay) {
    $("#thanh").style.width = Math.round(s.td * 100) + "%";
    $("#chu-td").textContent = s.chu_td || "";
  }
  if (s.so_nhat_ky !== soNk && !$("#nhat-ky").classList.contains("an")) docNhatKy();
}
async function docNhatKy() {
  const r = await api("/api/nhat_ky?tu=" + soNk);
  const pre = $("#nk");
  const cuoi = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
  pre.textContent += r.dong.map((d) => d + "\n").join("");
  soNk = r.tong;
  if (cuoi) pre.scrollTop = pre.scrollHeight;
}

dungLuoi();
setTimeout(vuaCuaSo, 50);
capNhat();
setInterval(capNhat, 1000);
