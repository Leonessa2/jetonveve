# ⚠️ DEPOT : Leonessa2/jetonveve   ·   CHEMIN : scraper/accueil.py   (NEUF, 29/11/2026)
"""
Les trois fichiers de l'accueil des sites — CONTRAT.md v5 (accord de Preda,
29/11/2026, demande de VeVe France pour la maquette V14).

    drops        drops.csv + drops.json          (section 6)
    cours-omi    omi.csv + omi.json              (section 7)
    classements  classements.csv + classements.json (section 8)

⭐ Rien n'est invente : chaque valeur vient du `catalogue`, du fichier
« floor du jour » (`floors-jour`) ou de gate.io. Une valeur inconnue reste
VIDE. Point decimal partout (CONTRAT section 1).

⛔ Ce module ECRIT des fichiers dans un dossier, il ne publie rien. La
publication (remplacement des releases) est faite par `accueil.yml`, et
seulement si la variable du depot `CONTRAT_ACCUEIL` vaut « 1 » (go de Preda).

Entrees (fichiers locaux, telecharges par le workflow) :
    ACCUEIL_CATALOGUE   catalogue.csv.gz        (release catalogue)
    ACCUEIL_FLOORS      floors_jour.csv.gz      (release floors-jour)
    ACCUEIL_FLOORS_META floors_jour.json        (date de collecte du floor du jour)
    ACCUEIL_VENTES      ventes_stackr.csv       (release etat-ventes-stackr de scrapeur-veve)
    ACCUEIL_VENTES_MIN  ventes reelles exigees sur 7 jours (0 = aucune)
    ACCUEIL_SORTIE      dossier de sortie (defaut « accueil_sortie »)
"""

from __future__ import annotations

import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import sys
from typing import Dict, List, Optional, Tuple

import requests

GATE = "https://api.gateio.ws/api/v4/spot/candlesticks"
PAIRE = "OMI_USDT"
UA = {"User-Agent": "veve-accueil/1.0", "Accept": "application/json"}

AVANT_JOURS = 7          # drops : J-7 ...
APRES_JOURS = 14         # ... J+14
OMI_JOURS = 120          # historique du cours
CLASSEMENT_TAILLE = 5
CLASSEMENT_RECUL = 7     # variation sur 7 jours
FLOOR_MINI = 1.0         # 1 $ (CONTRAT 3.1)
# Ventes reelles exigees sur les 7 derniers jours (0 = pas de condition).
# ⚠️ MESURE du 29/11 : sans condition, le top 5 n'est fait que de fiches sans
# marche (une offre a 6,99 $ disparait, la suivante est a 250 $ : « +3 476 % »).
# Avec 5 ventes sur 7 jours, le top 5 montre de vraies hausses. Choix de Preda.
VENTES_MIN = int(os.environ.get("ACCUEIL_VENTES_MIN", "0"))

DROPS_COLONNES = ["uuid", "series_uuid", "type", "nom", "marque", "licence",
                  "date_sortie", "heure_utc", "image", "tirage", "rarete",
                  "prix_boutique", "statut"]
OMI_COLONNES = ["date", "prix_usd"]
CLASSEMENT_COLONNES = ["type", "rang", "uuid", "nom", "rarete", "marque",
                       "image", "floor", "floor_j7", "variation_7j_pct",
                       "ventes_7j"]


# ---------------------------------------------------------------------------
# Petits lecteurs
# ---------------------------------------------------------------------------

def nombre(x) -> Optional[float]:
    """« 6,99 » comme « 6.99 » comme « 1 500 » -> float ; vide -> None."""
    t = str(x if x is not None else "")
    for e in (" ", " ", " "):
        t = t.replace(e, "")
    t = t.replace(",", ".").strip()
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def texte_nombre(v: Optional[float]) -> str:
    """Point decimal, sans zeros inutiles ; None -> vide."""
    if v is None:
        return ""
    return f"{v:.6f}".rstrip("0").rstrip(".")


