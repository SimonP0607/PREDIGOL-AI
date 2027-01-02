"""INT-T02 (IA-033): the LAB protocols are registered before any result and cannot change silently."""

from __future__ import annotations

import dataclasses
import math

import pytest

from fbi.research import protocol as proto

PINNED = {
    "INT-A02": "2a1cdb3ec31a6b5075010a989e6205bf60bc699c54891a62ac861ad0fd69ae6d",
    "INT-A09": "400778f85de7acdfc59b1d9e265d7f4c4d5fe42abc4abf71cb5785b33604bd36",
    "INT-B09": "2b8e49fb115f5cecbcb5e61f52d9ac11d8c8464ce7b3da97af62b3f9382e9232",
    "INT-A08": "a37fdb4265f407c892e11f793ce86a083667ec491f0251fdd4d1f1d3603a1c43",
    "INT-C02": "f954582c9594c509dfc93f4abd9a847292a023d74dc5495daf0eead00bd0cc63",
    "AD-A03": "205e671347e7c9ab21a4fb0ab03d1b6c66a2c4d9e44494f937e3e23707653bae",
    "AD-B03": "26021ed3ba8aed9d0f2d48ea9c4b87bb0d7a93f70de4b228bb35cd0bd6c12fc1",
    "AD-B07": "aac10f7f5cc48dfbf136283f0c76d1c6043556536b137e7df2bd4cbe05299128",
    "AD-B10": "0a63a09e50643bd1c18d2fb568649fa482d677aba15a6840258ac0816eeae216",
    "AD-B11": "fca7e4ccf7ebf7c4878ac9f2fb770238b932f6186af27b32942c0b083fd699af",
    "AD-B12": "6e992e8ec015836de3a5ee3bed12045ecb4dc52e3abab941a1e56eb6addb56db",
    "AD-B13": "2669661e73a7d8e4007dc097eb5798deafb0dca43e1c41bcf60386eb49dd4e97",
    "AD-B14": "be60d616ab0d744ed9a31ad81c7ceb20772b15dbcf67643f7b6d1386253bba63",
    "AD-B15": "2634f9d2cbe3ec7f622a96725010a51432ab3f921162e8d6e84438f9081d2654",
    "AD-K02": "6eff7d3066cbeed274d457c2694f478e339fc8232610be74f4c56f54e570def1",
    "AD-C08": "7ae65569c4f330956c9437c99a1224f36448d94fdba90d371d7ec6eb144943a4",
    "AD-C09": "f0bd0d90c7747bcab6e48dde47676c64b784d2d18fe9e78635c21efbc2106ed8",
    "AD-K03": "c5638110bd730e99a7d841caace34731bafb73cfac2c93d3c9bef89e49c719d3",
    "AD-K04": "9d37ca84b4dba0aa37e0b40cd9add0be4ea96951bac59e6c53802763482a9d14",
}
"""A registered protocol is frozen: changing one is a new version with its own PR, never an edit of these lines to make a test pass."""

PINNED_PM = {
    "PM-10-08": "9a8fdf48f635dda1977a6ea992a92ea9abf45050bd6233f3500a2d20ad45e50b",
    "PM-08-07": "3b3ac95d82db8166233b56206279723fb6419b5f890af6442a40a8b2dbd41488",
    "PM-09-07": "ed4015968c20d75928c9cd3bf6f73bcb555364ae7f0e6d326c3d32f33dd324ab",
    "PM-12-03-OP26": "99998f67d326b09666b976d3905ca8ade4dc730226e65a8e472d87df00338dca",
    "PM-12-03-OP27": "c8525423220e3cd5e188c2b9980a57cdd7291bf7e4aef5a5deb6bd549060eda5",
    "PM-12-03-OP29": "1b1ae6591a075429012021e8f4564631358f22c096160d153e50175a1a927a4c",
    "PM-12-03-OP30": "9192d1f5cab413e04052b326b3922b36f1dd60e5e340b5b52de353a74ea9ccd1",
}
"""IA-154: the LAB lines of the plan PM, registered on 21-nov-2026 before their export was taken; frozen the same way."""


def test_every_registered_protocol_is_pinned_and_unchanged() -> None:
    assert set(proto.PROTOCOLS) == set(PINNED)
    for key, fp in PINNED.items():
        assert proto.fingerprint(proto.PROTOCOLS[key]) == fp, key


