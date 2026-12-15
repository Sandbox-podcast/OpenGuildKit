// Each screenshot stays with its caption without script or reduced-motion support.
// At comfortable desktop sizes the live scroll scene mirrors the active chapter.
const story = document.querySelector(".story");
const chapters = Array.from(story.querySelectorAll(".chapters > li"));
const projection = story.querySelector(".projection");
const hero = document.querySelector(".hero");
const motion = matchMedia("(prefers-reduced-motion: no-preference)");
const wide = matchMedia("(min-width: 960px) and (min-height: 590px)");
const heroVariables = ["--turn", "--pitch", "--roll", "--lean", "--offset"];
let frame = 0;
let tracking = false;
let active;
let heroVisible = false;
let storyVisible = false;

const visibility = typeof IntersectionObserver === "function" ? new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.target === hero) heroVisible = entry.isIntersecting;
    if (entry.target === story) storyVisible = entry.isIntersecting;
  }
  update();
}, {rootMargin: "120px 0px"}) : null;

function selectChapter(chapter) {
  if (!chapter || chapter === active) return;
  active?.classList.remove("current");
  active?.removeAttribute("aria-current");
  active = chapter;
  chapter.classList.add("current");
  chapter.setAttribute("aria-current", "step");
  const source = chapter.querySelector(".shot");
  const screenshot = source.querySelector("img").cloneNode();
  screenshot.loading = "eager";
  screenshot.alt = "";
  projection.href = source.href;
  projection.replaceChildren(screenshot);
}

function draw() {
  frame = 0;
  if (!tracking) return;

  // Measure first, then update the two scenes. Offscreen scenes do not read layout.
  const box = heroVisible && hero.getBoundingClientRect();
  const half = window.innerHeight / 2;
  const storyBox = storyVisible && story.getBoundingClientRect();
  let selected;
  let distance = Infinity;
  if (storyBox && storyBox.top < half * 2 && storyBox.bottom > 0) {
    for (const chapter of chapters) {
      const rect = chapter.getBoundingClientRect();
      const position = rect.top + rect.height / 2 - half;
      if (Math.abs(position) < Math.abs(distance)) {
        selected = chapter;
        distance = position;
      }
    }
  }

  if (box && box.bottom > 0) {
    const depth = 1 - Math.min(1, Math.max(0, -box.top / Math.max(1, box.height) * 1.65));
    const values = [-9 * depth + "deg", 3 * depth + "deg", depth + "deg", 4 * depth + "deg", (depth - 1) * 5 + "%"];
    heroVariables.forEach((name, index) => setStyle(hero, name, values[index]));
  }
  if (selected) {
    selectChapter(selected);
    setStyle(projection, "--angle", Math.max(-3, Math.min(3, distance / half * 4)) + "deg");
  }
}

function setStyle(element, name, value) {
  if (element.style.getPropertyValue(name) !== value) element.style.setProperty(name, value);
}

function update() {
  if (tracking && !frame && (heroVisible || storyVisible)) frame = requestAnimationFrame(draw);
}

function layout() {
  const follow = wide.matches && motion.matches;
  if (tracking === follow) return;
  tracking = follow;
  story.classList.toggle("follow", follow);
  projection.hidden = !follow;
  if (follow) {
    if (visibility) {
      visibility.observe(hero);
      visibility.observe(story);
    } else {
      heroVisible = true;
      storyVisible = true;
    }
    window.addEventListener("scroll", update, {passive: true});
    window.addEventListener("resize", update);
    update();
  } else {
    visibility?.disconnect();
    heroVisible = false;
    storyVisible = false;
    window.removeEventListener("scroll", update);
    window.removeEventListener("resize", update);
    cancelAnimationFrame(frame);
    frame = 0;
    for (const name of heroVariables) hero.style.removeProperty(name);
    projection.style.removeProperty("--angle");
    projection.removeAttribute("href");
    projection.replaceChildren();
    active?.classList.remove("current");
    active?.removeAttribute("aria-current");
    active = undefined;
  }
}

motion.addEventListener("change", layout);
wide.addEventListener("change", layout);
story.addEventListener("focusin", event => {
  if (tracking) selectChapter(event.target.closest(".chapters > li"));
});
layout();

// Native links open the original files without script, including with modifiers.
const viewer = document.querySelector("dialog");
if (viewer.showModal) {
  const detail = viewer.querySelector(".detail");
  const scale = viewer.querySelector(".scale");
  const viewerTitle = viewer.querySelector("#titre-capture");
  let source;
  function fit(whole) {
    detail.classList.toggle("fit", whole);
    scale.textContent = whole ? "Taille réelle" : "Vue entière";
    const [x, y] = source.dataset.focus.split(" ").map(Number);
    detail.scrollLeft = whole ? 0 : x - detail.clientWidth / 2;
    detail.scrollTop = whole ? 0 : y - detail.clientHeight / 2;
  }
  scale.addEventListener("click", () => fit(!detail.classList.contains("fit")));
  viewer.addEventListener("close", () => source?.focus({preventScroll: true}));
  window.addEventListener("popstate", () => {
    if (viewer.open) viewer.close();
  });
  document.querySelectorAll(".shot, .projection, .hero-shot").forEach(link => {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || viewer.open) return;
      const isHero = link.classList.contains("hero-shot");
      source = link === projection ? active?.querySelector(".shot") : link;
      if (!source) return;
      event.preventDefault();
      const original = isHero ? hero.querySelector(".desktop") : source.querySelector("img");
      const image = original.cloneNode();
      image.className = "";
      image.loading = "eager";
      viewerTitle.textContent = isHero ? "Détail du tableau de bord" : source.closest("section").classList.contains("evidence")
        ? "Détail de la preuve simulée" : source.closest("li").querySelector("h3").textContent;
      detail.replaceChildren(image);
      viewer.showModal();
      fit(false);
    });
  });
}

const copy = document.querySelector(".command button");
if (navigator.clipboard?.writeText) {
  const status = document.getElementById("copie-installation");
  copy.hidden = false;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.querySelector(".command code").textContent);
      status.textContent = "Commande copiée.";
    } catch {
      status.textContent = "Copie refusée. Sélectionnez la commande pour la copier.";
    }
  });
}
