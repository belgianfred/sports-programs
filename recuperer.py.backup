#!/usr/bin/env python3
"""Lit les calendriers officiels Proximus (Pickx) et Telenet (Play Sports),
plus les matchs turcs annoncés par Spor Ekranı pour Digiturk. Garde le football, relie chaque match à ses numéros de chaîne en Flandre
et écrit programme.js, que index.html affiche.

Aucune dépendance : Python 3.9 ou plus récent suffit.
"""
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

URL_PROXIMUS = "https://sports.pickx.be/nl/"
URL_TELENET = ("https://www2.telenet.be/residential/nl/producten/telenet-tv/"
               "play-sports/sportkalender.html")
URL_DIGITURK = "https://www.sporekrani.com/home/league/"
LIGUES_DIGITURK = {
    "trendyol-super-lig": "Trendyol Süper Lig",
    "trendyol-1.-lig": "Trendyol 1. Lig",
    "ziraat-turkiye-kupasi-ztk": "Ziraat Türkiye Kupası",
}
SORTIE = Path(__file__).resolve().parent / "programme.js"
PREFIXE = "window.PROGRAMME = "
BRUXELLES = ZoneInfo("Europe/Brussels")
ISTANBUL = ZoneInfo("Europe/Istanbul")

# ---------------------------------------------------------------- Chaînes
# Proximus, Flandre : nom officiel -> (numéro NL, numéro FR)
CHAINES_PROXIMUS = {f"Pickx+ Sports {i}": (100 + i, 350 + i) for i in range(1, 11)}
CHAINES_PROXIMUS.update({
    "DAZN Pro League 1": (111, 361),
    "DAZN Pro League 2": (112, 362),
    "DAZN 1": (121, 371),
    "DAZN 2": (122, 372),
})
# Telenet, bouquet Play Sports uniquement (pas de DAZN).
CHAINES_TELENET = {
    "Play Sports 1": 200,
    "Play Sports 2": 201,
    "Play Sports 3": 202,
    "Play Sports 4": 203,
    "Play Sports 5": 204,
    "Play Sports Golf": 205,
    "Play Sports 6": 206,
    "Play Sports 7": 207,
}
# Digiturk Play (Europe) : nom affiché en Turquie -> nom dans l'application.
# Pas de numéros pour l'instant.
CHAINES_DIGITURK = {
    "bein sports 1": "beIN SPORTS INT",
    "bein sports 2": "beIN SPORTS 2",
    "bein sports 90+1": "beIN SPORTS 90+1",
    "bein sports max 1": "beIN SPORTS MAX 1",
    "bein sports max 2": "beIN SPORTS MAX 2",
    "a spor": "A Spor",
    "trt spor": "TRT Spor",
    "trt spor yildiz": "TRT Spor Yıldız",
    "ht spor": "HT Spor",
    "fb tv": "FB TV",
    "atv": "ATV",
    "a haber": "A Haber",
    "trt 1": "TRT 1",
}
# beIN SPORTS 3, 4 et 5 n'existent pas dans Digiturk Play : la chaîne exacte est inconnue.
BEIN_INCONNUE = "beIN SPORTS INT / 2 / MAX 1 / MAX 2"

MOIS = {m: i for i, m in enumerate(
    "januari februari maart april mei juni juli augustus september "
    "oktober november december".split(), 1)}


# ----------------------------------------------------------------- Outils
def telecharger(url):
    requete = urllib.request.Request(url, headers={
        "User-Agent": "programme-foot/1.0 (lecture quotidienne du calendrier)",
        "Accept-Language": "nl-BE,nl;q=0.9",
    })
    with urllib.request.urlopen(requete, timeout=40) as reponse:
        return reponse.read().decode("utf-8", "replace")


def propre(texte):
    return re.sub(r"\s+", " ", texte.replace("\u00a0", " ")).strip()


def deviner_annee(jour, mois, aujourdhui):
    """Les sites n'indiquent pas l'année : on prend la date la plus proche."""
    options = []
    for annee in (aujourdhui.year - 1, aujourdhui.year, aujourdhui.year + 1):
        try:
            options.append(date(annee, mois, jour))
        except ValueError:
            pass
    return min(options, key=lambda d: abs((d - aujourdhui).days))


def separer_equipes(texte):
    morceaux = re.split(r"\s+[-–]\s*|\s*[-–]\s+", texte, maxsplit=1)
    return morceaux if len(morceaux) == 2 and all(morceaux) else None