def test_a_protocol_fixes_everything_before_the_data() -> None:
    for p in [*proto.PROTOCOLS.values(), *proto.PM_LAB.values()]:
        for f in dataclasses.fields(p):
            value = getattr(p, f.name)
            assert value not in ("", (), None), (p.key, f.name)
        assert p.key.startswith(("INT-", "AD-", "PM-")) and p.version.startswith("proto-")
        assert p.version.endswith("-v1") or (p.key, p.version) == ("AD-B03", "proto-ad-b03-v2")
        # the protocols of the Intelligence plan were registered on 11-nov; those of the plan of the definitive architecture (AD-...) from
        # its approval on 16-nov (AD-B07, 17-nov, the day it was written: before its LAB run; AD-B03 v2 and AD-B10 to AD-B14, 16-dec,
        # IA-403, IA-406, IA-407 and IA-410, before their first measurement; AD-B15, 28-dec, IA-617, before the year that judges it was
        # looked at); the LAB lines of the plan PM (IA-154) on 21-nov, before their
        # export
        if p.key.startswith("INT-"):
            assert p.registered_on == "2026-11-11"
        elif p.key.startswith("AD-"):
            assert p.registered_on in ("2026-11-16", "2026-11-17") or (p.key, p.registered_on) in (("AD-B03", "2026-12-16"),
                                                                                                    ("AD-B10", "2026-12-16"),
                                                                                                    ("AD-B11", "2026-12-16"),
                                                                                                    ("AD-B12", "2026-12-16"),
                                                                                                    ("AD-B13", "2026-12-16"),
                                                                                                    ("AD-B14", "2026-12-16"),
                                                                                                    ("AD-B15", "2026-12-28"))
        else:
            assert p.registered_on == "2026-11-21" and p.seed == 20261121


def test_the_plan_lab_experiments_of_wave_one_have_a_protocol() -> None:
    for key in ("INT-A02", "INT-A09", "INT-B09"):
        assert proto.require(key).key == key


def test_e6_and_the_replay_bank_are_registered_before_their_first_run() -> None:
    """INT-A08 (E6, IA-052) and INT-C02 (the replay bank, IA-047): registered on their own, before any of their data is read."""
    for key, version in (("INT-A08", "proto-int-a08-v1"), ("INT-C02", "proto-int-c02-v1")):
        p = proto.require(key)
        assert p.version == version and p.seed == 20261111
        assert proto.stamp(key)["fingerprint"] == PINNED[key]


def test_an_experiment_without_a_protocol_does_not_run() -> None:
    with pytest.raises(LookupError, match="no hay protocolo registrado"):
        proto.require("INT-Z99")


def test_a_result_carries_key_version_and_fingerprint() -> None:
    s = proto.stamp("INT-A02")
    assert s == {"protocol": "INT-A02", "version": "proto-int-a02-v1", "fingerprint": PINNED["INT-A02"],
                 "framework": "lab-protocol-v1"}


def test_canonical_json_is_stable_and_order_free() -> None:
    p = proto.PROTOCOLS["INT-B09"]
    assert proto.canonical(p) == proto.canonical(dataclasses.replace(p))
    assert '"key":"INT-B09"' in proto.canonical(p)


def test_power_for_a_mean_is_the_textbook_7_85() -> None:
    assert (proto.z(0.975) + proto.z(0.80)) ** 2 == pytest.approx(7.849, abs=1e-3)
    assert proto.n_for_mean(1.0, 1.0) == 8
    assert proto.n_for_mean(2.0, 0.5) == math.ceil(7.84887 * 16)
    assert proto.n_for_mean(1.0, 0.1, two_sided=False) < proto.n_for_mean(1.0, 0.1)


def test_minimum_detectable_effect_inverts_the_sample_size() -> None:
    n = proto.n_for_mean(1.5, 0.3)
    assert proto.mde_for_mean(1.5, n) <= 0.3 < proto.mde_for_mean(1.5, n - 1)
    assert proto.mde_for_mean(1.0, 1) == pytest.approx(2.8016, abs=1e-4)


