/**
 * Kairos Route — Elite Design System JS
 * Navigation, Animations & Interactivity
 */

document.addEventListener('DOMContentLoaded', function () {
  // 1. Navigation Logic
  const navBtn = document.getElementById('nav-toggle-btn');
  const navMenu = document.getElementById('main-nav');
  const header = document.querySelector('header');

  if (navBtn && navMenu) {
    navBtn.addEventListener('click', function () {
      const expanded = navBtn.getAttribute('aria-expanded') === 'true';
      navBtn.setAttribute('aria-expanded', String(!expanded));
      navMenu.classList.toggle('active', !expanded);
      navBtn.classList.toggle('active', !expanded);
      document.body.style.overflow = !expanded ? 'hidden' : '';
    });

    // Close on Escape
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && navBtn.getAttribute('aria-expanded') === 'true') {
        navBtn.setAttribute('aria-expanded', 'false');
        navMenu.classList.remove('active');
        navBtn.classList.remove('active');
        document.body.style.overflow = '';
        navBtn.focus();
      }
    });

    // Close on link click (Mobile)
    navMenu.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        navBtn.setAttribute('aria-expanded', 'false');
        navMenu.classList.remove('active');
        navBtn.classList.remove('active');
        document.body.style.overflow = '';
      });
    });
  }

  // 2. Sticky Header Effects
  window.addEventListener('scroll', () => {
    if (window.scrollY > 50) {
      header.classList.add('header-scrolled');
    } else {
      header.classList.remove('header-scrolled');
    }
  });

  // 3. Scroll Reveal Animations (IntersectionObserver)
  const revealOptions = {
    threshold: 0.1,
    rootMargin: '0px 0px -50px 0px'
  };

  const revealTargets = document.querySelectorAll('.fade-in, .card, .product-card, .feature-list li');

  if (!('IntersectionObserver' in window)) {
    revealTargets.forEach(el => el.classList.add('visible'));
  } else {
    const revealObserver = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          revealObserver.unobserve(entry.target);
        }
      });
    }, revealOptions);

    revealTargets.forEach(el => {
      revealObserver.observe(el);
    });
  }

  // 4. Card Spotlight Effect (Mouse Tracking)
  document.querySelectorAll('.card').forEach(card => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      card.style.setProperty('--mouse-x', (e.clientX - rect.left) + 'px');
      card.style.setProperty('--mouse-y', (e.clientY - rect.top) + 'px');
    });
  });
});
