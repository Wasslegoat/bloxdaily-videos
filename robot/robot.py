"""Robot BloxDaily : programme les vidéos sur YouTube et publie les Reels sur Instagram, sans application tierce.

programme.json = ce qui doit sortir ; etat.json = ce qui est fait ; journal.md = la même chose, à lire.
cerveau.py = la suite : mesures, leçons, veille, premier commentaire, playlists, secours des films.
Les clés viennent des secrets du dépôt GitHub. Elles ne sont jamais affichées ni enregistrées.
"""
import json, os, re, subprocess, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ICI = Path(__file__).resolve().parent
PARIS = ZoneInfo("Europe/Paris")
OAUTH = os.environ.get("ROBOT_OAUTH", "https://oauth2.googleapis.com/token")
YT = os.environ.get("ROBOT_YT", "https://www.googleapis.com")
IG = os.environ.get("ROBOT_IG", "https://graph.instagram.com")  # ancien branchement, encore valable
IG_NEUF = os.environ.get("ROBOT_IG_NEUF", "https://graph.facebook.com/v27.0")  # « Unified login », le seul ouvert aux nouvelles applications
FICHIERS = os.environ.get("ROBOT_FICHIERS", "https://raw.githubusercontent.com/Wasslegoat/bloxdaily-videos/main")
FICHIERS2 = os.environ.get("ROBOT_FICHIERS2", "https://raw.githubusercontent.com/Wasslegoat/bloxdaily-videos-2/main")  # deuxième espace : chemins « espace2/… »
PAUSE = float(os.environ.get("ROBOT_PAUSE", "15"))
CHAINE, COMPTE = "UCJJcIKvYoEs05HFdgs5bVxQ", "bloxdaily_official"  # garde-fou : jamais sur un autre compte
CHAINE_EN, NOM_EN = os.environ.get("ROBOT_CHAINE_EN", ""), "bloxdailystories"  # chaîne anglaise : trouvée par son nom si son identifiant n'est pas rempli
AVANCE_YT, PAR_PASSAGE, PAR_JOUR = timedelta(days=14), 12, 6  # 6 envois d'avance par jour : YouTube bloque vers 10, et le film du mercredi doit toujours passer
ATTENTE_IG, RETARD_MAX = timedelta(minutes=80), timedelta(hours=6)

prog = json.loads((ICI / "programme.json").read_text())
etat = json.loads((ICI / "etat.json").read_text()) if (ICI / "etat.json").exists() else {}
erreurs = []


class Refus(Exception):
    pass


def maintenant():
    return datetime.now(timezone.utc)


def heure(v, reseau=""):
    """Heure prévue ; sur YouTube, une vidéo manquée garde à la place son heure de rattrapage."""
    return datetime.fromisoformat(etat.get(v["id"], {}).get(reseau, {}).get("rattrapage") or v["quand"]).replace(tzinfo=PARIS)


