// Scroll reveal animation - excluding footer
function revealElements() {
  const reveals = document.querySelectorAll(".reveal:not(footer .reveal)");
  reveals.forEach((element) => {
    const elementTop = element.getBoundingClientRect().top;
    const elementVisible = 150;

    if (elementTop < window.innerHeight - elementVisible) {
      element.classList.add("active");
    }
  });
}

// Particle effect
function createParticle() {
  const particle = document.createElement("div");
  particle.className = "particle";
  particle.style.left = Math.random() * 100 + "%";
  particle.style.animationDelay = Math.random() * 2 + "s";
  particle.style.animationDuration = Math.random() * 3 + 7 + "s";
  document.body.appendChild(particle);

  setTimeout(() => {
    particle.remove();
  }, 10000);
}

// Reveal on scroll
window.addEventListener("scroll", revealElements);
window.addEventListener("load", revealElements);

// Add initial particles and animate background
setInterval(createParticle, 3000);
for (let i = 0; i < 5; i++) {
  setTimeout(createParticle, i * 1000);
}

// // Background gradient transition
let colorIndex = 0;
const colors = [
  "linear-gradient(135deg, #0f0f23 0%, #1a1a3e 50%, #2d1b69 100%)",
  "linear-gradient(135deg, #1a1a3e 0%, #2d1b69 50%, #0f0f23 100%)",
  "linear-gradient(135deg, #2d1b69 0%, #0f0f23 50%, #1a1a3e 100%)",
];

setInterval(() => {
  colorIndex = (colorIndex + 1) % colors.length;
  document.body.style.background = colors[colorIndex];
}, 10000);

// Initialize animations
window.addEventListener("scroll", revealElements);
window.addEventListener("load", revealElements);
setInterval(createParticle, 3000);
