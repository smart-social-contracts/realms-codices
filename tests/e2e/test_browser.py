"""The codices in a browser: the people of a realm use the pages of Realms GOS, on a local network (`realms local`) that
runs the release REALMS_GOS, with the codex of this checkout. One film for each codex, in the folder FILMS; without that
folder these tests are skipped.

The tests of a codex are one story, in order. Who is not on the screen acts through the realm's operations.
"""

import hashlib
import json
import os
import re
import time
from decimal import Decimal

import pytest
from conftest import FILMS, ROOT, Realm
from test_every_codex import CODICES, MEMBERS, govern, settle

expect = pytest.importorskip("playwright.sync_api").expect
PORT, LEDGER = int(os.environ.get("PORT", 8391)), "ryjl3-tyaaa-aaaaa-aaaba-cai"  # the ICP ledger, as on the mainnet
PROPOSAL = "[data-proposal-id]"
JOIN_SCREEN = "# Before you join\nThis realm is a test.\n☐ I accept the rules of this realm"
NET, SIZE = f"http://127.0.0.1:{PORT}", {"width": 1280, "height": 800}
# A page around the realm's, as gos.earth has: it signs its member in, and says who that is and what happens.
AROUND = """<!doctype html><meta charset="utf-8"><style>html,body{margin:0;height:100%%;font:20px system-ui;overflow:hidden}
#bar{height:76px;background:#101828;color:#fff;display:flex;align-items:center;gap:18px;padding:0 24px;box-sizing:border-box}
#who{background:#2e90fa;border-radius:99px;padding:6px 16px;white-space:nowrap}
iframe{border:0;width:100%%;height:calc(100%% - 76px)}</style>
<div id="bar"><span id="who"></span><span id="say"></span></div><iframe id="realm" src="%(site)s%(path)s"></iframe><script>
const realm = document.getElementById('realm').contentWindow;
addEventListener('message', (e) => {
  if (e.source !== realm || e.data?.type !== 'bridge:hello') return;
  const {port1, port2} = new MessageChannel(), backendCanisterId = '%(backend)s';
  port1.onmessage = async ({data}) => data?.type === 'auth:request-delegation' && port1.postMessage({type: 'auth:delegation',
    payload: {...await signDelegation(data.payload.sessionPublicKeyDer), backendCanisterId}});
  realm.postMessage({type: 'bridge:init'}, '*', [port2]);
  port1.postMessage({type: 'config:realm', payload: {backendCanisterId, frontendCanisterId: '%(frontend)s', env: 'local', path: '%(path)s'}});
});</script>"""


class Purse:
    """The local network's ICP ledger, whose first tokens are the anonymous principal's."""

    def mint(self, owner, amount, subaccount=None):
        from ic.candid import Types, encode
        from ic.principal import Principal

        blob = Types.Opt(Types.Vec(Types.Nat8))
        to = Types.Record({"owner": Types.Principal, "subaccount": blob})
        arg = Types.Record({"to": to, "amount": Types.Nat, "fee": Types.Opt(Types.Nat), "memo": blob, "from_subaccount": blob,
                            "created_at_time": Types.Opt(Types.Nat64)})
        value = {"to": {"owner": Principal.from_str(owner).bytes, "subaccount": [subaccount] if subaccount else []},
                 "amount": amount, "fee": [], "memo": [], "from_subaccount": [], "created_at_time": []}
        return agent(None).update_raw(LEDGER, "icrc1_transfer", encode([{"type": arg, "value": value}]))


def key(name):
    from ic.identity import Identity

    return Identity(privkey=hashlib.sha256(name.encode()).hexdigest()) if name else Identity(anonymous=True)


def agent(name):
    from ic.agent import Agent
    from ic.client import Client

    return Agent(key(name), Client(NET))


