/* ==========================================================================
   TIDS — The Interior Design Studio — Narasaraopet — Interactivity
   ========================================================================== */

(function() {
  "use strict";

  /* ==========================================================================
     Preloader
     ========================================================================== */
  function initPreloader() {
    const preloader = document.getElementById("preloader");
    const fill = document.getElementById("progressFill");
    if (!preloader || !fill) return;

    let progress = 0;
    const interval = setInterval(() => {
      progress += Math.floor(Math.random() * 15) + 5;
      if (progress >= 100) {
        progress = 100;
        clearInterval(interval);
        setTimeout(() => {
          preloader.style.transition = "opacity 0.8s cubic-bezier(0.76, 0, 0.24, 1), visibility 0.8s";
          preloader.style.opacity = "0";
          preloader.style.visibility = "hidden";
          document.body.classList.add("loaded");
          
          // Trigger initial hero visual animation
          const heroBg = document.getElementById("heroBg");
          if (heroBg) {
            heroBg.style.transform = "scale(1)";
          }
        }, 300);
      }
      fill.style.width = progress + "%";
    }, 45);
  }

  /* ==========================================================================
     Custom Cursor (Desktop only)
     ========================================================================== */
  function initCustomCursor() {
    const cursor = document.getElementById("customCursor");
    const dot = document.getElementById("customCursorDot");
    if (!cursor || !dot) return;

    let posX = 0, posY = 0;
    let mouseX = 0, mouseY = 0;

    // Fast tracking for the inner dot
    window.addEventListener("mousemove", (e) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
      dot.style.left = mouseX + "px";
      dot.style.top = mouseY + "px";
    });

    // Lag/inertia tracking for the outer ring
    function updateRing() {
      posX += (mouseX - posX) * 0.12;
      posY += (mouseY - posY) * 0.12;
      cursor.style.left = posX + "px";
      cursor.style.top = posY + "px";
      requestAnimationFrame(updateRing);
    }
    updateRing();

    // Hover states
    const hoverElements = 'a, button, select, input, textarea, .work-card, .material-item, .filter-btn';
    
    document.addEventListener("mouseover", (e) => {
      if (e.target.closest(hoverElements)) {
        cursor.classList.add("hover");
      }
    });

    document.addEventListener("mouseout", (e) => {
      if (e.target.closest(hoverElements)) {
        cursor.classList.remove("hover");
      }
    });
  }

  /* ==========================================================================
     Navbar & Scroll Behavior
     ========================================================================== */
  function initScrollBehavior() {
    const navbar = document.getElementById("navbar");
    const navLinks = document.querySelectorAll(".nav-link");
    const sections = document.querySelectorAll("section[id]");
    
    window.addEventListener("scroll", () => {
      if (window.scrollY > 50) {
        navbar.classList.add("scrolled");
      } else {
        navbar.classList.remove("scrolled");
      }

      // Active state highlight based on viewport position
      let currentSectionId = "";
      sections.forEach(section => {
        const top = section.offsetTop - 150;
        const height = section.offsetHeight;
        if (window.scrollY >= top && window.scrollY < top + height) {
          currentSectionId = section.getAttribute("id");
        }
      });

      navLinks.forEach(link => {
        link.classList.remove("active");
        if (link.getAttribute("href") === "#" + currentSectionId) {
          link.classList.add("active");
        }
      });
    });

    // Mobile Navbar toggle
    const toggle = document.getElementById("navToggle");
    const navMenu = document.getElementById("navLinks");
    if (toggle && navMenu) {
      toggle.addEventListener("click", () => {
        toggle.classList.toggle("active");
        navMenu.classList.toggle("open");
      });

      navLinks.forEach(l => l.addEventListener("click", () => {
        toggle.classList.remove("active");
        navMenu.classList.remove("open");
      }));
    }
  }

  /* ==========================================================================
     Manifesto Typography Animation
     ========================================================================== */
  function initManifestoAnimation() {
    const textNode = document.getElementById("manifestoText");
    if (!textNode) return;

    // Wrap each word in a span so we can apply scroll reveal
    const text = textNode.textContent.trim();
    const words = text.split(" ");
    textNode.innerHTML = words.map(w => `<span>${w} </span>`).join("");

    const spans = textNode.querySelectorAll("span");

    // Scroll reveal logic
    window.addEventListener("scroll", () => {
      const rect = textNode.getBoundingClientRect();
      const windowHeight = window.innerHeight;
      
      // Calculate how far into the viewport the section is
      if (rect.top < windowHeight && rect.bottom > 0) {
        const scrolledRatio = (windowHeight - rect.top) / (windowHeight + rect.height * 0.4);
        
        spans.forEach((span, idx) => {
          // Stagger opacity according to ratio
          const triggerIndex = spans.length * scrolledRatio;
          if (idx < triggerIndex) {
            span.style.opacity = "1";
            span.style.color = "#ffffff";
          } else {
            span.style.opacity = "0.2";
            span.style.color = "rgba(255, 255, 255, 0.2)";
          }
        });
      }
    });
  }

  /* ==========================================================================
     Works Gallery
     ========================================================================== */
  function renderWorks() {
    const grid = document.getElementById("worksGrid");
    if (!grid) return;

    grid.innerHTML = PROJECTS.map(p => `
      <div class="work-card reveal-item" data-category="${p.category}">
        <div class="img-wrap">
          <img src="${p.img}" alt="${p.title} - ${p.category} space by TIDS" loading="lazy">
          <div class="card-hover-info">
            <div class="hover-info-inner">
              <p>${p.desc}</p>
              <div class="hover-specs">
                <span>${p.specs.area}</span>
                <span>/</span>
                <span>${p.specs.timeline}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="work-details">
          <div>
            <h3>${p.title}</h3>
            <div class="work-tags">
              ${p.materials.map(m => `<span>${m}</span>`).join("")}
            </div>
          </div>
          <div class="work-meta-right">
            <div class="work-cat">${p.category}</div>
            <div class="work-yr">${p.year} / ${p.location}</div>
          </div>
        </div>
      </div>
    `).join("");

    initGalleryFilters();
  }

  function initGalleryFilters() {
    const filters = document.querySelectorAll(".filter-btn");
    const cards = document.querySelectorAll(".work-card");
    if (!filters.length || !cards.length) return;

    filters.forEach(btn => {
      btn.addEventListener("click", () => {
        filters.forEach(f => f.classList.remove("active"));
        btn.classList.add("active");

        const category = btn.dataset.filter;
        cards.forEach(card => {
          card.style.transition = "opacity 0.4s cubic-bezier(0.25, 1, 0.5, 1), transform 0.4s cubic-bezier(0.25, 1, 0.5, 1)";
          if (category === "all" || card.dataset.category === category) {
            card.style.display = "flex";
            setTimeout(() => {
              card.style.opacity = "1";
              card.style.transform = "scale(1)";
            }, 50);
          } else {
            card.style.opacity = "0";
            card.style.transform = "scale(0.97)";
            setTimeout(() => {
              card.style.display = "none";
            }, 400);
          }
        });
      });
    });
  }

  /* ==========================================================================
     Materiality Tabs
     ========================================================================== */
  function initMaterialityShowcase() {
    const listNode = document.getElementById("materialList");
    const visual = document.getElementById("materialVisual");
    if (!listNode || !visual) return;

    // Render materials
    listNode.innerHTML = MATERIALS.map((m, idx) => `
      <div class="material-item ${idx === 0 ? 'active' : ''}" data-index="${idx}">
        <div class="material-header">
          <h4>${m.name}</h4>
          <span class="material-role">${m.role}</span>
        </div>
        <p>${m.desc}</p>
      </div>
    `).join("");

    const items = listNode.querySelectorAll(".material-item");
    const visualImages = [
      "works_shibuya.jpg", // Concrete
      "works_cafe.jpg",    // Cedar Wood
      "works_aoyama.jpg"   // Steel / Glass
    ];

    items.forEach(item => {
      item.addEventListener("click", () => {
        items.forEach(i => i.classList.remove("active"));
        item.classList.add("active");

        const index = parseInt(item.dataset.index);
        if (visualImages[index]) {
          visual.style.opacity = "0.3";
          visual.style.transform = "scale(1.02)";
          setTimeout(() => {
            visual.src = visualImages[index];
            visual.style.opacity = "1";
            visual.style.transform = "scale(1)";
          }, 300);
        }
      });
    });
  }

  /* ==========================================================================
     Render Team
     ========================================================================== */
  function renderTeam() {
    const grid = document.getElementById("teamGrid");
    if (!grid) return;

    grid.innerHTML = TEAM.map(t => `
      <div class="team-card">
        <div class="team-img-wrap">
          <img src="${t.img}" alt="${t.name} - ${t.role}" loading="lazy">
        </div>
        <div class="team-info">
          <h4>${t.name}</h4>
          <span class="team-role">${t.role}</span>
          <p class="team-bio">${t.bio}</p>
        </div>
      </div>
    `).join("");
  }

  /* ==========================================================================
     Form Validation & Handlers
     ========================================================================== */
  function initInquiryForm() {
    const form = document.getElementById("inquiryForm");
    const status = document.getElementById("formStatus");
    if (!form || !status) return;

    const validators = {
      name: (val) => val.trim().length >= 3 || "Please enter your full name (min 3 characters).",
      email: (val) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val) || "Please enter a valid email address.",
      projectType: (val) => val !== "" || "Please select a project type.",
      message: (val) => val.trim().length >= 10 || "Please provide brief details about your spatial vision (min 10 characters)."
    };

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      let isValid = true;

      Object.keys(validators).forEach(fieldName => {
        const fieldWrap = document.getElementById("f-" + fieldName);
        const input = form.elements[fieldName];
        if (!fieldWrap || !input) return;

        const validationResult = validators[fieldName](input.value);
        const errSpan = fieldWrap.querySelector(".err");

        if (validationResult !== true) {
          isValid = false;
          fieldWrap.classList.add("invalid");
          if (errSpan) errSpan.textContent = validationResult;
        } else {
          fieldWrap.classList.remove("invalid");
          if (errSpan) errSpan.textContent = "";
        }
      });

      if (isValid) {
        status.classList.add("show");
        form.reset();
        
        // Hide success message after 8 seconds
        setTimeout(() => {
          status.classList.remove("show");
        }, 8000);
      }
    });
  }

  /* ==========================================================================
     Initialization
     ========================================================================== */
  document.addEventListener("DOMContentLoaded", () => {
    initPreloader();
    initCustomCursor();
    initScrollBehavior();
    
    // Render and build dynamic sections
    renderWorks();
    initMaterialityShowcase();
    renderTeam();
    
    initManifestoAnimation();
    initInquiryForm();

    // Footer copyright year
    const yr = document.getElementById("year");
    if (yr) yr.textContent = new Date().getFullYear();
  });

})();
