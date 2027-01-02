"""Prépare la maquette : vrais chiffres du robot, programme des sorties, miniatures légères. Rien n'est inventé.
Écrit donnees.js et mini/*.webp à côté de ce fichier. hors_robot.json : ce que le robot ne sait pas (Metricool, abonnés).
Pas gardés dans le dépôt : mini/ (refait ici), polices/ (Lilita One et Nunito Sans, licence OFL, paquets npm
@fontsource/lilita-one et @fontsource-variable/nunito-sans) et video/ (aperçus : ffmpeg -i ville/v41.mp4 -vf scale=406:720)."""
import json, math, re, unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo
from PIL import Image

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
PARIS = ZoneInfo("Europe/Paris")
lit = lambda n: json.loads((RACINE / "robot" / f"{n}.json").read_text())
prog, etat, mes, fiches = lit("programme"), lit("etat"), lit("mesures"), lit("fiches")
hors = json.loads((ICI / "hors_robot.json").read_text())
MAINTENANT = datetime.fromisoformat(mes["dernier"]).astimezone(PARIS)
VIEILLES = {"s1_1": "v2/miniatures/vendredi", "s1_2": "v2/miniatures/jeudi2", "s1_3": "v2/miniatures/jeudi", "s1_4": "v2/miniatures/mercredi2", "s1_5": "v2/miniatures/mercredi", "s1_6": "miniatures/mardi2", "s1_7": "miniatures/mardi", "s1_8": "miniatures/lundi2"}  # les dossiers sont rangés par histoire, pas par jour


def simple(t):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", re.sub(r"#\w+", "", t or "").lower()))


def propre(t):
    return re.sub(r"\s*#\w+", "", t).strip()


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M")


def mini(nom, source):
    """Miniature légère, à la bonne forme."""
    (ICI / "mini").mkdir(exist_ok=True)
    im = Image.open(RACINE / source).convert("RGB")
    im.resize((360, 640) if im.height > im.width else (640, 360), Image.LANCZOS).save(ICI / "mini" / f"{nom}.webp", quality=74, method=6)


# ---------- nos vidéos sorties ----------
ids, sorties = {simple(f["titre"]): k for k, f in fiches.items()}, []
for vid, m in mes["videos"].items():
    d, r = datetime.fromisoformat(m["publie"].replace("Z", "+00:00")).astimezone(PARIS), m["releves"][-1]
    sorties.append({"video": vid, "id": ids.get(simple(m["titre"])), "titre": propre(m["titre"]), "quand": iso(d), "d": d, "vues": r[1], "likes": r[2], "comm": r[3], "duree": m["duree"], "r": [(d + timedelta(hours=x[0]), x[1], x[2]) for x in m["releves"]]})
sorties.sort(key=lambda s: -s["vues"])

# ---------- courbe : le total de toutes les vidéos à chaque relevé du robot ----------
T = []
for t in sorted({x[0] for s in sorties for x in s["r"]}):
    if not T or t - T[-1] > timedelta(minutes=12):
        T.append(t)
    else:
        T[-1] = t


def au(s, t, k):
    """Vues (k=1) ou likes (k=2) d'une vidéo au moment t, entre deux relevés."""
    if t < s["d"]:
        return 0
    r = [(s["d"], 0, 0)] * (s["d"] > T[0]) + s["r"]  # sortie pendant les relevés : elle part de zéro
    av, ap = [x for x in r if x[0] <= t], [x for x in r if x[0] > t]
    if not av:
        return ap[0][k]  # ancienne vidéo relevée plus tard : elle ne bouge presque plus
    if not ap:
        return av[-1][k]
    a, b = av[-1], ap[0]
    return a[k] + (b[k] - a[k]) * (t - a[0]).total_seconds() / (b[0] - a[0]).total_seconds()


