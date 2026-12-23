#!/usr/bin/env python3
"""Compare les numéros de chaîne de recuperer.py aux listes officielles :
  - Proximus : page tv.pickx.be/nl/channel-discovery (référence) et PDF Flandre
  - Telenet  : PDF "Zenderkaart voor Vlaanderen" le plus récent (TV-box)
Ne modifie jamais les numéros : écrit le résultat dans verification.js.
Dépendances : pypdf et playwright (installées par le workflow GitHub).
"""
import io
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

from recuperer import BRUXELLES, CHAINES_PROXIMUS, CHAINES_TELENET, telecharger

PAGE_PICKX = "https://tv.pickx.be/nl/channel-discovery"
PDF_PROXIMUS = "https://packaging.proximus.be/share/channels/tv-channels-flanders-nl.pdf"
PAGE_TELENET = ("https://www2.telenet.be/residential/nl/klantenservice/tv-en-entertainment/"
                "zenders/welke-zenders-biedt-telenet-aan.html")
SORTIE = Path(__file__).resolve().parent / "verification.js"


# ------------------------------------------------------- Lecture des sources
def texte_pdf(url):
    from pypdf import PdfReader
    requete = urllib.request.Request(url, headers={"User-Agent": "programme-foot/1.0"})
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(reponse.read())).pages)


def lire_page_pickx(url=PAGE_PICKX):
    """Ouvre la page, coche le filtre « Sports » et renvoie la liste affichée."""
    from playwright.sync_api import TimeoutError as Expire, sync_playwright
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        page = navigateur.new_page(locale="nl-BE", viewport={"width": 1280, "height": 1000})
        page.set_default_timeout(45000)
        page.goto(url)
        tuiles = page.get_by_role("button", name=re.compile("Kanaalnummer"))
        try:  # refuser les cookies recharge la page
            page.get_by_role("button", name="Alles afwijzen").click(timeout=15000)
            page.wait_for_timeout(3000)
        except Expire:
            pass
        tuiles.first.wait_for()
        # L'icône du filtre n'a pas de nom : c'est la première après le choix FR/NL.
        page.get_by_role("radiogroup").first.locator(
            "xpath=following::*[local-name()='svg'][1]").click()
        case = page.get_by_role("checkbox", name="Sports", exact=True)
        case.wait_for()
        if not case.is_checked():
            case.click()
        page.get_by_role("button", name=re.compile(r"^Toon \d+")).click()
        page.get_by_role("button", name=re.compile(r"^Pickx\+ Sports 2 N,")).first.wait_for()
        texte = page.locator("body").aria_snapshot()
        navigateur.close()
    return texte


