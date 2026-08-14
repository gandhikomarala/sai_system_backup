/* ============================================================
   TIDS — The Interior Design Studio — Narasaraopet Mock Data
   ============================================================ */

const STUDIO_METADATA = {
  name: "TIDS",
  fullName: "The Interior Design Studio",
  tagline: "Your interior over responsibility.",
  manifesto: "Design gives form to what materials, functions, the environment, and identity are naturally inclined to become.",
  coordinates: "16.2231° N, 80.0544° E",
  location: "Narasaraopet 522601, Palnadu District, AP",
  instagram: "tids.insta",
  followers: "347",
  posts: "68"
};

const PROJECTS = [
  {
    id: "narasaraopet-residence",
    title: "OY-House",
    category: "Residential",
    year: "2025",
    location: "Narasaraopet, Palnadu",
    materials: ["White Oak", "Raw Concrete", "Linen"],
    desc: "A minimalist modern residence in Narasaraopet emphasizing spatial volume, custom white oak joinery, and textured raw concrete surfaces. Designed to harvest morning sunlight.",
    img: "works_shibuya.jpg",
    specs: { area: "142 sqm", timeline: "14 months", type: "Private Residential" }
  },
  {
    id: "palnadu-studio",
    title: "Palnadu Studio",
    category: "Workspace",
    year: "2025",
    location: "Narasaraopet",
    materials: ["Brushed Aluminum", "Frosted Glass", "Steel"],
    desc: "A modular design gallery and creative workspace in Narasaraopet. Clean geometric partitions of brushed aluminum and frosted glass divide the space while maintaining diffuse light penetration.",
    img: "works_aoyama.jpg",
    specs: { area: "210 sqm", timeline: "9 months", type: "Creative Workspace" }
  },
  {
    id: "guntur-cafe",
    title: "CAFE SUMI",
    category: "Commercial",
    year: "2026",
    location: "Guntur",
    materials: ["Charcoal Plaster", "Cedar Wood", "Slate"],
    desc: "A meditative micro-cafe in Guntur focusing on tactile contrast. Textured dark charcoal plaster walls absorb light, while warm cedar wood benches offer a tactile seating experience.",
    img: "works_cafe.jpg",
    specs: { area: "45 sqm", timeline: "6 months", type: "Hospitality" }
  },
  {
    id: "vijayawada-penthouse",
    title: "K-Residence",
    category: "Residential",
    year: "2026",
    location: "Vijayawada",
    materials: ["Washi Paper", "Raw Concrete", "Cedar Wood"],
    desc: "A penthouse bedroom in Vijayawada balancing traditional materiality with modern raw structure. Sliding doors with custom-textured washi paper diffuse light next to a raw concrete column.",
    img: "works_washi.jpg",
    specs: { area: "88 sqm", timeline: "11 months", type: "Private Residence" }
  }
];

const MATERIALS = [
  {
    name: "RAW CONCRETE",
    role: "Structure & Atmosphere",
    desc: "Cast in-situ with rough board markings, concrete acts as our silent anchor, capturing the passage of time through shifting light and shadow."
  },
  {
    name: "NATURAL TIMBER",
    role: "Tactility & Warmth",
    desc: "From cedar to white oak, timber provides a direct tactile connection. We treat it with natural oils to preserve its scent and warm organic surface."
  },
  {
    name: "METAL & GLASS",
    role: "Precision & Light",
    desc: "Brushed aluminum and hand-rolled glass add elements of precision. They interact with light, diffusing and reflecting it across structural planes."
  }
];

const TEAM = [
  {
    name: "Kenji Takahashi",
    role: "Founder & Principal Architect",
    bio: "Principal designer at TIDS. Believes design should feel inevitable, responding to the natural inclination of materials and environment.",
    img: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><rect width='100%' height='100%' fill='%23121212'/><circle cx='150' cy='110' r='70' fill='%23222222'/><rect x='60' y='210' width='180' height='60' rx='30' fill='%23222222'/></svg>"
  },
  {
    name: "Elena Rossi",
    role: "Lead Interior Designer",
    bio: "Specializes in spatial layouts and material sensory research. Focuses on the relationship between acoustics, lighting, and tactile surfaces.",
    img: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><rect width='100%' height='100%' fill='%23121212'/><circle cx='150' cy='110' r='70' fill='%23222222'/><rect x='60' y='210' width='180' height='60' rx='30' fill='%23222222'/></svg>"
  }
];

const ICONS = {
  arrowRight: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M5 12h14M12 5l7 7-7 7"/></svg>',
  instagram: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/></svg>',
  mapPin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M21 10c0 7-9 13-9 13s-9-6-9-12a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>'
};
