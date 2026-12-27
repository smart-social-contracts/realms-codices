"""What happens when someone joins."""

from ggg_sdk import hook, realm

from .debts import bill
from .settings import BILLING, DASHBOARD, NAME


@hook
def on_user_register(args):
    """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
    user, fee, stage = args["user"], realm.setting("fees.registration", 0), realm.stage
    if stage in BILLING and fee > 0:
        runs = bill([user], fee, "registration")
        realm.effect("codex_remember", part="billed", memory=runs)
        realm.notify(user, "Welcome to " + NAME,
                     "Your account has been migrated into **%s**. Please settle your registration invoice "
                     "(`%s %s`) in the *Invoices* section. The **AI Assistant** can help you at any time."
                     % (NAME, fee, realm.currency), "welcome", DASHBOARD)
        return {"invoice": runs[-1][0]}
    realm.notify(user, "Welcome to " + NAME,
                 "Your account has been migrated into **%s** during the **%s** phase. **Nothing to pay for now.** "
                 "Your member dashboard shows your declaration and any *potential future* tax deadlines so you "
                 "can prepare ahead of the beta transition. Questions? Ask the **AI Assistant**." % (NAME, stage),
                 "welcome", DASHBOARD)
    return {"stage": stage}
