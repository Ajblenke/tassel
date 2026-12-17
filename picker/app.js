const base = "http://127.0.0.1:8324/proto-home/opt/";
let picks = {};
const st = document.getElementById("status");
async function save(){ await fetch("/picks",{method:"POST",body:JSON.stringify(picks)}); st.textContent="Saved " + new Date().toLocaleTimeString() + " · " + Object.keys(picks).filter(k=>picks[k].pick).length + " picked"; }
(async()=>{
  const items = await (await fetch("/items")).json(); picks = await (await fetch("/picks")).json();
  const m = document.getElementById("m");
  for (const [item, opts] of Object.entries(items)) {
    const s = document.createElement("section"); s.innerHTML = `<h2>${item}</h2>`;
    const row = document.createElement("div"); row.className = "row";
    for (const o of opts) {
      const d = document.createElement("div"); d.className = "opt" + ((picks[item]||{}).pick===o?" on":"");
      d.innerHTML = `<div class="bar"><button class="pick">Pick ${o.toUpperCase()}</button><a href="${base}${item}-${o}.html" target="_blank">open full page</a></div><iframe loading="lazy" src="${base}${item}-${o}.html"></iframe>`;
      d.querySelector(".pick").onclick = () => { picks[item] = {...(picks[item]||{}), pick:o}; row.querySelectorAll(".opt").forEach(x=>x.classList.remove("on")); d.classList.add("on"); save(); };
      row.append(d);
    }
    const t = document.createElement("textarea"); t.placeholder = "Optional note (for example: B, but with A's colors)"; t.value = (picks[item]||{}).note||"";
    let tm; t.oninput = () => { clearTimeout(tm); tm = setTimeout(()=>{ picks[item] = {...(picks[item]||{}), note:t.value}; save(); }, 500); };
    s.append(row, t); m.append(s);
  }
})();