def test_power_for_two_proportions() -> None:
    assert proto.n_for_two_proportions(0.5, 0.6) == 388
    assert proto.n_for_two_proportions(0.6, 0.5) == 388
    assert proto.n_for_two_proportions(0.5, 0.55) > proto.n_for_two_proportions(0.5, 0.6)


@pytest.mark.parametrize("bad", [0.0, 1.0, -0.1, 1.5])
def test_quantiles_reject_impossible_probabilities(bad: float) -> None:
    with pytest.raises(ValueError):
        proto.z(bad)


def test_power_inputs_are_checked() -> None:
    with pytest.raises(ValueError):
        proto.n_for_mean(0.0, 1.0)
    with pytest.raises(ValueError):
        proto.n_for_mean(1.0, 0.0)
    with pytest.raises(ValueError):
        proto.n_for_two_proportions(0.5, 0.5)
    with pytest.raises(ValueError):
        proto.mde_for_mean(1.0, 0)


def test_battery_v4_is_registered_before_its_first_run() -> None:
    """AD-A03 (IA-065): the protocol of battery-v4, registered before any of its answers exists; the owner signs it (v4-sign --confirm-owner)."""
    p = proto.require("AD-A03")
    assert p.version == "proto-ad-a03-v1" and p.seed == 20261116
    assert "0 % por defecto" in p.pass_rule and "3 %" in p.pass_rule
    assert proto.stamp("AD-A03")["fingerprint"] == PINNED["AD-A03"]


B03_V1 = "989b82a53fe35ae6712f39ce71d75588a1f868e38b9a2832ba2e393162364bd5"
"""AD-B03 v1 as it was registered (IA-073): kept, unchanged, beside the v2 that replaced it in the catalogue (IA-403)."""


def test_the_stable_seal_is_registered_before_its_first_reading() -> None:
    """AD-B03 (IA-073): the shadow version forecast-v1-seal starts writing with its deploy; the protocol that will judge it is older."""
    assert proto.B03.version == "proto-ad-b03-v1" and proto.B03.seed == 20261116 and proto.fingerprint(proto.B03) == B03_V1


def test_the_stable_seal_v2_judges_what_the_reader_sees_before_the_match_and_replaces_v1() -> None:
    """AD-B03 v2 (IA-403): registered on 16-dec-2026 before its first measurement; the catalogue offers v2 for the owner's signature."""
    p = proto.require("AD-B03")
    assert p is proto.B03_V2 and p.version == "proto-ad-b03-v2" and p.seed == 20261216 and p.registered_on == "2026-12-16"
    assert "12, 24 y 48 horas" in p.unit and "más de 6 horas" in p.unit and "1.500 partidos" in p.min_sample
    assert "límite superior" in p.pass_rule and "ECE" in p.pass_rule and "0,002" in p.pass_rule
    assert proto.stamp("AD-B03")["fingerprint"] == PINNED["AD-B03"] != B03_V1


def test_the_count_calibrator_is_registered_before_its_lab_run() -> None:
    """AD-B07 (IA-095): count-cal-v1 for corners and cards, one verdict per family; registered before the walk-forward reads any data."""
    p = proto.require("AD-B07")
    assert p.version == "proto-ad-b07-v1" and p.seed == 20261117 and p.registered_on == "2026-11-17"
    assert "VALIDADO" in p.pass_rule and "NO VALIDADO" in p.reject_rule and "INSUFICIENTE" in p.reject_rule
    assert "1.500 partidos" in p.min_sample and "60 días" in p.min_sample
    assert proto.stamp("AD-B07")["fingerprint"] == PINNED["AD-B07"]


def test_the_validation_board_is_registered_before_it_reads_any_outcome() -> None:
    """AD-K02 (IA-113): the board's thresholds, its yardstick and its correction, fixed before the board looks at a result."""
    p = proto.require("AD-K02")
    assert p.version == "proto-ad-k02-v1" and p.seed == 20261117
    assert "Bonferroni" in p.primary_metric and "+6,24 %" in p.pass_rule and "ECE" in p.pass_rule
    assert proto.stamp("AD-K02")["fingerprint"] == PINNED["AD-K02"]