# --------------------------------------------------------------- Proximus
class LecteurProximus(HTMLParser):
    """<h2>Zaterdag 26 december</h2> puis des <li> : sport, match, chaîne."""

    def __init__(self):
        super().__init__()
        self.titre = None
        self.ligne = None
        self.jour = ""
        self.lignes = []

    def handle_starttag(self, tag, attrs):
        if tag == "h2":
            self.titre = []
        elif tag == "li":
            self.ligne = []

    def handle_endtag(self, tag):
        if tag == "h2" and self.titre is not None:
            self.jour = propre("".join(self.titre))
            self.titre = None
        elif tag == "li" and self.ligne is not None:
            if len(self.ligne) >= 3:
                self.lignes.append((self.jour, self.ligne))
            self.ligne = None

    def handle_data(self, data):
        if self.titre is not None:
            self.titre.append(data)
        elif self.ligne is not None and propre(data):
            self.ligne.append(propre(data))


def noms_proximus(texte):
    """'DAZN Pro League 1/2' -> les deux chaînes possibles."""
    m = re.match(r"(Pickx\+ Sports|DAZN Pro League|DAZN)\s*([\d/ ]*)$", propre(texte), re.I)
    if not m:
        return []
    famille = {"pickx+ sports": "Pickx+ Sports", "dazn pro league": "DAZN Pro League",
               "dazn": "DAZN"}[m.group(1).lower()]
    numeros = re.findall(r"\d+", m.group(2))
    if numeros:
        noms = [f"{famille} {n}" for n in numeros]
    else:  # chaîne sans numéro : toutes celles de la famille
        noms = [n for n in CHAINES_PROXIMUS if re.fullmatch(re.escape(famille) + r" \d+", n)]
    return [n for n in noms if n in CHAINES_PROXIMUS]


def lire_proximus(html, aujourdhui):
    lecteur = LecteurProximus()
    lecteur.feed(html)
    matchs, ignores = [], []
    for titre, morceaux in lecteur.lignes:
        d = re.search(r"(\d{1,2})\s+([a-z]+)", titre.lower())
        if not d or d.group(2) not in MOIS or morceaux[0].lower() != "voetbal":
            continue
        intitule = " ".join(morceaux[1:-1])
        if "podcast" in intitule.lower():
            continue
        chaines = noms_proximus(morceaux[-1])
        if not chaines:
            ignores.append(f"Proximus : chaîne inconnue « {morceaux[-1]} » ({intitule})")
            continue
        competition, sep, reste = intitule.partition(": ")
        if not sep:
            competition, reste = re.sub(r"\s+Multi Live$", "", intitule), intitule
        matchs.append({
            "date": deviner_annee(int(d.group(1)), MOIS[d.group(2)], aujourdhui).isoformat(),
            "heure": None,
            "competition": competition,
            "equipes": separer_equipes(reste),
            "intitule": reste,
            "chaines": chaines,
        })
    if not matchs:
        raise ValueError("aucun match de football trouvé : la page a peut-être changé")
    return matchs, ignores


