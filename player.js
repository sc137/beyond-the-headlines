"use strict";
for (const article of document.querySelectorAll("article")) {
  const audio = article.querySelector("audio");
  const chapters = [...article.querySelectorAll(".chapters button")];
  const cues = [...article.querySelectorAll(".cues button")];
  function mark(button, active) {
    if (active) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
  function highlight() {
    const t = audio.currentTime;
    chapters.forEach((b, i) => mark(b, t >= +b.dataset.time &&
      (!chapters[i+1] || t < +chapters[i+1].dataset.time)));
    cues.forEach(b => mark(b, t >= +b.dataset.time && t < +b.dataset.end));
  }
  audio.addEventListener("timeupdate", highlight);
  audio.addEventListener("play", () => {
    for (const other of document.querySelectorAll("audio")) {
      if (other !== audio) other.pause();
    }
  });
  article.addEventListener("click", event => {
    const button = event.target.closest("button[data-time]");
    if (!button) return;
    const seek = () => { audio.currentTime = Number(button.dataset.time); };
    if (audio.readyState) seek();
    else audio.addEventListener("loadedmetadata", seek, {once:true});
    audio.play().catch(() => audio.focus());
  });
}