def test_the_credibility_by_type_is_registered_before_its_first_snapshot() -> None:
    """AD-C08 (IA-126): the minimum of resolved claims and the coverage of the interval, fixed before any credibility-v2 is read."""
    p = proto.require("AD-C08")
    assert p.version == "proto-ad-c08-v1" and p.seed == 20261117 and p.registered_on == "2026-11-17"
    assert "30 afirmaciones resueltas" in p.min_sample and "nunca sube ni baja un estado" in p.alternative
    assert proto.stamp("AD-C08")["fingerprint"] == PINNED["AD-C08"]


def test_the_extraction_protocol_is_registered_unsigned_before_the_bank_is_labelled() -> None:
    """AD-C09 (IA-127): extract-protocol-v1 - precision 47 of 50, corrected recall, labellers' agreement - registered before any page is
    labelled; it is the owner who signs it (scripts/ia_page_bank.py sign --confirm-owner), never the code, and row 17 stays as it is."""
    p = proto.require("AD-C09")
    assert p.version == "proto-ad-c09-v1" and p.seed == 20261117 and p.registered_on == "2026-11-17"
    assert "47 de sus 50" in p.pass_rule and "Bonferroni" in p.primary_metric and "fila 17" in p.pass_rule
    assert "nunca contra research v1" in p.question and "las etiquetas no entrenan nada" in p.split
    assert proto.stamp("AD-C09")["fingerprint"] == PINNED["AD-C09"]


def test_the_readers_and_sources_performance_is_registered_unsigned_with_its_power_before_any_report() -> None:
    """AD-K03 (IA-135): perf-v1 - each reader against the rules on the same selections, each source by type of fact - with the sample its
    power calculation asks (1.327 selections examined) fixed before the first report; the owner signs it, never the code."""
    p = proto.require("AD-K03")
    assert p.version == "proto-ad-k03-v1" and p.seed == 20261117 and p.registered_on == "2026-11-17"
    assert proto.n_for_mean(0.13, 0.01) == 1327 and "1.327" in p.min_sample and "Bonferroni" in p.primary_metric
    assert "ningún peso, umbral ni versión cambia" in p.alternative and "INSUFICIENTE" in p.reject_rule
    assert proto.stamp("AD-K03")["fingerprint"] == PINNED["AD-K03"]


def test_the_regression_of_the_replay_bank_is_registered_with_its_proposed_tolerance() -> None:
    """AD-K04 (IA-136): replay-regression-v1 - the upper end of the IC95 within 5 points, PROPOSED (the owner signs it), its causes
    and the rule that a verdict is never measured again over the same stored runs."""
    p = proto.require("AD-K04")
    assert p.version == "proto-ad-k04-v1" and p.seed == 20261111 and p.registered_on == "2026-11-17"
    assert "≤ 0,05" in p.pass_rule and "PROPUESTA" in p.pass_rule and "no se repite sobre las mismas ejecuciones" in p.stopping
    assert proto.stamp("AD-K04")["fingerprint"] == PINNED["AD-K04"]


def test_the_lab_lines_of_the_plan_pm_are_registered_before_their_export() -> None:
    """IA-154: PM-10-08, PM-08-07, PM-09-07 and one protocol per line of PM-12-03 (OP-26, OP-27, OP-29, OP-30; OP-28 stays with the
    Intelligence plan's E4/E6 and is not touched), registered on 21-nov-2026 before the lab-export-v2 export was read."""
    keys = {"PM-10-08", "PM-08-07", "PM-09-07", "PM-12-03-OP26", "PM-12-03-OP27", "PM-12-03-OP29", "PM-12-03-OP30"}
    assert set(proto.PM_LAB) == set(PINNED_PM) == keys
    assert not set(proto.PM_LAB) & set(proto.PROTOCOLS), "the signable catalogue (fbi.protosign, C-11) admits only INT-/AD- keys"
    for key in keys:
        p = proto.require(key)
        assert proto.fingerprint(p) == PINNED_PM[key], key
        assert "lab-export-v2" in p.data and p.version == f"proto-{key.lower()}-v1"
        assert proto.stamp(key)["fingerprint"] == PINNED_PM[key]
    # OP-29 is a new protocol: it does not repeat INT-A02 (rejected on 11-nov) and changes no figure
    assert "INT-A02" in proto.require("PM-12-03-OP29").question
    # nothing leaves the LAB: a pass is at most a candidate for the model gate, never production without the owner's signature
    for key in ("PM-12-03-OP26", "PM-12-03-OP27", "PM-12-03-OP29", "PM-12-03-OP30"):
        assert "firma del dueño" in proto.require(key).pass_rule
    assert "DM-14" in proto.require("PM-09-07").pass_rule
    assert "nunca baja un mínimo vigente" in proto.require("PM-10-08").pass_rule


