"""Critical mass: with enough citizens, the city is asked whether to enter beta, where money starts to flow."""

# Not taken from a country, as none has such stages. The codex only asks: any citizen can propose the same before that.

from ggg_sdk import hook, realm

from .billing import PAGE
from .settings import EVERY

COUNTED = 10  # pages in a run: a big city is counted over several


def start_counting():
    realm.schedule(count_citizens, EVERY)


@hook
def count_citizens(args):
    kept, wanted = realm.memory.get("growth") or {}, realm.setting("lifecycle.critical_mass", 0)
    if realm.stage != "alpha" or kept.get("asked") or wanted <= 0:
        return {}
    place, count = kept.get("from") or 1, kept.get("count") or 0
    for _ in range(COUNTED):
        page = realm.call("user_list", count=PAGE, **{"from": place})
        count += sum(u.get("status") == "active" for u in page["users"])
        place = page.get("next")
        if not place:
            break
    asked = count >= wanted
    if asked:
        realm.effect("proposal_create", title="Enter beta: the city has reached its critical mass",
                     description="The city has %d citizens. In beta the monthly fee, the salaries of its helpers and the "
                                 "taxes it has voted begin." % count,
                     action={"op": "realm_stage_set", "args": {"stage": "beta"}})
    realm.effect("codex_remember", part="growth",
                 memory={"from": place, "count": count if place else 0, "asked": asked})
    return {"citizens": count, "asked": asked}