# ---------------------------------------------------------------- Telenet
class LecteurTelenet(HTMLParser):
    """Transforme la page en lignes : ('h2'|'p'|'autre', texte)."""
    BLOCS = {"div", "section", "table", "tr", "td", "th", "ul", "li",
             "h1", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__()
        self.lignes = []
        self.tampon = []
        self.mode = "autre"
        self.muet = 0

    def vider(self):
        texte = propre("".join(self.tampon))
        if texte:
            self.lignes.append((self.mode, texte))
        self.tampon = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.muet += 1
        elif tag == "br":
            self.vider()
        elif tag in ("h2", "p"):
            self.vider()
            self.mode = tag
        elif tag in self.BLOCS:
            self.vider()

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.muet = max(0, self.muet - 1)
        elif tag in ("h2", "p"):
            self.vider()
            self.mode = "autre"
        elif tag in self.BLOCS:
            self.vider()

    def handle_data(self, data):
        if not self.muet:
            self.tampon.append(data)


LIGNE_TELENET = re.compile(
    r"^(\d{1,2})/(\d{1,2})\s+(.+?)\s+(\d{1,2})\s*[uUhH:]\s*(\d{2})\s*\|\s*(.+)$")


def lire_telenet(html, aujourdhui):
    lecteur = LecteurTelenet()
    lecteur.feed(html)
    lecteur.vider()
    matchs, dans_foot, competition = [], False, "Voetbal"
    for mode, texte in lecteur.lignes:
        if mode == "h2":
            dans_foot = texte.lower() == "voetbal"
            continue
        if not dans_foot:
            continue
        m = LIGNE_TELENET.match(texte)
        if m:
            jour, mois, intitule, h, mn, chaine = m.groups()
            matchs.append({
                "date": deviner_annee(int(jour), int(mois), aujourdhui).isoformat(),
                "heure": f"{int(h):02d}:{mn}",
                "competition": competition,
                "equipes": separer_equipes(intitule),
                "intitule": intitule,
                "chaines": [propre(c) for c in re.split(r"\s*(?:,|&|\+| en )\s*", chaine) if propre(c)],
            })
        elif mode == "autre":  # titre de compétition ; « Speeldag 16 » est dans un <p>
            competition = texte
    if not matchs:
        raise ValueError("aucun match de football trouvé : la page a peut-être changé")
    return matchs, []


# --------------------------------------------------------------- Digiturk
class LecteurDigiturk(HTMLParser):
    """Chaque match est un lien /home/match/ID/AAAA/MM/JJ/... qui contient
    l'heure, les équipes et les logos des chaînes (nom dans alt)."""

    def __init__(self):
        super().__init__()
        self.liens = []
        self.courant = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            m = re.search(r"/home/match/\d+/(\d{4})/(\d{2})/(\d{2})/", attrs.get("href") or "")
            self.courant = {"date": tuple(map(int, m.groups())), "textes": [], "logos": []} if m else None
        elif tag == "img" and self.courant and propre(attrs.get("alt") or ""):
            self.courant["logos"].append(propre(attrs["alt"]))

    def handle_endtag(self, tag):
        if tag == "a" and self.courant:
            self.liens.append(self.courant)
            self.courant = None

    def handle_data(self, data):
        if self.courant and propre(data):
            self.courant["textes"].append(propre(data))


def chaine_digiturk(nom):
    nom = propre(nom).lower().replace("ı", "i").replace("i̇", "i")
    if re.fullmatch(r"bein sports [345]", nom):
        return BEIN_INCONNUE
    return CHAINES_DIGITURK.get(nom)


def lire_digiturk(pages, aujourdhui):
    """pages = {nom de la compétition: html}"""
    matchs, notes, liens = [], [], 0
    for competition, html in pages.items():
        lecteur = LecteurDigiturk()
        lecteur.feed(html)
        for lien in lecteur.liens:
            heure = next((t for t in lien["textes"] if re.fullmatch(r"\d{1,2}[:.]\d{2}", t)), None)
            equipes = next((e for t in lien["textes"] if (e := separer_equipes(t))), None)
            if not heure or not equipes:
                continue
            liens += 1
            chaines = list(dict.fromkeys(c for c in map(chaine_digiturk, lien["logos"]) if c))
            if not chaines:
                notes.append(f"Digiturk : {' - '.join(equipes)} sur {', '.join(lien['logos'][1:])} "
                             "(chaîne absente de Digiturk Play), pas affiché")
                continue
            h, mn = map(int, re.split("[:.]", heure))
            quand = datetime(*lien["date"], h, mn, tzinfo=ISTANBUL).astimezone(BRUXELLES)
            matchs.append({
                "date": quand.date().isoformat(), "heure": quand.strftime("%H:%M"),
                "competition": competition, "equipes": equipes,
                "intitule": " - ".join(equipes), "chaines": chaines,
            })
    if not liens:
        raise ValueError("aucun match turc trouvé : la page a peut-être changé")
    return matchs, notes


# ------------------------------------------------- Reconnaître un même match
ALIAS = [
    (r"\b(club brugge|fc bruges|club bruges)\b", "clubbrugge"),
    (r"\b(cercle brugge|cercle bruges)\b", "cerclebrugge"),
    (r"\b(paris sg|psg|paris saint germain)\b", "parissg"),
    (r"\b(sint truiden|saint trond)\b", "stvv"),
    (r"\b(oud heverlee|ohl)\b", "oh"),
    (r"\bman\b", "manchester"), (r"\bnot\b", "nottingham"),
    (r"\bbarcelone\b", "barcelona"), (r"\bnaples\b", "napoli"),
    (r"\bmilaan\b", "milan"), (r"\brome\b", "roma"),
    (r"\bbayern munchen\b", "bayern"), (r"\bpraha\b", "praag"),
    (r"\bshakhtar donetsk\b", "shakhtar"), (r"\bsjachtar( donetsk)?\b", "shakhtar"),
    (r"\bmonchengladbach|m gladbach\b", "gladbach"),
]
VIDES = set("fc kv krc rsc rsca kaa kvc sk sv raal r royal ac as ssc us cf rcd rc ca acf fk "
            "vfb losc afc ud de sg".split())


def cle(equipe):
    t = equipe.replace("ø", "o").replace("Ø", "O").replace("ß", "ss")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = propre(re.sub(r"[^a-z0-9]+", " ", t))
    for motif, remplacement in ALIAS:
        t = re.sub(motif, remplacement, t)
    mots = set(t.split())
    return (mots - VIDES) or mots


def meme_equipe(a, b):
    a, b = cle(a), cle(b)
    speciaux = {"u19", "u21", "u23", "women", "vrouwen", "ladies", "dames", "futures", "jong"}
    return (a & speciaux) == (b & speciaux) and (a <= b or b <= a)


def meme_match(a, b):
    return bool(a["date"] == b["date"] and a["equipes"] and b["equipes"]
                and meme_equipe(a["equipes"][0], b["equipes"][0])
                and meme_equipe(a["equipes"][1], b["equipes"][1]))


# ---------------------------------------------------------------- Fusion
def fusionner(proximus, telenet, digiturk=()):
    resultat, notes = [], []
    for p in proximus:
        resultat.append({
            "date": p["date"], "heure": None, "competition": p["competition"],
            "equipes": p["equipes"], "intitule": p["intitule"],
            "proximus": [{"nom": n, "nl": CHAINES_PROXIMUS[n][0], "fr": CHAINES_PROXIMUS[n][1]}
                         for n in p["chaines"]],
            "telenet": [],
        })
    for t in telenet:
        chaines = [{"nom": n, "numero": CHAINES_TELENET[n]}
                   for n in t["chaines"] if n in CHAINES_TELENET]
        existant = next((r for r in resultat if meme_match(r, t)), None)
        if existant:
            existant["heure"] = t["heure"]  # Proximus ne publie pas les heures
            existant["telenet"] = chaines
        elif chaines:
            resultat.append({
                "date": t["date"], "heure": t["heure"], "competition": t["competition"],
                "equipes": t["equipes"], "intitule": t["intitule"],
                "proximus": [], "telenet": chaines,
            })
        else:
            notes.append(f"Telenet : {t['date']} {t['intitule']} sur {', '.join(t['chaines'])} "
                         "(hors chaînes 200-207), pas affiché")
    for d in digiturk:
        resultat.append({
            "date": d["date"], "heure": d["heure"], "competition": d["competition"],
            "equipes": d["equipes"], "intitule": d["intitule"],
            "proximus": [], "telenet": [], "digiturk": d["chaines"],
        })
    resultat.sort(key=lambda r: (r["date"], r["heure"] or "99:99"))
    return resultat, notes


def ancien_programme():
    try:
        texte = SORTIE.read_text(encoding="utf-8").strip()
        return json.loads(texte[len(PREFIXE):].rstrip(";"))
    except (OSError, ValueError):
        return {}


def construire(sources, maintenant, ancien):
    """sources = {nom: fonction qui renvoie (matchs, notes)}"""
    aujourdhui = maintenant.date()
    brut, etat, erreurs, notes = {}, {}, [], []
    for nom, fonction in sources.items():
        try:
            brut[nom], n = fonction(aujourdhui)
            etat[nom] = {"ok": True, "lu_le": maintenant.isoformat(timespec="minutes")}
            notes += n
        except Exception as e:  # une source en panne ne doit pas vider la page
            erreurs.append(f"{nom} : {e}")
            brut[nom] = ancien.get("brut", {}).get(nom, [])
            etat[nom] = {"ok": False, "lu_le": ancien.get("sources", {}).get(nom, {}).get("lu_le")}
    for nom in brut:
        brut[nom] = [m for m in brut[nom] if m["date"] >= aujourdhui.isoformat()]
    # Telenet ne publie que la semaine en cours : dernier jour couvert = dimanche.
    lu = etat["telenet"]["lu_le"]
    base = date.fromisoformat(lu[:10]) if lu else aujourdhui - timedelta(days=1)
    dernier = max([m["date"] for m in brut["telenet"]] + [base.isoformat()])
    dernier = date.fromisoformat(dernier)
    if lu:
        dernier += timedelta(days=6 - dernier.weekday())
    etat["telenet"]["jusqu_au"] = dernier.isoformat()
    matchs, n = fusionner(brut["proximus"], brut["telenet"], brut.get("digiturk", []))
    chaines = {
        "proximus": [{"nom": nom, "nl": nl, "fr": fr} for nom, (nl, fr) in CHAINES_PROXIMUS.items()],
        "telenet": [{"nom": nom, "numero": numero} for nom, numero in CHAINES_TELENET.items()],
        "digiturk": list(CHAINES_DIGITURK.values()),
    }
    return {"sources": etat, "chaines": chaines, "matchs": matchs, "brut": brut}, erreurs, notes + n


def ecrire(programme):
    SORTIE.write_text(PREFIXE + json.dumps(programme, ensure_ascii=False, indent=1) + ";\n",
                      encoding="utf-8")


def main():
    programme, erreurs, notes = construire({
        "proximus": lambda j: lire_proximus(telecharger(URL_PROXIMUS), j),
        "telenet": lambda j: lire_telenet(telecharger(URL_TELENET), j),
        "digiturk": lambda j: lire_digiturk(
            {nom: telecharger(URL_DIGITURK + page) for page, nom in LIGUES_DIGITURK.items()}, j),
    }, datetime.now(BRUXELLES), ancien_programme())
    ecrire(programme)
    print(f"{len(programme['matchs'])} matchs écrits dans {SORTIE.name}")
    for n in notes:
        print("Note :", n)
    for e in erreurs:
        print("ERREUR", e, file=sys.stderr)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