PINNED_SA = {
    "SA-IA270-GUARD": "758ccb9a843506c85949d6443c50ae0f26ec8ad26728cb908fa8ba4c6aed4c05",
    "SA-IA279-ELIG": "54ac5727c993c8e4cecd678a60c4cc27d439f77badb06845e884e209e14de204",
}
PINNED_IA477 = {"SA-IA477-PICKS": "b2b93754895cee244db675979c6428107ed863e34bbb42f597196bca07f29c2d"}
PINNED_IA598 = {"SA-IA598-COUNTS": "43b60063bbabe0af5df9ed28d626fce464078a00f34c1a601ea9d97426dd2a79"}
"""The prices of the counts a day before a match (``fbi.picks.counts_ahead``): what it says is held in tests/unit/test_counts_ahead_ia598.py."""
PINNED_IA635 = {"SA-IA635-IDEAS": "ab8aaa87f50957629b8edcb2286ca24e7f6e4a598c18b4fea8a6624830074fc5",
                "SA-IA636-COUNTS": "8a3cec946193ef6b56e7530a92e72ea408e66e9984c0c48e32bfeea896d747b1"}
"""The picks born from the reading of their match (``fbi.picks.ideas``) and, apart, the ones of the corners, the cards and the shots: what they say is held in
tests/unit/test_pick_ideas_measure_ia635.py and test_pick_ideas_counts_ia636.py."""
PINNED_IA712 = {"SA-IA712-IDEAS2": "65d15bba85f268ac06e1ee05a440406c1875823c9d0624147187684406c91d4e"}
"""The same picks with the page's figure up to date (``ideas-v2``): the one before was closed without being looked at, and stays as it was written."""
PINNED_IA715 = {"SA-IA715-HORA": "0bc22fef43b56d00c0231aac44f70fd69634a089f729f4652e417c359c1d5656"}
"""The page's figure with the prices of now, in shadow (``fbi.research.fresh_figure``): what its rule says is held in tests/unit/test_fresh_figure_ia715.py."""
PINNED_IA722 = {"SA-IA722-PRECIO": "e8617aed882b943860ae4fb892a95b83e6c20e9b1a91fcc5c7a8bda28cb26d69",
                "SA-IA722-RAZONES": "a029c31ef253a0e045196277647d72dc3fb56212c000cecaa3b13413c04c6991",
                "SA-IA722-UNITS": "4cd9e55042a081b9d16444fcec667de76122fb010162cc5212c152227d670b01"}
"""What the units of the picks rest on (``fbi.research.units_forward``): what they say is held in tests/unit/test_units_forward_ia722.py."""


PINNED_IA726 = {"SA-IA726-PARLAYS": "a23ba367478864aa6d7d20fd3c99aeae04ed2d7b01ba38fbf7f795d46a88873d"}
"""Whether what is said of the parlays of the readings comes true (``fbi.picks.parlays.forward``): what it says is held in tests/unit/test_reading_parlays_ia726.py."""


PINNED_IA671 = {"SA-IA671-CLUB": "d4880e5a8bb921a77fe751c700625d2eb8e0690b5e826b26cab225f8e278ae36"}
PINNED_IA675 = {"SA-IA675-HECHOS": "51c95ffb6b6db5afa26ce2492c79ca3245072a014af7afe2d7440f6e0f58e016"}
"""Which facts of the reading say something the page's figure does not (``aftermath.facts``): what it says is held in tests/unit/test_reading_facts_ia675.py."""
PINNED_IA682 = {"SA-IA682-AMBOS": "101f741b5483aad2a9bfdaea36ee74fc964049583b288321cb27f2d32b0376a0"}
"""Whether both teams to score is still said with too much confidence (``aftermath.both``): what it says is held in tests/unit/test_both_score_in_january_ia682.py."""
PINNED_IA696 = {"SA-IA696-TEMPORADA": "defbb9bc674976ec281a42bd2710551f2008f7e45b63ec4062f8995180cf3746"}
"""Whether how a season ends comes true in the tables that close in 2027 (``scripts.lab_season_outlook``): what it says is held in tests/unit/test_lab_season_outlook_ia696.py."""
PINNED_IA699 = {"SA-IA699-FINALES": "b2a3360fc88849dc1ee677429c3154e5188b89f1b3ffbbe6b358ab12dbf925ba"}
"""The same where a phase after the table decides it (``scripts.lab_season_finals``): what it says is held in tests/unit/test_lab_season_finals_ia699.py."""

