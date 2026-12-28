"""The taxes the city has voted, billed by the codex: no officer assesses them."""

# A tax is voted, never set by an office: Switzerland, Federal Constitution Art. 127 (its basis is in the law). So the codex
# bills only what a proposal adopted, from the first vote on. A later policy starts with the next period, as a tax reaches
# back to none that is over (Germany's Constitutional Court, BVerfGE 13, 261).
#
# A tax that citizens declare themselves is billed as they declare it, by the realm.

from ggg_sdk import hook, realm

from .settings import BILLING, EVERY

TAXPAYERS = 50  # billed in a run


def start_taxes():
    realm.schedule(bill_taxes, EVERY)


def period_of(day):
    """The tax period of the date ``day``: its year, or the first month of as many as `taxes.period_months` says."""
    months = int(realm.setting("taxes.period_months", 12))
    return day[:4] if months >= 12 else "%s-%02d" % (day[:4], (int(day[5:7]) - 1) // months * months + 1)


@hook
def bill_taxes(args):
    kept = realm.memory.get("taxes") or {}
    if not kept.get("voted"):
        latest = realm.call("proposal_list", status="executed", newest_first=True, count=50)["proposals"]
        if not any((p.get("action") or {}).get("op") == "tax_policy_propose" for p in latest):
            return {"voted": False}
        kept = {"voted": True}
        realm.effect("codex_remember", part="taxes", memory=kept)
    period = period_of(realm.today)
    # What the realm answered in the last run, as text: with no number in ``next`` that page was the last one or, with none
    # in ``count`` either, it failed. Then the period starts again: the realm skips whoever is billed for it already.
    last = kept.get("period")
    if last and (period < last or period.startswith(last)):
        period = last  # where the city changed how long a period is, this part of the year is billed already
    going_on = last == period
    after, answered = (str(kept.get(k)).isdigit() and going_on for k in ("next", "count"))
    if realm.stage not in BILLING or answered and not after:
        return {"billed": last}
    billed = realm.effect("tax_assess", period=period, count=TAXPAYERS, **{"from": int(kept["next"]) if after else 1})
    realm.effect("codex_remember", part="taxes",
                 memory={"voted": True, "period": period, "next": billed["next"], "count": billed["count"]})
    return {"period": period}