class Site(Realm):
    """A realm of ``codex`` on the local network, and the browser its people use."""

    def __init__(self, codex, browser):
        from realms.cli.commands import local

        self.codex, self.browser, self.ledger = codex, browser, Purse()
        self.voters = [n for n, seat in CODICES[codex][1].items() if seat.startswith(CODICES[codex][0].lower() or "-")]
        state = local.start_command(PORT, os.environ["REALMS_GOS"], yes=True, fresh=True, founder=self.who("founder"))
        self.id, self.frontend = (state["canisters"][c] for c in ("realm_backend", "realm_frontend"))
        packages = local.codex_packages(str(ROOT / "codices" / codex), os.environ["REALMS_GOS"])
        local.publish_command([str(p) for p in packages if p.name not in local.require_state()["published"]])
        local.setup_command(codex, None, LEDGER, before_launch=self.in_setup)
        self.show(record_video_dir=FILMS, record_video_size=SIZE)

    def in_setup(self):
        from realms.cli.commands import local

        local.op(local.require_state(), "setup_step", {"step": "tokens", "accounting_currency": "ICP",  # as the wizard does
                                                       "accounting_currency_decimals": 8, "token_canister_id": LEDGER})
        local.op(local.require_state(), "host_join_screen", {"text": JOIN_SCREEN})  # as the host does
        settle(self, CODICES[self.codex][1])

    def show(self, **film):
        """Open a new window."""
        self.page = self.browser.new_context(viewport=SIZE, **film).new_page()
        self.page.set_default_timeout(60_000)
        self.page.expose_function("signDelegation", self.sign)
        self.page.route(re.compile(r"^http://\w+\.localhost/"), self.around)

    def who(self, name):
        return key(name).sender().to_str()

    def call(self, op, who, query=False, **args):
        from ic.candid import Types, encode

        text = encode([{"type": Types.Text, "value": op}, {"type": Types.Text, "value": json.dumps(args)}])
        ask = agent(who).query_raw if query else agent(who).update_raw
        return json.loads(ask(self.id, "read" if query else "run", text)[0]["value"])

    def read(self, op, who="founder", **args):
        return self.ok(op, who, query=True, **args)

    def sign(self, session):
        """The member on the screen lets the page's own key act for them, for an hour."""
        from ic.utils import to_request_id

        until, member = time.time() + 3600, key(self.member)
        grant = {"pubkey": bytes(session), "expiration": int(until) * 10**9}
        signature = member.sign(b"\x1aic-request-auth-delegation" + to_request_id(grant))[1]
        return {"expiresAt": until * 1000, "delegation": {"publicKey": member.der_pubkey.hex(), "delegations": [
            {"signature": signature.hex(), "delegation": {"pubkey": grant["pubkey"].hex(), "expiration": f"{grant['expiration']:x}"}}]}}

    def around(self, route):
        route.fulfill(content_type="text/html", body=AROUND % {
            "site": f"http://{self.frontend}.localhost:{PORT}", "path": self.path, "backend": self.id, "frontend": self.frontend})

    def open(self, name, role, path, say):
        """``name`` opens ``path`` of the realm; the frame of the page, once it shows something."""
        self.member, self.path = name, f"{path}{'&' if '?' in path else '?'}portal=1"
        self.page.goto(f"http://{name}.localhost/")
        self.page.evaluate("who => document.getElementById('who').textContent = who", f"{name.title()}, {role}")
        self.say(say, 1.5 if say else 0)
        return self.page.frame_locator("#realm")

    def say(self, text, stay=1.5):
        self.page.evaluate("text => document.getElementById('say').textContent = text", text)
        self.page.wait_for_timeout(stay * 1000)

    def extension(self, name, role, extension, say):
        """``name`` opens the page of ``extension``; what it shows."""
        shown = self.open(name, role, f"/extensions/{extension}", say).locator(f"[data-extension-id={extension}]")
        return shown.frame_locator("iframe") if extension == "member_dashboard" else shown

    def propose_poll(self, name, role, title):
        """``name`` fills in the form of the voting page, for who decides in this codex. Returns the proposal's id."""
        page = self.extension(name, role, "voting", f"{name.title()} makes a proposal.")
        page.get_by_role("button", name="Submit Proposal").click()
        page.locator("#rt-type").select_option("poll")
        page.locator("#rt-org").select_option(CODICES[self.codex][0])
        page.locator("#rt-title").fill(title)
        page.locator("#rt-desc").fill("Twelve trees and a bench.")
        page.get_by_role("button", name="Submit Proposal").click()
        card = page.locator(PROPOSAL, has_text=title)
        expect(card).to_be_visible()
        self.say("Whoever may vote sees it now.", 3)
        return card.get_attribute("data-proposal-id")

    def vote_yes(self, name, role, title, say):
        """``name`` votes yes on the proposal ``title`` from the voting page, which is returned."""
        page = self.extension(name, role, "voting", say)
        yes = page.locator(PROPOSAL, has_text=title).get_by_role("button", name="Yes", exact=True)
        yes.scroll_into_view_if_needed()
        yes.click()
        return page

    def pay_bill(self, name, role, say):
        """``name`` pays the first bill of their dashboard: the money goes where the page says."""
        page = self.extension(name, role, "member_dashboard", say)
        page.get_by_role("button", name="💳 Pay").first.click()
        amount = page.get_by_text("Exact Amount to Send").locator("..").locator("code").inner_text()
        place = page.get_by_text("Subaccount (Hex)").locator("..").locator("code").inner_text()
        self.say(f"The page says where to send the money: {amount}.")
        self.ledger.mint(self.id, int(Decimal(amount.split()[0]) * 10**8), bytes.fromhex(place))
        page.get_by_role("button", name="Close").click()
        page.get_by_role("button", name="↻ Refresh").first.click()
        expect(page.get_by_role("cell", name="Paid", exact=True).first).to_be_visible()
        expect(page.get_by_role("button", name="💳 Pay")).to_have_count(0)
        self.say("The realm has found it on the ledger: paid.", 3)