PINNED_IA724 = {"SA-IA724-RIESGOS": "c8ce0515f943c5bdc67e49e0f8cc56cdaebd1858d641cecc9140738a84646680"}
"""The twenty-two risks of a pick, measured again every month (``fbi.research.pick_risks``): what it says is held in tests/unit/test_pick_risks_ia724.py."""


def test_what_a_club_s_sheet_may_call_a_tendency_is_registered_before_its_data_ia671() -> None:
    """The owner's fourth decision (31-dic-2026): only a class of line that holds in the matches after it is called a tendency; and that moves no probability."""
    assert set(proto.LEARNING) == set(PINNED_IA671) | set(PINNED_IA675) | set(PINNED_IA682) | set(PINNED_IA696) | set(PINNED_IA699) | set(PINNED_IA724)
    assert all(proto.fingerprint(proto.require(key)) == fp for key, fp in {**PINNED_IA675, **PINNED_IA682, **PINNED_IA696, **PINNED_IA699, **PINNED_IA724}.items())
    assert not set(proto.LEARNING) & (set(proto.PROTOCOLS) | set(proto.PM_LAB) | set(proto.SA_GATES))
    p = proto.require("SA-IA671-CLUB")
    assert proto.fingerprint(p) == PINNED_IA671[p.key] == proto.stamp(p.key)["fingerprint"]
    assert (p.registered_on, p.seed) == ("2026-12-31", 20261231) and "se mira una vez" in p.split
    assert "0,50" in p.pass_rule and "0,30" in p.pass_rule and "No mueve una probabilidad" in p.pass_rule
    assert "conteo simple" in p.data and "número par de goles" in p.data and "el estudio no vale" in p.reject_rule


def test_the_activation_gates_that_change_a_selection_rule_are_registered_before_their_data_ia288() -> None:
    """IA-288 (5-dic-2026): FBI_PICK_DISPLAY_PROB=on and FBI_SHARED_ELIGIBILITY=on change what the value gate lets through, so each has a
    protocol registered before any selection it reads exists (created from 5-dic 05:00 UTC), evaluated once."""
    assert set(proto.SA_GATES) == set(PINNED_SA) | set(PINNED_IA477) | set(PINNED_IA598) | set(PINNED_IA635) | set(PINNED_IA712) | set(PINNED_IA715) | set(PINNED_IA722) | set(PINNED_IA726)
    assert all(proto.fingerprint(proto.require(key)) == fp for key, fp in {**PINNED_IA598, **PINNED_IA635, **PINNED_IA712, **PINNED_IA715, **PINNED_IA722, **PINNED_IA726}.items())
    assert not set(proto.SA_GATES) & set(proto.PROTOCOLS) and not set(proto.SA_GATES) & set(proto.PM_LAB)
    for key, fp in PINNED_SA.items():
        p = proto.require(key)
        assert proto.fingerprint(p) == fp, key
        assert p.registered_on == "2026-12-05" and "05:00 UTC" in p.data and "Prospectivo" in p.split
        assert "Una sola evaluación" in p.stopping and proto.stamp(key)["fingerprint"] == fp
    guard = proto.require("SA-IA270-GUARD")
    assert "0,20" in guard.unit and "nunca toca una probabilidad" in guard.pass_rule and "2.000" in guard.min_sample
    assert "no inferioridad" in proto.require("SA-IA279-ELIG").alternative


