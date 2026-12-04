"""Recent dashboards, kept only in this browser (localStorage): nothing is stored on a server.

Each entry is a saved-view link (column mapping, filters, goal, notes; never the data itself).
"""

from __future__ import annotations

import json

import streamlit as st

from ui.i18n import t

KEY = "tessera_recent"
MAX_ITEMS = 8


def _json(value) -> str:
    # safe inside a <script> block
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def remember(name: str, link: str, note: str = "") -> None:
    """Add or refresh this dashboard at the top of the device's recent list."""
    if not (name and link):
        return
    entry = {"name": name[:80], "link": link, "note": note[:60]}
    st.html(f"""<script>
(function () {{
  try {{
    const e = {_json(entry)};
    const key = {_json(KEY)};
    let list = JSON.parse(localStorage.getItem(key) || "[]").filter(x => x && x.name !== e.name);
    e.when = new Date().toISOString().slice(0, 10);
    list.unshift(e);
    localStorage.setItem(key, JSON.stringify(list.slice(0, {MAX_ITEMS})));
  }} catch (err) {{}}
}})();
</script>""", unsafe_allow_javascript=True)


def landing_list() -> None:
    """A "Recent on this device" card on the landing page; stays hidden when the list is empty."""
    labels = {"title": t("recent_title"), "sub": t("recent_sub"), "clear": t("recent_clear"),
              "open": t("recent_open")}
    st.html(f"""<div id="ax-recent" class="ax-recent" hidden></div>
<script>
(function () {{
  const L = {_json(labels)};
  const key = {_json(KEY)};
  function draw(tries) {{
    const box = document.getElementById("ax-recent");
    if (!box) {{ if (tries < 40) setTimeout(() => draw(tries + 1), 50); return; }}
    let list = [];
    try {{ list = JSON.parse(localStorage.getItem(key) || "[]"); }} catch (err) {{}}
    list = list.filter(x => x && typeof x.link === "string" && /^https?:\\/\\//.test(x.link));
    box.replaceChildren();
    if (!list.length) {{ box.hidden = true; return; }}
    box.hidden = false;
    const head = document.createElement("div");
    head.className = "ax-recent-head";
    const h = document.createElement("strong"); h.textContent = L.title;
    const clear = document.createElement("button");
    clear.type = "button"; clear.className = "ax-recent-clear"; clear.textContent = L.clear;
    clear.onclick = () => {{ try {{ localStorage.removeItem(key); }} catch (err) {{}} draw(0); }};
    head.append(h, clear);
    const sub = document.createElement("div"); sub.className = "ax-recent-sub"; sub.textContent = L.sub;
    const ul = document.createElement("ul");
    for (const x of list) {{
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = x.link; a.target = "_top"; a.textContent = x.name; a.title = L.open;
      const meta = document.createElement("span");
      meta.textContent = [x.note, x.when].filter(Boolean).join(" · ");
      li.append(a, meta); ul.append(li);
    }}
    box.append(head, sub, ul);
  }}
  draw(0);
}})();
</script>""", unsafe_allow_javascript=True)