def sortie(release_date: str) -> Tuple[Optional[dt.date], str]:
    """`release_date` du catalogue -> (jour, « HH:MM » ou "").
    « 21/06/2026 15:00:00 » (heure UTC) ou « 03/11/2026 » (sans heure)."""
    s = (release_date or "").strip()
    for f, avec_heure in (("%d/%m/%Y %H:%M:%S", True), ("%d/%m/%Y %H:%M", True),
                          ("%d/%m/%Y", False), ("%Y-%m-%d", False)):
        try:
            d = dt.datetime.strptime(s, f)
        except ValueError:
            continue
        return d.date(), (d.strftime("%H:%M") if avec_heure else "")
    return None, ""


def genre(kind: str) -> str:
    k = (kind or "").strip().lower()
    return "comic" if k.startswith("comic") else ("collectible" if k else "")


def lire_catalogue(chemin: str) -> List[Dict[str, str]]:
    ouvrir = gzip.open if chemin.endswith(".gz") else open
    with ouvrir(chemin, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def nom_fiche(r: Dict[str, str]) -> str:
    return ((r.get("name_display") or "").strip() or (r.get("name") or "").strip())


# ---------------------------------------------------------------------------
# 6) drops
# ---------------------------------------------------------------------------

def drops(catalogue: List[Dict[str, str]], maintenant: dt.datetime) -> List[Dict[str, str]]:
    jour = maintenant.date()
    debut, fin = jour - dt.timedelta(days=AVANT_JOURS), jour + dt.timedelta(days=APRES_JOURS)
    out = []
    for r in catalogue:
        d, heure = sortie(r.get("release_date", ""))
        if d is None or not (debut <= d <= fin):
            continue
        if heure:
            h, m = (int(x) for x in heure.split(":"))
            instant = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=dt.timezone.utc)
            a_venir = instant > maintenant
        else:
            a_venir = d > jour
        tirage = nombre(r.get("tirage"))
        out.append({
            "uuid": (r.get("uuid") or "").strip(),
            "series_uuid": (r.get("series_uuid") or "").strip(),
            "type": genre(r.get("kind", "")),
            "nom": nom_fiche(r),
            "marque": (r.get("brand") or "").strip(),
            "licence": (r.get("licensor") or "").strip(),
            "date_sortie": d.isoformat(),
            "heure_utc": heure,
            "image": (r.get("image") or "").strip(),
            "tirage": str(int(tirage)) if tirage is not None else "",
            "rarete": (r.get("rarity") or "").strip(),
            "prix_boutique": texte_nombre(nombre(r.get("store_price"))),
            "statut": "a_venir" if a_venir else "",
        })
    out.sort(key=lambda x: (x["date_sortie"], x["heure_utc"] or "99:99", x["nom"], x["rarete"]))
    return out


# ---------------------------------------------------------------------------
# 7) cours de l'OMI
# ---------------------------------------------------------------------------

def bougies_gate(jours: int = OMI_JOURS) -> list:
    r = requests.get(GATE, params={"currency_pair": PAIRE, "interval": "1d",
                                   "limit": jours + 1}, headers=UA, timeout=40)
    r.raise_for_status()
    return r.json()


def cours_omi(bougies: list, maintenant: dt.datetime) -> Tuple[List[Dict[str, str]], dict]:
    """gate.io : [t, volume, CLOTURE, haut, bas, ouverture, quantite, fermee].
    Le CSV ne garde que les jours FERMES ; le JSON donne le dernier prix connu
    (bougie du jour, encore ouverte) et sa variation sur 7 jours."""
    jours: Dict[str, float] = {}
    dernier: Optional[Tuple[int, float]] = None
    for b in bougies:
        try:
            t, cloture, fermee = int(b[0]), float(b[2]), str(b[7]).lower() == "true"
        except (IndexError, TypeError, ValueError):
            continue
        d = dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat()
        if fermee:
            jours[d] = cloture
        if dernier is None or t > dernier[0]:
            dernier = (t, cloture)
    lignes = [{"date": d, "prix_usd": texte_nombre(v)} for d, v in sorted(jours.items())]
    meta = {"prix_usd": None, "variation_7j_pct": None, "mesure": None}
    if dernier:
        jour = dt.datetime.fromtimestamp(dernier[0], dt.timezone.utc).date()
        ref = jours.get((jour - dt.timedelta(days=CLASSEMENT_RECUL)).isoformat())
        meta["prix_usd"] = dernier[1]
        meta["mesure"] = maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")
        if ref:
            meta["variation_7j_pct"] = round(100.0 * (dernier[1] - ref) / ref, 2)
    return lignes, meta


