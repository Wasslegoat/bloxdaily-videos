"""Cerveau du robot : mesure nos vidéos, apprend, surveille les autres chaînes, pose le premier commentaire, range les playlists
et change la miniature d'un film qui démarre mal.

Chiffres publics -> mesures.json, lecons.md, veille.md. Chiffres privés (rétention, commentaires) -> prive.cms, chiffré avec certificat.pem.
Une panne ici n'empêche jamais de publier. Les noms des personnes qui commentent ne sont pas gardés.
"""
import html, json, math, re, subprocess, urllib.parse, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import median

LISTES = {"short": ("Dans cette ville… toutes les règles 🏙️", "Une ville, une règle par épisode. Laquelle tu ne pourrais JAMAIS respecter ?"),
          "film": ("Les films BloxDaily 🎬", "Les longues histoires de la ville, en entier.")}
RECHERCHES = ["dans cette ville roblox", "et si tu histoire animation", "in this town roblox", "in this world everyone roblox", "en este pueblo roblox"]
AGE_JUGE, AGE_TOT, ASSEZ = 72, 24, 3  # heures avant un vrai verdict, avant un premier avis ; nombre de vidéos pour tirer une leçon
VIDES = set("dans cette ville monde tout tous toute le la les un une de des du et si tu ta ton te es en est à a au je j ai mais mon ma que qui the in this town world everyone except me you your is a an of to and has have i it on are was with roblox animation story stories shorts en este pueblo todos menos yo el los las un una mi y nesta nessa cidade mundo todo menos eu o os as é um uma movie histoire histoires film pov part partie".split())


def lit_json(f, defaut):
    return json.loads(f.read_text()) if f.exists() else defaut


def ecrit_json(f, o):
    f.write_text(json.dumps(o, ensure_ascii=False, indent=1) + "\n")


def fr(n):
    return f"{n:,}".replace(",", " ")


