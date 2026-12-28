"""What happens when someone joins."""

from ggg_sdk import hook, realm

from .debts import bill
from .launch import arrives
from .settings import BILLING, DASHBOARD, fee
from .words import BILLED, NAME, WELCOME


@hook
def on_user_register(args):
    """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
    user, due, stage = args["user"], fee("registration"), realm.stage
    if not arrives(user):
        return {"stage": stage}
    if stage in BILLING and due > 0:
        runs = bill([user], due, "registration")
        realm.effect("codex_remember", part="billed", memory=runs)
        realm.notify(user, "Welcome to " + NAME, BILLED + " Please settle your registration invoice (`%s %s`) in the "
                     "*Invoices* section. The **AI Assistant** can help you at any time." % (due, realm.currency),
                     "welcome", DASHBOARD)
        return {"invoice": runs[-1][0]}
    realm.notify(user, "Welcome to " + NAME, WELCOME + " Questions? Ask the **AI Assistant**.", "welcome", DASHBOARD)
    return {"stage": stage}
