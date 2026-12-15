"use strict";
/* Theme: persisted explicit choice wins; otherwise prefers-color-scheme.
   Initial value is set pre-paint by the inline head script (no FOUC). */
function resolveTheme(stored, prefersDark) {
  if (stored === "dark" || stored === "light") return stored;
  return prefersDark ? "dark" : "light";
}

function highlightCode(text) {
  function esc(t) { return t.replace(/&/g, "&amp;").replace(/</g, "&lt;"); }
  var re = /("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')|(https?:\/\/[^\s"'<>]+)|((?:^|(?<=\s))(?:#[^\n]*|\/\/[^\n]*))|\b(python|py|def|return|import|from|if|else|elif|for|while|true|false|null|None|True|False|run|steps|uses|with)\b|(?<![\w-])(\d+(?:\.\d+)?)\b/gm;
  var out = "", last = 0, m;
  while ((m = re.exec(text)) !== null) {
    out += esc(text.slice(last, m.index));
    var cls = m[1] ? "tok-s" : m[3] ? "tok-c" : m[4] ? "tok-k" : m[5] ? "tok-n" : null;
    out += cls ? '<span class="' + cls + '">' + esc(m[0]) + "</span>" : esc(m[0]);
    last = m.index + m[0].length;
    if (m[0].length === 0) re.lastIndex++;
  }
  return out + esc(text.slice(last));
}
if (typeof module !== "undefined") module.exports = { resolveTheme, highlightCode };
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () {
  var btn = document.querySelector(".theme-btn");
  function sync() {
    var dark = document.documentElement.dataset.theme === "dark";
    if (btn) {
      btn.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
      btn.setAttribute("aria-pressed", String(dark));
      btn.querySelector(".icon-sun").style.display = dark ? "" : "none";
      btn.querySelector(".icon-moon").style.display = dark ? "none" : "";
    }
  }
  if (btn) btn.addEventListener("click", function () {
    var next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("aeh-theme", next); } catch (e) {}
    sync();
  });
  sync();
  /* Copy buttons on every code block */
  document.querySelectorAll("pre").forEach(function (pre) {
    var wrap = document.createElement("div"); wrap.className = "codewrap";
    pre.parentNode.insertBefore(wrap, pre); wrap.appendChild(pre);
    var b = document.createElement("button");
    b.type = "button"; b.className = "copy-btn"; b.textContent = "Copy";
    b.setAttribute("aria-label", "Copy code to clipboard");
    b.addEventListener("click", function () {
      var text = pre.innerText;
      function done() { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1600); }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, done);
      else { var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); } catch (e) {} ta.remove(); done(); }
    });
    wrap.appendChild(b);
  });
  /* Lightweight syntax highlighting (own tokenizer, no CDN).
     Single pass: strings and URLs are consumed whole before comments are
     considered, so "//" inside https://... and "#" inside a URL fragment
     are never mis-highlighted as comments. A comment marker only counts
     at line start or after whitespace. */
  document.querySelectorAll("pre code").forEach(function (code) {
    code.innerHTML = highlightCode(code.textContent);
  });
});