@pytest.fixture(scope="module", params=CODICES)
def site(request):
    from playwright.sync_api import sync_playwright
    from realms.cli.commands import local

    expect.set_options(timeout=60_000)
    os.environ["REALMS_LOCAL_HOME"] = os.path.join(FILMS, "network-" + request.param)  # never one's own realm
    with sync_playwright() as playwright:  # the page around is served by nobody, so Chromium takes it for a stranger's
        browser = playwright.chromium.launch(args=["--disable-features=LocalNetworkAccessChecks"])
        try:
            out = Site(request.param, browser)
            film = out.page
            yield out
            film.context.close()
            film.video.save_as(os.path.join(FILMS, f"{request.param}.webm"))
            film.video.delete()
        finally:
            local.stop_command(quiet=True)


def test_a_newcomer_joins_with_an_invitation(site):
    inviter = "founder" if site.codex == "agora" else "paula"  # a minister, or a registrar
    code = site.ok("invite_create", inviter, max_uses=1)["invite"]["code"]
    page = site.open("nora", "a newcomer", f"/join?code={code}", "Nora joins with an invitation.")
    page.locator("#join-terms-agree").check()
    page.get_by_role("button", name="Continue").click()
    page.get_by_role("button", name="Join Realm").click()
    expect(page.get_by_text("You've successfully joined the realm")).to_be_visible()
    site.say("She is a citizen.", 3)


def test_who_governs_decides_and_nobody_else(site):
    first, *others, last = site.voters or [*MEMBERS, "founder"]
    role = {"agora": "in Parliament", "dominion": "in the Government", "syntropia": "a citizen"}[site.codex]
    proposal = site.propose_poll(first, role, "A park by the river")
    page = site.vote_yes("nora", "a newcomer", "A park by the river", "Nora tries to vote …")
    expect(page.get_by_text(re.compile("proposal_vote|eligible|suspended"))).to_be_visible()
    site.say("… and the realm refuses.", 3)
    for name in [first, *others]:
        site.ok("proposal_vote", name, proposal=proposal, choice="yes")
    page = site.vote_yes(last, role, "A park by the river", f"The others have voted yes. {last.title()} is the last.")
    expect(page.locator(PROPOSAL, has_text="A park by the river").get_by_text("Accepted")).to_be_visible()
    site.say("Decided.", 3)