def quand(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def flux(R, chaine, base):
    """Quinze dernières vidéos d'une chaîne, page publique de YouTube."""
    with urllib.request.urlopen(f"{base}/feeds/videos.xml?channel_id={chaine}", timeout=30) as r:
        x = r.read().decode()
    L = []
    for e in x.split("<entry>")[1:]:
        g = lambda m: html.unescape((re.search(m, e) or [0, ""])[1])
        L.append({"video": g(r"<yt:videoId>(.*?)</"), "titre": g(r"<title>(.*?)</title>"), "publie": g(r"<published>(.*?)</"), "vues": int(g(r'views="(\d+)"') or 0), "likes": int(g(r'starRating count="(\d+)"') or 0)})
    return L


def duree(t):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", t or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else None


class Cerveau:
    def __init__(self, R, yt, base="https://www.youtube.com", analyse="https://youtubeanalytics.googleapis.com", en=None):
        self.en = en
        self.R, self.yt, self.base, self.analyse, self.ici = R, yt, base, analyse, R.ICI
        self.mesures = lit_json(self.ici / "mesures.json", {"videos": {}})
        self.fiches = lit_json(self.ici / "fiches.json", {})
        self.essais = lit_json(self.ici / "essais.json", [])
        self.t = R.maintenant()

    # ---------- mesurer ----------
    def a_mesurer(self, attente):
        d = self.mesures.get("dernier")
        return not d or self.t - quand(d) > attente

    def mesure(self):
        if self.yt.pret:
            ids = [i["contentDetails"]["videoId"] for i in self.yt.lit("playlistItems", part="contentDetails", playlistId="UU" + self.R.CHAINE[2:], maxResults="50").get("items", [])]
            L = []
            for i in self.yt.lit("videos", part="snippet,statistics,contentDetails,status", id=",".join(ids)).get("items", []) if ids else []:
                if i["status"]["privacyStatus"] == "public":
                    s = i["statistics"]
                    L.append({"video": i["id"], "titre": i["snippet"]["title"], "publie": i["snippet"]["publishedAt"], "vues": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)), "comm": int(s.get("commentCount", 0)), "duree": duree(i["contentDetails"]["duration"])})
        else:
            L = flux(self.R, self.R.CHAINE, self.base)
        for v in L:
            m = self.mesures["videos"].setdefault(v["video"], {"releves": []})
            m.update({k: v[k] for k in ("titre", "publie", "duree") if v.get(k)})
            h, rel = self.age(m), m["releves"]
            if not rel or h - rel[-1][0] >= max(1, 0.12 * rel[-1][0]):  # relevés serrés au début, puis de plus en plus espacés
                rel.append([round(h, 1), v["vues"], v["likes"], v.get("comm")])
        self.mesures["dernier"] = self.t.isoformat(timespec="minutes")
        ecrit_json(self.ici / "mesures.json", self.mesures)

    def age(self, m):
        return (self.t - quand(m["publie"])).total_seconds() / 3600

    def vues_a(self, m, h):
        """Vues à h heures, entre deux relevés (les premières heures vont vite : on raisonne en logarithme du temps)."""
        r = [x for x in m["releves"] if x[0] > 0]
        av, ap = [x for x in r if x[0] <= h], [x for x in r if x[0] >= h]
        if av and ap:
            a, b = av[-1], ap[0]
            return a[1] if a[0] == b[0] else a[1] + (b[1] - a[1]) * (math.log(h) - math.log(a[0])) / (math.log(b[0]) - math.log(a[0]))
        return ap[0][1] if ap and h >= AGE_JUGE else None  # suivie trop tard : un short ne bouge presque plus après 3 jours

    # ---------- apprendre ----------
    def fiche(self, m):
        t = self.R.simple(m["titre"])
        return next((f for f in self.fiches.values() if self.R.simple(f["titre"]) == t), {})

    def traits(self, m, f):
        T = dict(f.get("traits", {}))
        h = quand(m["publie"]).astimezone(self.R.PARIS).hour
        T["heure"] = "le matin" if h < 13 else "l'après-midi" if h < 19 else "le soir"
        d = m.get("duree") or f.get("duree")
        if d and d <= 180:
            T["longueur"] = "moins de 50 s" if d < 50 else "50 s et plus"
        return T

    def juge(self):
        L = []
        for i, m in self.mesures["videos"].items():
            f, h = self.fiche(m), self.age(m)
            g = "film" if f.get("genre") == "film" or (m.get("duree") or 0) > 180 else "short"
            r = m["releves"][-1]
            L.append({"video": i, "titre": m["titre"], "genre": g, "age": h, "vues": r[1], "likes": r[2], "comm": r[3], "traits": self.traits(m, f), "essai": f.get("essai"), "v": {a: self.vues_a(m, a) for a in (AGE_TOT, AGE_JUGE)} if h >= AGE_TOT else {}})
        for x in L:
            a = AGE_JUGE if x["age"] >= AGE_JUGE else AGE_TOT
            moi, autres = x["v"].get(a), [y["v"][a] for y in L if y is not x and y["genre"] == x["genre"] and y["v"].get(a) is not None]
            x["note"] = moi / max(1, median(autres)) if moi is not None and len(autres) >= ASSEZ else None
            x["sur"] = a == AGE_JUGE
            x["avis"] = "trop tôt" if x["note"] is None else "ça marche" if x["note"] >= 1.5 else "ça rate" if x["note"] <= 0.67 else "normal"
        return L

    @staticmethod
    def lecons(L):
        """Compare les vidéos qui ont un trait à celles qui ne l'ont pas. Sauf pour la recette elle-même, on compare à recette égale :
        sinon les anciennes vidéos, toutes sorties le soir, feraient croire que le soir est mauvais."""
        J, out = [x for x in L if x["note"] is not None and x["genre"] == "short"], []
        recette = lambda x: x["traits"].get("recette")
        base = {r: max(0.01, median(y["note"] for y in J if recette(y) == r)) for r in {recette(x) for x in J}}
        for k in sorted({k for x in J for k in x["traits"]}):
            for val in sorted({str(x["traits"][k]) for x in J if k in x["traits"]}):
                n = lambda x: x["note"] / (1 if k == "recette" else base[recette(x)])
                R_ = {recette(x) for x in J if str(x["traits"].get(k)) == val} & {recette(x) for x in J if k in x["traits"] and str(x["traits"][k]) != val}
                ici = [x for x in J if k in x["traits"] and (k == "recette" or recette(x) in R_)]
                av = [n(x) for x in ici if str(x["traits"][k]) == val]
                ss = [n(x) for x in ici if str(x["traits"][k]) != val]
                if av and ss:
                    q = median(av) / max(0.01, median(ss))
                    out.append({"trait": k, "valeur": val, "nb": len(av), "effet": q, "conseil": "pas encore assez de vidéos" if min(len(av), len(ss)) < ASSEZ else "à refaire" if q >= 1.25 else "à éviter" if q <= 0.8 else "sans effet clair"})
        return sorted(out, key=lambda x: -x["effet"])

    def verdict_essais(self, L):
        out = []
        for e in self.essais:
            N = [x["note"] for x in L if x["essai"] == e["id"] and x["note"] is not None and x["sur"]]
            q = median(N) if N else None
            out.append({**e, "nb": len(N), "effet": q, "verdict": "en attente" if not N else "on garde" if q >= 1.25 and len(N) >= 2 else "on arrête" if q <= 0.8 and len(N) >= 2 else "à retester"})
        return out

    def ecrit_lecons(self, L, lecons, essais):
        p = lambda x: f"{x:.1f}".replace(".", ",")
        S = ["# Ce que le robot a appris", "", f"Mis à jour le {self.t.astimezone(self.R.PARIS):%d/%m/%Y à %H:%M}. Une note de 2 veut dire deux fois plus de vues que nos autres vidéos au même âge.", ""]
        for titre, avis in (("Ce qui marche : on continue", "ça marche"), ("Ce qui rate : on cherche pourquoi", "ça rate")):
            S += [f"## {titre}", ""] + ([f"- **{x['titre'].replace(' #shorts', '')}** : note {p(x['note'])}, {x['vues']} vues, {x['likes']} likes" + ("" if x["sur"] else " (premier avis, moins de 3 jours)") for x in sorted(L, key=lambda x: -(x["note"] or 0)) if x["avis"] == avis] or ["- Rien pour l'instant."]) + [""]
        S += ["## Les points communs", "", "| Point commun | Vidéos | Effet | Conseil |", "|---|---|---|---|"] + [f"| {x['trait']} : {x['valeur']} | {x['nb']} | × {p(x['effet'])} | {x['conseil']} |" for x in lecons]
        S += ["", "## Les nouveautés testées", ""] + ([f"- **{e['idee']}** : {e['verdict']} ({e['nb']} vidéo{'s' if e['nb'] > 1 else ''} mesurée{'s' if e['nb'] > 1 else ''})" for e in essais] or ["- Aucune pour l'instant."])
        (self.ici / "lecons.md").write_text("\n".join(S) + "\n")

    # ---------- regarder les autres ----------
    def veille(self):
        chaines, tout, panne = lit_json(self.ici / "surveille.json", []), [], []

        def une(c):
            try:
                return c, flux(self.R, c["id"], self.base)
            except Exception as e:
                return c, type(e).__name__
        with ThreadPoolExecutor(4) as ex:
            for c, F in ex.map(une, chaines):
                if isinstance(F, str):
                    panne.append(c["nom"])
                    continue
                for v in F:
                    v["jours"] = max(0.25, (self.t - quand(v["publie"])).total_seconds() / 86400)
                for v in F:
                    ref = [w["vues"] for w in F if w is not v and w["jours"] >= 2]
                    if v["jours"] <= 21 and v["vues"] >= 20000:
                        tout.append({**v, "chaine": c["nom"], "type": c["type"], "langue": c["langue"], "fois": round(v["vues"] / max(1, median(ref)), 1) if len(ref) >= 4 else None})
        vus, neuves = {v["video"] for v in tout}, {}
        if self.yt.pret:  # recherche officielle : trouve les chaînes qu'on ne connaît pas encore
            connues = {c["id"] for c in chaines} | {self.R.CHAINE}
            for q in RECHERCHES:
                try:
                    for i in self.yt.lit("search", part="snippet", q=q, type="video", order="viewCount", maxResults="25", publishedAfter=(self.t - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")).get("items", []):
                        if i["snippet"]["channelId"] not in connues and i["id"]["videoId"] not in vus:
                            neuves[i["id"]["videoId"]] = {"video": i["id"]["videoId"], "titre": html.unescape(i["snippet"]["title"]), "chaine": i["snippet"]["channelTitle"], "id": i["snippet"]["channelId"], "publie": i["snippet"]["publishedAt"]}
                except self.R.Refus as e:
                    print(f"recherche « {q} » : {e}", flush=True)
            ids = list(neuves)
            for k in range(0, len(ids), 50):
                for i in self.yt.lit("videos", part="statistics", id=",".join(ids[k:k + 50])).get("items", []):
                    neuves[i["id"]]["vues"] = int(i["statistics"].get("viewCount", 0))
        neuves = sorted((v for v in neuves.values() if v.get("vues", 0) >= 200000), key=lambda v: -v["vues"])[:20]
        for v in tout:
            v["parjour"] = round(v["vues"] / v["jours"])
        explose = sorted((v for v in tout if v["fois"] and v["fois"] >= 2.5 and v["jours"] <= 14), key=lambda v: -v["parjour"])[:15]
        haut = sorted(tout, key=lambda v: -v["parjour"])[:25]
        mots = lambda V: Counter(w for v in V for w in set(re.findall(r"[a-zà-ÿ]{3,}", v["titre"].lower())) - VIDES)
        H, T = mots(haut), mots(tout)
        sujets = [(w, n, T[w]) for w, n in H.most_common(60) if n >= 2 and n / len(haut) > 1.5 * T[w] / max(1, len(tout))][:12] if haut else []
        R = {"le": self.t.isoformat(timespec="minutes"), "explose": explose, "haut": haut, "sujets": sujets, "neuves": neuves, "panne": panne}
        ecrit_json(self.ici / "veille.json", R)  # remplacé à chaque passage : on ne garde pas les chiffres des autres
        ligne = lambda v: f"| {v['titre'].replace('|', '/')} | {v['chaine'].replace('|', '/')} | {fr(v['vues'])} | {fr(v.get('parjour', 0))} | {('× ' + str(v['fois']).replace('.', ',')) if v.get('fois') else ''} |"
        S = ["# Ce qui marche chez les autres", "", f"Relevé du {self.t.astimezone(self.R.PARIS):%d/%m/%Y}, {len(chaines) - len(panne)} chaînes lues. On s'inspire des idées, on ne copie ni les histoires ni les personnages.", "", "## Ce qui explose", "", "Vidéos de moins de 14 jours qui font au moins 2,5 fois l'habitude de leur chaîne.", "", "| Titre | Chaîne | Vues | Vues par jour | Habitude |", "|---|---|---|---|---|"]
        S += [ligne(v) for v in explose] + ["", "## Les plus rapides en ce moment", "", "| Titre | Chaîne | Vues | Vues par jour | Habitude |", "|---|---|---|---|---|"] + [ligne(v) for v in haut[:15]]
        S += ["", "## Mots qui reviennent dans les plus rapides", "", ", ".join(f"{w} ({n})" for w, n, _ in sujets) or "Rien de net."]
        if neuves:
            S += ["", "## Chaînes nouvelles à regarder", ""] + [f"- {v['titre']} ({v['chaine']}) : {fr(v['vues'])} vues" for v in neuves[:10]]
        (self.ici / "veille.md").write_text("\n".join(S) + "\n")

    # ---------- chiffres privés ----------
    def rapport(self, **p):
        q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": "2026-12-01", "endDate": f"{self.t:%Y-%m-%d}", **p})
        r = self.R.appel(f"{self.analyse}/v2/reports?{q}", entetes=self.yt.auth)[1]
        return [dict(zip([c["name"] for c in r.get("columnHeaders", [])], l)) for l in r.get("rows", [])]

    def prive(self, L):
        """Rétention, abonnés gagnés, commentaires. Renvoie ce qui a pu être lu ; chaque panne est notée."""
        P, pannes = {"videos": {}, "commentaires": []}, []

        def essaie(nom, f):
            try:
                return f()
            except self.R.Refus as e:
                pannes.append(f"{nom} : {e}")
        for m in ("averageViewDuration,averageViewPercentage,subscribersGained,shares", "videoThumbnailImpressions,videoThumbnailImpressionsClickRate"):
            for l in essaie(m.split(",")[0], lambda: self.rapport(dimensions="video", metrics="views," + m, sort="-views", maxResults="200")) or []:
                P["videos"].setdefault(l.pop("video"), {}).update(l)
        for x in sorted(L, key=lambda x: x["age"]):
            if x["age"] < 60 or x["vues"] < 100 or sum("courbe" in v for v in P["videos"].values()) >= 40:
                continue
            c = essaie("courbe", lambda: self.rapport(dimensions="elapsedVideoTimeRatio", metrics="audienceWatchRatio", filters=f"video=={x['video']}"))
            if c is None:
                break
            if c:
                P["videos"].setdefault(x["video"], {})["courbe"] = [[round(l["elapsedVideoTimeRatio"], 2), round(l["audienceWatchRatio"], 3)] for l in c]
                P["videos"][x["video"]]["fuites"] = self.fuites(P["videos"][x["video"]]["courbe"], x)
        for c in (essaie("commentaires", lambda: self.yt.lit("commentThreads", part="snippet", allThreadsRelatedToChannelId=self.R.CHAINE, maxResults="100", order="time", textFormat="plainText")) or {}).get("items", []):
            s = c["snippet"]["topLevelComment"]["snippet"]
            if s.get("authorChannelId", {}).get("value") != self.R.CHAINE:
                P["commentaires"].append({"video": c["snippet"].get("videoId"), "texte": s["textDisplay"][:300], "likes": s.get("likeCount", 0), "le": s["publishedAt"][:16], "reponses": c["snippet"].get("totalReplyCount", 0)})
        P["pannes"] = pannes
        P["le"] = self.t.isoformat(timespec="minutes")
        return P

    def fuites(self, courbe, x):
        """Les deux passages où le plus de monde part, avec la phrase dite à ce moment-là."""
        m = self.mesures["videos"][x["video"]]
        f = self.fiche(m)
        d = m.get("duree") or f.get("duree")
        if not d or len(courbe) < 20:
            return []
        P, out = [], []
        for i in range(len(courbe) - 3):
            if 0.04 <= courbe[i][0] <= 0.9:
                j = max(range(i, i + 3), key=lambda k: courbe[k][1] - courbe[k + 1][1])  # l'endroit précis de la plus forte chute
                P.append((courbe[j + 1][0], courbe[i][1] - courbe[i + 3][1]))
        for r, perte in sorted(P, key=lambda z: -z[1]):
            s = r * d
            if perte > 0.01 and all(abs(s - o["seconde"]) > 0.1 * d for o in out):
                dit = [t for t0, t in f.get("texte", []) if t0 <= s + 0.5]
                out.append({"seconde": round(s, 1), "perte": round(perte, 3), "phrase": dit[-1] if dit else None})
            if len(out) == 2:
                break
        return out

    def chiffre(self, P):
        cert = self.ici / "certificat.pem"
        if cert.exists():
            r = subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "PEM", "-out", str(self.ici / "prive.cms"), str(cert)], input=json.dumps(P, ensure_ascii=False).encode(), capture_output=True)
            if r.returncode:
                print("chiffrement impossible : chiffres privés non gardés", flush=True)

    # ---------- agir ----------
    def publiees(self, jours, yt=None):
        """Nos vidéos du programme déjà visibles par tout le monde, depuis moins de n jours."""
        C, yt = {}, yt or self.yt
        for v in self.R.prog:
            e, age = self.R.etat.get(v["id"], {}).get(yt.reseau, {}), self.t - self.R.heure(v, yt.reseau)
            vid = e.get("video") or (re.search(r"youtu\.be/([\w-]+)", e.get("lien", "")) or [0, None])[1]
            if vid and timedelta(0) < age < timedelta(days=jours):
                C[vid] = v
        if not C:
            return []
        P = {i["id"] for i in yt.lit("videos", part="status", id=",".join(list(C)[:50])).get("items", []) if i["status"]["privacyStatus"] == "public"}
        return [(i, v) for i, v in C.items() if i in P]

    def commente(self, V, yt=None):
        """Premier commentaire : la question de la vidéo, celle qui finit par 👇 dans le texte."""
        yt = yt or self.yt
        for vid, v in V:
            e = self.R.etat[v["id"]][yt.reseau]
            texte = v.get("commentaire") or next((l for l in v["texte"].split("\n") if "👇" in l), None)
            if not texte or e.get("commentaire") or self.t - self.R.heure(v, yt.reseau) > timedelta(days=2):
                continue
            try:
                self.R.appel(f"{self.R.YT}/youtube/v3/commentThreads?part=snippet", json.dumps({"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": texte}}}}).encode(), {**yt.auth, "Content-Type": "application/json; charset=UTF-8"})
                self.R.note(v, yt.reseau, commentaire="posé")
            except self.R.Refus as x:
                print(f"{v['id']} commentaire : {x}", flush=True)
                if str(x).startswith("403"):
                    return

    def range(self, L):
        """Deux playlists : les shorts « Dans cette ville » et les films."""
        veut = {g: [x["video"] for x in sorted(L, key=lambda x: x["age"], reverse=True) if x["genre"] == g and ("dans cette ville" in x["titre"].lower() or g == "film")] for g in LISTES}
        if not any(veut.values()):
            return
        P = {i["snippet"]["title"]: i["id"] for i in self.yt.lit("playlists", part="snippet", mine="true", maxResults="50").get("items", [])}
        ent = {**self.yt.auth, "Content-Type": "application/json; charset=UTF-8"}
        for g, ids in veut.items():
            nom, desc = LISTES[g]
            if not ids:
                continue
            if nom not in P:
                P[nom] = self.R.appel(f"{self.R.YT}/youtube/v3/playlists?part=snippet,status", json.dumps({"snippet": {"title": nom, "description": desc, "defaultLanguage": "fr"}, "status": {"privacyStatus": "public"}}).encode(), ent)[1]["id"]
                print("playlist créée :", nom, flush=True)
            dedans, page = set(), {}
            while True:
                r = self.yt.lit("playlistItems", part="contentDetails", playlistId=P[nom], maxResults="50", **page)
                dedans |= {i["contentDetails"]["videoId"] for i in r.get("items", [])}
                if not r.get("nextPageToken"):
                    break
                page = {"pageToken": r["nextPageToken"]}
            for i in [i for i in ids if i not in dedans][:10]:
                self.R.appel(f"{self.R.YT}/youtube/v3/playlistItems?part=snippet", json.dumps({"snippet": {"playlistId": P[nom], "resourceId": {"kind": "youtube#video", "videoId": i}}}).encode(), ent)

    def secours(self, V):
        """Un film qui démarre mal reçoit sa 2e miniature après 2 jours, puis son 2e titre après 5 jours. Une seule chose à la fois, pour savoir ce qui a servi."""
        films = [m for i, m in self.mesures["videos"].items() if (m.get("duree") or 0) > 180]
        for vid, v in V:
            m, e = self.mesures["videos"].get(vid), self.R.etat[v["id"]]["youtube"]
            if not m or not v.get("miniature_b"):
                continue
            h = self.age(m)
            ref = [x for x in (self.vues_a(f, 48) for f in films if f is not m) if x]
            faible = (self.vues_a(m, min(h, 48)) or 0) < (median(ref) if len(ref) >= 2 else 300)
            if h >= 48 and "secours" not in e and not faible:
                self.R.note(v, "youtube", secours="pas besoin")
            elif h >= 48 and "secours" not in e:
                self.R.appel(f"{self.R.YT}/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media", self.R.appel_fichier(v["miniature_b"]), {**self.yt.auth, "Content-Type": "image/jpeg"}, "POST")
                self.R.note(v, "youtube", secours="2e miniature", secours_vues=m["releves"][-1][:2])
            elif h >= 120 and e.get("secours") == "2e miniature" and v.get("titre_b"):
                h0, v0 = e["secours_vues"]
                h1, v1 = m["releves"][-1][:2]
                if (v1 - v0) / max(1, h1 - h0) < 1.2 * v0 / max(1, h0):
                    s = self.yt.lit("videos", part="snippet", id=vid)["items"][0]["snippet"]
                    corps = {k: s[k] for k in ("description", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in s}
                    self.R.appel(f"{self.R.YT}/youtube/v3/videos?part=snippet", json.dumps({"id": vid, "snippet": {**corps, "title": v["titre_b"]}}).encode(), {**self.yt.auth, "Content-Type": "application/json; charset=UTF-8"}, "PUT")
                    self.R.note(v, "youtube", secours="2e miniature et 2e titre")
                else:
                    self.R.note(v, "youtube", secours="2e miniature, ça repart")

    def taches(self):
        """Petits travaux uniques demandés dans taches.json, comme remettre une miniature sur une vidéo postée à la main."""
        fait = self.R.etat.setdefault("taches", {})
        for t in lit_json(self.ici / "taches.json", []):
            vid = self.yt.titres.get(self.R.simple(t["titre"]))
            if fait.get(t["id"]) or not vid:
                continue
            try:
                self.R.appel(f"{self.R.YT}/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media", self.R.appel_fichier(t["miniature"]), {**self.yt.auth, "Content-Type": "image/jpeg"}, "POST")
                fait[t["id"]] = "fait"
            except self.R.Refus as e:
                fait[t["id"]] = f"refusé ({e})"
                self.R.erreurs.append(f"{t['id']} : {e}")
            self.R.sauve()

    def stock(self):
        """Prévient une fois quand il reste moins de 3 jours de vidéos."""
        for r, nom in (("youtube", "YouTube"), ("instagram", "Instagram")):
            if not self.R.etat.get("connexions", {}).get(r, "").startswith("branché"):
                continue
            fin = max((self.R.heure(v) for v in self.R.prog if r in v["reseaux"]), default=None)
            bas, cle = fin is not None and fin - self.t < timedelta(days=3), f"alerte_{r}"
            if bas and not self.R.etat.get(cle):
                self.R.erreurs.append(f"{nom} : il reste moins de 3 jours de vidéos (dernière le {fin:%d/%m})")
            if bas != bool(self.R.etat.get(cle)):
                self.R.etat[cle] = bas
                self.R.sauve()

    def passe(self):
        def sans_casser(nom, f, *a):
            try:
                return f(*a)
            except self.R.Refus as e:
                print(f"{nom} : {e}", flush=True)
            except Exception as e:
                print(f"{nom} : panne interne ({type(e).__name__} : {str(e)[:200]})", flush=True)
        if self.yt.pret:
            V = sans_casser("vidéos visibles", self.publiees, 14) or []
            sans_casser("commentaires", self.commente, V)
            sans_casser("tâches", self.taches)
        if self.en and self.en.pret:  # chaîne anglaise : même premier commentaire, en anglais
            sans_casser("commentaires anglais", lambda: self.commente(self.publiees(14, self.en), self.en))
        sans_casser("stock", self.stock)
        premier = self.yt.pret and not (self.ici / "prive.cms").exists()  # tout juste branché : lecture sans attendre
        if not premier and not self.a_mesurer(timedelta(hours=2, minutes=50)):
            return
        # bilan chaque soir, au premier passage après 20 h à Paris (19 h UTC) : tout est frais pour le rendez-vous de minuit
        soir = self.t.astimezone(timezone.utc).replace(hour=19, minute=0, second=0, microsecond=0)
        soir -= timedelta(days=1) if soir > self.t else timedelta(0)
        nouveau_jour = premier or not self.mesures.get("bilan") or quand(self.mesures["bilan"]) < soir
        sans_casser("mesure", self.mesure)
        L = sans_casser("avis", self.juge) or []
        if self.yt.pret:
            sans_casser("secours", self.secours, V)
        if nouveau_jour:
            sans_casser("veille", self.veille)
            sans_casser("leçons", lambda: self.ecrit_lecons(L, self.lecons(L), self.verdict_essais(L)))
            if self.yt.pret:
                sans_casser("playlists", self.range, L)
                P = sans_casser("chiffres privés", self.prive, L)
                if P:
                    self.chiffre(P)
            self.mesures["bilan"] = self.t.isoformat(timespec="minutes")
            ecrit_json(self.ici / "mesures.json", self.mesures)
        self.R.sauve("Robot : mesures et leçons")
