"use strict";
{
// ---------- outils ----------
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const p2 = n => String(n).padStart(2, "0"), nf = n => Math.round(n).toLocaleString("fr-FR").replace(/\s/g, "\u00a0");
const ico = (n, p = "") => `<svg class="i" aria-hidden="true" ${p}><use href="#${n}"/></svg>`;
const JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
// Toutes les heures sont celles de Paris, lues et affichées telles quelles.
const T = s => new Date(s), MNT = T(D.maintenant);
const cle = d => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
const iso = d => `${cle(d)}T${p2(d.getHours())}:${p2(d.getMinutes())}`;
const h = d => `${d.getHours()}\u00a0h${d.getMinutes() ? "\u00a0" + p2(d.getMinutes()) : ""}`;
const num = d => d.getDate() === 1 ? "1er" : d.getDate();
const jourLong = d => `${JOURS[d.getDay()]} ${num(d)} ${MOIS[d.getMonth()]}`;
const dans = d => Math.round((T(cle(d) + "T12:00") - T(cle(MNT) + "T12:00")) / 864e5);
const jourDit = d => ({"-1": "hier", 0: "aujourd'hui", 1: "demain"})[dans(d)] ?? jourLong(d);
const quand = d => `${dans(d) === 0 && d.getHours() >= 18 ? "ce soir" : jourDit(d)} à ${h(d)}`;
const cap = s => s[0].toUpperCase() + s.slice(1);
const newYork = d => h(new Date(d - 6 * 36e5));
const reste = d => {
  const m = Math.round((d - MNT) / 6e4), H = Math.floor(m / 60), j = Math.floor(H / 24);
  return H < 1 ? `${m} min` : H < 24 ? `${H}\u00a0h\u00a0${p2(m % 60)}` : j === 1 ? `1 jour et ${H % 24}\u00a0h` : `${j} jours`;
};
const doux = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";

// ---------- données ----------
const NOM = {fr: "BloxDaily", en: "Blox Daily Stories"};
const ETAT = {sortie: ["Sortie", "ok"], programmee: ["Programmée", "montre"], prete: ["Prête", "boite"], probleme: ["Problème", "stop"]};
const APERCUS = new Set(["v41", "v42", "v43", "v44", "v49_en"]);
const PLACES = {fr: {short: ["10:00", "20:30"], film: ["16:00"]}, en: {short: ["01:30", "21:30"], film: ["23:00"]}};
let cal = D.calendrier.map(c => ({...c, vue: false}));
const S = {ecran: "accueil", ch: "tout", per: 1, jour: cle(MNT)};
const ok = v => S.ch === "tout" || v.ch === S.ch;
const puceCh = c => `<span class="ch ${c}" title="${NOM[c]}">${c.toUpperCase()}</span>`;
const puce = (e, t) => `<span class="etat ${e}">${ico(ETAT[e][1])}${t || ETAT[e][0]}</span>`;
const parMetricool = v => v.reseaux.some(r => r[2] === "Metricool");

// ---------- accueil ----------
const releves = D.courbe.filter(p => !p[3]);
const base = () => S.per === 3 ? releves[0] : releves.reduce((a, b) => Math.abs(MNT - T(b[0]) - 864e5) < Math.abs(MNT - T(a[0]) - 864e5) ? b : a);
const points = () => { const b = base(); return D.courbe.filter(p => p[0] >= b[0]).map(p => ({t: +T(p[0]), v: p[1] - b[1], tot: p[1], id: p[3]})); };

function accueil() {
  const en = S.ch === "en", b = base(), fin = D.courbe.at(-1), premiere = cal.find(v => v.ch === "en");
  const vif = `<p class="vif"><svg aria-hidden="true"><use href="#eclair"/></svg>Relevé à ${h(MNT)}</p>`;
  if (en) {
    const d = T(premiere.quand);
    $("#nombre").innerHTML = `${vif}<p class="geant">J-${dans(d)}</p><p class="sous">avant ta première vidéo en anglais, ${quand(d)}</p>`;
  } else {
    $("#nombre").innerHTML = `${vif}<p class="geant">+${nf(fin[1] - b[1])}</p><p class="sous">vues depuis ${S.per === 3 ? "le " + jourLong(T(b[0])).split(" ").slice(1).join(" ") : jourDit(T(b[0]))}, ${h(T(b[0]))}</p>`;
    $("#total").textContent = `${nf(fin[1])} vues en tout`;
    for (const x of $$("[data-per]")) { x.setAttribute("aria-pressed", +x.dataset.per === S.per); x.onclick = () => { S.per = +x.dataset.per; accueil(); }; }
  }
  $("#tableau").hidden = en;
  const ab = D.abonnes.at(-1), av = D.abonnes.at(-2), comm = D.sorties.filter(s => s.comm != null);
  $("#trois").innerHTML = en
    ? `<div><b>?</b><span>abonnés</span><small>pas disponible</small></div><div><b>0</b><span>like</span></div><div><b>0</b><span>commentaire</span></div>`
    : `<div><b>${nf(ab[1])}</b><span>abonnés</span><small>+${ab[1] - av[1]} en ${-dans(T(av[0] + "T12:00"))} jours</small></div>
       <div><b>${nf(fin[2])}</b><span>likes</span><small>+${fin[2] - b[2]} depuis ${S.per === 3 ? "le " + num(T(b[0])) + " " + COURT[T(b[0]).getMonth()] : jourDit(T(b[0]))}</small></div>
       <div><b>${nf(comm.reduce((n, s) => n + s.comm, 0))}</b><span>commentaires</span><small>sur ${comm.length} vidéos</small></div>`;
  $("#alerte").hidden = en;
  suite(); top5(); monnaie();
  if (!en) courbe();
}

function courbe() {
  const svg = $("#courbe"), W = svg.clientWidth, H = svg.clientHeight;
  if (!W) return;
  const P = points(), t0 = P[0].t, t1 = P.at(-1).t, max = P.at(-1).v, pas = [100, 200, 500, 1000, 2000, 5000].find(p => max / p <= 3.5) ?? 1e4;
  const sol = H - 26, X = t => (t - t0) / (t1 - t0) * (W - 24), Y = v => sol - v / max * (sol - 26);
  let g = "";
  for (let v = pas; v <= max; v += pas) g += `<path d="M0 ${Y(v).toFixed(1)}H${W}" stroke="#16140C" stroke-opacity=".22"/><text x="16" y="${(Y(v) - 5).toFixed(1)}">${nf(v)}</text>`;
  const L = P.map((p, i) => `${i ? "L" : "M"}${X(p.t).toFixed(1)} ${Y(p.v).toFixed(1)}`).join("");
  let axe = "";
  const d = new Date(t0); d.setMinutes(0, 0, 0);
  for (d.setHours(d.getHours() + 1); +d < t1; d.setHours(d.getHours() + 1)) {
    const x = X(+d), H0 = d.getHours();
    if (x < 26 || x > W - 40 || (S.per === 3 ? H0 !== 0 : H0 % 6)) continue;
    axe += `<path d="M${x.toFixed(1)} ${sol}v6" stroke="#16140C" stroke-width="3"/><text x="${x.toFixed(1)}" y="${H - 5}" text-anchor="middle">${S.per === 3 ? `${num(d)} ${COURT[d.getMonth()]}` : H0 === 0 ? "minuit" : H0 === 12 ? "midi" : H0 + " h"}</text>`;
  }
  const fin = P.at(-1), x = X(fin.t), y = Y(fin.v);
  svg.innerHTML = `<path d="${L}V${sol}H0Z" fill="#FFD21F"/>${g}<path d="${L}" fill="none" stroke="#16140C" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>
    <path d="M0 ${sol}H${W}" stroke="#16140C" stroke-width="3"/>${axe}
    ${P.filter(p => p.id).map(p => `<rect x="${(X(p.t) - 6).toFixed(1)}" y="${(Y(p.v) - 6).toFixed(1)}" width="12" height="12" rx="2.5" fill="#fff" stroke="#16140C" stroke-width="3"/>`).join("")}
    <path id="fil" d="" stroke="#16140C" stroke-width="2"/><use href="#eclair" x="${(x - 19).toFixed(1)}" y="${(y - 21).toFixed(1)}" width="40" height="40"/>`;
  svg.setAttribute("aria-label", `Vues gagnées, de 0 à ${nf(max)}. Chaque carré blanc est une sortie.`);
  const montre = i => {
    const p = P[i], b = $("#bulle"), v = p.id && D.sorties.find(s => s.id === p.id), px = X(p.t);
    courbe.i = i;
    b.replaceChildren(Object.assign(document.createElement("b"), {textContent: `+${nf(p.v)}`}), `${jourDit(new Date(p.t))}, ${h(new Date(p.t))}${v ? " : sortie de « " + v.titre + " »" : ""}`);
    b.hidden = false;
    const l = b.offsetWidth;
    b.style.transform = `translate(${Math.max(8, Math.min(W - l - 8, px - l / 2))}px,${Math.max(-40, Y(p.v) - b.offsetHeight - 16)}px)`;
    $("#fil").setAttribute("d", `M${px.toFixed(1)} ${Y(p.v).toFixed(1)}V${sol}`);
  };
  const cache = () => { $("#bulle").hidden = true; $("#fil")?.setAttribute("d", ""); };
  const proche = e => { const q = e.clientX - svg.getBoundingClientRect().left; return P.reduce((m, p, i) => Math.abs(X(p.t) - q) < Math.abs(X(P[m].t) - q) ? i : m, 0); };
  svg.onpointerdown = svg.onpointermove = e => montre(proche(e));
  svg.onpointerleave = e => e.pointerType === "mouse" && cache();
  svg.onblur = cache;
  svg.onkeydown = e => { const k = {ArrowLeft: -1, ArrowRight: 1}[e.key]; if (k) { e.preventDefault(); montre(Math.max(0, Math.min(P.length - 1, (courbe.i ?? P.length - 1) + k))); } };
  cache();
}

function suite() {
  const v = cal.find(c => ok(c) && T(c.quand) > MNT);
  if (!v) return void ($("#suite").innerHTML = `<p class="vide">Rien de prévu.</p>`);
  const d = T(v.quand), f = v.genre === "film";
  $("#suite").innerHTML = `<div class="suite"${f ? ' style="grid-template-columns:1fr"' : ""}><button data-v="${v.id}" aria-label="Voir l'aperçu"><img ${f ? 'class="film" style="aspect-ratio:16/9"' : ""} src="mini/${v.id}.webp" alt="Miniature de « ${esc(v.titre)} »"></button>
    <div class="pas"><h3>${esc(v.titre)}</h3><p class="dans">${cap(quand(d))}<b>dans ${reste(d)}</b></p><p class="meta">${puceCh(v.ch)}${esc(v.reseaux.map(r => r[0]).join(", "))}</p>${puce(v.reseaux[0][1])}<button class="gros" data-v="${v.id}">Voir l'aperçu</button></div></div>`;
}

function top5() {
  if (S.ch === "en") return void ($("#top").innerHTML = `<p class="vide">Pas encore de vidéo sortie sur cette chaîne.</p>`);
  const L = D.sorties.slice(0, 5), max = L[0].vues;
  $("#top").innerHTML = `<ol class="top">${L.map(s => `<li><button data-v="${s.id}"><img src="mini/${s.id}.webp" alt="" loading="lazy"><span><span class="ti">${esc(s.titre)}</span><span class="b"><i style="width:calc((100% - 62px)*${(s.vues / max).toFixed(3)})"></i><b>${nf(s.vues)}</b></span></span></button></li>`).join("")}</ol>
    <details class="tab"><summary>Les chiffres de la courbe</summary><table><thead><tr><th scope="col">Relevé</th><th scope="col">Vues en tout</th><th scope="col">Likes</th></tr></thead><tbody>${[...releves].reverse().map(p => `<tr><td>${num(T(p[0]))} ${COURT[T(p[0]).getMonth()]}, ${h(T(p[0]))}</td><td>${nf(p[1])}</td><td>${nf(p[2])}</td></tr>`).join("")}</tbody></table></details>`;
}

function monnaie() {
  const en = S.ch === "en", n = D.abonnes.at(-1)[1], M = 1e6, fin = new Date(MNT - 90 * 864e5);
  const shorts = D.sorties.filter(v => v.duree <= 180 && T(v.quand) >= fin).reduce((a, v) => a + v.vues, 0);
  const gros = x => x >= M ? `${x / M} millions` : nf(x);
  // val : le chiffre d'aujourd'hui, ou null ; a : repère des dons, b : repère de la pub
  const jauge = (nom, val, a, b, vide = "pas disponible") => {
    const r = a / b * 100, tot = r < 30;
    return `<div class="jauge"><p class="nom">${nom}</p><p class="val">${val === null ? vide : `<b>${nf(val)}</b> sur ${gros(b)}`}</p>
      <div class="piste">${val ? `<i style="width:${Math.min(100, val / b * 100)}%"></i>` : ""}<u style="left:${r}%"></u></div>
      <div class="rep"><span style="${tot ? `margin-left:${r}%` : `width:${r}%;text-align:end`}"><b>${gros(a)}</b>dons et abonnements</span><span><b>${gros(b)}</b>pub</span></div></div>`;
  };
  $("#monnaie").innerHTML = `<h2>Vers la monétisation</h2><p class="qui">${puceCh(en ? "en" : "fr")}${NOM[en ? "en" : "fr"]}</p>
    <div class="m1">${jauge("Tes abonnés", en ? null : n, 500, 1000)}</div>
    <div class="m2"><p class="soit">Et l'un des deux :</p>
    ${jauge("Heures vues sur tes films, en un an", null, 3000, 8000, "pas disponible dans la maquette")}
    ${jauge("Vues de tes shorts, en 90 jours", en ? null : shorts, 3 * M, 20 * M)}</div>
    <div class="mi"><p class="info">Les heures passées sur tes shorts ne comptent pas, seulement celles des films. YouTube ne garde que les vues « qualifiées » : son chiffre à lui est dans YouTube Studio, onglet Revenus, et il peut être plus petit.</p>
    <p class="info">Règle de YouTube à partir du 1er février 2027. Jusqu'au 31 janvier, la pub demande ${nf(4000)} heures ou 10 millions de vues.</p></div>`;
}

// ---------- calendrier ----------
function calendrier() {
  const V = cal.filter(ok), par = {}, fin = T(cal.at(-1).quand.slice(0, 10) + "T12:00");
  for (const v of V) (par[v.quand.slice(0, 10)] ??= []).push(v);
  const J = [];
  for (const d = T(cle(MNT) + "T12:00"); d <= fin; d.setDate(d.getDate() + 1)) J.push(new Date(d));
  const pts = (L, c) => L.filter(v => v.ch === c).map(v => `<i class="${c}${v.genre === "film" ? " film" : ""}${v.reseaux.some(r => r[1] === "probleme") ? " x" : ""}"></i>`).join("");
  $("#jours").innerHTML = J.map(d => { const k = cle(d), L = par[k] ?? [], pb = L.some(v => v.reseaux.some(r => r[1] === "probleme"));
    return `<button data-j="${k}" aria-label="${jourLong(d)}, ${L.length} vidéo${L.length > 1 ? "s" : ""}${pb ? ", un problème" : ""}">${JOURS[d.getDay()].slice(0, 3)}<b>${d.getDate()}</b><span class="pts">${pts(L, "fr")}</span><span class="pts">${pts(L, "en")}</span></button>`; }).join("");
  $("#liste").innerHTML = J.map(d => { const k = cle(d), L = par[k] ?? [];
    return `<div class="jour" id="j-${k}"><h2>${dans(d) < 2 ? `<span>${jourDit(d)}, </span>${jourLong(d)}` : jourLong(d)}</h2>${L.length ? `<ul>${L.map(ligne).join("")}</ul>` : `<p class="vide">Rien de prévu.</p>`}</div>`; }).join("");
  for (const b of $$("#jours button")) b.onclick = () => { S.fixe = Date.now() + 900; marque(b.dataset.j); $(`#j-${b.dataset.j}`).scrollIntoView({behavior: doux(), block: "start"}); };
  marque(par[S.jour] || J.some(d => cle(d) === S.jour) ? S.jour : cle(MNT));
  heures();
}

function ligne(v) {
  const d = T(v.quand), pb = v.reseaux.find(r => r[1] === "probleme");
  return `<li><button class="vid ${v.genre}" data-v="${v.id}"><span class="hh">${h(d)}</span><span class="im"><img src="mini/${v.id}.webp" alt="" loading="lazy">${v.vue ? ico("ok") : ""}</span>
    <span class="d"><span class="ti">${esc(v.titre)}</span><span class="meta">${puceCh(v.ch)}${esc(v.reseaux.map(r => r[0]).join(", "))}</span><span class="etats">${puce(v.reseaux[0][1])}${pb ? puce("probleme", pb[0] + " bloqué") : ""}</span></span></button></li>`;
}

function marque(k) {
  S.jour = k;
  for (const b of $$("#jours button")) {
    const ici = b.dataset.j === k;
    if (ici && b.getAttribute("aria-current") !== "true") { const c = $("#jours"); c.scrollTo({left: b.offsetLeft - c.offsetLeft - 72, behavior: doux()}); }
    b.setAttribute("aria-current", ici);
  }
}
let attente = 0;
addEventListener("scroll", () => {
  if (S.ecran !== "calendrier" || attente || Date.now() < (S.fixe ?? 0)) return;
  attente = requestAnimationFrame(() => { attente = 0; const a = $$(".jour").filter(j => j.getBoundingClientRect().top < 150).at(-1) ?? $(".jour"); if (a && a.id.slice(2) !== S.jour) marque(a.id.slice(2)); });
}, {passive: true});

function heures() {
  const med = L => { const s = [...L].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const H = D.heures, a = med(H.matin), b = med(H.soir), l = (n, v) => `<div class="hb"><span>${n}</span><div><i style="width:calc((100% - 58px)*${(v / Math.max(a, b)).toFixed(3)})"></i><b>${nf(v)}</b></div></div>`;
  const prem = T(cal.find(v => v.ch === "en").quand);
  $("#heures").innerHTML = (S.ch === "en" ? "" : `<div><h3>${puceCh("fr")}BloxDaily</h3>${l("Matin, 10 h", a)}${l("Soir, 20 h 30", b)}<p>Vues d'un short au bout de 24 h. Mesuré sur ${H.matin.length} vidéos le matin et ${H.soir.length} le soir : c'est encore peu pour être sûr.</p></div>`)
    + (S.ch === "fr" ? "" : `<div><h3>${puceCh("en")}Blox Daily Stories</h3><p>Pas encore de chiffres : la première vidéo sort ${quand(prem)} (${newYork(prem)} à New York).</p></div>`);
}

// ---------- fiche ----------
const F = $("#fiche");
const ouvre = (titre, corps, bas, avant = "") => {
  F.innerHTML = `<div class="fh">${avant}<h2 id="ft">${titre}</h2><button data-a="ferme" aria-label="Fermer">${ico("croix")}</button></div><div class="fc">${corps}</div><div class="fa">${bas}</div>`;
  if (!F.open) F.showModal();
  F.querySelector(".fc").scrollTop = 0;
};
const DIT = {sortie: "sortie", programmee: "programmée", prete: "prête", probleme: "bloqué"};

function fiche(id) {
  const s = D.sorties.find(x => x.id === id), v = cal.find(c => c.id === id) ?? {...s, ch: "fr", genre: "short", reseaux: [["YouTube", "sortie", "robot"]]};
  const d = T(v.quand), passe = d < MNT, lu = APERCUS.has(id), e = v.reseaux[0][1];
  const infos = [v.ch === "en" && `${newYork(d)} à New York`, v.duree && `${Math.round(v.duree)} secondes`].filter(Boolean).join(" · ");
  const chiffre = (n, mot) => `<div><b>${n == null ? "?" : nf(n)}</b><span>${mot}${n > 1 ? "s" : ""}</span>${n == null ? "<small>pas disponible</small>" : ""}</div>`;
  const stats = s ? `<div><div class="trois">${chiffre(s.vues, "vue")}${chiffre(s.likes, "like")}${chiffre(s.comm, "commentaire")}</div><p class="meta">Chiffres de ${h(MNT)}</p></div>` : "";
  const sens = {programmee: v.reseaux[0][2] === "Metricool" ? "Programmée dans Metricool." : "YouTube l'a déjà. Elle sortira à l'heure, même si le robot tombe en panne.", prete: "La vidéo est finie. Le robot l'enverra à YouTube dans les prochains jours."}[e];
  ouvre(esc(v.titre), `<div class="ecranv ${v.genre}"><img src="mini/${id}.webp" alt="Miniature">${lu ? `<button data-a="lire" data-id="${id}" aria-label="Lire la vidéo"><span>${ico("play")}</span></button>` : ""}</div>
    ${lu || passe ? "" : `<p class="meta" style="justify-content:center">Dans la vraie appli, la vidéo se lira ici.</p>`}
    <p class="quand">${cap(quand(d))}<small>${infos}</small></p>${stats}
    <div><ul class="res">${v.reseaux.map(r => `<li><span>${r[0]}${r[2] === "Metricool" ? " <small>par Metricool</small>" : ""}</span>${puce(r[1], r[1] === "probleme" ? "Bloqué" : "")}</li>`).join("")}</ul>${sens ? `<p class="meta" style="margin-top:4px">${sens}</p>` : ""}</div>
    ${v.texte ? `<details><summary>Le texte sous la vidéo</summary><p class="texte">${esc(v.texte)}</p></details>` : ""}`,
    passe ? `<a class="gros seul" href="https://youtu.be/${esc(v.video)}" target="_blank" rel="noopener">Voir sur YouTube</a>`
      : `<button class="gros blanc" data-a="decale" data-id="${id}">Décaler</button><button class="gros" data-a="valide" data-id="${id}">${v.vue ? ico("ok") + "Validée" : "Valider"}</button>`, puceCh(v.ch));
}

const prise = (v, k) => cal.find(c => c.id !== v.id && c.ch === v.ch && c.quand === k);
function libre(v) {  // première place habituelle de la chaîne sans vidéo, après la date actuelle
  for (const d = T(v.quand.slice(0, 10) + "T12:00"), n = {i: 0}; n.i < 90; n.i++, d.setDate(d.getDate() + 1))
    for (const t of PLACES[v.ch][v.genre]) {
      const k = `${cle(d)}T${t}`;
      if (k > v.quand && (v.genre === "short" || d.getDay() === 3) && !prise(v, k)) return k;
    }
}

function decale(id) {
  const v = cal.find(c => c.id === id);
  if (v.reseaux[0][2] === "Metricool") return ouvre("Décaler", `<p>Ce film est programmé dans Metricool, pas par le robot. L'appli ne peut pas le déplacer : ça se change dans Metricool.</p>`, `<button class="gros seul" data-a="fiche" data-id="${id}">Retour</button>`);
  const s = cal.find(c => c.ch === v.ch && c.genre === v.genre && c.quand > v.quand && c.reseaux[0][2] === "robot"), l = libre(v), m = T(v.quand);
  m.setDate(m.getDate() + 1);
  ouvre("Décaler", `<p><b>${esc(v.titre)}</b><br>Prévue ${quand(T(v.quand))}.</p><div class="opt" id="opt">
    ${s ? `<label><input type="radio" name="o" value="echange" data-s="${s.id}" checked><span><b>Échanger avec la suivante</b><small>« ${esc(s.titre)} » passe ${quand(T(v.quand))}, et celle-ci ${quand(T(s.quand))}.</small></span></label>` : ""}
    <label><input type="radio" name="o" value="${l}"${s ? "" : " checked"}><span><b>${cap(quand(T(l)))}</b><small>La première place libre de ${NOM[v.ch]}.</small></span></label>
    <label><input type="radio" name="o" value="moi" id="o-moi"><span><b>Choisir moi-même</b><span class="dh"><label for="o-jour">Jour<input type="date" id="o-jour" value="${cle(m)}" min="${cle(MNT)}"></label><label for="o-heure">Heure<input type="time" id="o-heure" value="${v.quand.slice(11)}"></label></span></span></label></div>
    <p class="gene" id="gene" hidden></p>`, `<button class="gros blanc" data-a="fiche" data-id="${id}">Retour</button><button class="gros" data-a="confirme" data-id="${id}">Continuer</button>`);
  for (const x of ["#o-jour", "#o-heure"]) $(x).onfocus = $(x).oninput = () => { $("#o-moi").checked = true; $("#gene").hidden = true; };
}

let projet = null;
function confirme(id) {
  const v = cal.find(c => c.id === id), o = F.querySelector("[name=o]:checked");
  let ch;
  if (o.value === "echange") { const s = cal.find(c => c.id === o.dataset.s); ch = [[v, s.quand], [s, v.quand]]; }
  else {
    const k = o.value === "moi" ? `${$("#o-jour").value}T${$("#o-heure").value}` : o.value, g = $("#gene");
    const non = k.length < 16 ? "Choisis un jour et une heure." : T(k) <= MNT ? "Cette heure est déjà passée." : prise(v, k) ? "Il y a déjà une vidéo à cette heure-là. Utilise « Échanger » ou change l'heure." : "";
    if (non) { g.textContent = non; g.hidden = false; g.scrollIntoView({block: "nearest"}); return; }
    ch = [[v, k]];
  }
  projet = ch.map(([c, k]) => [c.id, k]);
  const meme = ch.length === 1 && cal.find(c => c.id !== id && c.ch === v.ch && Math.abs(T(c.quand) - T(ch[0][1])) < 3 * 36e5), mc = ch.some(([c]) => parMetricool(c));
  ouvre("Tu confirmes ?", `<ul class="avant">${ch.map(([c, k]) => `<li><img src="mini/${c.id}.webp" alt=""><div><p>${esc(c.titre)}</p><s>${cap(quand(T(c.quand)))}</s><b>${cap(quand(T(k)))}</b></div></li>`).join("")}</ul>
    ${meme ? `<p class="gene">Attention : « ${esc(meme.titre)} » sort presque en même temps, à ${h(T(meme.quand))}.</p>` : ""}
    <p>Le robot changera l'heure sur YouTube. Rien ne bouge tant que tu n'as pas dit oui.</p>${mc ? `<p>Instagram et TikTok passent encore par Metricool : il faudra les changer là-bas.</p>` : ""}`,
    `<button class="gros blanc" data-a="decale" data-id="${id}">Retour</button><button class="gros" data-a="oui">Oui, décaler</button>`);
}

// ---------- message du bas ----------
let fin = 0;
function mot(t, defaire) {
  $("#mot span").textContent = t; $("#mot").hidden = false; $("#annule").hidden = !defaire;
  $("#annule").onclick = () => { defaire(); $("#mot").hidden = true; };
  clearTimeout(fin); fin = setTimeout(() => $("#mot").hidden = true, 7000);
}
const rendu = () => S.ecran === "calendrier" ? calendrier() : S.ecran === "accueil" && accueil();

const A = {
  ferme: () => F.close(), fiche, decale, confirme,
  lire: id => { F.querySelector(".ecranv").innerHTML = `<video src="video/${id}.mp4" poster="mini/${id}.webp" controls autoplay playsinline></video>`; },
  valide: id => { const v = cal.find(c => c.id === id); v.vue = !v.vue; rendu(); if (v.vue) { F.close(); mot(`« ${v.titre} » est validée.`, () => { v.vue = false; rendu(); }); } else fiche(id); },
  oui: () => {
    const avant = cal.map(c => c.quand), ids = cal.map(c => c.id);
    for (const [id, k] of projet) cal.find(c => c.id === id).quand = k;
    const tri = () => cal.sort((a, b) => a.quand < b.quand ? -1 : 1);
    tri(); const k = projet[0][1].slice(0, 10); F.close(); if (S.ecran !== "calendrier") va("calendrier"); S.jour = k; rendu(); S.fixe = Date.now() + 600; $(`#j-${k}`).scrollIntoView({block: "start"});
    mot("C'est décalé, dans la maquette seulement.", () => { ids.forEach((id, i) => cal.find(c => c.id === id).quand = avant[i]); tri(); rendu(); });
  },
  touchees: () => { F.close(); S.ch = S.ch === "en" ? "tout" : S.ch; va("calendrier"); S.jour = "2027-01-08"; rendu(); S.fixe = Date.now() + 600; $("#j-2027-01-08").scrollIntoView({block: "start"}); },
  reessaie: () => { F.close(); mot("Dans la vraie appli, le robot réessaie tout de suite."); },
};
const alerte = () => ouvre("Instagram bloque le robot", `<p>Instagram répond « API access blocked » depuis ${h(T("2027-01-02T14:26"))}. Encore bloqué à ${h(MNT)}.</p>
  <div><h3>Ça marche toujours</h3><ul class="puce"><li>YouTube, sur tes deux chaînes.</li><li>Instagram jusqu'au jeudi 7 janvier : ces vidéos passent par Metricool.</li></ul></div>
  <div><h3>Ce qui est menacé</h3><ul class="puce"><li>Les vidéos Instagram à partir du vendredi 8 janvier, 10 h.</li></ul></div>`,
  `<button class="gros blanc" data-a="reessaie">Réessayer</button><button class="gros" data-a="touchees">Voir les vidéos</button>`);
$("#alerte").onclick = $("#sonnette").onclick = alerte;
F.addEventListener("click", e => { if (e.target === F) return F.close(); const b = e.target.closest("[data-a]"); if (b) A[b.dataset.a](b.dataset.id); });
F.addEventListener("close", () => F.replaceChildren());
document.addEventListener("click", e => { const b = e.target.closest("main [data-v]"); if (b) fiche(b.dataset.v); });

// ---------- écrans ----------
const LISTES = {
  videos: [["Toutes tes vidéos", "Version 1", "À trier par vues, likes, commentaires ou date."], ["Où les gens partent", "Version 1", "La seconde et la phrase où ils décrochent. Le taux de clic de la miniature demande une autorisation de plus."], ["Shorts à transformer en film", "Version 1", "Ceux qui ont le mieux marché."]],
  commentaires: [["Tous les commentaires", "Version 1", "Ceux des deux chaînes au même endroit. Tu réponds depuis l'appli."], ["Ce que ton public réclame", "Version 1", "Les demandes qui reviennent le plus, tout en haut."]],
  plus: [["Le robot", "Version 2", "Ce qu'il a appris, ce qu'il va tester. Le mettre en pause, relancer une vidéo."], ["Alertes", "Version 2", "Une vidéo décolle, ou le robot a un problème."], ["Mon public", "Version 2", "Les pays, les âges, et tes deux chaînes côte à côte."], ["Discuter avec Claude", "Version 3", "Il connaît tes chiffres, tes vidéos et les leçons du robot."], ["Idées", "Version 3", "Tu notes ou tu dictes. Et ce qui explose chez les autres chaînes."], ["Widget", "Version 3", "Les vues du jour sur l'écran de ton téléphone."], ["Revenus", "Plus tard", "Une fois tes chaînes monétisées."]],
};
for (const [k, L] of Object.entries(LISTES)) $(`#l-${k}`).innerHTML = L.map(([a, b, c]) => `<li><h3>${a}</h3><em>${b}</em><p>${c}</p></li>`).join("");

function va(e) {
  if (!$(`#e-${e}`)) e = "accueil";
  S.ecran = e;
  for (const s of $$("main>section")) s.hidden = s.id !== `e-${e}`;
  for (const b of $$(".barre button")) b.dataset.e === e ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current");
  for (const b of $$("[data-ch]")) b.setAttribute("aria-pressed", b.dataset.ch === S.ch);
  scrollTo(0, 0); rendu();
}
for (const b of $$(".barre button")) b.onclick = () => { if (b.dataset.e === "calendrier") S.jour = cle(MNT); va(b.dataset.e); try { history.replaceState(null, "", "#" + b.dataset.e); } catch {} };
for (const b of $$("[data-ch]")) b.onclick = () => { S.ch = b.dataset.ch; for (const x of $$("[data-ch]")) x.setAttribute("aria-pressed", x.dataset.ch === S.ch); rendu(); };
addEventListener("hashchange", () => va(location.hash.slice(1)));
const taille = new ResizeObserver(() => S.ecran === "accueil" && S.ch !== "en" && courbe());
taille.observe($("#trace"));
va(location.hash.slice(1) || "accueil");
}
