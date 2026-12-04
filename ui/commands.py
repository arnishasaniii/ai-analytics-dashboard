"""
Keyboard shortcuts and a command bar.

    Ctrl/Cmd + K   open the command bar (search tabs and actions)
    Alt + 1..9     jump to the 1st..9th tab
    /              focus the question box
    ?              show the shortcuts

The key listener is a few lines of JavaScript that only clicks the app's own
buttons and tabs; every action still runs through normal Streamlit code.
"""

from __future__ import annotations

import streamlit as st

from ui.i18n import LANGUAGES, t

LANGUAGE_NAMES = {"en": "English", "sq": "Shqip"}

_JS = """
<script>
(function () {
  if (window.__axKeys) return;
  window.__axKeys = true;
  const click = (k) => { const b = document.querySelector('.st-key-' + k + ' button'); if (b) b.click(); };
  const typing = (el) => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k') {
      e.preventDefault(); click('cmd_open'); return;
    }
    if (e.altKey && !e.ctrlKey && !e.metaKey && /^Digit[1-9]$/.test(e.code)) {
      const tabs = document.querySelectorAll('.st-key-main_tabs_en [role=tab], .st-key-main_tabs_sq [role=tab], [data-testid=stTabs] [role=tab]');
      const tab = tabs[Number(e.code.slice(5)) - 1];
      if (tab) { e.preventDefault(); tab.click(); }
      return;
    }
    if (typing(document.activeElement) || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === '/' && !e.shiftKey) {
      const box = document.querySelector('[data-testid=stChatInput] textarea');
      if (box) { e.preventDefault(); box.focus(); }
    } else if (e.key === '?' || (e.shiftKey && e.code === 'Slash')) {
      e.preventDefault(); click('cmd_help');
    }
  });
})();
</script>
"""

SHORTCUTS = (("Ctrl / ⌘ + K", "kb_cmd"), ("Alt + 1…9", "kb_tabs"), ("/", "kb_ask"), ("?", "kb_help"))


def install() -> None:
    """Hidden trigger buttons plus the key listener. Call once per run, before st.stop() paths too."""
    with st.container(key="cmd_triggers"):
        if st.button("cmd", key="cmd_open"):
            command_bar()
        if st.button("help", key="cmd_help"):
            shortcuts_dialog()
    st.html(_JS, unsafe_allow_javascript=True)


def _shortcuts_body() -> None:
    for keys, desc in SHORTCUTS:
        left, right = st.columns([2, 5], vertical_alignment="center")
        left.markdown(f"`{keys}`")
        right.markdown(t(desc))


def shortcuts_dialog() -> None:
    # a dialog's title is fixed when it is decorated, so build it per call to follow the language
    st.dialog(t("kb_title"), width="medium")(_shortcuts_body)()


def _actions() -> list:
    """(label, icon, kind, value): tabs registered by the app, then global actions."""
    out = [(label, _icon(label), "tab", label) for label in st.session_state.get("_cmd_tabs", [])]
    if len(LANGUAGES) > 1:
        other = next(k for k in LANGUAGES if k != st.session_state.get("lang", "en"))
        out.append((t("cmd_lang", name=LANGUAGE_NAMES[other]), ":material/translate:", "lang", other))
    if st.session_state.get("source"):
        out.append((t("start_over"), ":material/restart_alt:", "start_over", None))
    out.append((t("kb_title"), ":material/keyboard:", "help", None))
    return out


def _run(kind: str, value) -> None:
    ss = st.session_state
    if kind == "tab":
        ss["_cmd_goto_tab"] = value
    elif kind == "lang":
        ss["_cmd_lang"] = value
    elif kind == "start_over":
        ss["_cmd_start_over"] = True
    elif kind == "help":
        ss["_cmd_help"] = True
    st.rerun()


def command_bar() -> None:
    st.dialog(t("cmd_title"), width="medium", icon=":material/search:")(_command_body)()


def _command_body() -> None:
    query = st.text_input(t("cmd_search"), placeholder=t("cmd_placeholder"), key="cmd_query",
                          label_visibility="collapsed", icon=":material/search:").strip().lower()
    items = [a for a in _actions() if not query or query in _plain(a[0]).lower()]
    if not items:
        st.caption(t("cmd_none"))
    for n, (label, icon, kind, value) in enumerate(items[:14]):
        if st.button(_plain(label), icon=icon, key=f"cmd_item_{n}", type="tertiary", width="stretch"):
            _run(kind, value)
    st.caption(t("cmd_hint"))


def _icon(label: str) -> str:
    return label.split(" ", 1)[0] if label.startswith(":material/") else ":material/tab:"


def _plain(label: str) -> str:
    """Tab labels start with a ':material/x:' icon code; drop it for display and search."""
    return label.split(": ", 1)[1] if label.startswith(":material/") and ": " in label else label


def apply_pending(start_over=None) -> None:
    """Run what the command bar asked for. Call early, before the language switch is drawn."""
    ss = st.session_state
    if ss.pop("_cmd_help", False):
        shortcuts_dialog()
    lang = ss.pop("_cmd_lang", None)
    if lang in LANGUAGES:
        ss["lang"] = lang
        if lang == "en":
            st.query_params.pop("lang", None)
        else:
            st.query_params["lang"] = lang
    if ss.pop("_cmd_start_over", False) and start_over:
        start_over()


def register_tabs(labels: list, tabs_key: str) -> None:
    """Tell the command bar which tabs exist, and switch tab if it asked to. Call just before st.tabs."""
    st.session_state["_cmd_tabs"] = list(labels)
    goto = st.session_state.pop("_cmd_goto_tab", None)
    if goto in labels:
        st.session_state[tabs_key] = goto