# ---------------------------------------------------------------------------
# 8) classements du moment
# ---------------------------------------------------------------------------

def etat_floors(chemin: str, jours: List[dt.date]) -> Dict[str, Dict[dt.date, Tuple[Optional[float], bool]]]:
    """{uuid: {jour: (floor, suspect)}} pour chaque jour demande, en reportant la
    derniere ligne connue (CONTRAT 3.7 : une ligne seulement quand ca change)."""
    jours = sorted(jours)
    cles = [j.isoformat() for j in jours]
    out: Dict[str, Dict[dt.date, Tuple[Optional[float], bool]]] = {}
    ouvrir = gzip.open if chemin.endswith(".gz") else open
    with ouvrir(chemin, "rt", encoding="utf-8", newline="") as f:
        courant, etat = None, {}
        for r in csv.DictReader(f):
            u = r["veve_uuid"]
            if u != courant:
                if courant is not None:
                    out[courant] = etat
                courant, etat = u, {}
            d = r["date"]
            for j, k in zip(jours, cles):
                if d <= k:
                    etat[j] = (nombre(r["floor"]), r.get("floor_suspect", "") == "oui")
        if courant is not None:
            out[courant] = etat
    return out


def ventes_7j(chemin: str, jour: dt.date) -> Dict[str, int]:
    """{veve_uuid: nombre de ventes VeVe + StackR} entre J-7 (exclu) et J
    (inclus), depuis `ventes_stackr.csv` (release etat-ventes-stackr)."""
    debut, fin = (jour - dt.timedelta(days=CLASSEMENT_RECUL)).isoformat(), jour.isoformat()
    n: Dict[str, int] = {}
    with open(chemin, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("ts_utc") or "")[:10]
            if debut < d <= fin:
                u = (r.get("element_id") or "").strip()
                n[u] = n.get(u, 0) + 1
    return n


def classements(catalogue: List[Dict[str, str]], floors_chemin: str,
                jour: dt.date, ventes: Optional[Dict[str, int]] = None,
                ventes_min: int = 0) -> List[Dict[str, str]]:
    if ventes_min and ventes is None:
        raise RuntimeError("fichier des ventes absent : condition de ventes impossible")
    ventes = ventes or {}
    avant = jour - dt.timedelta(days=CLASSEMENT_RECUL)
    etats = etat_floors(floors_chemin, [avant, jour])
    candidats: Dict[str, list] = {"comic": [], "collectible": []}
    for r in catalogue:
        u = (r.get("uuid") or "").strip()
        g = genre(r.get("kind", ""))
        d, _ = sortie(r.get("release_date", ""))
        e = etats.get(u)
        if g not in candidats or d is None or d > avant or not e:
            continue
        if ventes_min and ventes.get(u, 0) < ventes_min:
            continue
        maint, ancien = e.get(jour), e.get(avant)
        if not maint or not ancien:
            continue
        (f1, s1), (f0, s0) = maint, ancien
        if f1 is None or f0 is None or s1 or s0 or f1 < FLOOR_MINI or f0 < FLOOR_MINI:
            continue
        var = 100.0 * (f1 - f0) / f0
        if var <= 0:
            continue
        candidats[g].append((var, f1, f0, u, r))
    out = []
    for g in ("comic", "collectible"):
        tri = sorted(candidats[g], key=lambda c: (-c[0], -c[1], c[3]))
        for rang, (var, f1, f0, u, r) in enumerate(tri[:CLASSEMENT_TAILLE], 1):
            out.append({"type": g, "rang": str(rang), "uuid": u, "nom": nom_fiche(r),
                        "rarete": (r.get("rarity") or "").strip(),
                        "marque": (r.get("brand") or "").strip(),
                        "image": (r.get("image") or "").strip(),
                        "floor": texte_nombre(f1), "floor_j7": texte_nombre(f0),
                        "variation_7j_pct": f"{var:.1f}",
                        "ventes_7j": str(ventes.get(u, 0)) if ventes else ""})
    return out


