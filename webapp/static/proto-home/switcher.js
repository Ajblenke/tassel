// PROTOTYPE switcher: flips between variant files A.html, B.html, C.html. Throwaway.
(function () {
  const V = [["A", "Product hero"], ["D", "Chalkboard"]];
  const here = (location.pathname.match(/([AD])\.html$/) || [, "A"])[1];
  const i = V.findIndex(v => v[0] === here);
  const go = d => { location.href = V[(i + d + V.length) % V.length][0] + ".html" + location.hash; };
  const bar = document.createElement("div");
  bar.setAttribute("style", "position:fixed;bottom:18px;left:50%;transform:translateX(-50%);z-index:9999;background:#111;color:#fff;font:600 14px system-ui;border-radius:999px;padding:6px 8px;display:flex;gap:8px;align-items:center;box-shadow:0 6px 24px rgba(0,0,0,.35)");
  const b = (t, d) => { const x = document.createElement("button"); x.textContent = t; x.setAttribute("style", "background:#333;color:#fff;border:0;border-radius:999px;width:30px;height:30px;cursor:pointer;font:inherit"); x.onclick = () => go(d); return x; };
  const lab = document.createElement("span"); lab.textContent = "PROTOTYPE " + V[i][0] + " · " + V[i][1]; lab.setAttribute("style", "padding:0 6px");
  bar.append(b("‹", -1), lab, b("›", 1));
  document.addEventListener("keydown", e => { const t = e.target; if (t.matches && t.matches("input,textarea,[contenteditable]")) return; if (e.key === "ArrowLeft") go(-1); if (e.key === "ArrowRight") go(1); });
  document.addEventListener("DOMContentLoaded", () => document.body.append(bar));
})();
