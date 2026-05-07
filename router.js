(function () {
  var AGENT = window.AGENT;
  var AGENT_NAME = window.AGENT_NAME;

  // Active window: 3 days before open house date through 2 days after
  // Covers Thu–Mon for a Saturday open house, Thu–Tue for Sunday
  function isActive(dateStr) {
    var ohDate = new Date(dateStr + 'T12:00:00');
    var today = new Date();
    today.setHours(0, 0, 0, 0);
    var diffDays = (today - ohDate) / 86400000;
    return diffDays >= -3 && diffDays <= 2;
  }

  function formatSlug(slug) {
    // "2634-S-Park-St-Salt-Lake-City" → "2634 S Park St Salt Lake City"
    return slug.replace(/-/g, ' ');
  }

  function formatDate(dateStr) {
    var d = new Date(dateStr + 'T12:00:00');
    return d.toLocaleDateString('en-US', {
      weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
    });
  }

  function render(html) {
    document.getElementById('app').innerHTML = html;
  }

  function showNoOpenHouse() {
    render(
      '<div class="router-page">' +
        '<div class="router-header">' +
          '<div class="router-logo">ABODEslc</div>' +
          '<div class="router-header-label">Open House Guides</div>' +
        '</div>' +
        '<div class="router-body">' +
          '<div class="router-icon">🏡</div>' +
          '<h1 class="router-title">No Open House<br>This Weekend</h1>' +
          '<p class="router-sub">' + AGENT_NAME + ' isn\'t hosting an open house right now, but the ABODEslc team is always ready to help.</p>' +
          '<div class="router-actions">' +
            '<a href="tel:3853551290" class="btn-primary">Call ABODEslc</a>' +
            '<a href="https://abodeslc.com" class="btn-outline">abodeslc.com</a>' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function showPicker(guides) {
    var cards = guides.map(function (g) {
      return (
        '<a class="oh-card" href="../' + g.path + '">' +
          '<div class="oh-card-address">' + formatSlug(g.slug) + '</div>' +
          '<div class="oh-card-date">' + formatDate(g.date) + '</div>' +
          '<div class="oh-card-arrow">View Guide →</div>' +
        '</a>'
      );
    }).join('');

    render(
      '<div class="router-page">' +
        '<div class="router-header">' +
          '<div class="router-logo">ABODEslc</div>' +
          '<div class="router-header-label">Open House Guides</div>' +
        '</div>' +
        '<div class="router-body">' +
          '<div class="router-icon">🏡</div>' +
          '<p class="router-presented">Open houses with <strong>' + AGENT_NAME + '</strong></p>' +
          '<h1 class="router-title">Choose Your<br>Open House</h1>' +
          '<div class="oh-cards">' + cards + '</div>' +
        '</div>' +
      '</div>'
    );
  }

  function showFlash(guide) {
    render(
      '<div class="router-page">' +
        '<div class="router-header">' +
          '<div class="router-logo">ABODEslc</div>' +
          '<div class="router-header-label">Open House Guides</div>' +
        '</div>' +
        '<div class="router-body">' +
          '<div class="router-icon">🏡</div>' +
          '<p class="router-sub">Loading ' + AGENT_NAME + '\'s open house guide…</p>' +
        '</div>' +
      '</div>'
    );
    setTimeout(function () {
      window.location.href = '../' + guide.path;
    }, 350);
  }

  fetch('../manifest.json')
    .then(function (r) { return r.json(); })
    .then(function (data) {
      var mine = (data.guides || []).filter(function (g) { return g.agent === AGENT; });
      var active = mine.filter(function (g) { return isActive(g.date); });

      if (active.length === 0) {
        showNoOpenHouse();
      } else if (active.length === 1) {
        showFlash(active[0]);
      } else {
        showPicker(active);
      }
    })
    .catch(function () { showNoOpenHouse(); });
})();