def appel(url, donnees=None, entetes=None, methode=None, delai=120):
    """Renvoie (en-têtes, réponse). En cas d'erreur, ne garde que le message du service, jamais l'adresse appelée."""
    r = urllib.request.Request(url, data=donnees, headers=entetes or {}, method=methode)
    try:
        with urllib.request.urlopen(r, timeout=delai) as rep:
            corps = rep.read()
            return rep.headers, json.loads(corps) if corps.strip().startswith((b"{", b"[")) else {}
    except urllib.error.HTTPError as e:
        corps = e.read().decode("utf-8", "replace")
        try:
            m = json.loads(corps).get("error")
            m = (m.get("error_user_msg") or m.get("message")) + (f" [code {m['code']}{'/' + str(m['error_subcode']) if m.get('error_subcode') else ''}]" if "blocked" in str(m.get("message")) and m.get("code") != e.code else "") if isinstance(m, dict) else f"{m} {json.loads(corps).get('error_description', '')}"
        except ValueError:
            m = corps[:200]
        raise Refus(f"{e.code} : {m}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise Refus(f"connexion impossible ({type(e).__name__})") from None


def simple(t):
    """Texte réduit à ses lettres et chiffres, pour reconnaître une vidéo déjà en ligne."""
    t = unicodedata.normalize("NFKD", re.sub(r"#\w+", "", t or "").lower())
    return re.sub(r"[^a-z0-9]", "", t)


def note(v, reseau, **infos):
    etat.setdefault(v["id"], {})[reseau] = {**etat.get(v["id"], {}).get(reseau, {}), **infos, "le": datetime.now(PARIS).strftime("%d/%m/%Y %H:%M")}
    print(f"{v['id']} {reseau} : {infos.get('statut') or infos}", flush=True)
    sauve()


def sauve(message="Robot : mise à jour du journal"):
    (ICI / "etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n")
    lignes = ["# Journal du robot", "", f"Dernier changement : {datetime.now(PARIS):%d/%m/%Y à %H:%M} (heure de Paris)", ""]
    R = [("YouTube", "youtube"), ("Instagram", "instagram")]
    if any("youtube_en" in v["reseaux"] for v in prog) or "trouvée" in etat.get("connexions", {}).get("youtube_en", ""):
        R.append(("YouTube anglais", "youtube_en"))
    for nom, cle in R:
        lignes.append(f"- {nom} : {etat.get('connexions', {}).get(cle, 'pas encore branché')}")
    avance = [v for v in prog if heure(v) > maintenant()]
    lignes.append(f"- Vidéos d'avance : {len(avance)}" + (f", jusqu'au {max(map(heure, avance)):%d/%m}" if avance else ""))
    lignes += ["", "À lire aussi : [ce que le robot a appris](lecons.md) et [ce qui marche chez les autres](veille.md)."]
    lignes += ["", "| Date | Vidéo | " + " | ".join(n for n, _ in R) + " |", "|---|---|" + "---|" * len(R)]
    for v in sorted(prog, key=heure):
        c = []
        for _, r in R:
            e = etat.get(v["id"], {}).get(r, {})
            attend = f"rattrapage le {heure(v, r):%d/%m à %H:%M}" if e.get("rattrapage") else "à venir"
            c.append("non prévu" if r not in v["reseaux"] else (f"[{e['statut']}]({e['lien']})" if e.get("lien") else e.get("statut", attend)))
        lignes.append(f"| {heure(v):%d/%m %H:%M} | {v['titre'].replace('|', '/')} | {' | '.join(c)} |")
    (ICI / "journal.md").write_text("\n".join(lignes) + "\n")
    if os.environ.get("ROBOT_GIT") != "1":
        return
    g = lambda *a: subprocess.run(["git", "-C", str(ICI.parent), *a], capture_output=True, text=True)
    g("add", "robot")
    if g("diff", "--cached", "--quiet").returncode == 0:
        return
    g("-c", "user.name=robot-bloxdaily", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-qm", message)
    for i in range(5):
        if g("push", "-q", "origin", "HEAD:main").returncode == 0:
            return
        g("pull", "-q", "--rebase", "origin", "main")
        time.sleep(2 * i)
    erreurs.append("le journal n'a pas pu être enregistré")


def connexion(reseau, texte):
    if etat.get("connexions", {}).get(reseau) != texte:
        etat.setdefault("connexions", {})[reseau] = texte
        sauve()
    print(f"{reseau} : {texte}", flush=True)


# ---------- YouTube ----------
LIMITE = r"exceeded the number of videos|uploaded too many|quota|^429"  # « trop pour aujourd'hui » : on réessaie plus tard
TELEPHONE = "miniatures refusées tant que la chaîne n'est pas vérifiée par téléphone (https://www.youtube.com/verify), elles seront mises toutes seules ensuite"
FORMES = {"YT_CLIENT_ID": (r"\d{6,}-[a-z0-9]{20,}\.apps\.googleusercontent\.com", "l'ID client, qui finit par .apps.googleusercontent.com"),
          "YT_CLIENT_SECRET": (r"GOCSPX-[\w-]{20,}", "le code secret, qui commence par GOCSPX-"),
          "YT_REFRESH_TOKEN": (r"1//[\w-]{30,}", "le Refresh token, qui commence par 1//")}


def range_cles(cles):
    """Remet les clés d'aplomb (espaces, guillemets, texte autour, cases échangées, fin oubliée). Renvoie les clés et ce qui cloche, sans jamais citer une valeur."""
    brut, propre, cloche = {k: re.sub(r"\s+", "", x) for k, x in cles.items()}, {}, []
    for k, x in brut.items():
        forme, nom = FORMES[k.removesuffix("_EN")]
        trouve = next((m.group(0) for y in [x] + [y for c, y in brut.items() if c != k] if (m := re.search(forme, y))), None)
        if not trouve and k == "YT_CLIENT_ID" and (m := re.search(r"\d{6,}-[a-z0-9]{32}(?![a-z0-9])", x)):
            trouve = m.group(0) + ".apps.googleusercontent.com"
        propre[k] = trouve or x
        if not trouve:
            debuts = {"YT_CLIENT_ID": r"^\d{6,}-", "YT_CLIENT_SECRET": "^GOCSPX-", "YT_REFRESH_TOKEN": "^1//"}
            vu = next((("la bonne valeur, mais coupée" if c == k.removesuffix("_EN") else FORMES[c][1].split(",")[0]) for c, d in debuts.items() if re.search(d, x)), "")
            vu = vu or ("une adresse e-mail" if "@" in x else "l'Access token" if x.startswith("ya29.") else "le code d'autorisation" if x.startswith("4/") else "juste un numéro" if x.isdigit() else "le nom du secret" if x.startswith("YT_") else "")
            cloche.append(f"{k} n'a pas la bonne forme : il faut {nom}" + (f" (là, on dirait {vu})" if vu else ""))
    return propre, cloche


class YouTube:
    def __init__(self, reseau="youtube", jeton="YT_REFRESH_TOKEN", chaine=CHAINE, langue="fr"):
        self.reseau, self.chaine, self.langue = reseau, chaine, langue
        cles = {k: os.environ.get(k, "").strip() for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", jeton)}
        manque = [k for k, x in cles.items() if not x]
        self.pret = self.plein = False
        if manque and reseau != "youtube":
            return  # la chaîne anglaise est facultative : rien à signaler
        if manque:
            return connexion("youtube", "pas encore branché" + ("" if len(manque) == 3 else f" (il manque {', '.join(manque)})"))
        cles, cloche = range_cles(cles)
        try:
            _, r = appel(OAUTH, urllib.parse.urlencode({"client_id": cles["YT_CLIENT_ID"], "client_secret": cles["YT_CLIENT_SECRET"], "refresh_token": cles[jeton], "grant_type": "refresh_token"}).encode())
            self.auth = {"Authorization": "Bearer " + r["access_token"]}
            c = self.lit("channels", part="snippet,status", mine="true").get("items", [])
            if c and not chaine:  # chaîne anglaise : reconnue à son nom exact, jamais la chaîne française
                if c[0]["id"] == CHAINE:
                    raise Refus("cette clé ouvre la chaîne française : refaire la connexion en choisissant BloxDaily Stories")
                if re.sub(r"[^a-z]", "", c[0]["snippet"]["title"].lower()) != NOM_EN:
                    return connexion(reseau, f"chaîne trouvée : {c[0]['snippet']['title']} ({c[0]['id']}), à confirmer avant d'y publier")
                self.chaine = chaine = c[0]["id"]
            if not c or c[0]["id"] != chaine:
                raise Refus("ce n'est pas la chaîne BloxDaily, rien n'est publié")
            self.titres = {simple(i["snippet"]["title"]): i["snippet"]["resourceId"]["videoId"] for i in self.lit("playlistItems", part="snippet", playlistId="UU" + chaine[2:], maxResults="50").get("items", [])}
            self.pret = True
            connexion(reseau, f"branché sur la chaîne {c[0]['snippet']['title']}")
            tel = c[0].get("status", {}).get("longUploadsStatus")  # « allowed » = numéro de téléphone vérifié sur cette chaîne
            if tel:
                connexion(f"{reseau}_telephone", "numéro vérifié" if tel == "allowed" else f"numéro pas encore vérifié sur cette chaîne ({tel})")
        except Refus as e:
            if "quota" in str(e):  # trop d'appels aujourd'hui : rien n'est cassé, ça repart le lendemain vers 9 h
                return print(f"{reseau} : limite de Google atteinte pour aujourd'hui, la suite attend", flush=True)
            if "unauthorized_client" in str(e):
                cloche.append("ce Refresh token n'a pas été créé avec cette clé : dans l'outil de Google, remplir d'abord la roue dentée (ID client et code secret), puis refaire Authorize et Exchange")
            erreurs.append(f"{reseau} : {e}")
            connexion(reseau, f"refusé ({e})" + "".join(f" ; {x}" for x in cloche))

    def lit(self, quoi, **p):
        return appel(f"{YT}/youtube/v3/{quoi}?{urllib.parse.urlencode(p)}", entetes=self.auth)[1]

    def rattrape(self):
        """Une vidéo manquée (clé posée trop tard, panne) n'est pas perdue : elle prend la prochaine place libre, une de plus par jour."""
        h, mn = (23, 30) if self.langue == "en" else (15, 0)
        pris = {heure(v, self.reseau).date() for v in prog if etat.get(v["id"], {}).get(self.reseau, {}).get("rattrapage")}
        jour = datetime.now(PARIS).replace(hour=h, minute=mn, second=0, microsecond=0)
        for v in sorted(prog, key=heure):
            if self.reseau not in v["reseaux"] or etat.get(v["id"], {}).get(self.reseau, {}).get("statut") or simple(v["titre"]) in self.titres or heure(v, self.reseau) - maintenant() >= -RETARD_MAX:
                continue
            while jour - maintenant() < timedelta(minutes=30) or jour.date() in pris:
                jour += timedelta(days=1)
            pris.add(jour.date())
            note(v, self.reseau, rattrapage=f"{jour:%Y-%m-%dT%H:%M}")

    def passe(self, horizon, maxi):
        if not self.pret or self.plein:
            return
        self.rattrape()
        for v in sorted(prog, key=lambda v: heure(v, self.reseau)):
            reste = heure(v, self.reseau) - maintenant()
            if self.reseau not in v["reseaux"] or etat.get(v["id"], {}).get(self.reseau, {}).get("statut") or reste > horizon or maxi <= 0:
                continue
            if reste > timedelta(hours=12) and sum(e.get(self.reseau, {}).get("envoye") == f"{datetime.now(PARIS):%d/%m/%Y}" for e in etat.values() if isinstance(e, dict) and isinstance(e.get(self.reseau), dict)) >= int(os.environ.get("ROBOT_PAR_JOUR", PAR_JOUR)):
                continue
            deja = self.titres.get(simple(v["titre"]))
            if deja:
                note(v, self.reseau, statut="déjà sur la chaîne", lien=f"https://youtu.be/{deja}", video=deja, miniature="non touchée")
            else:
                maxi -= 1
                try:
                    self.envoie(v, reste)
                except Refus as e:
                    if re.search(LIMITE, str(e)):  # limite d'envois par jour de YouTube : la suite partira plus tard, rien de cassé
                        print(f"{v['id']} {self.reseau} : limite d'envois du jour atteinte, la suite attend le prochain passage", flush=True)
                        if reste < timedelta(hours=6):
                            erreurs.append(f"{v['id']} {self.reseau} : limite d'envois atteinte alors que la vidéo sort bientôt")
                        self.plein = True
                        return
                    erreurs.append(f"{v['id']} {self.reseau} : {e}")
                    print(f"{v['id']} {self.reseau} : échec, nouvel essai au prochain passage ({e})", flush=True)

    def envoie(self, v, reste):
        video = appel_fichier(v["video"])
        if len(video) < 200_000 or video[4:8] != b"ftyp" or b"moov" not in video:
            raise Refus("le fichier vidéo est abîmé, rien n'est envoyé")
        statut = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "privacyStatus": "public"}
        prog_ = reste > timedelta(minutes=10)
        if prog_:
            statut |= {"privacyStatus": "private", "publishAt": heure(v, self.reseau).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        infos = {"snippet": {"title": v["titre"], "description": v["texte"], "tags": v["tags"], "categoryId": "24", "defaultLanguage": self.langue, "defaultAudioLanguage": self.langue}, "status": statut}
        L = {k: x for k, x in v.get("langues", {}).items() if k != self.langue and x.get("titre")}
        if L:  # le titre et le texte s'affichent dans la langue du spectateur
            infos["localizations"] = {self.langue: {"title": v["titre"], "description": v["texte"]}, **{k: {"title": x["titre"], "description": x["texte"]} for k, x in L.items()}}
        h, _ = appel(f"{YT}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status{',localizations' if L else ''}", json.dumps(infos).encode(),
                     {**self.auth, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(video))})
        _, r = appel(h["Location"], video, {**self.auth, "Content-Type": "video/mp4"}, "PUT", 900)
        self.titres[simple(v["titre"])] = r["id"]
        note(v, self.reseau, statut=f"programmé le {heure(v, self.reseau):%d/%m à %H:%M}" if prog_ else "publié", lien=f"https://youtu.be/{r['id']}", video=r["id"], miniature="à mettre", envoye=f"{datetime.now(PARIS):%d/%m/%Y}")

    def miniatures(self, duree):
        """YouTube n'accepte la miniature d'un Short qu'une fois la vidéo traitée."""
        fin, bloc = time.time() + duree, etat.setdefault("miniatures_bloquees", {})
        if bloc.get(self.reseau) and maintenant() - datetime.fromisoformat(bloc[self.reseau]) < timedelta(hours=2, minutes=50):
            return erreurs.append(f"{self.reseau} : {TELEPHONE}")
        while self.pret:
            reste = [v for v in prog if etat.get(v["id"], {}).get(self.reseau, {}).get("miniature") == "à mettre"]
            if not reste:
                return
            try:
                ids = ",".join(etat[v["id"]][self.reseau]["video"] for v in reste[:50])
                fini = {i["id"] for i in self.lit("videos", part="processingDetails", id=ids).get("items", []) if i.get("processingDetails", {}).get("processingStatus") == "succeeded"}
            except Refus as e:
                return None if re.search(LIMITE, str(e)) else erreurs.append(f"miniatures : {e}")
            for v in reste:
                vid = etat[v["id"]][self.reseau]["video"]
                if vid in fini:
                    if "sous_titres" not in etat[v["id"]][self.reseau] and self.sous_titres(v, vid) is False:
                        return print(f"{self.reseau} : limite de Google atteinte pour aujourd'hui, la suite attend", flush=True)
                    try:
                        appel(f"{YT}/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media", appel_fichier(v["miniature"]), {**self.auth, "Content-Type": "image/jpeg"}, "POST")
                        bloc.pop(self.reseau, None)
                        note(v, self.reseau, miniature="mise")
                    except Refus as e:
                        if re.search(LIMITE, str(e)):
                            return print(f"{v['id']} {self.reseau} : trop de miniatures aujourd'hui, nouvel essai au prochain passage", flush=True)
                        if "permissions to upload and set custom" in str(e):  # chaîne pas encore vérifiée par téléphone : tout attend, un essai toutes les 3 h
                            bloc[self.reseau] = maintenant().isoformat(timespec="minutes")
                            sauve()
                            return erreurs.append(f"{self.reseau} : {TELEPHONE}")
                        note(v, self.reseau, miniature="refusée")
                        erreurs.append(f"{v['id']} miniature : {e}")
            if time.time() > fin:
                return
            time.sleep(PAUSE)


    def sous_titres(self, v, vid):
        """Sous-titres exacts, dans chaque langue prête : YouTube traduit mieux à partir d'eux. Un refus n'est pas grave."""
        mis = []
        for code, chemin in [(self.langue, v.get("sous_titres"))] + [(k, x.get("sous_titres")) for k, x in v.get("langues", {}).items() if k != self.langue]:
            if not chemin:
                continue
            try:
                infos = json.dumps({"snippet": {"videoId": vid, "language": code, "name": {"fr": "Français", "en": "English"}.get(code, code)}}).encode()
                corps = b"--bd\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n" + infos + b"\r\n--bd\r\nContent-Type: application/octet-stream\r\n\r\n" + appel_fichier(chemin) + b"\r\n--bd--"
                appel(f"{YT}/upload/youtube/v3/captions?uploadType=multipart&part=snippet", corps, {**self.auth, "Content-Type": "multipart/related; boundary=bd"})
                mis.append(code)
            except Refus as e:
                print(f"{v['id']} sous-titres {code} : {e}", flush=True)
                if re.search(LIMITE, str(e)) and not mis:
                    return False
        if mis:
            note(v, self.reseau, sous_titres="mis" if mis == [self.langue] else "mis (" + ", ".join(mis) + ")")


def adresse(chemin):
    """Adresse en ligne d'un fichier : premier espace, ou deuxième s'il commence par « espace2/ »."""
    return f"{FICHIERS2}/{chemin[8:]}" if chemin.startswith("espace2/") else f"{FICHIERS}/{chemin}"


def appel_fichier(chemin):
    try:
        with urllib.request.urlopen(adresse(chemin), timeout=300) as r:
            return r.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise Refus(f"fichier {chemin} introuvable ({getattr(e, 'code', type(e).__name__)})") from None


# ---------- Instagram ----------
class Instagram:
    def __init__(self):
        brut = re.sub(r"[\s\"'«»]", "", os.environ.get("IG_TOKEN", ""))
        self.jeton, self.pret = re.sub(r"^.*access_token=", "", brut, flags=re.I).split("&")[0], False
        if not self.jeton:
            return connexion("instagram", "pas encore branché")
        self.hote = IG if self.jeton.startswith("IG") else IG_NEUF
        try:
            vu = "l'App secret" if re.fullmatch(r"[0-9a-f]{32}", self.jeton) else "juste un numéro" if self.jeton.isdigit() else "une adresse" if self.jeton.startswith("http") else ""
            if vu:
                raise Refus(f"IG_TOKEN n'a pas la bonne forme (là, on dirait {vu}) : il faut le long texte donné par « Generate token »")
            comptes = self.comptes()
            moi = next((c for c in comptes if c.get("username") == COMPTE), None)
            if not moi:
                raise Refus(f"ce token n'ouvre pas le compte {COMPTE}, rien n'est publié" + (f" (il ouvre {', '.join(str(c.get('username')) for c in comptes)})" if comptes else " : au moment de la connexion, il faut cocher ce compte"))
            self.id, self.pret = moi["id"], True
            connexion("instagram", f"branché sur le compte {moi['username']}")
        except Refus as e:
            erreurs.append(f"Instagram : {e}")
            connexion("instagram", f"refusé ({e})")

    def comptes(self):
        """Les comptes Instagram que ce token ouvre : [{id, username}]."""
        if self.hote == IG:
            moi = self.lit("me", fields="user_id,username")
            return [{"id": moi["user_id"], "username": moi.get("username")}]
        return self.lit("me/assigned_instagram_accounts", fields="id,username").get("data", [])

    def lit(self, quoi, **p):
        return appel(f"{self.hote}/{quoi}?{urllib.parse.urlencode({**p, 'access_token': self.jeton})}")[1]

    def ecrit(self, quoi, **p):
        return appel(f"{self.hote}/{quoi}", urllib.parse.urlencode({**p, "access_token": self.jeton}).encode())[1]

    def prepare(self, v):
        """Instagram va chercher la vidéo et la prépare. Rien n'est encore visible."""
        c = self.ecrit(f"{self.id}/media", media_type="REELS", video_url=adresse(v["video"]), cover_url=adresse(v["miniature"]),
                       caption=v["texte"], share_to_feed="true", is_ai_generated="true")["id"]
        for _ in range(60):
            s = self.lit(c, fields="status_code,status")
            if s.get("status_code") == "FINISHED":
                return c
            if s.get("status_code") in ("ERROR", "EXPIRED"):
                raise Refus(f"vidéo refusée par Instagram ({s.get('status')})")
            time.sleep(PAUSE)
        raise Refus("Instagram met trop de temps à préparer la vidéo")

    def essai(self):
        """Une seule fois après le branchement : prépare une vidéo sans la publier, pour voir si tout passe."""
        a_venir = [v for v in prog if "instagram" in v["reseaux"]]
        if self.pret and a_venir and "essai_instagram" not in etat.get("connexions", {}):
            try:
                self.prepare(a_venir[0])
                connexion("essai_instagram", "réussi")
            except Refus as e:
                erreurs.append(f"essai Instagram : {e}")
                connexion("essai_instagram", f"raté ({e})")

    def passe(self):
        if not self.pret:
            return
        for v in sorted(prog, key=heure):
            reste = heure(v) - maintenant()
            if "instagram" not in v["reseaux"] or etat.get(v["id"], {}).get("instagram", {}).get("statut") or reste > ATTENTE_IG:
                continue
            if reste < -RETARD_MAX:
                note(v, "instagram", statut="raté (trop tard, pas publié)")
                erreurs.append(f"{v['id']} : raté sur Instagram")
                continue
            try:
                for m in self.lit(f"{self.id}/media", fields="caption,permalink", limit="30").get("data", []):
                    if simple(m.get("caption"))[:60] == simple(v["texte"])[:60]:
                        note(v, "instagram", statut="déjà sur le compte", lien=m["permalink"])
                        break
                else:
                    c = self.prepare(v)
                    time.sleep(max(0, (heure(v) - maintenant()).total_seconds()))
                    m = self.ecrit(f"{self.id}/media_publish", creation_id=c)["id"]
                    note(v, "instagram", statut="publié")
                    note(v, "instagram", lien=self.lit(m, fields="permalink").get("permalink"))
            except Refus as e:
                erreurs.append(f"{v['id']} Instagram : {e}")
                print(f"{v['id']} instagram : {e}", flush=True)


if __name__ == "__main__":
    yt, en, ig = YouTube(), YouTube("youtube_en", "YT_REFRESH_TOKEN_EN", CHAINE_EN, "en"), Instagram()
    yt.passe(timedelta(hours=3), PAR_PASSAGE)  # le plus urgent d'abord
    en.passe(timedelta(hours=3), PAR_PASSAGE)
    ig.passe()
    ig.essai()
    yt.passe(AVANCE_YT, PAR_PASSAGE)
    en.passe(AVANCE_YT, PAR_PASSAGE)
    yt.miniatures(600)
    en.miniatures(600)
    try:
        import cerveau
        cerveau.Cerveau(sys.modules[__name__], yt, *[os.environ[k] for k in ("ROBOT_WWW", "ROBOT_ANALYSE") if k in os.environ], en=en).passe()
    except Exception as e:  # le cerveau ne doit jamais empêcher de publier
        print(f"cerveau : panne ({type(e).__name__} : {str(e)[:200]})", flush=True)
    if erreurs:
        jour, deja = f"{datetime.now(PARIS):%d/%m/%Y}", etat.get("alertes", {})
        neuves = [e for e in erreurs if deja.get(e) != jour]
        if neuves:
            etat["alertes"] = {e: jour for e in erreurs}
            sauve()
            sys.exit("À regarder :\n- " + "\n- ".join(erreurs))  # GitHub prévient alors le propriétaire par e-mail
        sys.exit(print("Déjà signalé aujourd'hui :\n- " + "\n- ".join(erreurs)))  # même souci : un seul e-mail par jour
    print("Tout est bon.")