def test_the_rule_of_the_pick_of_the_day_by_its_argument_is_registered_before_its_first_pick_ia477() -> None:
    """IA-477 (17-dic-2026): ``daily-set-v8`` chooses the owner's evaluation set, so its protocol is registered before any pick it chose
    exists (chosen from 18-dic 05:00 UTC), measured first against the near-close price, evaluated once, and passing publishes nothing."""
    from fbi.picks import argued

    (key, fp), = PINNED_IA477.items()
    p = proto.require(key)
    assert proto.fingerprint(p) == fp and proto.stamp(key)["fingerprint"] == fp
    assert p.registered_on == "2026-12-17" and "05:00 UTC" in p.data and "Prospectivo" in p.split and "Una sola evaluación" in p.stopping
    assert argued.RULE_VERSION in p.data and argued.RULE_VERSION in p.unit and "valor al cierre" in p.primary_metric
    assert "no publica nada" in p.pass_rule and "FBI_PICKS_SOURCE" in p.pass_rule and "200 picks" in p.min_sample
    assert any("noticia a favor" in s for s in p.secondary), "the owner's hypothesis - the edge comes from the news - is measured apart"
    assert key in argued.__doc__


def test_the_no_price_calibrator_is_registered_before_its_measurement() -> None:
    """AD-B10 (IA-406): platt for the figures with no price at all, registered on 16-dec before the measurement reads any outcome."""
    p = proto.require("AD-B10")
    assert (p.version, p.registered_on, p.seed) == ("proto-ad-b10-v1", "2026-12-16", 20261217)
    assert "1.500" in p.min_sample and "0,03" in p.pass_rule and "no aplica" in p.pass_rule
    assert proto.stamp("AD-B10")["fingerprint"] == PINNED["AD-B10"]


def test_the_outcome_calibrator_is_registered_before_its_measurement() -> None:
    """AD-B11 (IA-407): a calibrator fitted on every outcome, for the figures with no price and the goals by half; registered on 16-dec."""
    p = proto.require("AD-B11")
    assert (p.version, p.registered_on, p.seed) == ("proto-ad-b11-v1", "2026-12-16", 20261218)
    assert "28 días" in p.split and "0,03" in p.pass_rule and "HTFT" in p.unit and "DC_1H" in p.unit
    assert proto.stamp("AD-B11")["fingerprint"] == PINNED["AD-B11"]


def test_the_raw_figure_is_judged_only_on_matches_after_its_registration() -> None:
    """AD-B12 (IA-407): the raw figure, calibrated on its own, judged from 16-dec (05:00 UTC) on; registered on 16-dec."""
    p = proto.require("AD-B12")
    assert (p.version, p.registered_on, p.seed) == ("proto-ad-b12-v1", "2026-12-16", 20261219)
    assert "16-dic-2026 a las 05:00 UTC" in p.data and "una sola vez" in p.stopping and "sin mirar" in p.stopping
    assert proto.stamp("AD-B12")["fingerprint"] == PINNED["AD-B12"]


def test_both_teams_to_score_with_an_old_price_is_judged_only_on_matches_after_its_registration() -> None:
    """AD-B13 (IA-407): a logit2 fitted on every outcome for both teams to score with a price older than six hours; registered on 16-dec."""
    p = proto.require("AD-B13")
    assert (p.version, p.registered_on, p.seed) == ("proto-ad-b13-v1", "2026-12-16", 20261220)
    assert "16-dic-2026 a las 05:00 UTC" in p.data and "+0,002" in p.pass_rule and "sin mirar" in p.stopping
    assert proto.stamp("AD-B13")["fingerprint"] == PINNED["AD-B13"]


def test_the_corners_and_yellow_cards_with_no_calibrator_are_registered_before_their_measurement() -> None:
    """AD-B14 (IA-410): the count markets of family-v1 that AD-B07 left without a calibrator, outcome-cal-v1 first and the raw figure only
    where it does not pass; registered on 16-dec before the measurement reads any outcome."""
    p = proto.require("AD-B14")
    assert (p.version, p.registered_on, p.seed) == ("proto-ad-b14-v1", "2026-12-16", 20261221)
    assert "YELLOW_1X2" in p.unit and "CORNERS_DC" in p.unit and "AD-B07" in p.unit and "Orden fijo" in p.pass_rule
    assert "1.500" in p.min_sample and "28 días" in p.split and "6 horas" in p.data
    assert proto.stamp("AD-B14")["fingerprint"] == PINNED["AD-B14"]