# à l'instant d'une sortie, la vidéo a zéro vue : ces points donnent à la courbe sa vraie forme de marches
P = [(t, None) for t in T[:-1]] + [(s["d"], s["id"]) for s in sorties if T[0] < s["d"]]
courbe = [[iso(t), round(sum(au(s, t, 1) for s in sorties)), round(sum(au(s, t, 2) for s in sorties)), i] for t, i in sorted(P, key=lambda x: x[0])]
courbe.append([iso(MAINTENANT), sum(s["vues"] for s in sorties), sum(s["likes"] for s in sorties), None])

# ---------- meilleures heures : vues au bout de 24 h, à recette égale ----------
def a24(s):
    h = [((t - s["d"]).total_seconds() / 3600, v) for t, v, _ in s["r"]]
    av, ap = [x for x in h if 0 < x[0] <= 24], [x for x in h if x[0] >= 24]
    if av and ap:
        a, b = av[-1], ap[0]
        return a[1] if a[0] == b[0] else a[1] + (b[1] - a[1]) * (math.log(24) - math.log(a[0])) / (math.log(b[0]) - math.log(a[0]))
    return ap[0][1] if ap else None


heures = {}
for s in sorties:
    v = a24(s)
    if v and s["duree"] <= 180 and (s["id"] or "").startswith("v"):
        heures.setdefault("matin" if s["d"].hour < 13 else "apresmidi" if s["d"].hour < 19 else "soir", []).append(round(v))

# ---------- calendrier : le robot + ce qui passe encore par Metricool ----------
cal, ig = [], etat.get("connexions", {}).get("instagram", "")
for v in prog:
    en = "youtube_en" in v["reseaux"]
    e = etat.get(v["id"], {}).get("youtube_en" if en else "youtube", {})
    passe = datetime.fromisoformat(v["quand"]).replace(tzinfo=PARIS) < MAINTENANT
    R = [["YouTube", "sortie" if passe else "programmee" if e.get("statut") else "prete", "robot"]]
    if v["quand"] in hors["reels"] and not en:
        R += [["Instagram", "sortie" if passe else "programmee", "Metricool"], ["TikTok", "sortie" if passe else "programmee", "Metricool"]]
    if "instagram" in v["reseaux"]:
        R.append(["Instagram", "probleme" if ig.startswith("refusé") else "prete", "robot"])
    film = v["video"].startswith("long/")
    cal.append({"id": v["id"], "quand": v["quand"], "ch": "en" if en else "fr", "genre": "film" if film else "short", "titre": propre(v["titre"]), "texte": v["texte"].split("\n\n#")[0][:700], "reseaux": R, "video": e.get("video"), "duree": fiches.get(v["id"], {}).get("duree") or fiches.get(v["id"].removesuffix("_en"), {}).get("duree") if not film else None})
    mini(v["id"], v["miniature"])
for f in hors["films"]:
    cal.append({"id": f["id"], "quand": f["quand"], "ch": "fr", "genre": "film", "titre": f["titre"], "texte": f["texte"], "reseaux": [["YouTube", "programmee", "Metricool"]], "video": None, "duree": None})
    mini(f["id"], f["miniature"])
cal.sort(key=lambda c: c["quand"])
for s in sorties[:6]:
    if not (ICI / "mini" / f"{s['id']}.webp").exists() and s["id"]:
        mini(s["id"], f"{VIEILLES[s['id']]}.jpg" if s["id"] in VIEILLES else f"ville/miniatures/{s['id']}.jpg")

D = {"maintenant": iso(MAINTENANT), "courbe": courbe, "abonnes": hors["abonnes"], "heures": heures,
     "sorties": [{k: s[k] for k in ("id", "video", "titre", "quand", "vues", "likes", "comm", "duree")} for s in sorties], "calendrier": cal}
(ICI / "donnees.js").write_text("const D = " + json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + ";\n")
print(D["maintenant"], "| vues", courbe[-1], "| relevés", len(courbe), "| calendrier", len(cal), "| heures", heures)
print([(s["id"], s["vues"], s["titre"][:30]) for s in sorties[:6]])
