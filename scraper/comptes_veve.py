"""Comptes VeVe a ne jamais compter comme collectionneurs (lecture seule).

La liste est tenue par le Scrapeur : Leonessa2/scrapeur-veve,
`data/comptes_veve.csv`, mise a jour chaque lundi par `comptes-veve.yml`
depuis la liste officielle de Collect Explorer. Decision de Preda du
17/12/2026 : exclusion EN INTERNE (detenteurs, profils, actifs), CONTRAT
inchange.

`charger()` ne leve jamais : depot injoignable ou fichier bizarre -> liste
integree du 17/12. On n'exclut donc jamais MOINS que ces 16 comptes.
"""
from __future__ import annotations

import csv
import io
import re
import urllib.request
from typing import Set

URL = ("https://raw.githubusercontent.com/Leonessa2/scrapeur-veve/main/"
       "data/comptes_veve.csv")

INTEGREE = frozenset({
    "0x7be178ba43a9828c22997a3ec3640497d88d2fd3",  # VeVe Collection
    "0xb1af72a77b9065c55cda0680b86655a79b62e42c",  # Market Intermediary
    "0x11ecdc0ad75a55b0a70a7c1abb34c399d825a4b0",  # VeVe Minter
    "0xe5e03888702504fe4714b63b226878e6b0369ba5",  # Collect Market
    "0xaa138c4ac900a15d8658efda9aeb5b856916862f",  # Craft Storage
    "0xea5fdaf74298f949fc5ed802620284c5503561ea",  # StackR
    "0x63903c1c20827c4fed58e09b182fdc5235ac0bd0",  # Withholding account
    "0xdb721de5f825fcb3d2dbe3a4778e34e43ae7c095",  # Promo
    "0xdf74f459a70dc6d2658daab742c532c427f2a30e",  # Slot Free
    "0x84d134af1503b50d5f84581e34ecd38ff79ab703",  # Slot Paid
    "0xc4817870a6a75704985be4f9933643a27739afc1",  # VeVe Store
    "0x39e3816a8c549ec22cd1a34a8cf7034b3941d8b1",  # Burn user
    "0x9d27b9efd04f8d1566c9886445b04e2050c2c9f5",  # Marvel
    "0x5a4bc62fc4c49a946be594abb7d2d84d235d84d3",  # Dynamite Entertainment
    "0x140df6ce6aec84792311da49feedcb817e5ea736",  # Humanoids
    "0x0ca1228cc9e74a2e09fa6c5e081d1dc305adaba4",  # ABLAZE Publishing
})
_ADR = re.compile(r"^0x[0-9a-f]{40}$")


def analyser(texte: str) -> Set[str]:
    return {a for a in ((r.get("adresse") or "").strip().lower()
                        for r in csv.DictReader(io.StringIO(texte)))
            if _ADR.match(a)}


def charger(url: str = URL) -> Set[str]:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            lus = analyser(r.read().decode("utf-8"))
        print(f"comptes VeVe : {len(lus)} lus dans scrapeur-veve", flush=True)
    except Exception as e:
        print(f"comptes VeVe : liste integree du 17/12 ({e})", flush=True)
        lus = set()
    return set(INTEGREE) | lus


def liste_sql(adresses) -> str:
    """('a','b',...) pour un `NOT IN` DuckDB (adresses deja validees)."""
    sures = sorted(a for a in adresses if _ADR.match(a))
    return "('" + "','".join(sures) + "')"
