/**
 * Marks the page when it reaches both sides of the screen, so the panels keep clear of the notch
 * on a sideways phone (see --safe-left in styles.css). Chrome on iPhones already keeps the page
 * beside the notch but still reports the notch's width, which would leave the gap twice.
 */
function mark() {
  const across = window.innerWidth > window.innerHeight ? Math.max : Math.min;
  const full = window.innerWidth >= across(screen.width, screen.height) - 1;
  document.documentElement.classList.toggle('edge-to-edge', full);
}

export function watchEdges() {
  mark();
  window.addEventListener('resize', mark);
}
