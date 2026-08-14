/**
 * Nani Rao's Mobile Accessories & Repairing - Main Interactive Scripts
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide Icons if loaded
  if (window.lucide) {
    lucide.createIcons();
  }

  // --- MOBILE MENU TOGGLE ---
  const mobileMenuBtn = document.getElementById('mobile-menu-btn');
  const navLinks = document.getElementById('nav-links');

  if (mobileMenuBtn && navLinks) {
    mobileMenuBtn.addEventListener('click', () => {
      navLinks.classList.toggle('active');
      mobileMenuBtn.classList.toggle('active');
    });

    // Close menu when link clicked
    navLinks.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        navLinks.classList.remove('active');
        mobileMenuBtn.classList.remove('active');
      });
    });
  }

  // --- CATALOG FILTERING ---
  const filterBtns = document.querySelectorAll('.filter-tab');
  const catalogItems = document.querySelectorAll('.product-card');

  filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      // Update active tab
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const filterValue = btn.dataset.filter;

      catalogItems.forEach(item => {
        if (filterValue === 'all' || item.dataset.category === filterValue) {
          item.style.display = 'flex';
          item.style.animation = 'fadeInUp 0.4s ease forwards';
        } else {
          item.style.display = 'none';
        }
      });
    });
  });

  // --- REPAIR ESTIMATOR & WHATSAPP MESSAGE BUILDER ---
  const brandSelect = document.getElementById('calc-brand');
  const modelSelect = document.getElementById('calc-model');
  const issueSelect = document.getElementById('calc-issue');
  const quotePriceEl = document.getElementById('calc-price');
  const quoteTimeEl = document.getElementById('calc-time');
  const whatsappBookBtn = document.getElementById('calc-whatsapp-btn');

  // Phone models mapping per brand
  const brandModels = {
    iphone: ['iPhone 15 / 15 Pro', 'iPhone 14 / 14 Pro', 'iPhone 13 / 13 Pro', 'iPhone 12 / 12 Pro', 'iPhone 11 / XR / 11 Pro', 'iPhone X / XS / XS Max', 'iPhone 7 / 8 / SE'],
    samsung: ['Galaxy S24 / S23 Ultra', 'Galaxy S22 / S21 FE', 'Galaxy A54 / A34 / A14', 'Galaxy M34 / M14', 'Galaxy F54 / F14', 'Galaxy Note Series'],
    vivo: ['Vivo V30 / V29 / V27', 'Vivo T2 / T1 Pro', 'Vivo Y200 / Y100 / Y56', 'Vivo X100 / X90 Series'],
    oppo: ['Oppo Reno 11 / 10 / 8', 'Oppo F25 / F23 / F21', 'Oppo A79 / A58 / A38'],
    oneplus: ['OnePlus 12 / 12R', 'OnePlus 11 / 11R', 'OnePlus 10R / 9R / 8T', 'OnePlus Nord 3 / CE 3 / CE 2'],
    realme: ['Realme 12 Pro / 11 Pro', 'Realme Narzo 60 / 50', 'Realme C67 / C55 / C35'],
    xiaomi: ['Redmi Note 13 / 12 / 11', 'Redmi 13C / 12 / 10', 'Poco X6 / X5 Pro', 'Xiaomi 14 / 13T']
  };

  // Base estimate prices in INR
  const issueEstimates = {
    display: { price: '₹1,200 - ₹3,500', time: '45 Mins' },
    touch: { price: '₹800 - ₹1,800', time: '30 Mins' },
    battery: { price: '₹750 - ₹1,600', time: '30 Mins' },
    charging: { price: '₹350 - ₹700', time: '20 Mins' },
    speaker: { price: '₹300 - ₹600', time: '20 Mins' },
    water: { price: '₹500 - ₹1,500', time: '1 - 2 Hours' },
    motherboard: { price: '₹1,500 - ₹4,000', time: 'Same Day' }
  };

  function updateModelsDropdown() {
    if (!brandSelect || !modelSelect) return;
    const selectedBrand = brandSelect.value;
    modelSelect.innerHTML = '<option value="">Select Model</option>';

    if (selectedBrand && brandModels[selectedBrand]) {
      brandModels[selectedBrand].forEach(m => {
        const opt = document.createElement('option');
        opt.value = m;
        opt.textContent = m;
        modelSelect.appendChild(opt);
      });
      modelSelect.disabled = false;
    } else {
      modelSelect.disabled = true;
    }
    updateEstimateQuote();
  }

  function updateEstimateQuote() {
    if (!issueSelect || !quotePriceEl || !quoteTimeEl || !whatsappBookBtn) return;
    const issueVal = issueSelect.value;
    const brandVal = brandSelect.options[brandSelect.selectedIndex]?.text || '';
    const modelVal = modelSelect.value || 'Mobile';

    if (issueVal && issueEstimates[issueVal]) {
      const est = issueEstimates[issueVal];
      quotePriceEl.textContent = est.price;
      quoteTimeEl.textContent = est.time;

      const issueText = issueSelect.options[issueSelect.selectedIndex].text;
      const msg = `Hello Nani Rao's Mobile Accessories! 👋%0A%0AI want to get a repair quote / book appointment:%0A• *Brand:* ${brandVal}%0A• *Model:* ${modelVal}%0A• *Issue:* ${issueText}%0A%0AEstimated Cost: ${est.price}%0AEstimated Time: ${est.time}%0A%0APlease confirm availability at your shop opposite LG Showroom, Narasaraopet.`;

      whatsappBookBtn.href = `https://wa.me/917386738665?text=${msg}`;
    } else {
      quotePriceEl.textContent = 'Select Issue';
      quoteTimeEl.textContent = '--';
      whatsappBookBtn.href = `https://wa.me/917386738665?text=Hi%20Nani%20Rao's%20Mobile,%20I%20have%20an%20inquiry%20about%20mobile%20repairing%20and%20accessories.`;
    }
  }

  if (brandSelect) brandSelect.addEventListener('change', updateModelsDropdown);
  if (modelSelect) modelSelect.addEventListener('change', updateEstimateQuote);
  if (issueSelect) issueSelect.addEventListener('change', updateEstimateQuote);

  // Helper function to order products via WhatsApp
  window.orderProductViaWhatsApp = function(productName, price) {
    const msg = `Hello Nani Rao's Mobile Accessories! 🛍️%0A%0AI would like to inquire about buying:%0A• *Product:* ${productName}%0A• *Price:* ${price}%0A%0AIs this item available in stock at your Narasaraopet shop?`;
    window.open(`https://wa.me/917386738665?text=${msg}`, '_blank');
  };

  // Toast message helper
  window.showToast = function(msg) {
    let toast = document.getElementById('toast-msg');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'toast-msg';
      toast.className = 'toast';
      document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(() => {
      toast.classList.remove('show');
    }, 3000);
  };
});
