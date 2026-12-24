import { cupcake } from './art.js';

const root = document.documentElement;
const base = root.dataset.base;
const slug = root.dataset.class;
const main = document.getElementById('main');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const state = { site: null, room: null, term: null, query: '', sort: 'total', page: 1 };
const PAGE_SIZE = 50;
const MAX_ICONS = 20;

const esc = (value) => String(value).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (value) => Number(value).toLocaleString('en-AU');
const plural = (n, word) => `${num(n)} ${word}${n === 1 ? '' : 's'}`;
const day = (iso, options = { day: 'numeric', month: 'short' }) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-AU', { ...options, timeZone: 'UTC' });
const fold = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toLowerCase();
const animated = () => !reduced.matches && !root.classList.contains('calm');
const remember = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* private browsing */ } },
};

// The query string makes every refresh skip the hosting cache.
async function load(path) {
  const response = await fetch(`${base}data/${path}.json?t=${Date.now()}`, { cache: 'no-store' });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

function badgeFor(total) {
  return state.site.badges.findLast((b) => total >= b.min) ?? state.site.badges[0];
}
const badgeChip = (badge) => `<span class="chip"><span aria-hidden="true">${esc(badge.icon)}</span> ${esc(badge.name)}</span>`;

function chrome() {
  const { site, theme, classes } = state.site;
  for (const [name, value] of Object.entries(theme)) root.style.setProperty(`--${name}`, value);
  document.getElementById('brand').innerHTML = `${cupcake('pink')}<span>${esc(site.title)}</span>`;
  document.getElementById('footer').innerHTML = `<p>${esc(site.footer)}</p><button type="button" class="ghost" id="calm" aria-pressed="false">Pause motion</button>`;
  document.getElementById('actions').innerHTML = `
    ${slug ? `<label class="select"><span>Class</span><select id="class-select">
      ${classes.map((c) => `<option value="${esc(c.slug)}"${c.slug === slug ? ' selected' : ''}>${esc(c.name)}</option>`).join('')}
    </select></label>` : ''}`;
  document.getElementById('class-select')?.addEventListener('change', (e) => {
    location.href = `${base}${encodeURIComponent(e.target.value)}/`;
  });
  const calm = document.getElementById('calm');
  const setCalm = (on) => {
    root.classList.toggle('calm', on);
    calm.setAttribute('aria-pressed', on);
    remember.set('calm', on ? '1' : '');
  };
  setCalm(remember.get('calm') === '1');
  calm.hidden = reduced.matches;
  calm.addEventListener('click', () => setCalm(!root.classList.contains('calm')));
}

const floaters = () => `<div class="floaters" aria-hidden="true">${['pink', 'lavender', 'gold', 'cream'].map((c) => cupcake(c)).join('')}</div>`;

function home() {
  const { site, classes } = state.site;
  document.title = site.title;
  main.innerHTML = `
    <section class="hero home">${floaters()}
      <h1>${esc(site.title)}</h1><p class="tagline">${esc(site.tagline)}</p>
    </section>
    <h2 class="center">Choose your class</h2>
    <div class="class-grid">${classes.map((c, i) => `
      <a class="class-card" href="${esc(c.slug)}/">${cupcake(['pink', 'lavender', 'gold'][i % 3])}
        <strong>${esc(c.name)}</strong><span>${esc(c.term)}</span>
        <span>${plural(c.total, 'cupcake')}, ${plural(c.hunters, 'hunter')}</span></a>`).join('')}
    </div>`;
}

function podium(view) {
  const titles = state.site.podiumTitles;
  const winners = view.students.filter((s) => s.rank <= 3 && s.total > 0);
  if (!winners.length) return `<section class="card empty">${cupcake('pink')}<h2>The first cupcake is still up for grabs</h2></section>`;
  const steps = [1, 2, 3].map((rank) => ({ rank, people: winners.filter((s) => s.rank === rank) })).filter((s) => s.people.length);
  const tied = steps.some((s) => s.people.length > 1);
  return `<section class="podium-section" aria-labelledby="podium-title">
    <h2 id="podium-title" class="center">Top 3 Cupcake Hunters</h2>
    <ol class="podium">${steps.map(({ rank, people }) => {
      const badge = badgeFor(people[0].total);
      const shown = people.slice(0, 4);
      return `<li class="step rank-${rank}">
        <button type="button" class="treat" aria-label="Celebrate rank ${rank}">${cupcake(['gold', 'lavender', 'pink'][rank - 1], rank === 1)}</button>
        <div class="winners">${shown.map((p) => `<strong>${esc(p.name)}</strong>`).join('')}
          ${people.length > shown.length ? `<span>and ${people.length - shown.length} more in the tracker</span>` : ''}</div>
        <div class="block">
          <span class="medal" aria-hidden="true">${['🥇', '🥈', '🥉'][rank - 1]}</span>
          <span class="title">${esc(titles[rank - 1])}</span>
          <span class="score"><b data-count="${people[0].total}">${num(people[0].total)}</b> cupcakes${people.length > 1 ? ' each' : ''}</span>
          <span class="rank-label">Rank ${rank}${people.length > 1 ? ', shared' : ''}</span>
          ${badgeChip(badge)}
        </div></li>`;
    }).join('')}</ol>
    ${tied ? '<p class="note center">Same cupcakes, same rank. After a tie, the next rank number is skipped.</p>' : ''}
  </section>`;
}

function stats(view) {
  const updated = new Date(state.room.publishedAt);
  const zone = state.site.site.timezone;
  const cards = [
    ['Class cupcakes', view.stats.total, 'pink'],
    ['Cupcake hunters', view.stats.hunters, 'lavender'],
    ['Highest total', view.stats.highest, 'gold'],
  ];
  if (view.stats.average !== null) cards.splice(2, 0, ['Average per student', view.stats.average, 'cream']);
  return `<section class="stats" aria-label="Class statistics">
    ${cards.map(([label, value, tone]) => `<div class="stat ${tone}"><span>${label}</span><b data-count="${value}">${num(value)}</b></div>`).join('')}
    <div class="stat plain"><span>Last updated</span>
      <b class="date">${updated.toLocaleDateString('en-AU', { day: 'numeric', month: 'short', timeZone: zone })}</b>
      <small>${updated.toLocaleTimeString('en-AU', { hour: 'numeric', minute: '2-digit', timeZone: zone })}${view.lastSession ? `, latest session ${day(view.lastSession)}` : ''}</small></div>
  </section>`;
}

function milestone(view) {
  const goals = state.site.classMilestones;
  const total = view.stats.total;
  const next = goals.find((g) => g > total);
  const reached = goals.filter((g) => g <= total);
  const width = next ? Math.max(0, Math.min(100, (total / next) * 100)) : 100;
  return `<section class="card milestone"><div><h2>Class milestone</h2>
      <p>${next ? `${plural(next - total, 'cupcake')} to go until ${num(next)} together` : 'Every class milestone reached!'}</p></div>
    <div class="track big" role="img" aria-label="${num(total)} of ${num(next ?? total)} cupcakes"><i data-width="${width}"></i></div>
    <ul class="goals">${reached.map((g) => `<li>⭐ ${num(g)}</li>`).join('')}${next ? `<li class="next">${num(next)}</li>` : ''}</ul>
  </section>`;
}

function chart(title, note, bars, headings, labelAll) {
  const max = Math.max(...bars.map((b) => b.value), 1);
  const peak = bars.findIndex((b) => b.value === max);
  return `<section class="card chart"><h2>${title}</h2><p class="note">${note}</p>
    <div class="bars" role="group" aria-label="${title}">${bars.map((b, i) => `
      <div class="bar" tabindex="0" role="img" aria-label="${esc(b.tip)}" data-tip="${esc(b.tip)}">
        <span class="value">${labelAll || i === peak ? num(b.value) : ''}</span>
        <i data-height="${Math.max(0, b.value / max)}"></i></div>`).join('')}</div>
    <div class="ticks${bars.length > 8 ? ' dense' : ''}" aria-hidden="true">${bars.map((b, i) => `<span${!labelAll && i % 2 ? ' class="minor"' : ''}>${esc(b.label)}</span>`).join('')}</div>
    <details><summary>Show as a table</summary><table><thead><tr>${headings.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead>
      <tbody>${bars.map((b) => `<tr><td>${esc(b.label)}</td><td>${num(b.value)}</td></tr>`).join('')}</tbody></table></details></section>`;
}

function distribution(students) {
  const top = Math.max(...students.map((s) => s.total), 0);
  const size = [1, 2, 5, 10, 20, 50, 100].find((s) => top / s < 8) ?? Math.ceil((top + 1) / 8);
  const bars = Array.from({ length: Math.floor(top / size) + 1 }, (_, i) => {
    const [low, high] = [i * size, i * size + size - 1];
    const value = students.filter((s) => s.total >= low && s.total < low + size).length;
    const label = size === 1 ? `${low}` : `${low}–${high}`;
    return { label, value, tip: `${label} cupcakes: ${plural(value, 'student')}` };
  });
  return chart('Cupcake spread', 'How many students have collected each amount', bars, ['Cupcakes', 'Students'], true);
}

function weekly(view) {
  const bars = view.weeks.map((w) => ({ label: day(w.week), value: w.total, tip: `Week of ${day(w.week)}: ${plural(w.total, 'cupcake')}` }));
  return chart('Weekly cupcakes', 'Cupcakes the class earned, by week starting Monday', bars, ['Week of', 'Cupcakes'], false);
}

function badgeCollection(view) {
  const { badges } = state.site;
  return `<section class="card"><h2>Badge collection</h2><ul class="badges">${badges.map((b, i) => {
    const holders = view.students.filter((s) => s.total >= b.min).length;
    const next = badges[i + 1];
    const range = !next ? `${b.min}+` : next.min - b.min === 1 ? `${b.min}` : `${b.min}–${next.min - 1}`;
    if (b.min === 0 && !state.room.hasRoster) return '';
    return `<li><span class="badge-icon" aria-hidden="true">${esc(b.icon)}</span><strong>${esc(b.name)}</strong>
      <span>${range} ${range === '1' ? 'cupcake' : 'cupcakes'}</span><small>${holders ? `Unlocked by ${num(holders)}` : 'Waiting to be claimed'}</small></li>`;
  }).join('')}</ul></section>`;
}

function recent(view) {
  if (!view.recent.length) return '';
  return `<section class="card"><h2>Fresh from the oven</h2><p class="note">Newest badges unlocked</p><ul class="recent">${view.recent.map((r) => {
    const badge = state.site.badges[r.badge];
    return `<li><span class="badge-icon" aria-hidden="true">${esc(badge.icon)}</span><div><strong>${esc(r.name)}</strong><span>${esc(badge.name)}</span></div><time datetime="${r.date}">${day(r.date)}</time></li>`;
  }).join('')}</ul></section>`;
}

function trackerRows() {
  const wanted = fold(state.query.trim());
  const list = state.term.students.filter((s) => fold(s.name).includes(wanted));
  if (state.sort === 'name') list.sort((a, b) => a.name.localeCompare(b.name, 'vi'));
  const pages = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
  state.page = Math.min(state.page, pages);
  const visible = list.slice((state.page - 1) * PAGE_SIZE, state.page * PAGE_SIZE);
  document.getElementById('found').textContent = wanted ? `${plural(list.length, 'hunter')} found` : '';
  document.getElementById('rows').innerHTML = visible.map((s) => {
    const badge = badgeFor(s.total);
    const next = state.site.badges.find((b) => b.min > s.total);
    const width = next ? Math.max(0, ((s.total - badge.min) / (next.min - badge.min)) * 100) : 100;
    const icons = Math.max(0, Math.min(MAX_ICONS, Math.floor(s.total)));
    return `<tr><td class="rank">${s.total > 0 ? s.rank : '–'}</td><th scope="row">${esc(s.name)}</th>
      <td class="total"><b>${num(s.total)}</b></td>
      <td class="visual">${[Math.min(icons, 10), icons - 10].filter((n) => n > 0).map((n) => `<span class="cups" data-icons="${n}" aria-hidden="true"></span>`).join('')}${s.total > MAX_ICONS ? `<span class="extra" aria-hidden="true">+${num(s.total - MAX_ICONS)}</span>` : ''}
        <div class="track" aria-hidden="true"><i data-width="${width}"></i></div>
        <small>${next ? `${num(next.min - s.total)} more to ${esc(next.name)}` : 'Top badge reached'}</small></td>
      <td class="badge-cell">${badgeChip(badge)}</td></tr>`;
  }).join('') || '<tr><td colspan="5" class="none">No hunter matches that name. Try a shorter spelling.</td></tr>';
  document.getElementById('pager').innerHTML = pages > 1 ? `
    <button type="button" class="ghost" data-step="-1"${state.page === 1 ? ' disabled' : ''}>Previous</button>
    <span>Page ${state.page} of ${pages}</span>
    <button type="button" class="ghost" data-step="1"${state.page === pages ? ' disabled' : ''}>Next</button>` : '';
  applySizes(document.getElementById('rows'));
}

function tracker() {
  return `<section class="card" aria-labelledby="tracker-title"><h2 id="tracker-title">Whole-class tracker</h2>
    <p class="note">${state.room.hasRoster ? 'Everyone on the class roster.' : 'Shows students recorded in the cupcake log. Not here yet? Your first cupcake will add you.'}</p>
    <div class="controls">
      <label class="search"><span>Find a hunter</span><input id="search" type="search" autocomplete="off" placeholder="Type a name"></label>
      <label class="select"><span>Sort by</span><select id="sort"><option value="total">Most cupcakes</option><option value="name">Name, A to Z</option></select></label>
      <span id="found" role="status"></span>
    </div>
    <table class="tracker"><thead><tr><th scope="col">Rank</th><th scope="col">Student</th><th scope="col">Total</th><th scope="col">Cupcakes</th><th scope="col">Badge</th></tr></thead>
      <tbody id="rows"></tbody></table><div id="pager" class="pager"></div></section>`;
}

function applySizes(scope) {
  scope.querySelectorAll('[data-width]').forEach((el) => el.style.setProperty('width', `${el.dataset.width}%`));
  scope.querySelectorAll('[data-height]').forEach((el) => el.style.setProperty('--h', el.dataset.height));
  scope.querySelectorAll('[data-icons]').forEach((el) => el.style.setProperty('--n', el.dataset.icons));
}

function countUp() {
  if (!animated()) return;
  const items = [...main.querySelectorAll('[data-count]')].map((el) => [el, Number(el.dataset.count), el.textContent]);
  const start = performance.now();
  const tick = (now) => {
    const t = Math.min(1, (now - start) / 900);
    const eased = 1 - (1 - t) ** 3;
    for (const [el, target, final] of items) el.textContent = t < 1 ? num(Math.round(target * eased)) : final;
    if (t < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function confetti(origin, amount = 28) {
  if (!animated() || !origin?.animate) return;
  const box = origin.getBoundingClientRect();
  const layer = document.createElement('div');
  layer.className = 'confetti';
  layer.setAttribute('aria-hidden', 'true');
  document.body.append(layer);
  const colours = ['--pink', '--lavender', '--purple', '--gold'];
  const runs = Array.from({ length: amount }, (_, i) => {
    const bit = document.createElement('i');
    bit.className = i % 4 === 0 ? 'spark' : '';
    bit.style.background = `var(${colours[i % 4]})`;
    bit.style.left = `${box.left + box.width / 2}px`;
    bit.style.top = `${box.top + box.height / 3}px`;
    layer.append(bit);
    const angle = Math.random() * Math.PI * 2;
    const reach = 60 + Math.random() * 130;
    const [x, y] = [Math.cos(angle) * reach, Math.sin(angle) * reach - 50];
    return bit.animate([
      { transform: 'translate(0,0) scale(.4)', opacity: 1 },
      { transform: `translate(${x}px,${y}px) rotate(200deg)`, opacity: 1, offset: 0.45 },
      { transform: `translate(${x * 1.2}px,${y + 170}px) rotate(480deg)`, opacity: 0 },
    ], { duration: 1500 + Math.random() * 700, easing: 'cubic-bezier(.2,.7,.4,1)', fill: 'forwards' }).finished;
  });
  Promise.allSettled(runs).then(() => layer.remove());
}

function celebrateMilestone(view) {
  const key = `milestone:${slug}:${view.key}`;
  const reached = state.site.classMilestones.filter((g) => g <= view.stats.total).length;
  const before = remember.get(key);
  remember.set(key, reached);
  if (before === null || reached <= Number(before)) return;
  const card = main.querySelector('.milestone');
  card.classList.add('party');
  new IntersectionObserver((entries, watcher) => {
    if (entries[0].isIntersecting) { watcher.disconnect(); confetti(card, 40); }
  }, { threshold: 0.6 }).observe(card);
}

function classPage(celebrate = true) {
  const { room, term: view } = state;
  document.title = `${room.name} | ${state.site.site.title}`;
  main.innerHTML = `
    <section class="hero">${floaters()}
      <h1>${esc(room.name)}</h1><p class="tagline">${esc(state.site.site.tagline)}</p>
      <div class="hero-actions">${room.terms.length > 1 ? `<label class="select"><span>Trimester</span><select id="term">
          ${room.terms.map((t) => `<option value="${esc(t.key)}"${t === view ? ' selected' : ''}>${esc(t.label)}</option>`).join('')}</select></label>`
        : `<span class="period">${esc(view.label)}</span>`}
        <button type="button" class="primary" id="share">Copy class link</button></div>
    </section>
    ${podium(view)}${stats(view)}${milestone(view)}
    <div class="two">${view.weeks.length ? weekly(view) : ''}${distribution(view.students)}</div>
    ${tracker()}<div class="two">${badgeCollection(view)}${recent(view)}</div>`;
  applySizes(main);
  trackerRows();
  countUp();

  document.getElementById('term')?.addEventListener('change', (e) => {
    state.term = room.terms.find((t) => t.key === e.target.value);
    state.query = ''; state.sort = 'total'; state.page = 1;
    const url = new URL(location.href);
    url.searchParams.set('term', state.term.key);
    history.replaceState(null, '', url);
    classPage(false);
    document.getElementById('term').focus();
  });
  document.getElementById('share').addEventListener('click', async (e) => {
    const button = e.currentTarget;
    try { await navigator.clipboard.writeText(location.href); button.textContent = 'Link copied'; }
    catch { button.textContent = 'Copy the address bar link'; }
    setTimeout(() => { button.textContent = 'Copy class link'; }, 2200);
  });
  document.getElementById('search').addEventListener('input', (e) => { state.query = e.target.value; state.page = 1; trackerRows(); });
  document.getElementById('sort').addEventListener('change', (e) => { state.sort = e.target.value; state.page = 1; trackerRows(); });
  document.getElementById('pager').addEventListener('click', (e) => {
    const step = Number(e.target.dataset.step);
    if (step) { state.page += step; trackerRows(); }
  });
  main.querySelectorAll('.treat').forEach((b) => b.addEventListener('click', () => confetti(b)));
  tooltips();
  if (celebrate) {
    setTimeout(() => confetti(main.querySelector('.rank-1 .treat')), 700);
    celebrateMilestone(view);
  }
}

function tooltips() {
  const tip = document.getElementById('tooltip');
  const show = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    tip.textContent = e.currentTarget.dataset.tip;
    tip.hidden = false;
    const half = tip.offsetWidth / 2;
    tip.style.left = `${Math.max(half + 8, Math.min(innerWidth - half - 8, box.left + box.width / 2))}px`;
    tip.style.top = `${box.top - 6}px`;
  };
  const hide = () => { tip.hidden = true; };
  main.querySelectorAll('[data-tip]').forEach((el) => {
    el.addEventListener('pointerenter', show);
    el.addEventListener('focus', show);
    el.addEventListener('pointerleave', hide);
    el.addEventListener('blur', hide);
  });
  addEventListener('scroll', hide, { passive: true });
}

try {
  const [site, room] = await Promise.all([load('index'), slug ? load(slug) : null]);
  state.site = site;
  chrome();
  if (room) {
    state.room = room;
    const wanted = new URLSearchParams(location.search).get('term');
    state.term = room.terms.find((t) => t.key === wanted) ?? room.terms.find((t) => t.key === room.defaultTerm);
    classPage();
  } else home();
} catch (error) {
  console.error(error);
  main.innerHTML = `<section class="card empty">${cupcake('lavender')}<h2>The cupcakes didn't load</h2><p>Check your connection, then refresh this page.</p></section>`;
}
