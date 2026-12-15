// The static page keeps every caption with its image. On large screens the
// current screenshot follows the reader instead of scrolling out of view.
const story = document.querySelector(".story");
const chapters = Array.from(story.querySelectorAll("li"));
const projection = story.querySelector(".projection");
const hero = document.querySelector(".hero");
const motion = matchMedia("(prefers-reduced-motion: no-preference)");
const wide = matchMedia("(min-width: 960px) and (min-height: 590px)");
let frame = 0;
let active;

function draw() {
  frame = 0;
  const box = hero.getBoundingClientRect();
  const half = window.innerHeight / 2;
  const storyBox = story.getBoundingClientRect();
  const inView = !projection.hidden && storyBox.top < half * 2 && storyBox.bottom > 0;
  const distances = inView ? chapters.map((chapter) => {
    const rect = chapter.getBoundingClientRect();
    return rect.top + rect.height / 2 - half;
  }) : [];

  if (box.bottom > 0) {
    const depth = 1 - Math.min(1, Math.max(0, -box.top / box.height * 1.65));
    hero.style.setProperty("--turn", -14 * depth + "deg");
    hero.style.setProperty("--pitch", 4 * depth + "deg");
    hero.style.setProperty("--roll", 2 * depth + "deg");
    hero.style.setProperty("--lean", 5 * depth + "deg");
    hero.style.setProperty("--offset", (depth - 1) * 12 + "%");
  }
  if (!inView) return;
  const nearest = distances.reduce((a, b) => Math.abs(a) < Math.abs(b) ? a : b);
  const chapter = chapters[distances.indexOf(nearest)];
  if (active !== chapter) {
    active?.classList.remove("current");
    active = chapter;
    chapter.classList.add("current");
    const screenshot = chapter.querySelector("img").cloneNode();
    screenshot.loading = "eager";
    projection.replaceChildren(screenshot);
  }
  projection.style.setProperty("--angle", Math.max(-6, Math.min(6, nearest / half * 8)) + "deg");
}

function update() {
  if (!frame) frame = requestAnimationFrame(draw);
}

function layout() {
  const follow = wide.matches && motion.matches;
  story.classList.toggle("follow", follow);
  projection.hidden = !follow;
  if (motion.matches) {
    window.addEventListener("scroll", update, {passive: true});
    window.addEventListener("resize", update);
    update();
  } else {
    window.removeEventListener("scroll", update);
    window.removeEventListener("resize", update);
    cancelAnimationFrame(frame);
    frame = 0;
  }
}

motion.addEventListener("change", layout);
wide.addEventListener("change", layout);
layout();

const copy = document.querySelector(".command button");
if (navigator.clipboard?.writeText) {
  const status = document.querySelector("[role=status]");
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
