# ⚠️ DEPOT : Leonessa2/jetonveve · CHEMIN : tests/test_accueil.py (NEUF, 29/11/2026)
# Banc des fichiers de l'accueil (CONTRAT v5). Hors reseau.
import datetime as dt
import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper import accueil as A  # noqa: E402

MAINT = dt.datetime(2026, 11, 29, 10, 0, tzinfo=dt.timezone.utc)


def _fiche(uuid, kind="Collectible", sortie="01/10/2026 16:00:00", **k):
    r = {"uuid": uuid, "series_uuid": "", "kind": kind, "name": uuid, "rarity": "COMMON",
         "brand": "B", "licensor": "L", "release_date": sortie, "tirage": "1 500",
         "store_price": "6,99", "image": "https://x/i.png"}
    r.update(k)
    return r


def test_sortie_et_heure():
    assert A.sortie("21/06/2026 15:00:00") == (dt.date(2026, 6, 21), "15:00")
    assert A.sortie("03/11/2026") == (dt.date(2026, 11, 3), "")
    assert A.sortie("") == (None, "")


def test_drops_fenetre_statut_et_point_decimal():
    cat = [_fiche("passe", sortie="22/11/2026 16:00:00"),        # J-7 : dedans
           _fiche("trop-vieux", sortie="21/11/2026 16:00:00"),   # J-8 : dehors
           _fiche("ce-soir", sortie="29/11/2026 16:00:00"),      # a venir (16 h > 10 h)
           _fiche("comic", kind="Comic", sortie="30/11/2026"),   # sans heure, a venir
           _fiche("loin", sortie="14/12/2026 16:00:00"),          # J+15 : dehors
           _fiche("j14", sortie="13/12/2026 16:00:00")]
    d = {x["uuid"]: x for x in A.drops(cat, MAINT)}
    assert set(d) == {"passe", "ce-soir", "comic", "j14"}
    assert d["passe"]["statut"] == "" and d["ce-soir"]["statut"] == "a_venir"
    assert d["comic"]["heure_utc"] == "" and d["comic"]["statut"] == "a_venir"
    assert d["comic"]["type"] == "comic" and d["passe"]["type"] == "collectible"
    assert d["passe"]["prix_boutique"] == "6.99" and d["passe"]["tirage"] == "1500"


def test_cours_omi_jours_fermes_et_variation():
    jour = lambda n: int(dt.datetime(2026, 11, n, tzinfo=dt.timezone.utc).timestamp())
    b = [[str(jour(n)), "1", str(0.0001 + n * 1e-6), "0", "0", "0", "0", "true"]
         for n in range(15, 29)]
    b.append([str(jour(29)), "1", "0.000130", "0", "0", "0", "0", "false"])
    lignes, meta = A.cours_omi(b, MAINT)
    assert lignes[-1]["date"] == "2026-11-28"                     # jour ouvert exclu
    assert meta["prix_usd"] == 0.00013
    ref = 0.0001 + 22 * 1e-6
    assert meta["variation_7j_pct"] == round(100 * (0.00013 - ref) / ref, 2)


def _floors(tmp_path, lignes):
    p = tmp_path / "f.csv.gz"
    with gzip.open(p, "wt", encoding="utf-8") as f:
        f.write("veve_uuid,date,floor,floor_suspect\n")
        for x in lignes:
            f.write(",".join(x) + "\n")
    return str(p)


def test_classements_regle(tmp_path):
    fl = _floors(tmp_path, [
        ("a", "2026-11-01", "10", ""), ("a", "2026-11-25", "20", ""),     # +100 %
        ("b", "2026-11-01", "10", ""), ("b", "2026-11-28", "50", "oui"),  # suspect
        ("c", "2026-11-01", "0.5", ""), ("c", "2026-11-28", "5", ""),     # < 1 $
        ("d", "2026-11-01", "10", ""), ("d", "2026-11-28", "9", ""),      # baisse
        ("e", "2026-11-01", "10", ""), ("e", "2026-11-28", "15", ""),     # +50 %
        ("n", "2026-11-25", "10", ""), ("n", "2026-11-28", "30", "")])    # trop recent
    cat = [_fiche(u) for u in "abcde"] + [_fiche("n", sortie="25/11/2026 16:00:00")]
    c = A.classements(cat, fl, dt.date(2026, 11, 28))
    assert [(x["uuid"], x["rang"], x["variation_7j_pct"]) for x in c] == [
        ("a", "1", "100.0"), ("e", "2", "50.0")]
    # avec la condition de ventes, seule la fiche qui a assez de ventes reste
    c = A.classements(cat, fl, dt.date(2026, 11, 28), {"a": 2, "e": 5}, 5)
    assert [x["uuid"] for x in c] == ["e"] and c[0]["ventes_7j"] == "5"
    try:
        A.classements(cat, fl, dt.date(2026, 11, 28), None, 5)
        raise AssertionError("aurait du refuser sans fichier de ventes")
    except RuntimeError:
        pass
