/* ---------------------------------------------------------------------------
   Interactive map on the member clubs page.

   Plain JavaScript, no libraries, no requests: the club data is embedded in
   the page by scripts/build-pages.py, and the map itself is an inline SVG.

   Pins are HTML buttons laid over the map at percentage positions, so they
   stay 44px tap targets at any width and are reachable by keyboard. Clubs in
   the same city share a pin. Pins that end up too close together on screen,
   which happens on phones (Delft, Eindhoven, Aachen and Leuven are a few
   pixels apart), merge into one numbered pin. This is recomputed on resize.

   The full club list below the map is the real content. If this script does
   not run, nothing is lost but the pins.
   --------------------------------------------------------------------------- */
(function () {
  'use strict';

  var dataEl = document.getElementById('clubs-data');
  var map = document.querySelector('[data-map]');
  if (!dataEl || !map) return;

  var data = JSON.parse(dataEl.textContent);
  var layer = map.querySelector('.pins');
  var card = document.querySelector('[data-map-card]');
  var filterButtons = document.querySelectorAll('[data-filter]');
  var MERGE_DISTANCE = 30; // px between pin centres before they merge

  var state = { membersOnly: false, open: null };

  // One group per city.
  var byCity = {};
  data.clubs.forEach(function (club) {
    var g = byCity[club.city];
    if (!g) g = byCity[club.city] = { cities: [club.city], x: club.x, y: club.y, clubs: [] };
    g.clubs.push(club);
  });
  var cityGroups = Object.keys(byCity).map(function (k) { return byCity[k]; });

  function visibleGroups() {
    return cityGroups.map(function (g) {
      var clubs = state.membersOnly ? g.clubs.filter(function (c) { return c.member; }) : g.clubs;
      return { cities: g.cities.slice(), x: g.x, y: g.y, clubs: clubs };
    }).filter(function (g) { return g.clubs.length; });
  }

  // Greedy merge of groups that sit closer than MERGE_DISTANCE on screen.
  function cluster(groups) {
    var w = layer.clientWidth, h = layer.clientHeight;
    groups.sort(function (a, b) { return b.clubs.length - a.clubs.length; });
    var out = [];
    groups.forEach(function (g) {
      var px = g.x / 100 * w, py = g.y / 100 * h;
      var hit = null;
      for (var i = 0; i < out.length; i++) {
        if (Math.hypot(out[i].px - px, out[i].py - py) < MERGE_DISTANCE) { hit = out[i]; break; }
      }
      if (hit) {
        var n = hit.clubs.length, m = g.clubs.length;
        hit.px = (hit.px * n + px * m) / (n + m);
        hit.py = (hit.py * n + py * m) / (n + m);
        hit.clubs = hit.clubs.concat(g.clubs);
        hit.cities = hit.cities.concat(g.cities);
      } else {
        out.push({ px: px, py: py, clubs: g.clubs.slice(), cities: g.cities.slice() });
      }
    });
    out.forEach(function (c) {
      c.key = c.cities.slice().sort().join('|');
      c.x = c.px / w * 100;
      c.y = c.py / h * 100;
    });
    return out;
  }

  function describe(c) {
    var names = c.clubs.map(function (club) {
      return club.name + (club.member ? ' (ESRA member)' : '');
    });
    var place = c.cities.join(', ');
    return c.clubs.length === 1 ? place + ': ' + names[0] : c.clubs.length + ' clubs in ' + place + ': ' + names.join('; ');
  }

  function render() {
    var clusters = cluster(visibleGroups());
    layer.textContent = '';
    clusters.forEach(function (c) {
      var hasMember = c.clubs.some(function (club) { return club.member; });
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'pin' + (hasMember ? ' member' : '') + (c.clubs.length > 1 ? ' cluster' : '');
      b.style.left = c.x + '%';
      b.style.top = c.y + '%';
      b.setAttribute('aria-label', describe(c));
      b.setAttribute('aria-expanded', String(state.open === c.key));
      b.title = c.cities.join(', ');
      var dot = document.createElement('span');
      dot.className = 'dot';
      if (c.clubs.length > 1) dot.textContent = c.clubs.length;
      b.appendChild(dot);
      b.addEventListener('click', function () { toggle(c); });
      layer.appendChild(b);
    });
    // If the open pin disappeared (filter or merge changed), close the card.
    if (state.open && !clusters.some(function (c) { return c.key === state.open; })) {
      state.open = null;
      showHint();
    }
  }

  function showHint() {
    card.innerHTML = '<h3>Select a pin</h3><p class="hint">Tap or click a pin to see the clubs there. ' +
      'Filled pins include an ESRA member club. Numbered pins group nearby cities.</p>';
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function toggle(c) {
    state.open = state.open === c.key ? null : c.key;
    if (!state.open) { showHint(); render(); return; }
    var items = c.clubs.slice().sort(function (a, b) {
      return (b.member - a.member) || a.city.localeCompare(b.city) || a.name.localeCompare(b.name);
    }).map(function (club) {
      var name = club.website
        ? '<a href="' + esc(club.website) + '" target="_blank" rel="noopener">' + esc(club.name) + '</a>'
        : esc(club.name);
      var tags = (club.member ? ' <span class="tag member">ESRA member</span>' : '') +
        (club.placeholder ? ' <span class="tag placeholder">Placeholder</span>' : '');
      return '<li><b>' + name + '</b>' + tags + '<small>' + esc(club.university) + '</small>' +
        '<small>' + esc(club.city) + ', ' + esc(club.countryName) + '</small></li>';
    }).join('');
    card.innerHTML = '<h3>' + esc(c.cities.join(', ')) + '</h3><p class="hint">' + c.clubs.length +
      (c.clubs.length === 1 ? ' club' : ' clubs') + '</p><ul>' + items + '</ul>';
    render();
  }

  filterButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      state.membersOnly = btn.getAttribute('data-filter') === 'members';
      filterButtons.forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
      render();
    });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && state.open) { state.open = null; showHint(); render(); }
  });

  var t;
  window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(render, 120); });

  showHint();
  render();
})();