# ---------------------------------------------------------------------------
# Ecriture
# ---------------------------------------------------------------------------

def ecrire(dossier: str, base: str, colonnes: List[str], lignes: List[Dict[str, str]],
           collecte: dt.datetime, extra: Optional[dict] = None) -> dict:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=colonnes, lineterminator="\n")
    w.writeheader()
    w.writerows(lignes)
    donnees = buf.getvalue().encode("utf-8")
    with open(os.path.join(dossier, f"{base}.csv"), "wb") as f:
        f.write(donnees)
    meta = {"collecte": collecte.strftime("%Y-%m-%dT%H:%M:%SZ"), "lignes": len(lignes),
            "sha256": hashlib.sha256(donnees).hexdigest(), "contrat": "v5"}
    meta.update(extra or {})
    with open(os.path.join(dossier, f"{base}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return meta


def main() -> int:
    maintenant = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    dossier = os.environ.get("ACCUEIL_SORTIE", "accueil_sortie")
    os.makedirs(dossier, exist_ok=True)
    cat_chemin = os.environ.get("ACCUEIL_CATALOGUE", "catalogue.csv.gz")
    fl_chemin = os.environ.get("ACCUEIL_FLOORS", "floors_jour.csv.gz")
    fl_meta = os.environ.get("ACCUEIL_FLOORS_META", "floors_jour.json")
    echecs = []

    try:
        catalogue = lire_catalogue(cat_chemin)
    except Exception as e:                                  # noqa: BLE001
        print(f"[accueil] ⛔ catalogue illisible : {e} — drops et classements non produits.")
        catalogue = []
        echecs.append("catalogue")

    if catalogue:
        d = drops(catalogue, maintenant)
        m = ecrire(dossier, "drops", DROPS_COLONNES, d, maintenant,
                   {"fenetre": [AVANT_JOURS, APRES_JOURS]})
        print(f"[accueil] drops : {m['lignes']} fiches "
              f"({sum(1 for x in d if x['statut'] == 'a_venir')} à venir)")

    try:
        lignes, meta = cours_omi(bougies_gate(), maintenant)
        if not lignes or meta["prix_usd"] is None:
            raise RuntimeError("aucune bougie lue")
        m = ecrire(dossier, "omi", OMI_COLONNES, lignes, maintenant,
                   {"source": f"gate.io {PAIRE}", **meta})
        print(f"[accueil] cours-omi : {m['lignes']} jours, prix {meta['prix_usd']} $, "
              f"7 j {meta['variation_7j_pct']} %")
    except Exception as e:                                  # noqa: BLE001
        print(f"[accueil] ⛔ cours de l'OMI : {e} — fichier non produit.")
        echecs.append("cours-omi")

    if catalogue:
        try:
            with open(fl_meta, encoding="utf-8") as f:
                jour = dt.date.fromisoformat(json.load(f)["collecte"][:10])
            v_chemin = os.environ.get("ACCUEIL_VENTES", "ventes_stackr.csv")
            ventes = ventes_7j(v_chemin, jour) if os.path.exists(v_chemin) else None
            c = classements(catalogue, fl_chemin, jour, ventes, VENTES_MIN)
            m = ecrire(dossier, "classements", CLASSEMENT_COLONNES, c, maintenant,
                       {"jour": jour.isoformat(), "recul_jours": CLASSEMENT_RECUL,
                        "ventes_min": VENTES_MIN})
            print(f"[accueil] classements (floor du jour du {jour}) : {m['lignes']} lignes")
            for x in c:
                print(f"[accueil]   {x['type']:<11} {x['rang']} | {x['nom']} {x['rarete']} "
                      f"| {x['floor_j7']} -> {x['floor']} $ ({x['variation_7j_pct']} %)")
        except Exception as e:                              # noqa: BLE001
            print(f"[accueil] ⛔ classements : {e} — fichier non produit.")
            echecs.append("classements")

    if echecs:
        print(f"[accueil] 🔴 non produit(s) : {', '.join(echecs)} — les releases "
              "correspondantes gardent leur dernière bonne copie.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