def lien_pdf_telenet(html):
    """Dernier PDF TV-box pour la Flandre lié depuis la page d'aide Telenet."""
    mois = ["jan", "feb", "ma", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
    candidats = []
    for lien in re.findall(r"""["']([^"']+\.pdf)["']""", html):
        nom = lien.rsplit("/", 1)[-1]
        m = re.match(r"(?:Zendernummers|Zenderkaart)-TV-?box-([a-z]+)(\d{2})(.*)\.pdf$", nom, re.I)
        if not m or re.search(r"FR|BR", m.group(3), re.I):
            continue
        # « mei » avant « ma » (maart)
        rang = next((i for i in sorted(range(12), key=lambda i: -len(mois[i]))
                     if m.group(1).lower().startswith(mois[i])), None)
        if rang is not None:
            candidats.append((int(m.group(2)), rang, lien))
    if not candidats:
        raise ValueError("lien vers le PDF TV-box introuvable sur la page d'aide")
    return urljoin(PAGE_TELENET, max(candidats)[2])


# --------------------------------------------------- Texte -> {nom: numéros}
def numeros_page_pickx(texte):
    """'DAZN 1 N, Kanaalnummer 121' -> {('DAZN 1', 'N'): {121}}"""
    trouve = {}
    for nom, langue, numero in re.findall(
            r'"((?:Pickx\+ Sports|DAZN Pro League|DAZN) \d+) ([NF]), Kanaalnummer (\d+)', texte):
        trouve.setdefault((nom, langue), set()).add(int(numero))
    return trouve


def numeros_pdf(texte, familles):
    """'111 | ● HD DAZN Pro League 1' ou '101-110 Pickx+ Sports 1-10' -> {nom: {numéros}}"""
    texte = re.sub(r"\s+", " ", texte)
    entre = r"[\s|●•]*(?:HD)?[\s|●•]*"
    trouve = {}
    for famille in familles:
        f = re.escape(famille)
        for debut, _fin, premier, dernier in re.findall(
                rf"\b(\d{{3}}) ?[-–] ?(\d{{3}}){entre}{f} (\d+) ?[-–] ?(\d+)", texte):
            for i in range(int(premier), int(dernier) + 1):
                trouve.setdefault(f"{famille} {i}", set()).add(int(debut) + i - int(premier))
        for numero, n in re.findall(rf"\b(\d{{2,3}}){entre}{f} (\d+)(?!\d| ?[-–] ?\d)", texte):
            trouve.setdefault(f"{famille} {n}", set()).add(int(numero))
        if famille == "Play Sports":
            for numero in re.findall(rf"\b(\d{{3}}){entre}Play Sports Golf\b", texte):
                trouve.setdefault("Play Sports Golf", set()).add(int(numero))
    return trouve


# ------------------------------------------------------------- Comparaison
def comparer(attendus, trouve):
    """attendus = {clé: numéro}. Renvoie (confirmés, écarts, absents)."""
    ok, ecarts, absents = [], [], []
    for cle, numero in attendus.items():
        nom = cle if isinstance(cle, str) else f"{cle[0]} ({'NL' if cle[1] == 'N' else 'FR'})"
        vus = trouve.get(cle)
        if not vus:
            absents.append(f"{nom} : {numero} dans la page, chaîne absente de la liste")
        elif numero in vus:
            ok.append(nom)
        else:
            ecarts.append(f"{nom} : {numero} dans la page, "
                          f"{'/'.join(map(str, sorted(vus)))} dans la liste officielle")
    return ok, ecarts, absents


def attendus_proximus(avec_langue):
    if avec_langue:
        return {(n, l): num for n, paire in CHAINES_PROXIMUS.items() for l, num in zip("NF", paire)}
    return {n: paire[0] for n, paire in CHAINES_PROXIMUS.items()}


def controler(lectures):
    """lectures = {nom: fonction -> texte}. Renvoie (résultat, problèmes, remarques)."""
    sources, problemes, remarques = {}, [], []

    def lire(nom):
        try:
            return lectures[nom]()
        except Exception as e:
            remarques.append(f"{nom} : lecture impossible ({type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''})")
            return None

    # 1. Page Pickx : la référence, avec les langues.
    texte = lire("Page Pickx")
    page_lue = False
    if texte is not None:
        trouve = numeros_page_pickx(texte)
        page_lue = bool(trouve)
        if page_lue:
            ok, ecarts, absents = comparer(attendus_proximus(True), trouve)
            problemes += [f"Page Pickx : {x}" for x in ecarts + absents]
            remarques += [f"Page Pickx : nouvelle chaîne {n} {l}, numéro {sorted(v)[0]}"
                          for (n, l), v in trouve.items() if n not in CHAINES_PROXIMUS and l == "N"]
            sources["Page Pickx"] = {"confirmes": len(ok), "total": len(ok + ecarts + absents)}
        else:
            remarques.append("Page Pickx : aucune chaîne reconnue, la page a peut-être changé")

    # 2. PDF Proximus : second avis. Il est parfois plus ancien que la page,
    #    donc il ne déclenche une alerte que si la page n'a pas pu être lue.
    texte = lire("PDF Proximus")
    if texte is not None:
        ok, ecarts, absents = comparer(attendus_proximus(False),
                                       numeros_pdf(texte, ["Pickx+ Sports", "DAZN Pro League", "DAZN"]))
        (remarques if page_lue else problemes).extend(f"PDF Proximus : {x}" for x in ecarts)
        remarques += [f"PDF Proximus : {x}" for x in absents]
        sources["PDF Proximus"] = {"confirmes": len(ok), "total": len(ok + ecarts + absents)}

    # 3. PDF Telenet.
    texte = lire("PDF Telenet")
    if texte is not None:
        trouve = numeros_pdf(texte, ["Play Sports"])
        if trouve:
            ok, ecarts, absents = comparer(CHAINES_TELENET, trouve)
            problemes += [f"PDF Telenet : {x}" for x in ecarts + absents]
            remarques += [f"PDF Telenet : nouvelle chaîne {n}, numéro {sorted(v)[0]}"
                          for n, v in trouve.items() if n not in CHAINES_TELENET]
            sources["PDF Telenet"] = {"confirmes": len(ok), "total": len(ok + ecarts + absents)}
        else:
            remarques.append("PDF Telenet : aucune chaîne Play Sports reconnue")

    return {
        "le": datetime.now(BRUXELLES).isoformat(timespec="minutes"),
        "sources": sources,
        "proximus": page_lue or "PDF Proximus" in sources,
        "telenet": "PDF Telenet" in sources,
        "problemes": problemes,
        "remarques": remarques,
    }


def main():
    r = controler({
        "Page Pickx": lire_page_pickx,
        "PDF Proximus": lambda: texte_pdf(PDF_PROXIMUS),
        "PDF Telenet": lambda: texte_pdf(lien_pdf_telenet(telecharger(PAGE_TELENET))),
    })
    SORTIE.write_text("window.VERIFICATION = " + json.dumps(r, ensure_ascii=False, indent=1) + ";\n",
                      encoding="utf-8")
    for nom, s in r["sources"].items():
        print(f"{nom} : {s['confirmes']} numéros confirmés sur {s['total']}")
    for x in r["remarques"]:
        print(f"::warning::{x}")
    for x in r["problemes"]:
        print(f"::error::{x}")
    return 1 if r["problemes"] else 0


if __name__ == "__main__":
    sys.exit(main())