def test_the_codex_bills_and_a_citizen_pays(site):
    if site.codex == "syntropia":
        site.pay_bill("nora", "a newcomer", "Nora owes a deposit: a house in a zone. Until then she has no vote.")
        site.propose_poll("ana", "a citizen", "A bridge")
        page = site.vote_yes("nora", "a citizen", "A bridge", "Now Nora votes like everybody.")
        expect(page.get_by_text("You voted: Yes.").first).to_be_visible()
    govern(site, "realm_stage_set", *["nora"][:site.codex == "syntropia"], stage="beta")
    for _ in range(60):
        if any(i["status"] == "pending" for i in site.invoices("ana")):
            break
        time.sleep(2)
    site.pay_bill("ana", "a citizen", "The realm has entered beta, and the codex has billed the fee.")
    assert all(i["status"] == "paid" for i in site.invoices("ana")) and site.healthy()


def test_a_judge_rules_on_a_dispute(site):
    page = site.extension("ana", "a citizen", "justice_litigation", "Ana takes Ben to court.")
    page.get_by_role("button", name="Create litigation", exact=True).click()
    page.locator("#jl-defendant").fill(site.who("ben"))
    page.locator("#jl-title").fill("The fence")
    page.get_by_role("button", name="Create Litigation", exact=True).click()
    expect(page.get_by_text(re.compile(r"Litigation case \S+ created!"))).to_be_visible()
    site.say("The dispute is filed.", 3)
    page = site.extension("julia", "a judge", "justice_litigation", "Julia, a judge, takes the case.")
    page.get_by_text("The fence").first.click()
    page.get_by_label("Court ID").fill(site.court)
    page.get_by_role("button", name="Accept", exact=True).click()
    expect(page.get_by_text("CASE-1").first).to_be_visible()
    site.ok("case_assign", "julia", case="CASE-1", judge=site.judge)  # no page does this
    page = site.extension("julia", "a judge", "justice_litigation", "She writes the verdict.")
    ruling = page.get_by_role("button", name="Execute Verdict", exact=True)
    ruling.first.click()
    page.locator("#jl-verdict-decision").fill("Ben moves the fence.")
    page.locator("#jl-verdict-reasoning").fill("It stands on Ana's land.")
    ruling.last.click()
    expect(page.locator("#jl-verdict-decision")).to_have_count(0)
    page = site.extension("ana", "a citizen", "justice_litigation", "Ana reads what the judge decided.")
    page.get_by_text("The fence").first.click()
    expect(page.get_by_text("Ben moves the fence.").first).to_be_visible()
    site.say("The verdict.", 3)


def test_every_page_of_the_menu_opens(site):
    """For a citizen and for who governs, each with their own menu. Not in the film."""
    site.page.context.close()
    site.show()
    wrong = []
    site.page.on("pageerror", lambda error: wrong.append((site.path, str(error))))
    site.page.on("console", lambda said: said.type == "error" and wrong.append((site.path, said.text)))
    for name in ("nora", "paula"):
        links = site.open(name, "", "/extensions/voting", "").locator("aside nav a[href]")
        expect(links.get_by_text("Justice").first).to_be_attached()  # the menu is complete
        menu = {a.get_attribute("href") for a in links.all()}
        assert len(menu) > 10
        for path in sorted(menu):
            page = site.open(name, "", path, "")
            if path.startswith("/extensions/"):
                expect(page.locator(f"[data-extension-id={path.rpartition('/')[2]}]")).to_be_visible()
            expect(page.locator("aside").get_by_text("Justice").first).to_be_attached()
            site.page.wait_for_timeout(500)
            expect(page.locator("body")).not_to_contain_text("Loading")
            wrong += [(path, text) for text in re.findall(
                r"Failed to load.*|.*could not be (?:loaded|read).*|Something went wrong.*|unknown operation.*|needs [a-z]+\.[a-z_]+",
                page.locator("body").inner_text())]
    assert not [w for w in wrong if "Content Security Policy" not in w[1]]  # the dashboard's translations, in any realm
