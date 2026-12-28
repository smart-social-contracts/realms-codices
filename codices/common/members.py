"""What happens when someone joins."""

from ggg_sdk import hook, realm

from .debts import bill
from .settings import BILLING, DASHBOARD
from .words import BILLED, NAME, WELCOME


@hook
def on_user_register(args):
    """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
    user, fee, stage = args["user"], realm.setting("fees.registration", 0), realm.stage
    if stage in BILLING and fee > 0:
        runs = bill([user], fee, "registration")
        realm.effect("codex_remember", part="billed", memory=runs)
        realm.notify(user, "Welcome to " + NAME, BILLED + " Please settle your registration invoice (`%s %s`) in the "
                     "*Invoices* section. The **AI Assistant** can help you at any time." % (fee, realm.currency),
                     "welcome", DASHBOARD)
        return {"invoice": runs[-1][0]}
    realm.notify(user, "Welcome to " + NAME, WELCOME + " Questions? Ask the **AI Assistant**.", "welcome", DASHBOARD)
    return {"stage": stage}
