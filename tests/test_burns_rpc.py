# ⚠️ DEPOT : Leonessa2/jetonveve   ·   CHEMIN : tests/test_burns_rpc.py   (NEUF, 29/11/2026)
# Banc de la source RPC des burns : un log Transfer doit devenir EXACTEMENT
# l'item Blockscout que lisent les accumulateurs, et la decompo doit regrouper
# par transaction comme avant. Hors reseau.
# ⚠️ CE QUE CE BANC NE COUVRE PAS : il ne prouve pas que le RPC repond. La
# contre-epreuve reelle (04/10/2026, identique aux CSV Blockscout) est notee
# dans scraper/burns.py.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper import burns as B  # noqa: E402

OMI_1 = hex(10 ** 18)          # 1 OMI


def _log(de, vers, valeur, tx="0xAA", bloc=52238971, idx=0,
         ts=0x68E35FC0):       # 2025-10-06 06:20 UTC -> 2025-10-05 PT
    return {"address": B.OMI_BASE, "blockNumber": hex(bloc),
            "blockTimestamp": hex(ts), "logIndex": hex(idx),
            "transactionHash": tx, "data": valeur, "removed": False,
            "topics": [B.TRANSFER_TOPIC, B._sujet(de), B._sujet(vers)]}


def test_sujet():
    assert B._sujet("0xABCDEF0000000000000000000000000000000001") == (
        "0x" + "0" * 24 + "abcdef0000000000000000000000000000000001")


def test_log_vers_item_au_format_blockscout():
    it = B._log_vers_item(_log(B.MARKETPLACE_ADDR, B.STACKR_ADDR, OMI_1))
    assert it["block_number"] == 52238971
    assert it["to"]["hash"] == B.STACKR_ADDR
    assert it["from"]["hash"] == B.MARKETPLACE_ADDR
    assert it["token"]["symbol"] == B.OMI_SYMBOL
    assert it["total"]["value"] == str(10 ** 18)
    assert B._pt_date(it["timestamp"]) == "2025-10-05"


def test_depot_compte_par_accumulate():
    daily = {}
    items = [B._log_vers_item(_log(B.MARKETPLACE_ADDR, B.STACKR_ADDR, OMI_1)),
             B._log_vers_item(_log(B.MARKETPLACE_ADDR, B.STACKR_ADDR,
                                   hex(2 * 10 ** 18), tx="0xBB", idx=1))]
    n, _, _ = B._accumulate(daily, items, 0)
    assert n == 2 and daily[("2025-10-05", "StackR")] == [2, 3.0]


def test_decompo_regroupe_par_transaction():
    vendeur = "0x" + "1" * 40
    items = [B._log_vers_item(lg) for lg in (
        _log(B.MARKETPLACE_ADDR, vendeur, hex(98 * 10 ** 18), tx="0xAA"),
        _log(B.MARKETPLACE_ADDR, B.STACKR_ADDR, hex(2 * 10 ** 18), tx="0xAA",
             idx=1),
        # une sortie SANS payout (pas une vente) : ignoree, comme avant
        _log(B.MARKETPLACE_ADDR, B.STACKR_ADDR, OMI_1, tx="0xBB", idx=2))]
    split = {}
    assert B._traiter_decompo(split, items) == 2
    assert split["2025-10-05"] == [1, 2.0, 100.0, 0, 0.0]


def test_rpc_seulement_en_incremental():
    fait = {"backfill_done": True, "split_done": True, "gem_done": True}
    assert B.source_rpc(fait) == (B.SOURCE == "rpc")
    assert not B.source_rpc({**fait, "gem_done": False})
